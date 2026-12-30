"""인허가 자료의 면적을 우리 식당에 맞춰 scripts/waiting_area.json에 저장한다. 이름이 같고 100m 안에 있을 때만 쓴다.
실행: python scripts/waiting_area.py && python scripts/waiting_match.py"""
import json, math, re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GU = {"seongsu": "SD", "hongdae": "MP", "apgujeong": "GN"}
flat = lambda s: re.sub(r"[^0-9a-z가-힣]", "", s.lower())


def names(s):
    """같은 가게로 볼 이름들. 괄호, 주식회사, 지점 이름을 뗀 것까지"""
    bare = re.sub(r"\(.*?\)|주식회사", " ", s.replace("(주)", " "))
    out = {flat(s), flat(bare)} | {flat(x) for x in re.findall(r"\((.*?)\)", s) if len(flat(x)) > 2}
    short = re.sub(r"\s*(성수|서울숲|홍대|합정|연남|망원|상수|신사|압구정|도산|도산공원|청담|강남|서울)?\s*(직영|본|\d+호)?점$|\s+(성수|홍대|합정|연남|망원|신사|압구정|도산|청담)$", "", bare.strip())
    return {n for n in out | {flat(short)} if len(n) > 1}


def solve(m, v):
    """3x3 연립방정식"""
    m = [r[:] + [x] for r, x in zip(m, v)]
    for i in range(3):
        p = max(range(i, 3), key=lambda r: abs(m[r][i])); m[i], m[p] = m[p], m[i]
        for r in range(3):
            if r != i:
                k = m[r][i] / m[i][i]; m[r] = [a - k * b for a, b in zip(m[r], m[i])]
    return [m[i][3] / m[i][i] for i in range(3)]


def fit(pairs):
    """인허가 좌표(중부원점 TM)를 위경도 기준 미터로 옮기는 일차식. 어긋난 짝을 버리며 세 번 맞춘다"""
    use = pairs
    for _ in range(6):
        ata = [[sum(a[i] * a[j] for a, _ in use) for j in range(3)] for i in range(3)]
        co = [solve(ata, [sum(a[i] * b[k] for a, b in use) for i in range(3)]) for k in range(2)]
        gap = lambda p: math.dist([sum(c * x for c, x in zip(row, p[0])) for row in co], p[1])
        cut = max(40, sorted(map(gap, use))[len(use) // 2] * 3)
        use = [p for p in pairs if gap(p) < cut]
    return co, sorted(map(gap, use)), len(pairs)


out = {}
for r in json.loads((ROOT / "waiting/data.json").read_text(encoding="utf-8")):
    rows = [a for a in json.loads((ROOT / f"data/area/{GU[r['key']]}.json").read_text(encoding="utf-8")) if a["X"] and a["SITEAREA"] >= 10]
    lat0, lon0 = r["stations"][0]["lat"], r["stations"][0]["lon"]
    geo = lambda p: ((p["lon"] - lon0) * 111320 * math.cos(math.radians(lat0)), (p["lat"] - lat0) * 110950)
    x0, y0 = float(rows[0]["X"]), float(rows[0]["Y"])
    tm = lambda a: (float(a["X"]) - x0, float(a["Y"]) - y0, 1.0)
    by = {}
    for a in rows:
        for n in names(a["BPLCNM"]):
            by.setdefault(n, []).append(a)
    spots = [*r["eat"], *[g for g in r["go"] if g["kind"] == "카페"], *r["more"]]
    co, gaps, n = fit([(tm(by[flat(p["name"])][0]), geo(p)) for p in spots if len(by.get(flat(p["name"]), [])) == 1])
    where = lambda a: [sum(c * x for c, x in zip(row, tm(a))) for row in co]
    hit = 0
    for i, p in enumerate(spots):
        near = [(math.dist(where(a), geo(p)), a) for n in names(p["name"]) for a in by.get(n, [])]
        near = [(flat(a["BPLCNM"]) != flat(p["name"]), d, a) for d, a in near if d < 100]
        if near:
            _, d, a = min(near, key=lambda x: x[:2])
            out[f"{r['key']}|{p['name']}|{p['lat']}"] = [round(a["SITEAREA"], 1), a["BPLCNM"], round(d)]
            hit += i < len(r["eat"])
    print(r["name"], f"좌표 맞춤 {len(gaps)}/{n}쌍, 가운데 오차 {gaps[len(gaps) // 2]:.0f}m | AI 식당 {hit}/{len(r['eat'])}")
(ROOT / "scripts/waiting_area.json").write_text(json.dumps(out, ensure_ascii=False, indent=0), encoding="utf-8")
print("모두", len(out))
