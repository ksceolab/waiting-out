import { options, varied, instead, route, measuredPace, pastPace, waitFor, metres, key, MEAL, TABLES, tablesOf, PER_TABLE, TABLES_ALL, MEAL_URL, TABLES_URL } from "./plan.js";
import { makeRope } from "./rope.js";

const $ = (id) => document.getElementById(id);
const el = (tag, text = "", props = {}) => Object.assign(document.createElement(tag), { textContent: text, ...props });
const clock = (t) => { const d = new Date(t), h = d.getHours(); return `${h < 12 ? "오전" : "오후"} ${h % 12 || 12}시${d.getMinutes() ? ` ${d.getMinutes()}분` : ""}`; };
const genrank = (q) => `https://www.genrank.com/ko-kr/q/${q}`;
const entity = (e) => `https://www.genrank.com/ko-kr/e/${encodeURIComponent(e)}`;
const day = (w) => { const [, m, d] = w.split("-").map(Number); return `${m}월 ${d}일`; };
const weeks = (a) => `${day(a.weeks[0])}~${day(a.weeks.at(-1))} 주 측정`;
const out = (text, href) => el("a", text, { href, target: "_blank", rel: "noopener" });
const plain = (s) => s.toLowerCase().replace(/[\s·.,&()\-]/g, "");
const KEY = "waiting3";

const page = document.body.dataset; // eat: 식당 페이지면 "지역|이름", home: 첫 화면이면 있음
let all, pool = [], example = false; // example: 아직 숫자를 안 넣어서 예로 보여 주는 중
let eat = null, picked = null, base = 0, first = null; // base: 숫자를 마지막으로 넣은 시각, first: 처음 넣은 팀 수와 시각
let skip = new Set(), swapped = ""; // skip: 가 보니 줄이 길었던 곳, swapped: 다른 곳으로 바꿨을 때 할 말
let loose = false; // 고리를 장소가 아닌 곳에 놓아 두었는지
let leaveAt = Infinity, shown = null, away = false; // shown: 지금 보여 주는 길, away: 이미 나가 있을 만큼 시간이 지났는지

const teams = () => Math.min(300, Math.max(0, Math.round(Number($("teams").value) || 0)));
const mins = () => Math.min(600, Math.max(0, Math.round(Number($("mins").value) || 0)));
const tables = () => Math.min(200, Math.max(0, Math.round(Number($("tables").value) || 0)));
const save = () => { if (example) return; try { localStorage.setItem(KEY, JSON.stringify(eat && { eat: key(eat), name: eat.name, from: eat.from, teams: teams(), mins: mins(), tables: tables(), first, picked: shown && picked, base })); } catch {} };

