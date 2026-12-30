// 지도 위의 끈. 끈 길이 = 지금 있어도 제때 걸어서 돌아올 수 있는 거리.
// 시간이 가면 짧아지고, 팽팽해지면 돌아갈 때다. 계산은 app.js가 넘겨준 분(分)만 쓴다.
import { metres, key } from "./plan.js";

const WALK = 67, DETOUR = 1.3; // 1분에 67m, 직선보다 30% 더 걷는다. plan.js와 같다
const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
const at = (p) => [p.lat, p.lon];
const far = (m) => (m >= 1000 ? `${(m / 1000).toFixed(1)}km` : `${Math.round(m / 10) * 10}m`);

// onPick(장소): 고리를 어떤 곳에 놓았을 때. onLoose(): 아무 데도 아닌 곳에 놓았을 때
export function makeRope({ stage, slider, now: nowLabel, pull, live, clock, onPick, onLoose }) {
  const box = stage.querySelector("#map"), cv = stage.querySelector("canvas"), g = cv.getContext("2d"), card = stage.querySelector("#left"), N = 30;
  let s = null, map, post, me, marks = [], road, here = null, spot = null, detour = DETOUR, taut = false, fly = null, watch = null, shownId = "", pts = null, W = 0, H = 0, running = false;

  const real = () => (Date.now() - s.base) / 60000;
  const passed = () => real() + Number(slider.value);
  const reach = () => Math.max(0, ((s.free - passed()) * WALK) / detour);
  const toward = (p, len) => { const d = metres(s.eat, p), k = d ? Math.min(1, len / d) : 0; return { lat: s.eat.lat + (p.lat - s.eat.lat) * k, lon: s.eat.lon + (p.lon - s.eat.lon) * k }; };

  function build() {
    map = L.map(box, { zoomControl: false, scrollWheelZoom: false, dragging: false, doubleClickZoom: false, touchZoom: false, boxZoom: false, keyboard: false, zoomSnap: 0.1 });
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", { maxZoom: 19, attribution: '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>, 길찾기 <a href="https://routing.openstreetmap.de/about.html">FOSSGIS</a>' }).addTo(map);
    new ResizeObserver(size).observe(stage);
  }
  function size() {
    const r = cv.getBoundingClientRect(), q = Math.min(2, devicePixelRatio || 1);
    if (!r.width) return;
    W = r.width; H = r.height; cv.width = W * q; cv.height = H * q; g.setTransform(q, 0, 0, q, 0, 0);
    map.invalidateSize({ animate: false }); fit(); if (shownId) declutter();
  }
  function fit() { if (s && map) map.fitBounds(L.latLngBounds([s.eat, ...s.spots].map(at)).pad(0.02), { paddingTopLeft: [Math.min(118, W * 0.22), 88], paddingBottomRight: [Math.min(104, W * 0.24), 56], maxZoom: 16.5, animate: false }); }

  // 식당이나 갈 곳이 바뀌었을 때 지도를 새로 꾸민다
  function dress() {
    map.eachLayer((l) => { if (!(l instanceof L.TileLayer)) l.remove(); });
    fit();
    const name = document.createElement("span"); name.textContent = s.eat.name; card.replaceChildren(document.createElement("b"), name);
    post = L.marker(at(s.eat), { icon: L.divIcon({ className: "post", html: s.eat.from ? "역" : "식당", iconSize: [42, 42] }), interactive: false, zIndexOffset: 500 }).addTo(map);
    marks = s.spots.map((p) => {
      const b = document.createElement("button"); b.type = "button"; b.textContent = p.name; b.onclick = () => choose(p);
      const m = L.marker(at(p), { icon: L.divIcon({ className: `spot${p.lon < s.eat.lon ? " west" : ""}`, html: b, iconSize: [0, 0] }), keyboard: false }).addTo(map);
      return m;
    });
    me = L.marker(at(s.eat), { icon: L.divIcon({ className: "me", html: "<i></i><em>나</em>", iconSize: [58, 58] }), draggable: true, autoPan: false, keyboard: false, zIndexOffset: 1000, alt: "내 자리" }).addTo(map);
    me.on("dragstart", () => { quiet = 0; fly = null; spot = null; detour = DETOUR; });
    me.on("drag", () => {
      const m = me.getLatLng(), p = { lat: m.lat, lon: m.lng };
      here = toward(p, reach());
      if (metres(here, p) > 1) me.setLatLng(at(here)); // 끈보다 멀리는 못 간다
      show();
    });
    me.on("dragend", () => {
      const q = px(here), near = s.spots.filter((p, i) => !marks[i].getElement().hidden).map((p) => [px(p).distanceTo(q), p]).sort((a, b) => a[0] - b[0])[0];
      if (near && near[0] < 34 && metres(s.eat, near[1]) <= reach()) choose(near[1]); else onLoose();
    });
    here = { lat: s.eat.lat, lon: s.eat.lon }; spot = null; pts = null; road = null;
  }
  // 식당 번호표나 다른 이름과 겹치는 이름은 숨긴다. 앞에 있는 곳일수록 먼저 자리를 잡는다
  function declutter() {
    const taken = [card.getBoundingClientRect(), post.getElement().getBoundingClientRect(), live.getBoundingClientRect()], edge = stage.getBoundingClientRect();
    for (const m of marks) {
      const e = m.getElement(), r = e.querySelector("button").getBoundingClientRect(), hit = (q) => r.left < q.right + 2 && r.right > q.left - 2 && r.top + 6 < q.bottom && r.bottom - 6 > q.top;
      e.hidden = taken.some(hit) || r.left < edge.left || r.right > edge.right;
      if (!e.hidden) taken.push(r);
    }
  }
  // 잠깐 알려 줄 말. 4초 동안은 다른 말로 덮지 않는다
  let quiet = 0;
  function tell(text) { quiet = Date.now() + 4000; pull.textContent = text; }
  function choose(p) {
    stopLive(); detour = DETOUR;
    if (metres(s.eat, p) > reach()) { kick(12); tell(`${p.name}까지는 줄이 안 닿아요.`); return; }
    onPick(p);
  }
  function goTo(p) {
    if (calm || !running) { place(p); return; }
    const a = { ...here }, t0 = performance.now();
    fly = (t) => { let k = Math.max(0, Math.min(1, (t - t0) / 900)); k = k * k * (3 - 2 * k); place({ lat: a.lat + (p.lat - a.lat) * k, lon: a.lon + (p.lon - a.lon) * k }); if (k >= 1) fly = null; };
  }
  // 시간을 넘겨 볼 때와 손으로 끌 때만 끈이 고리를 당긴다. 진짜 시간이 지난 거면 나는 아직 그곳에 있다
  function place(p) { here = watch != null || (p === spot && !Number(slider.value)) ? { lat: p.lat, lon: p.lon } : toward(p, reach()); me.setLatLng(at(here)); show(); }

  function show() {
    const len = reach(), d = metres(s.eat, here), back = Math.ceil((d * detour) / WALK - 0.01), left = s.turn - passed(), was = taut, ahead = Number(slider.value) > 0;
    taut = d > 40 && (len - d) * detour < WALK * 0.35;
    if (taut && !was) { navigator.vibrate?.([60, 50, 120]); kick(9); }
    stage.classList.toggle("taut", taut);
    pull.classList.toggle("taut", taut);
    const text = left <= s.turn - s.free ? (d > 40 ? `지금 돌아가세요. 걸어서 ${back}분이에요.` : "곧 내 차례예요. 식당 앞에 계세요.")
      : taut ? `줄이 팽팽해요. 돌아가세요. 걸어서 ${back}분이에요.`
      : d <= 40 ? `지금 ${far(len)}까지 갈 수 있어요. 고리를 끌어 보세요.`
      : `${spot ? spot.name : "여기"}에 ${Math.max(0, Math.round(s.free - passed() - back))}분 더 있을 수 있어요. 줄은 ${far(len)} 남았어요.`;
    if (Date.now() >= quiet && pull.textContent !== text) pull.textContent = text;
    nowLabel.textContent = ahead ? clock(s.base + passed() * 60000) : "지금";
    slider.setAttribute("aria-valuetext", nowLabel.textContent);
    const n = Math.max(0, Math.round(s.teams * (1 - passed() / Math.max(1, s.turn)))), b = card.querySelector("b");
    if (b.textContent !== `${n}팀 남음`) { const u = document.createElement("small"); u.textContent = "팀 남음"; b.replaceChildren(String(n), u); }
    s.spots.forEach((p, i) => { const c = marks[i].getElement().classList; c.toggle("far", metres(s.eat, p) * DETOUR > (s.free - passed()) * WALK); c.toggle("on", spot === p && watch == null); });
  }

  // ---- 내 위치 ----
  function stopLive() { if (watch == null) return; navigator.geolocation.clearWatch(watch); watch = null; live.textContent = "내 위치로 보기"; me?.dragging?.enable(); }
  live.onclick = () => {
    if (!s) return;
    if (watch != null) { stopLive(); here = { lat: s.eat.lat, lon: s.eat.lon }; if (spot) goTo(spot); else place(here); return; }
    if (!navigator.geolocation) { tell("이 브라우저에서는 위치를 볼 수 없어요."); return; }
    live.textContent = "위치 찾는 중";
    const bad = (t) => { stopLive(); tell(t); };
    watch = navigator.geolocation.watchPosition((r) => {
      if (watch == null) return;
      const p = { lat: r.coords.latitude, lon: r.coords.longitude };
      if (metres(s.eat, p) > 3000) return bad("식당에서 3km 넘게 떨어져 있어요. 식당 근처에서 켜 주세요.");
      live.textContent = "내 위치 끄기"; fly = null; spot = null; detour = DETOUR; me.dragging.disable(); slider.value = 0;
      if (!map.getBounds().pad(-0.1).contains(at(p))) map.fitBounds(L.latLngBounds([at(s.eat), at(p)]).pad(0.3), { maxZoom: 16.5, animate: false });
      place(p);
    }, (e) => bad(e.code === 1 ? "위치를 허용하지 않아서 볼 수 없어요. 고리를 손으로 옮겨 보세요." : "위치를 찾지 못했어요. 고리를 손으로 옮겨 보세요."), { enableHighAccuracy: true, timeout: 15000, maximumAge: 10000 });
  };

  // ---- 끈 그리기 ----
  const px = (p) => map.latLngToContainerPoint(at(p));
  function kick(v) { if (pts && !calm) pts.forEach((p, i) => { p.oy = p.y + Math.sin((i / N) * Math.PI) * v * (i % 2 ? 1 : -1); }); }
  function step() {
    const a = px(s.eat), b = px(here), d = a.distanceTo(b), m = metres(s.eat, here), scale = m > 1 ? d / m : a.distanceTo(px({ lat: s.eat.lat + 0.001, lon: s.eat.lon })) / 111.2;
    // 다 그리면 화면을 덮어서, 남는 끈은 일부만 늘어뜨린다
    const slack = taut ? 0 : Math.min(130, Math.max(0, reach() * scale - d) * 0.3), seg = (d + slack) / (N - 1);
    pts ??= Array.from({ length: N }, () => ({ x: a.x, y: a.y, ox: a.x, oy: a.y }));
    const hold = () => { Object.assign(pts[0], { x: a.x, y: a.y }); Object.assign(pts[N - 1], { x: b.x, y: b.y }); };
    for (const p of pts) { const vx = (p.x - p.ox) * 0.9, vy = (p.y - p.oy) * 0.9; p.ox = p.x; p.oy = p.y; p.x += vx; p.y += vy + Math.min(0.55, slack / 40); }
    for (let k = 0; k < 40; k++) {
      hold();
      for (let i = 1; i < N; i++) {
        const p = pts[i - 1], q = pts[i], dx = q.x - p.x, dy = q.y - p.y, l = Math.hypot(dx, dy) || 0.001, f = ((l - seg) / l) * 0.5;
        p.x += dx * f; p.y += dy * f; q.x -= dx * f; q.y -= dy * f;
      }
    }
    hold();
  }
  function trace(color, width) {
    g.beginPath(); g.moveTo(pts[0].x, pts[0].y);
    for (let i = 1; i < N - 1; i++) g.quadraticCurveTo(pts[i].x, pts[i].y, (pts[i].x + pts[i + 1].x) / 2, (pts[i].y + pts[i + 1].y) / 2);
    g.lineTo(pts[N - 1].x, pts[N - 1].y); g.strokeStyle = color; g.lineWidth = width; g.stroke();
  }
  function draw() {
    g.clearRect(0, 0, W, H); g.lineCap = g.lineJoin = "round";
    const e = pts[N - 1]; g.save(); g.beginPath(); g.rect(0, 0, W, H); g.arc(e.x, e.y, 20, 0, 7); g.clip("evenodd"); g.beginPath(); g.rect(0, 0, W, H); g.arc(pts[0].x, pts[0].y, 20, 0, 7); g.clip("evenodd"); // 고리와 말뚝 안쪽은 비운다
    g.translate(0, 5); trace("rgba(23,25,28,.16)", 10); g.translate(0, -5);
    trace("#0f4d42", 11); trace("#17695a", 8);
    g.strokeStyle = "#dcebe6"; g.lineWidth = 2.2; let left = 5; // 비스듬한 흰 올이 꼬임으로 보인다
    for (let i = 1; i < N; i++) {
      const p = pts[i - 1], q = pts[i], l = Math.hypot(q.x - p.x, q.y - p.y); if (l < 0.01) continue;
      const ux = (q.x - p.x) / l, uy = (q.y - p.y) / l; let t = left;
      for (; t < l; t += 9) { const x = p.x + ux * t, y = p.y + uy * t; g.beginPath(); g.moveTo(x - ux * 3 - uy * 3.4, y - uy * 3 + ux * 3.4); g.lineTo(x + ux * 3 + uy * 3.4, y + uy * 3 - ux * 3.4); g.stroke(); }
      left = t - l;
    }
    g.restore();
  }
  function frame(t) { if (!s || document.hidden) { running = false; return; } fly?.(t); step(); draw(); requestAnimationFrame(frame); }
  function run() { if (!running && s) { running = true; requestAnimationFrame(frame); } }
  document.addEventListener("visibilitychange", () => { if (!document.hidden) run(); });
  setInterval(() => { if (s && !fly && here && !document.hidden) place(watch == null && spot ? spot : here); }, 1000); // 진짜 시간도 흐른다
  slider.oninput = () => { if (!s) return; quiet = 0; fly = null; if (watch != null) stopLive(); place(spot ?? here); };

  return {
    // next: { eat, spots, free, turn, base, teams, pick: { p, back } | null, line }. null이면 감춘다
    set(next) {
      if (!next || !window.L) { s = null; fly = null; stopLive(); stage.hidden = true; pull.textContent = ""; shownId = ""; return; }
      stage.hidden = false;
      stage.querySelector("svg")?.remove();
      const same = s && s.base === next.base && s.turn === next.turn && s.eat === next.eat, ahead = same ? slider.value : 0; // 장소만 바꿨으면 넘겨 본 시간은 그대로 둔다
      s = next;
      if (!map) build();
      const id = key(s.eat) + (s.eat.from ?? s.eat.name) + s.spots.map(key).join();
      slider.max = Math.max(1, s.turn - real()).toFixed(1); slider.value = ahead;
      if (id !== shownId) { stopLive(); size(); dress(); declutter(); shownId = id; }
      road?.remove(); road = s.line ? L.polyline(s.line, { color: "#17191c", weight: 3, opacity: 0.5, dashArray: "1 7" }).addTo(map) : null;
      const old = spot;
      if (s.pick) { spot = s.spots.find((p) => key(p) === key(s.pick.p)) ?? s.pick.p; const d = metres(s.eat, spot); detour = d > 5 ? (s.pick.back * WALK) / d : DETOUR; }
      else if (watch == null) spot = null;
      if (watch != null) show();
      else if (spot && spot !== old) goTo(spot);
      else if (!fly) place(spot ?? here);
      run();
    },
    state: () => ({ taut, reach: Math.round(reach()), d: Math.round(metres(s.eat, here)), spot: spot?.name, live: watch != null, text: pull.textContent }),
  };
}
