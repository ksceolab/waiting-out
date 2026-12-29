"""지역별 가게 위치를 OpenStreetMap에서 받아 data/waiting/<지역>/osm.json에 저장한다."""
import json, sys, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BOX = {"seoul-seongdong": "37.536,127.036,37.553,127.066", "seoul-mapo": "37.545,126.900,37.570,126.932",
       "seoul-gangnam": "37.513,127.017,37.533,127.047"}  # 신사, 압구정, 도산공원

for region in sys.argv[1:] or BOX:
    b = BOX[region]
    parts = "".join(f'nwr["name"]{t}({b});' for t in ('["amenity"~"cafe|restaurant|fast_food|bar|pub"]', '["shop"]', '["tourism"]', '["leisure"~"park|garden"]', '["railway"="station"]'))
    query = f"[out:json][timeout:40];({parts});out center tags;"
    req = urllib.request.Request("https://overpass-api.de/api/interpreter", data=urllib.parse.urlencode({"data": query}).encode(), headers={"User-Agent": "waiting-demo/0.1"})
    body = json.loads(urllib.request.urlopen(req, timeout=50).read())
    out = ROOT / "data/waiting" / region
    out.mkdir(parents=True, exist_ok=True)
    (out / "osm.json").write_text(json.dumps(body, ensure_ascii=False), encoding="utf-8")
    el = body["elements"]
    print(region, len(el))
    print("  역", sorted({(e["tags"]["name"], round((e.get("center") or e)["lat"], 4), round((e.get("center") or e)["lon"], 4)) for e in el if e["tags"].get("railway") == "station"}))
    print("  구경", sorted({(e["tags"]["name"], e["tags"].get("tourism") or e["tags"].get("leisure")) for e in el if e["tags"].get("tourism") in ("museum", "gallery", "attraction") or e["tags"].get("leisure") in ("park", "garden")}))