// ---- 내 웨이팅 기록: 몇 팀이 몇 분에 줄었는지 이 휴대폰에만 남긴다 ----
const LOG = "waitinglog1";
let log = [], pending = null, timer; // pending: 숫자를 다 고칠 때까지 잠깐 들고 있는 기록
try { const v = JSON.parse(localStorage.getItem(LOG)); if (Array.isArray(v)) log = v.filter((r) => r.gone > 0 && r.min > 0 && r.name); } catch {}
const place = (p) => `${key(p)}|${p.name}`;
function writeLog(next) {
  log = next.slice(-50);
  try { localStorage.setItem(LOG, JSON.stringify(log)); return true; } catch { return false; }
}
function keep() {
  clearTimeout(timer);
  if (!pending) return true;
  const r = pending; pending = null;
  return writeLog([...log.filter((x) => x.at !== r.at), r]);
}
function note() {
  clearTimeout(timer); pending = null;
  if (example || !eat || !first || !measuredPace(first, teams(), base)) return;
  pending = { place: place(eat), name: eat.name, at: first.at, gone: first.teams - teams(), min: Math.round((base - first.at) / 60000) };
  timer = setTimeout(() => { keep(); renderLog(); }, 2500); // 45를 35로 고치는 중에 지나가는 "3"은 남기지 않는다
}
document.addEventListener("visibilitychange", () => { if (document.hidden) keep(); });
const date = (t) => { const d = new Date(t); return `${d.getMonth() + 1}월 ${d.getDate()}일`; };
function renderLog(said = "", undo) {
  const box = $("log");
  box.hidden = !log.length && !said;
  box.replaceChildren(el("h2", "내 웨이팅 기록"));
  if (said) box.append(el("p", said, { className: "done" }));
  if (undo) { const b = el("button", "잘못 눌렀어요. 되돌리기", { type: "button" }); b.onclick = undo; box.append(b); }
  if (log.length) {
    const ul = el("ul");
    for (const r of [...log].reverse().slice(0, 10)) {
      const li = el("li"), del = el("button", "지우기", { type: "button", ariaLabel: `${r.name} ${date(r.at)} 기록 지우기` }), t = el("div");
      t.append(el("b", r.name), el("span", `${date(r.at)}, ${r.min}분 동안 ${r.gone}팀 (한 팀에 ${(r.min / r.gone).toFixed(1)}분)`));
      del.onclick = () => { clearTimeout(timer); pending = null; writeLog(log.filter((x) => x !== r)); renderLog(); render(); };
      li.append(t, del); ul.append(li);
    }
    box.append(ul);
  }
  box.append(el("p", "같은 식당에 다시 가면 이 속도로 계산해요. 기록은 이 휴대폰에만 남아요.", { className: "src" }));
}
// 들어갔을 때: 걸린 시간을 남기고 끝낸다
function entered() {
  const now = Date.now(), min = Math.round((now - first.at) / 60000), who = eat, was = { eat, picked, first, base, away }, old = log;
  clearTimeout(timer); pending = null;
  let said = "기다린 시간이 5분보다 짧거나 두 팀이 안 돼서 기록하지 않았어요.";
  if (min >= 5 && first.teams >= 2) {
    pending = { place: place(who), name: who.name, at: first.at, gone: first.teams, min };
    said = keep() ? `${who.name}, ${first.teams}팀에 ${min}분 걸렸어요. 맛있게 드세요!` : "이 브라우저가 저장을 막아 두어서 기록하지 못했어요.";
  }
  skip = new Set(); swapped = "";
  eat = picked = first = shown = null; loose = false; leaveAt = Infinity;
  save(); renderBooked(); $("q").value = ""; renderHits(); rope.set(null);
  renderLog(said, () => { writeLog(old); ({ eat, picked, first, base, away } = was); renderBooked(); renderHits(); render(); renderLog(); $("stage").scrollIntoView({ block: "start" }); });
  $("log").scrollIntoView({ block: "center" });
}

