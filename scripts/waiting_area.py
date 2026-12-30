"""서울 열린데이터광장의 일반음식점·휴게음식점 인허가 자료에서 영업 중인 곳을 data/area/<구>.json에 저장한다."""
import json, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data/area"
KEEP = ("BPLCNM", "SITEAREA", "RDNWHLADDR", "SITEWHLADDR", "X", "Y", "UPTAENM", "APVPERMYMD")


def key():
    import os
    if os.environ.get("SEOUL_API_KEY"):
        return os.environ["SEOUL_API_KEY"].strip()
    for line in (ROOT / ".env").read_text(encoding="utf-8-sig").splitlines():
        if line.startswith("SEOUL_API_KEY="):
            return line.split("=", 1)[1].strip()
    sys.exit("SEOUL_API_KEY가 없습니다.")


def page(k, name, a, b):
    for n in range(4):
        try:
            with urllib.request.urlopen(f"http://openapi.seoul.go.kr:8088/{k}/json/{name}/{a}/{b}/", timeout=40) as r:
                d = json.load(r)
            if name in d:
                return d[name]
            why = d.get("RESULT", {}).get("CODE", "모르는 답")
        except Exception as e:  # 주소에 키가 들어 있어서 오류 종류만 적는다
            why = type(e).__name__
        time.sleep(1 + n)
    sys.exit(f"{name} {a}~{b}: {why}")


if __name__ == "__main__":
    k = key()
    OUT.mkdir(parents=True, exist_ok=True)
    for gu in ("SD", "MP", "GN"):
        rows = []
        for kind in ("072404", "072405"):  # 일반음식점, 휴게음식점
            name = f"LOCALDATA_{kind}_{gu}"
            total = page(k, name, 1, 1)["list_total_count"]
            with ThreadPoolExecutor(4) as ex:
                got = [r for p in ex.map(lambda a: page(k, name, a, a + 999), range(1, total + 1, 1000)) for r in p["row"]]
            assert len(got) == total, (name, len(got), total)
            rows += [{x: (r.get(x) or "").strip() for x in KEEP} for r in got if r["TRDSTATEGBN"] == "01"]
            print(name, total, flush=True)
        for r in rows:
            r["SITEAREA"] = float(r["SITEAREA"].replace(",", "") or 0)
        (OUT / f"{gu}.json").write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
        print(gu, "영업 중", len(rows), "면적 있음", sum(r["SITEAREA"] > 0 for r in rows), flush=True)
