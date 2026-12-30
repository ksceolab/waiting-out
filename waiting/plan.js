// 시간 계산과 갈 곳 고르기만 모았다. 단위는 분.

// 자리가 꽉 찬 식당에서는 (한 팀이 앉아 있는 시간 ÷ 테이블 수)마다 한 자리가 난다.
export const MEAL = 34; // 통계청 2024년 생활시간조사, 점심 식사 시간(저녁은 35분)
export const TABLES = 22; // 2021 외식업체 식재료 구매현황 보고서, 매출 5억 원 이상 업체의 평균 테이블 수
export const TABLES_ALL = 12.1; // 같은 보고서, 일반음식점 평균
export const PER_TABLE = 8.4; // 같은 보고서, 일반음식점 평균 신고면적 102.2㎡ ÷ 테이블 12.1개. 매출 5억 원 이상도 184.3㎡ ÷ 22개로 같다
// 서울시에 신고된 면적으로 어림한 테이블 수. 아주 큰 곳은 60개까지만 본다
export const tablesOf = (m2) => (m2 ? Math.min(60, Math.max(2, Math.round(m2 / PER_TABLE))) : 0);
export const MEAL_URL = "https://www.segye.com/newsView/20250728509117";
export const TABLES_URL = "https://www.krei.re.kr/attach/pdf/e1832dc4-d1ae-49a9-88e2-40917b1d2faf.pdf";

export const key = (p) => `${p.lat},${p.lon}`;
export const routeId = (stops) => stops.map(key).join(">");

export function metres(a, b) {
  const rad = Math.PI / 180;
  const x = (b.lon - a.lon) * rad * Math.cos(((a.lat + b.lat) / 2) * rad), y = (b.lat - a.lat) * rad;
  return Math.hypot(x, y) * 6371000;
}
const walkMin = (m) => Math.max(1, Math.ceil(m / 67)); // 1분에 67m

// 처음 넣은 팀 수와 지금 팀 수로 실제 속도를 잰다. 5분, 2팀은 지나야 믿는다.
export function measuredPace(first, teams, now) {
  const gone = first.teams - teams, min = (now - first.at) / 60000;
  return gone >= 2 && min >= 5 ? min / gone : null;
}

// 전에 이 식당에서 기다린 기록으로 한 팀에 걸리는 시간을 낸다. 최근 다섯 번만 본다.
export function pastPace(log) {
  const last = log.slice(-5), gone = last.reduce((s, r) => s + r.gone, 0);
  return gone ? last.reduce((s, r) => s + r.min, 0) / gone : null;
}

// 내 차례까지 남은 시간. spare는 먼저 돌아올 여유.
// past는 전에 이 식당에서 재어 둔 속도.
export function waitFor({ teams, mins, pace, past, tables, m2 }) {
  if (mins) return { how: "app", min: mins, spare: 10 };
  if (pace) return { how: "real", min: Math.round(teams * pace), spare: 10 };
  if (past) return { how: "past", min: Math.round(teams * past), spare: 10 };
  if (!tables && m2) return { how: "area", min: Math.round((teams * MEAL) / tablesOf(m2)), spare: 10 };
  return { how: "guess", min: Math.round((teams * MEAL) / (tables || TABLES)), spare: 5 };
}

const CHAIN = /스타벅스|이디야|투썸|커피빈|할리스|탐앤탐스|빽다방|메가|엔젤리너스|공차|파스쿠찌|컴포즈|더벤티|설빙/;
const SHOP = /가게|책방|화방/;
// 가 볼 만한 정도. AI 서비스 여러 곳이 말한 카페일수록 높다.
const worth = (p) => (p.about ? 0.5 : 0) + (p.ai ? 1.5 + p.ai * 0.6 : p.kind !== "카페" ? (SHOP.test(p.kind) ? 1.3 : 1.7) : CHAIN.test(p.name) ? 0.3 : 0.8);
const least = (p) => (p.kind === "카페" ? 20 : 12); // 이보다 짧으면 권하지 않는다
const most = (p) => (p.kind === "카페" ? 40 : SHOP.test(p.kind) ? 25 : 45); // 이보다 길면 지루하다고 본다

// stops를 차례로 들르고 돌아오는 길. road는 실제 걷는 거리, 없으면 직선보다 30% 더 걷는다고 본다.
export function route(eat, stops, free, road) {
  const pts = [eat, ...stops, eat];
  const legs = pts.slice(1).map((p, i) => walkMin(road?.legs?.[i] ?? metres(pts[i], p) * 1.3));
  const rest = free - legs.reduce((a, b) => a + b, 0);
  // 두 곳이면 첫 곳은 45%까지만 머물고 나머지는 카페에서 쉰다
  const firstStay = Math.min(most(stops[0]), Math.floor(rest * 0.45));
  const stays = stops.length === 1 ? [rest] : [firstStay, rest - firstStay];
  const walk = legs.reduce((a, b) => a + b, 0);
  const score = stops.reduce((s, p, i) => s + worth(p) - Math.max(0, stays[i] - most(p)) / 8, 0) - (walk / free) * 4 - (stops.length - 1) * 0.6 - Math.max(0, walk - 35) / 5;
  return { id: routeId(stops), stops, legs, stays, walk, score, ok: stops.every((p, i) => stays[i] >= least(p)) };
}

// 기다리는 시간에 맞는 길을 좋은 순서로. 짧으면 가까운 한 곳, 길면 더 먼 곳이나 두 곳이 앞에 온다.
export function options(eat, places, wait, roads = new Map()) {
  const free = wait.min - wait.spare;
  const near = places.filter((p) => key(p) !== key(eat) && metres(eat, p) * 1.3 < (free / 2) * 67);
  const make = (stops) => route(eat, stops, free, roads.get(routeId(stops)));
  const one = near.map((p) => make([p])).filter((o) => o.ok).sort((a, b) => b.score - a.score);
  const cafes = one.filter((o) => o.stops[0].kind === "카페").slice(0, 14), sights = one.filter((o) => o.stops[0].kind !== "카페").slice(0, 14);
  const two = sights.flatMap((s) => cafes.map((c) => make([s.stops[0], c.stops[0]]))).filter((o) => o.ok);
  return [...one, ...two].sort((a, b) => b.score - a.score);
}

// 가 보니 줄이 길 때: 지금 있는 곳(here)에서 가깝고, 차례 전에 식당으로 돌아올 수 있는 곳. left는 돌아와 있어야 할 때까지 남은 시간
export function instead(eat, here, places, left) {
  return places.filter((p) => key(p) !== key(eat) && key(p) !== key(here)).map((p) => {
    const there = walkMin(metres(here, p) * 1.3), back = walkMin(metres(p, eat) * 1.3);
    return { p, there, stay: left - there - back };
  }).filter((x) => x.stay >= 15).sort((a, b) => a.there - (a.p.about ? 4 : 0) - (b.there - (b.p.about ? 4 : 0)))[0] ?? null;
}

// 목록에 비슷한 것만 늘어서지 않게, 이미 나온 장소가 든 길은 건너뛴다
export function varied(list, shown, n) {
  const seen = new Set(shown?.stops.map(key)), out = [];
  for (const o of list) {
    if (out.length === n) break;
    if (o.stops.some((p) => seen.has(key(p)))) continue;
    o.stops.forEach((p) => seen.add(key(p)));
    out.push(o);
  }
  return out;
}