// ---- 식당 찾기 ----
function makePool() {
  for (const r of all) {
    const near = (p) => r.stations.map((s) => [metres(p, s), s.name.replace(" 근처", "")]).sort((a, b) => a[0] - b[0])[0][1];
    for (const p of [...r.eat, ...r.go.filter((g) => g.kind === "카페"), ...r.more]) pool.push({ ...p, area: r, where: `${r.name}, ${near(p)} 쪽` });
    for (const s of r.stations) pool.push({ ...s, area: r, station: true, where: `${r.name}, 역 기준으로 찾기` });
  }
}
function search(text) {
  const q = plain(text);
  if (!q) return [];
  const score = (p) => { const n = plain(p.name); return (n.startsWith(q) ? 0 : 2) + (p.ai ? 0 : 1); };
  return pool.filter((p) => plain(p.name).includes(q)).sort((a, b) => score(a) - score(b) || a.name.length - b.name.length).slice(0, 7);
}
function rows(list, typed) {
  const ul = el("ul");
  for (const p of list) {
    const b = el("button", "", { type: "button" });
    b.append(el("b", p.name), el("span", p.where));
    b.onclick = () => choose(typed ? { ...p, name: typed, from: p.name.replace(" 근처", "") } : p);
    const li = el("li"); li.append(b); ul.append(li);
  }
  return ul;
}
function renderHits() {
  const text = $("q").value.trim(), hits = search(text), box = $("hits");
  box.replaceChildren();
  if (hits.length) box.append(rows(hits));
  else if (text) box.append(el("p", "목록에 없는 식당이에요. 가까운 역을 고르면 그 근처로 찾아 드려요."), rows(pool.filter((p) => p.station), text));
  else if (!example) {
    const line = pool.filter((p) => p.talk).sort((a, b) => b.talk - a.talk);
    const pick = all.flatMap((r) => line.filter((p) => p.area === r).slice(0, r.key === "seongsu" ? 2 : 1));
    box.append(el("p", `${all.map((r) => r.name).join(", ")}에서 찾아요. AI가 줄이 있다고 한 곳부터 볼까요?`), rows(pick));
  }
}
function choose(p) {
  example = false;
  keep(); renderLog();
  rope.set(null); // 예시로 보던 식당을 그대로 골라도 고리는 식당 앞에서 시작한다
  skip = new Set(); swapped = "";
  eat = p; picked = null; loose = false; first = null; $("mins").value = $("tables").value = ""; shown = null;
  changed();
  $("teams").focus({ preventScroll: true });
}
function renderBooked() {
  $("find").hidden = !!eat && !(example && "home" in page); $("booked").hidden = $("panel").hidden = $("why").hidden = !eat; if (!eat) $("answer").hidden = true; document.body.classList.toggle("on", !!eat);
  $("others").replaceChildren();
  if (!eat) return;
  $("tables").placeholder = eat.m2 ? `약 ${tablesOf(eat.m2)}` : "모름";
  const box = $("booked"), again = el("button", "바꾸기", { type: "button" });
  again.onclick = () => { keep(); renderLog(); eat = null; save(); rope.set(null); renderBooked(); $("q").value = ""; renderHits(); $("q").focus(); };
  const who = el("div");
  box.classList.toggle("eg", example && "home" in page);
  who.append(el("span", example && "home" in page ? "예로 보는 곳" : "웨이팅 건 곳"), el("b", eat.name), el("span", eat.from ? `${eat.from}에서 출발하는 것으로 계산해요` : eat.station ? eat.area.name : eat.where));
  box.replaceChildren(who, ...($("find").hidden ? [again] : []));
  if (eat.e && !page.eat && !example) {
    const t = el("p");
    t.append(`AI ${eat.ai}곳이 답 ${eat.n}편에서 추천했어요. ${eat.talk ? `줄이 있다고 한 AI: ${eat.said.join(", ")}. ` : ""}`, out("GenRank.com", entity(eat.e)), ` ${weeks(eat.area)}`);
    box.append(t);
  }
}

// ---- 지도와 걷는 길 ----
const roads = new Map(); // "식당|들를 곳들" → { legs: 구간별 거리, line }
const roadsFrom = () => new Map([...roads].filter(([k, v]) => v.legs && k.startsWith(key(eat) + "|")).map(([k, v]) => [k.split("|")[1], v]));
async function loadRoad(from, o) {
  const id = `${key(from)}|${o.id}`;
  if (roads.has(id)) return;
  roads.set(id, {});
  try {
    const at = [from, ...o.stops, from].map((p) => `${p.lon},${p.lat}`).join(";");
    const res = await fetch(`https://routing.openstreetmap.de/routed-foot/route/v1/foot/${at}?overview=full&geometries=geojson`, { signal: AbortSignal.timeout(8000) });
    const r = (await res.json()).routes[0];
    roads.set(id, { legs: r.legs.map((l) => l.distance), line: r.geometry.coordinates.map(([x, y]) => [y, x]) });
  } catch { roads.set(id, { failed: true }); }
  if (eat && key(eat) === key(from)) render();
}
// 지도에 이름을 띄울 곳: 식당에서 가깝고, 어떤 곳인지 알고, 이름이 서로 겹치지 않는 곳
function spotsNear(must) {
  const near = openNow(eat.area.go).filter((p) => key(p) !== key(eat) && !skip.has(key(p))).map((p) => [metres(eat, p), p]).filter(([d]) => d > 150 && d < 480);
  const rank = ([d, p]) => (p.about ? 0 : 10) - (p.ai ?? 0) + d / 400, out = [...must], known = near.filter(([, p]) => p.about);
  for (const [, p] of (known.length >= 3 ? known : near).sort((a, b) => rank(a) - rank(b))) {
    if (out.length >= 7) break;
    if (out.every((q) => Math.abs(p.lat - q.lat) > 0.0011 || Math.abs(p.lon - q.lon) > 0.0045)) out.push(p);
  }
  return out;
}
let spots = [], spotsOf = "";
const rope = makeRope({ stage: $("stage"), slider: $("time"), now: $("when"), pull: $("pull"), live: $("live"), clock,
  onPick: (p) => { swapped = ""; picked = [key(p)]; loose = away = false; render(); },
  onLoose: () => { swapped = ""; picked = null; loose = true; render(); } });
