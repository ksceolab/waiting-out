"""지역별 식당과 다녀올 곳을 waiting/data.json으로 만든다. 실행: python scripts/waiting_build.py [--check]

이름과 웨이팅 이야기: GenRank 최근 4주 답변(waiting_fetch.py). 위치: OpenStreetMap(waiting_osm.py). 이름이 맞는 곳만 넣는다.
답변 원문은 싣지 않는다.
"""
import json, re, sys
from collections import Counter, defaultdict
from pathlib import Path
from waiting_about import CLOSED, DROP, FROM_AI, KIND, KNOWN, SEARCHED

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parent.parent
WAIT = r"웨이팅|대기 ?(?:줄|시간|팀|인원|가 ?길|가 ?있|가 ?많)|줄을? ?서|줄이 ?길|오픈런"
MINUTES = r"(?:웨이팅|대기|기다)[^\n.]{0,25}?\d+\s*(?:분|시간)|\d+\s*(?:분|시간)[^\n.]{0,12}(?:웨이팅|대기|기다)"
# 동네 전체 이야기, 줄이 없다는 이야기, 예약 기능 소개는 그 식당의 줄 이야기로 세지 않는다
NOT_THIS = r"성수(?:동)?[은는]|참고로|관리가 가능|웨이팅 없이|웨이팅이 적|원격 웨이팅|웨이팅이나|길지 않"
# GenRank.com 화면에 나오는 이름. 새 모델로 바뀌어도 앞부분으로 찾는다
AI = {"google/": "Gemini", "anthropic/": "Claude", "openai/": "ChatGPT", "serpapi/google-ai-overview": "구글 AI 개요", "serpapi/naver-ai-overview": "네이버 AI 브리핑", "serpapi/naver-ai-mode": "네이버 AI탭"}
ai_name = lambda m: next((v for k, v in AI.items() if m.startswith(k)), m)
# 공개 지도에 다른 지점만 있는 곳
SKIP = {"우이락 망원본점", "청기와타운 마포점", "요쇼쿠 서울숲 본점"}
REGIONS = {
    "seongsu": {"slug": "seoul-seongdong", "name": "성수", "stations": ["성수", "뚝섬", "서울숲"], "first": "소문난성수감자탕",
        # 표기가 달라 자동으로 못 맞춘 곳. 직접 보고 이었다.
        "alias": {"사운드프로바이더": "사운드 프로바이더 Cafe&Bar", "세디치": "세디치 - sedici", "이태리국시 성수": "이태리국시성수 주식회사",
                  "메이탄 성수서울숲점": "메이탄 성수서울숲 주식회사", "소바식당": "주식회사 식당컴퍼니 소바식당", "ACENO 아세누": "Aceno(아세누)"},
        "sights": {"서울숲": "공원", "언더스탠드에비뉴": "가게와 전시", "코사이어티": "전시 공간", "디뮤지엄": "미술관"}},
    "hongdae": {"slug": "seoul-mapo", "name": "홍대", "stations": ["홍대입구", "합정", "상수", "망원"], "first": "", "alias": {},
        "sights": {"경의선숲길공원": "공원", "홍익문화공원": "공원", "양화진역사공원": "공원", "망원한강공원": "공원"}},
    "apgujeong": {"slug": "seoul-gangnam", "name": "신사·압구정", "stations": ["신사", "압구정", "압구정로데오"], "first": "", "alias": {},
        "sights": {"도산공원": "공원", "도산 안창호 기념관": "기념관", "코리아나 화장박물관": "박물관", "SH 갤러리 서울": "갤러리", "Hyundai Motorstudio Seoul": "전시 공간"}},
}


def norm(s):
    s = re.sub(r"\(.*?\)", "", s).lower().strip()
    s = re.sub(r"(서울)?(성수|서울숲|뚝섬|홍대|연남|합정|망원|상수|마포|서교)?(동|역|입구)?\s*(본점|직영점|플래그십|점)$", "", s).strip()
    s = re.sub(r"\s*(성수|서울|홍대|연남|합정|망원)$", "", s).strip()
    s = re.sub(r"^(성수|카페|cafe)\s+", "", s)
    return re.sub(r"[\s·.,&\-]", "", s)


def label(s):
    """화면에 쓸 이름. 괄호 안이 한글이고 밖이 영문이면 한글을 쓴다."""
    out, inside = re.sub(r"\s*\(.*?\)", "", s), re.findall(r"\((.*?)\)", s)
    return inside[0] if inside and not re.search("[가-힣]", out) and re.search("[가-힣]", inside[0]) else out


def names(s):
    return {n for n in [norm(s), *map(norm, re.findall(r"\((.*?)\)", s))] if len(n) > 1}


