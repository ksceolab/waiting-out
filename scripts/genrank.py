"""GenRank API 호출. 키는 환경 변수 GENRANK_API_KEY나 .env에서 읽는다."""
import json, os, sys, time
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parent.parent


def load_key():
    key, env = os.environ.get("GENRANK_API_KEY", ""), ROOT / ".env"
    if not key and env.exists():
        for line in env.read_text(encoding="utf-8-sig").splitlines():
            if line.startswith("GENRANK_API_KEY="):
                key = line.split("=", 1)[1].strip().strip('"')
    if not key:
        sys.exit("키 없음: 환경 변수나 .env에 GENRANK_API_KEY를 넣어 주세요")
    return key


def get(path, key):
    for _ in range(4):
        try:
            with urlopen(Request("https://www.genrank.com/api/v2" + path, headers={"Authorization": "Bearer " + key}), timeout=40) as r:
                body = json.load(r)
            time.sleep(2.2)
            return body
        except HTTPError as e:
            if e.code not in (429, 503):
                raise
            wait = int(e.headers.get("Retry-After") or 30)
            if wait > 120:
                sys.exit("하루 또는 한 달 한도를 다 썼습니다")
            time.sleep(wait + 1)
    sys.exit("여러 번 시도했지만 받지 못했습니다: " + path)