// mine: 고른 길. 머물 시간이 모자라 권하지 않는 곳이어도 고리는 그 자리에 둔다
function drawRope(mine, wait, free) {
  const road = mine && roads.get(`${key(eat)}|${mine.id}`), last = mine?.stops.at(-1), id = key(eat) + eat.name;
  $("scrub").hidden = !window.L;
  $("mapnote").textContent = !window.L ? "지도를 불러오지 못했어요. 아래 네이버 지도로 길을 볼 수 있어요." : road?.failed ? "걷는 길을 받지 못해서 직선 거리로 어림했어요. 실제로는 더 걸릴 수 있어요." : "";
  if (spotsOf !== id) { spots = spotsNear([]); spotsOf = id; }
  if (last && !spots.some((p) => key(p) === key(last))) spots = spotsNear([last]);
  rope.set({ eat, spots, free, turn: wait.min, base, teams: teams(), pick: last ? { p: last, back: mine.legs.at(-1) } : null, line: road?.line });
}
// 네이버 지도 앱 도보 길찾기. 주소 형식은 네이버 클라우드 '지도앱 연동 URL Scheme' 문서를 따랐다.
function naver(p) {
  const q = new URLSearchParams({ slat: eat.lat, slng: eat.lon, sname: eat.from ?? eat.name, dlat: p.lat, dlng: p.lon, dname: p.name, appname: location.origin }).toString().replace(/\+/g, "%20");
  const web = out(`${p.name} 네이버 지도에서 보기`, "https://map.naver.com/p/search/" + encodeURIComponent(`${eat.area.name.split("·")[0]} ${p.name}`));
  const ua = navigator.userAgent, box = $("go");
  const app = /Android/.test(ua) ? `intent://route/walk?${q}#Intent;scheme=nmap;action=android.intent.action.VIEW;category=android.intent.category.BROWSABLE;package=com.nhn.android.nmap;end`
    : /iPhone|iPad/.test(ua) ? `nmap://route/walk?${q}` : null;
  if (app) box.append(el("a", `네이버 지도로 ${p.name} 가기`, { href: app, className: "go" }), web);
  else box.append(Object.assign(web, { className: "go" }));
}

