"""지역별 맛집·카페 질문의 최근 4주 답을 data/waiting/<지역>/<주>/<질문>.json에 저장한다. 받은 것은 건너뛴다."""
import json, sys
from urllib.error import HTTPError
from genrank import ROOT, get, load_key

REGIONS = sys.argv[1:] or ["seoul-seongdong", "seoul-mapo", "seoul-gangnam"]


def main():
    key = load_key()
    runs = get("/runs?language=ko&scope=regional&weeks=8", key)["runs"]
    weeks = sorted({r["week_start"] for r in runs if r["status"] == "completed"}, reverse=True)[:4]
    for region in REGIONS:
        slugs = {}
        for cat in ("places-dining", "places-cafes"):
            for q in get(f"/categories/{cat}/questions?language=ko&limit=200&region_id={region}", key)["questions"]:
                if q["status"] == "active":
                    slugs[q["slug"]] = q["text"]
        for week in weeks:
            out = ROOT / "data/waiting" / region / week
            out.mkdir(parents=True, exist_ok=True)
            for slug in slugs:
                # 윈도우 경로 길이 제한(260자) 때문에 이름을 줄인다
                f = out / f"{slug.replace('places-', '').replace('--' + region, '')}.json"
                if f.exists():
                    continue
                try:
                    body = get(f"/questions/{slug}/results?language=ko&week={week}&region_id={region}", key)
                except HTTPError as e:
                    if e.code != 404:
                        raise
                    print("없음", week, slug, flush=True)
                    continue
                f.write_text(json.dumps(body, ensure_ascii=False), encoding="utf-8")
        print(region, weeks, len(slugs), len(list((ROOT / "data/waiting" / region).glob("*/*.json"))), flush=True)


if __name__ == "__main__":
    main()