def build(key, cfg):
    base = ROOT / "data/waiting" / cfg["slug"]
    weeks = sorted(d.name for d in base.iterdir() if d.is_dir())[-4:]
    ents = defaultdict(lambda: {"q": Counter(), "ai": set(), "talk": set(), "slug": "", "n": 0})
    asked, by = {}, defaultdict(lambda: [0, 0])  # by: AI마다 [웨이팅을 말한 답, 전체 답]
    total = talk = minutes = 0
    for f in sorted(f for w in weeks for f in (base / w).glob("*.json")):
        x = json.loads(f.read_text(encoding="utf-8"))
        q = x["question"]["slug"]
        ask = asked.setdefault(q, {"q": q, "text": x["question"]["text"], "total": 0, "talk": 0})
        for r in x["responses"]:
            text = re.sub(r"\(https?://[^)]*\)", "", r["response_text"] or "")
            if not text.strip():
                continue
            said = bool(re.search(WAIT, text))
            total += 1; ask["total"] += 1
            talk += said; ask["talk"] += said
            by[ai_name(r["model_id"])][0] += said; by[ai_name(r["model_id"])][1] += 1
            if m := next((m for m in re.finditer(MINUTES, text) if not re.search("도보|걸어", text[max(0, m.start() - 8):m.end()])), None):
                minutes += 1
                if "--check" in sys.argv:
                    print("   분:", r["model_id"], text[max(0, m.start() - 40):m.end() + 30].replace("\n", " "))
            parts = re.split(r"\n(?=#{2,4} |\s*[-*|] |\d+\. )", text)
            for e in r["entities"]:
                d = ents[e["name"]]
                d["q"][q] += 1; d["ai"].add(r["model_id"]); d["n"] += 1; d["slug"] = e["slug"]
                short = re.sub(r"\s*\(.*?\)", "", e["name"])
                for part in parts:
                    others = sum(re.sub(r"\s*\(.*?\)", "", o["name"]) in part for o in r["entities"])
                    if short in part and others == 1 and any(re.search(WAIT, s) and not re.search(NOT_THIS, s) for s in re.split(r"(?<=[.!?요다])\s", part)):
                        d["talk"].add((f.parent.name, q, r["model_id"]))
                        if "--check" in sys.argv:
                            s = re.search(WAIT, part)
                            print("   줄:", short, "|", part[max(0, s.start() - 45):s.end() + 25].replace("\n", " "))
                        break

    osm = json.loads((base / "osm.json").read_text(encoding="utf-8"))["elements"]
    index, exact, spots = {}, {}, {}
    for o in osm:
        t = o["tags"]; c = o.get("center") or o
        pos = {"id": f"{o['type'][0]}{o['id']}", "lat": round(c["lat"], 5), "lon": round(c["lon"], 5), "osm": t.get("name")}
        exact.setdefault(t.get("name"), pos)
        if t.get("amenity") or t.get("shop"):
            for k in ("name", "name:ko", "name:en"):
                for n in names(t.get(k, "")):
                    index.setdefault(n, []).append(pos)
        elif t.get("railway") == "station":
            spots.setdefault(("역", t["name"]), pos)
        else:
            spots.setdefault(("곳", t["name"]), pos)

    eat, go, skipped = {}, {}, []
    for name, d in ents.items():
        if name in SKIP:
            continue
        pos = exact.get(cfg["alias"].get(name))
        if not pos:
            hits = {p["id"]: p for n in names(name) for p in index.get(n, [])}
            # 같은 이름이 100m 넘게 떨어져 여럿이면 어느 가게인지 모르니 뺀다
            lat, lon = [p["lat"] for p in hits.values()], [p["lon"] for p in hits.values()]
            if hits and (max(lat) - min(lat) > 0.001 or max(lon) - min(lon) > 0.0012):
                skipped.append(name)
                continue
            pos = next(iter(hits.values()), None)
        if not pos:
            continue
        if "--check" in sys.argv and re.sub(r"\s", "", pos["osm"]) != re.sub(r"\s", "", label(name)):
            print("   이름 비교:", name, "=", pos["osm"])
        cafe_q = next((q for q in d["q"] if q.startswith("places-cafes")), None)
        cafe = bool(cafe_q) or "베이커리" in name
        item = {"name": label(name), "lat": pos["lat"], "lon": pos["lon"], "ai": len(d["ai"]), "q": cafe_q or sorted(d["q"])[0], "e": d["slug"], "n": d["n"]}
        if not cafe:
            item["qs"] = dict(d["q"]); item["by"] = sorted(map(ai_name, d["ai"]))
        if d["talk"]:
            item["talk"] = len(d["talk"]); item["tw"] = sorted({w for w, *_ in d["talk"]}); item["said"] = sorted({ai_name(m) for *_, m in d["talk"]})
        side = go if cafe else eat
        if pos["id"] not in side or side[pos["id"]]["ai"] < item["ai"]:
            side[pos["id"]] = {**item, **({"kind": "카페"} if cafe else {})}
    for i in go:
        eat.pop(i, None)
    for name, kind in cfg["sights"].items():
        if p := spots.get(("곳", name)):
            go[name] = {"name": name, "lat": p["lat"], "lon": p["lon"], "ai": 0, "kind": kind}
    # AI가 말한 카페가 가까이 없을 때 채울 카페. 공개 지도에만 있는 곳이라 ai가 0이다.
    used, taken = {g["name"] for g in go.values()} | {e["name"] for e in eat.values()}, set(go) | set(eat)
    for o in osm:
        t = o["tags"]; c = o.get("center") or o; oid = f"{o['type'][0]}{o['id']}"
        name = label(t.get("name:ko") or t["name"])
        if t.get("amenity") == "cafe" and oid not in taken and name not in used and re.search("[가-힣]", name) and not re.search("PC|피씨|보드|만화|키즈|노래", name):
            go[oid] = {"name": name, "lat": round(c["lat"], 5), "lon": round(c["lon"], 5), "ai": 0, "kind": "카페"}
    # 오래 기다릴 때 들를 곳. 공개 지도의 갤러리, 책방, 소품 가게
    for o in osm:
        t = o["tags"]; c = o.get("center") or o; oid = f"{o['type'][0]}{o['id']}"
        kind = {"gallery": "갤러리", "museum": "박물관"}.get(t.get("tourism")) or {"books": "책방", "gift": "소품 가게", "art": "갤러리", "music": "음반 가게", "interior_decoration": "소품 가게"}.get(t.get("shop"))
        name = label(t.get("name:ko") or t["name"])
        if kind and oid not in go and name not in cfg["sights"] and re.search("[가-힣]", name) and not re.search("화랑협회|복사|인쇄|사무|만화|총판", name):
            go[oid] = {"name": name, "lat": round(c["lat"], 5), "lon": round(c["lon"], 5), "ai": 0, "kind": kind}
    for i in [i for i, g in go.items() if g["name"] in DROP]:
        del go[i]
    for g in go.values():
        g["kind"] = KIND.get(g["name"], g["kind"])
        if about := FROM_AI.get(g["name"]) or SEARCHED.get(g["name"]) or KNOWN.get(g["name"]):
            g["about"] = about
        if g["name"] in CLOSED:
            g["closed"] = CLOSED[g["name"]]
    print("  설명 없는 곳(카페는 AI가 말한 곳만)", [g["name"] for g in go.values() if "about" not in g and (g["ai"] or g["kind"] != "카페")])
    # 검색용: AI 답에 없어도 공개 지도에 있는 식당은 찾을 수 있게 한다
    more = []
    for o in osm:
        t = o["tags"]; c = o.get("center") or o; oid = f"{o['type'][0]}{o['id']}"
        name = label(t.get("name:ko") or t["name"])
        if t.get("amenity") in ("restaurant", "fast_food") and oid not in taken and re.search("[가-힣]", name):
            more.append({"name": name, "lat": round(c["lat"], 5), "lon": round(c["lon"], 5)})
    stations = [{"name": f"{n}역 근처", "lat": spots[("역", n)]["lat"], "lon": spots[("역", n)]["lon"]} for n in cfg["stations"] if ("역", n) in spots]
    print(cfg["name"], weeks, "답", total, "줄 이야기", talk, "분까지", minutes, "| 식당", len(eat), "+ 지도", len(more), "다녀올 곳", len(go), dict(Counter(g["kind"] for g in go.values())), "역", len(stations), "| 줄 이야기 식당", sum("talk" in e for e in eat.values()), "| 여러 지점이라 뺌", skipped)
    if "--check" in sys.argv:
        print("  다녀올 곳", [(g["name"], g["kind"], g["ai"]) for g in go.values()])
        print("  식당", [(e["name"], e.get("talk", 0)) for e in eat.values()])
    return {"key": key, "name": cfg["name"], "slug": cfg["slug"], "first": cfg["first"], "weeks": weeks,
            "count": {"total": total, "talk": talk, "minutes": minutes}, "by": dict(by), "asked": list(asked.values()),
            "stations": stations, "eat": sorted(eat.values(), key=lambda x: x["name"]), "more": more, "go": list(go.values())}


def main():
    out = [build(k, c) for k, c in REGIONS.items()]
    # 서울시 인허가 자료의 면적(waiting_match.py가 만든 것)
    area = json.loads((ROOT / "scripts/waiting_area.json").read_text(encoding="utf-8"))
    for r in out:
        for p in [*r["eat"], *r["go"], *r["more"]]:
            if a := area.get(f"{r['key']}|{p['name']}|{p['lat']}"):
                p["m2"] = a[0]
        print(r["name"], "면적을 아는 식당", sum("m2" in e for e in r["eat"]), "/", len(r["eat"]))
    # 자료를 덜 받았으면 멈춰서, 올라가 있는 파일을 그대로 둔다
    for r in out:
        if len(r["weeks"]) < 4 or r["count"]["total"] < 40 or len(r["eat"]) < 10 or len(r["more"]) < 300 or not r["stations"]:
            sys.exit(f"{r['name']} 자료가 모자라 저장하지 않았습니다")
    (ROOT / "waiting/data.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


if __name__ == "__main__":
    main()