// ---- 답 ----
// 여는 시각 자료가 없어서, 전시 공간은 오전 10시 전과 오후 5시 뒤에는 권하지 않는다(보통 6시쯤 닫는다고 봄)
const openNow = (all) => { const d = new Date(base), h = d.getHours(), list = all.filter((p) => !p.closed?.includes(d.getDay())); return h >= 10 && h < 17 ? list : list.filter((p) => !/갤러리|박물관|미술관|기념관|전시 공간/.test(p.kind)); };
const title = (o) => o.stops.map((p) => p.name).join(" 들렀다가 ");
function render() {
  if (!eat) return;
  const now = Date.now(), pace = first && measuredPace(first, teams(), base);
  const wait = waitFor({ teams: teams(), mins: mins(), pace, past: pastPace(log.filter((r) => r.place === place(eat))), tables: tables(), m2: eat.m2 }), at = (m) => clock(base + m * 60000);
  const say = $("say"), turn = $("turn");
  for (const id of ["say", "turn", "others", "go", "done"]) $(id).replaceChildren();
  leaveAt = Infinity;
  renderBasis();
  const rs = roadsFrom(), list = options(eat, openNow(eat.area.go).filter((p) => !skip.has(key(p))), wait, rs), free = wait.min - wait.spare;
  // 예를 보여 줄 때는 한 곳을 골라 둔 모습으로 연다
  if (example && !picked && !loose) {
    const near = list.filter((x) => x.stops.length === 1 && x.stops[0].about); // 끈이 잘 보이게 5분 넘게 걷는 곳부터
    picked = (near.find((x) => metres(eat, x.stops[0]) > 260) ?? near[0])?.stops.map(key) ?? null;
  }
  // 이미 나가 있으면 시간이 모자라도 고른 곳에서 돌아올 시각을 알려 준다
  const stops = picked?.map((k) => eat.area.go.find((p) => key(p) === k));
  const mine = stops?.every(Boolean) ? route(eat, stops, free, rs.get(picked.join(">"))) : null;
  const o = mine && (mine.ok || away) ? mine : null;
  // 45를 35로 고치는 중에 잠깐 "3"이 되어도 고른 곳을 잊지 않는다. 시간이 다시 맞으면 그대로 나온다
  shown = o;
  if (mine) loadRoad(eat, mine);
  drawRope(mine && (away || free > mine.legs.at(-1)) ? mine : null, wait, free);
  save();
  $("answer").hidden = !o;

  const times = el("div", "", { className: "times" });
  times.append(o ? bigTime("내 차례(약)", at(wait.min), "") : bigTime("내 차례", at(wait.min), "쯤"));
  turn.append(times, el("p",
    example ? `앞에 ${teams()}팀이 남았다고 보고 계산한 예예요. 내 숫자로 바꿔 보세요.`
    : wait.how === "area" ? `서울시에 신고된 면적 ${Math.round(eat.m2)}㎡에 맞춰 테이블을 약 ${tablesOf(eat.m2)}개로 봤어요. 10분 뒤 남은 팀 수를 다시 넣으면 실제 속도로 고쳐 드려요.`
    : wait.how === "guess" && tables() ? `적어 준 테이블 ${tables()}개로 계산했어요. 10분 뒤 남은 팀 수를 다시 넣으면 실제 속도로 고쳐 드려요.`
    : wait.how === "guess" ? "식당마다 달라요. 10분 뒤 남은 팀 수를 다시 넣으면 이 식당 속도로 고쳐 드려요."
    : wait.how === "past" ? "전에 이 식당에서 기다린 내 기록으로 계산했어요."
    : wait.how === "real" ? `${Math.round((base - first.at) / 60000)}분 동안 ${first.teams - teams()}팀 줄어든 속도로 계산했어요.`
    : `앱에 뜬 ${mins()}분으로 계산했어요.`));
  if (o) {
    const moving = away && o.stops.length > 1, leave = base + (free - (moving ? Math.max(o.legs[0], o.legs.at(-1)) : o.legs.at(-1))) * 60000;
    const t = bigTime("일어날 시각", now >= leave ? "지금" : clock(leave), "");
    t.classList.add("up"); times.prepend(t);
    turn.append(el("p", `${title(o)}에 다녀올 때예요.`));
  }
  if (!example) {
    const b = el("button", "식당에 들어갔어요", { type: "button", className: "in" });
    b.onclick = entered;
    $("done").append(b, el("p", "누르면 걸린 시간을 기록해 두고, 다음에 이 식당에 오면 그 속도로 계산해요."));
  }
  if (!o && !list.length) {
    turn.querySelector("p").after(el("p", wait.min <= 10 ? "지금 식당 앞으로 가세요." : "앉았다 오기엔 짧아요. 가까운 데만 잠깐 다녀오세요.", { className: "stay-put" }));
    return;
  }
  if (o) renderPick(o, wait, free, at, now);
  renderList(list, o, wait, at);
}

// 시각을 크게 보여 준다
function bigTime(before, big, after) {
  const b = el("h2", "", { className: "time" });
  if (before) b.append(el("span", before));
  b.append(el("b", big));
  if (after) b.append(el("span", after));
  return b;
}

// 고른 곳: 언제 일어나야 하는지와 가는 길
function renderPick(o, wait, free, at, now) {
  const say = $("say"), last = o.stops.at(-1);
  // 두 곳을 도는 중이면 지금 어디 있는지 모르니 더 먼 쪽에서 돌아오는 시간으로 본다
  const moving = away && o.stops.length > 1, back = moving ? Math.max(o.legs[0], o.legs.at(-1)) : o.legs.at(-1);
  const leave = base + (free - back) * 60000;
  if (now >= leave) {
    say.append(el("p", title(o), { className: "where" }), bigTime("", "지금 돌아가세요", ""), el("p", "남은 팀 수를 다시 넣으면 고쳐 드려요."));
    return;
  }
  leaveAt = leave;
  say.append(el("p", title(o), { className: "where" }));
  if (o.stops.length === 1 && o.stops[0].about) say.append(el("p", o.stops[0].about, { className: "about" }));
  if (o.stops.length > 1) for (const p of o.stops) say.append(el("p", `${p.name}: ${p.about ?? p.kind}`, { className: "about" }));
  if (moving) say.append(el("p", `${clock(leave)}에는 어디 있든 돌아가세요.`));
  else if (o.stops.length > 1) say.append(el("p", `${clock(leave)}에는 ${last.name}에서 일어나세요.`));
  if (!away) {
    const bar = el("ol", "", { className: "bar" });
    const parts = o.stops.flatMap((p, i) => [["걷기", o.legs[i], "walk"], [o.stops.length > 1 ? p.kind : "머물기", o.stays[i], "stay"]]);
    for (const [name, min, cls] of [...parts, ["걷기", o.legs.at(-1), "walk"], ["여유", wait.spare, "spare"]]) {
      const li = el("li", "", { className: cls });
      li.style.flexGrow = min;
      li.append(el("b", `${min}분`), el("span", name));
      bar.append(li);
    }
    say.append(bar);
    if (o.stops.length > 1) say.append(el("p", `${o.stops[0].name}에서는 ${at(o.legs[0] + o.stays[0])}에 나오면 돼요.`));
  }
  if (swapped) say.append(el("p", swapped, { className: "swapped" }));
  naver(o.stops[0]);
  for (const p of o.stops) {
    const b = el("button", `${p.name}에도 줄이 길어요`, { type: "button", className: "tell" });
    b.onclick = () => swap(p, free);
    $("go").append(b);
  }
  $("go").append(el("p", "카페에 줄이 있는지는 미리 알 수 없어요. 누르면 거기서 가까운 다른 곳으로 바꿔 드려요.", { className: "src" }));
  const src = el("p", "", { className: "src" });
  for (const p of o.stops) {
    if (p.q) src.append(`${p.name}: AI ${p.ai}곳이 답 ${p.n}편에서 말했어요. `, out("GenRank.com", entity(p.e)), ` ${weeks(eat.area)}. `);
    else src.append(`${p.name}: AI 답에는 없고 공개 지도에 있는 곳이에요. `);
  }
  src.append("영업 중인지는 지도에서 확인하세요.");
  $("go").append(src);
  const tell = el("button", "일행에게 보내기", { type: "button", className: "tell" });
  tell.onclick = async () => {
    const text = `${eat.name} 기다리는 동안 ${title(o)} 다녀와요. ${clock(leave)}에는 일어나야 해요.`, url = new URL(eat.e ? `p/${encodeURIComponent(eat.e)}/` : ".", import.meta.url).href;
    try {
      if (navigator.share) await navigator.share({ text, url });
      else { await navigator.clipboard.writeText(`${text} ${url}`); tell.textContent = "복사했어요. 붙여 넣어 보내세요"; }
    } catch (e) { if (e.name !== "AbortError") tell.textContent = "보내지 못했어요"; }
  };
  $("go").append(tell, calendar(o, leave, at(wait.min)));
}

function swap(from, free) {
  skip.add(key(from)); spotsOf = "";
  const x = instead(eat, from, openNow(eat.area.go).filter((p) => !skip.has(key(p))), free - (Date.now() - base) / 60000);
  if (x) { picked = [key(x.p)]; loose = false; away = true; swapped = `${from.name}에서 걸어서 ${x.there}분이에요. 가면 ${Math.floor(x.stay)}분쯤 있을 수 있어요.`; }
  else { picked = null; loose = true; swapped = ""; }
  render();
  if (!x) $("mapnote").textContent = "차례 전에 다녀올 만한 다른 곳이 없어요. 식당 쪽으로 돌아가세요.";
  $("stage").scrollIntoView({ block: "start" });
}

// 화면이 꺼져 있으면 진동이 오지 않으니, 달력 앱의 알림으로 일어날 시각을 알려 준다
function calendar(o, leave, turnAt) {
  const utc = (t) => new Date(t).toISOString().replace(/[-:]|\.\d+/g, ""), safe = (s) => s.replace(/[\\;,]/g, "\\$&");
  const ics = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//waiting-out//KO", "BEGIN:VEVENT", `UID:${base}-${leave}@waiting-out`, `DTSTAMP:${utc(Date.now())}`, `DTSTART:${utc(leave)}`, `DTEND:${utc(leave + 10 * 60000)}`,
    `SUMMARY:${safe(`${eat.name}으로 돌아가기`)}`, `DESCRIPTION:${safe(`줄이 팽팽해졌어요. 내 차례는 ${turnAt}쯤이에요.`)}`, "BEGIN:VALARM", "ACTION:DISPLAY", "TRIGGER:PT0M", "DESCRIPTION:돌아갈 시각", "END:VALARM", "END:VEVENT", "END:VCALENDAR", ""].join("\r\n");
  return el("a", "달력에 알림 넣기", { href: `data:text/calendar;charset=utf-8,${encodeURIComponent(ics)}`, download: "일어날 시각.ics", className: "tell" });
}

// 들러볼 만한 곳: 고르기 전에는 이 목록이 먼저 보인다
function renderList(list, o, wait, at) {
  // 어떤 곳인지 아는 곳이 셋 이상이면 그곳들만 보여 준다
  const known = list.filter((x) => x.stops.every((p) => p.about)), solo = new Set(known.filter((x) => x.stops.length === 1).map((x) => x.id));
  if (solo.size >= 3) list = known;
  const ones = varied(list.filter((x) => x.stops.length === 1), o, o ? 4 : 6), twos = varied(list.filter((x) => x.stops.length > 1), o, 2);
  const group = (head, items) => {
    if (!items.length) return;
    const ul = el("ul");
    for (const x of items) {
      const b = el("button", "", { type: "button" }), two = x.stops.length > 1, p = x.stops[0];
      const walk = el("i");
      walk.append(el("b", `${two ? x.walk : x.legs[0]}분`), two ? "모두 걷기" : "걸어서");
      b.append(walk, el("b", title(x)));
      if (two) for (const s of x.stops) b.append(el("span", `${s.name}: ${s.about ?? s.kind}`));
      else b.append(el("span", p.about ?? "어떤 곳인지는 아직 못 적었어요. 고르면 네이버 지도로 볼 수 있어요"));
      if (!two) b.append(el("em", `${p.about ? "" : `${p.kind}, `}${x.stays[0]}분 머물고 ${at(x.legs[0] + x.stays[0])}에 일어나기${p.ai ? `, AI ${p.ai}곳` : ""}`));
      b.onclick = () => { swapped = ""; picked = x.stops.map(key); loose = away = false; render(); $("stage").scrollIntoView({ block: "start" }); };
      const li = el("li"); li.append(b); ul.append(li);
    }
    const box = el("section"); box.append(el("h3", head), ul);
    if (items.some((x) => x.stops.some((p) => p.ai))) {
      const src = el("p", "AI가 말한 곳: ", { className: "from" });
      src.append(out("GenRank.com 카페 질문", genrank(`places-cafes--${eat.area.slug}`)), ` ${weeks(eat.area)}`);
      box.append(src);
    }
    $("others").append(box);
  };
  group(o ? "다른 데로 바꿀까요?" : "기다리는 동안 어디 들러볼까요?", ones);
  group("시간이 넉넉하니 두 곳도 돼요", twos);
}

function renderBasis() {
  const box = $("basis"), n = tables() || tablesOf(eat.m2) || TABLES, src = el("p"), how = el("p"), a = eat.area, c = a.count;
  how.append(el("b", `식사 ${MEAL}분 ÷ 테이블 ${n}개 = 한 팀에 약 ${(MEAL / n).toFixed(1)}분`));
  src.append("식사 시간은 통계청 2024년 생활시간조사의 점심 시간이에요(", out("세계일보 보도", MEAL_URL), "). ", ...(eat.m2 && !tables()
    ? [`테이블 수는 서울시에 신고된 ${eat.name} 면적 ${eat.m2}㎡를 테이블 하나에 ${PER_TABLE}㎡씩으로 나눴어요(`, out("서울 열린데이터광장 음식점 인허가 정보", "https://data.seoul.go.kr/"), `). ${PER_TABLE}㎡는 일반음식점 평균 신고면적 102.2㎡를 평균 테이블 ${TABLES_ALL}개로 나눈 값이에요(`, out("2021 외식업체 식재료 구매현황 보고서", TABLES_URL), "). 주방이 넓거나 바 자리가 많으면 달라요."]
    : [`테이블 수를 모르면 ${TABLES}개로 봐요. 매출 5억 원이 넘는 음식점의 평균이고, 일반음식점 전체 평균은 ${TABLES_ALL}개예요(`, out("2021 외식업체 식재료 구매현황 보고서", TABLES_URL), ")."]));
  box.replaceChildren(el("p", "자리가 꽉 찬 식당은 한 테이블이 비어야 다음 팀이 들어가요. 그래서 이렇게 계산해요."), how, src,
    el("p", "주문을 기다리거나 천천히 먹으면 더 걸리고, 포기하는 팀이 많으면 더 빨라져요. 그래서 앱에 뜬 예상 시간이 있으면 그걸 먼저 쓰고, 남은 팀 수를 다시 넣으면 실제로 줄어든 속도로 바꿔요."));
  $("source").replaceChildren(
    `${{ seongsu: "성수", hongdae: "마포", apgujeong: "강남" }[a.key]} 맛집과 카페를 물은 AI 답 ${c.total}편 중 ${c.talk}편이 웨이팅을 말했고, 몇 분인지 말한 답은 ${c.minutes}편이에요. 출처: `,
    out("GenRank.com", genrank(`places-dining--${a.slug}`)), ` ${weeks(a)}.`);
}

function changed() {
  if (example) { example = false; first = null; }
  base = Date.now();
  // 팀 수가 늘었거나 1분 안에 고친 값은 새 시작점으로 본다
  if (!first || teams() > first.teams || base - first.at < 60000) { first = { teams: teams(), at: base }; away = false; }
  // 처음 넣고 5분이 지났으면 이미 나가 있다고 보고, 보여 주던 길을 바꾸지 않는다
  else if (shown && base - first.at >= 5 * 60000) { picked = shown.stops.map(key); away = true; }
  note();
  renderBooked();
  render();
}

const slow = setTimeout(() => $("hits").replaceChildren(el("p", "연결이 느려요. 식당 목록을 받고 있어요.")), 3000);
try {
  const res = await fetch(new URL("data.json", import.meta.url), { signal: AbortSignal.timeout(20000) });
  if (!res.ok) throw new Error(res.status);
  all = await res.json();
  makePool();
  $("q").disabled = false;
  let s = null;
  try { s = JSON.parse(localStorage.getItem(KEY)); } catch {}
  // 3시간 안에 넣은 값이면 이어서 보여 준다
  const [areaKey, name] = (page.eat ?? "").split("|"), here = page.eat && pool.find((p) => p.area.key === areaKey && p.name === name && p.e);
  if (here && s?.eat !== key(here)) s = null; // 다른 식당 페이지를 열었으면 그 식당으로 시작한다
  const old = s?.first && Date.now() - s.first.at < 3 * 3600000 && pool.find((p) => key(p) === s.eat && (s.from ? p.station : p.name === s.name));
  if (old) { eat = s.from ? { ...old, name: s.name, from: s.from } : old; $("teams").value = s.teams; $("mins").value = s.mins || ""; $("tables").value = s.tables || ""; ({ first, picked, base } = s); away = !!picked && base - first.at >= 5 * 60000; }
  else if ((eat = here || ("home" in page && pool.find((p) => p.name === all[0].first)) || null)) { example = true; $("teams").value = 30; base = Date.now(); first = { teams: 30, at: base }; }
  clearTimeout(slow);
  renderBooked(); renderHits(); render(); renderLog();
  $("q").oninput = renderHits;
  $("teams").oninput = () => { $("mins").value = ""; changed(); }; // 새 팀 수를 넣으면 전에 적은 예상 시간은 지난 값이다
  $("mins").oninput = $("tables").oninput = changed;
  for (const b of document.querySelectorAll("[data-add]")) b.onclick = () => { $("teams").value = Math.min(300, Math.max(0, teams() + Number(b.dataset.add))); $("teams").oninput(); };
  $("form").onsubmit = (e) => { e.preventDefault(); const hit = (!eat || example) && search($("q").value)[0]; if (hit) choose(hit); };
  setInterval(() => { if (Date.now() >= leaveAt) render(); }, 5000);
} catch (e) {
  console.error(e);
  clearTimeout(slow);
  const again = el("button", "다시 받기", { type: "button" });
  again.onclick = () => location.reload();
  $("find").hidden = false;
  $("hits").replaceChildren(el("p", "식당 목록을 받지 못했어요. 인터넷 연결을 확인해 주세요."), again);
}
