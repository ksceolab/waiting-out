"""waiting/data.json으로 첫 화면, 식당(p/), 질문(q/), 동네(r/) 페이지와 공유 그림(og/), sitemap.xml을 만든다.

실행: python scripts/waiting_pages.py [--home]   --home이면 첫 화면만. 공유 그림에는 Pillow가 필요하다.
"""
import html, json, math, os, re, shutil, sys
from datetime import date
from pathlib import Path
from urllib.parse import quote

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "waiting"
SITE = os.environ.get("SITE_URL", "https://ksceolab.github.io/waiting-out/")
GR = "https://www.genrank.com/ko-kr/"
TEMPLATE = (ROOT / "scripts/waiting_page.html").read_text(encoding="utf-8")
esc = html.escape
day = lambda w: "{}월 {}일".format(*map(int, w.split("-")[1:]))
weeks = lambda r: f"{day(r['weeks'][0])}~{day(r['weeks'][-1])} 주 측정"
link = lambda text, url: f'<a href="{esc(url)}">{esc(text)}</a>'
gr = lambda kind, slug, text="GenRank.com": f'<a href="{GR}{kind}/{quote(slug)}" target="_blank" rel="noopener">{esc(text)}</a>'


def page(path, title, desc, intro, extra="", near="", data="", app=True):
    root = "../" * path.count("/")
    og = f"{SITE}og/{quote(path.strip('/').replace('/', '-') or 'home')}.png"
    head = "\n".join([f"<title>{esc(title)}</title>", f'<meta name="description" content="{esc(desc)}">', f'<link rel="canonical" href="{SITE}{quote(path)}">',
        '<meta property="og:type" content="website">', f'<meta property="og:title" content="{esc(title)}">', f'<meta property="og:description" content="{esc(desc)}">',
        f'<meta property="og:url" content="{SITE}{quote(path)}">', f'<meta property="og:image" content="{og}">', '<meta property="og:image:width" content="1200">', '<meta property="og:image:height" content="630">', '<meta name="twitter:card" content="summary_large_image">'])
    t = TEMPLATE
    if not app:
        t = re.sub(r"<!--app-->.*?<!--/app-->\n", "", t, flags=re.S)
        t = re.sub(r"  <details id=\"why\".*?</details>\n\n", "", t, flags=re.S)
        t = re.sub(r"<script.*?</script>\n|<link rel=\"stylesheet\" href=\"https://unpkg.*?>\n|    <p id=\"source\"></p>\n", "", t)
    t = re.sub(r"<!--/?app-->\n", "", t)
    for k, v in {"head": head, "root": root, "data": data, "intro": intro, "extra": extra, "near": near}.items():
        t = t.replace("{{" + k + "}}", v)
    d = OUT / path
    d.mkdir(parents=True, exist_ok=True)
    (d / "index.html").write_text(t, encoding="utf-8", newline="\n")


def walk(a, b):
    x = math.radians(b["lon"] - a["lon"]) * math.cos(math.radians(a["lat"]))
    return max(1, math.ceil(math.hypot(x, math.radians(b["lat"] - a["lat"])) * 6371000 * 1.3 / 67))


def row(e, root):
    talk = f"줄이 있다고 한 답 {e['talk']}편, " if e.get("talk") else ""
    return f"<li><b>{link(e['name'], f'{root}p/{quote(e['e'])}/')}</b>{talk}AI {e['ai']}곳이 답 {e['n']}편에서 추천 ({gr('e', e['e'])})</li>"


def bars(data):
    """AI마다 웨이팅을 말한 답의 비율. (막대 목록, 가장 많이 말한 AI, 한 번도 말하지 않은 AI들)"""
    by = {}
    for r in data:
        for name, (k, n) in r["by"].items():
            a = by.setdefault(name, [0, 0]); a[0] += k; a[1] += n
    top = sorted(by.items(), key=lambda x: (-x[1][0] / x[1][1], x[0]))
    rows = "".join(f'<li><span>{esc(name)}</span><i><u style="width:{100 * k / n:.0f}%"></u></i><b>{100 * k / n:.0f}%</b><em>{n}편 중 {k}편</em></li>' for name, (k, n) in top)
    return f'<ul class="bars">{rows}</ul>', top[0], [name for name, (k, _) in top if not k]


def font(size):
    from PIL import ImageFont
    for name, idx in (("NotoSansKR-VF.ttf", 0), ("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", 1)):
        try:
            f = ImageFont.truetype(name, size, index=idx)
        except OSError:
            continue
        if name.endswith("VF.ttf"):
            f.set_variation_by_axes([700])
        return f
    sys.exit("공유 그림에 쓸 Noto Sans KR 글꼴이 없습니다")


def picture(path, small, big, line):
    """번호표 모양 공유 그림"""
    from PIL import Image, ImageDraw
    im = Image.new("RGB", (1200, 630), "#dfe3e7")
    d = ImageDraw.Draw(im)
    d.rectangle((90, 70, 1110, 560), fill="#fff")
    for x in range(90, 1111, 34):
        d.ellipse((x - 9, 61, x + 9, 79), fill="#dfe3e7"); d.ellipse((x - 9, 551, x + 9, 569), fill="#dfe3e7")
    size = 84
    while size > 40 and max(d.textlength(s, font(size)) for s in big.split("\n")) > 900:
        size -= 4
    d.text((150, 125), small, "#5a6169", font(34))
    d.multiline_text((150, 185), big, "#17191c", font(size), spacing=14)
    for x in range(150, 1050, 26):
        d.line((x, 432, x + 13, 432), "#d3d8dd", 4)
    d.text((150, 462), line, "#17695a", font(38))
    (OUT / "og").mkdir(exist_ok=True)
    im.quantize(32).save(OUT / "og" / f"{path.strip('/').replace('/', '-') or 'home'}.png", optimize=True)


def main():
    data = json.loads((OUT / "data.json").read_text(encoding="utf-8"))
    total, talk, minutes = (sum(r["count"][k] for r in data) for k in ("total", "talk", "minutes"))
    said = f"{minutes}편" if minutes else "한 편도 없어요"
    brand = lambda root: f'  <p class="brand">{link("웨이팅 걸어놓고", root or "./")}</p>\n'
    areas = ", ".join(r["name"] for r in data)

    # 첫 화면
    chart, (most, (mk, mn)), silent = bars(data)
    finding = f"{', '.join(silent)}은 줄 선다는 말을 한 번도 안 했어요" if silent else f"줄 선다는 말은 {most}가 가장 많이 했어요"
    line = [(r, e) for r in data for e in r["eat"] if e.get("talk")]
    line.sort(key=lambda x: (-x[1]["talk"], -x[1]["n"]))
    page("", f"웨이팅 걸어놓고: {areas}에서 기다리는 동안 다녀올 곳", f"맛집·카페를 물은 AI 답 {total}편 중 {talk}편이 웨이팅을 말했지만 몇 분인지 말한 답은 {minutes}편. 남은 팀 수를 넣으면 다녀올 곳과 일어날 시각을 알려 줍니다.",
        brand("") + f'  <h1>웨이팅 걸어놓고 어디 다녀올까요?</h1>\n  <p class="lead">남은 팀 수를 넣으면 다녀올 곳과 일어날 시각을 알려 드려요.</p>',
        f'''  <section class="said">
    <h2>{esc(finding)}</h2>
    <p>{esc(areas)} 맛집과 카페를 여섯 AI에게 똑같이 물었어요. 답에서 웨이팅을 말한 비율이에요.</p>
    {chart}
    <p>몇 분 기다리는지 말한 답은 {total}편 중 {said}{"이에요" if minutes else ""}. 그래서 AI에게 맛집을 물었다면, 줄은 따로 확인하고 가세요.</p>
    <p class="src">답에 “웨이팅”, “대기 줄”, “오픈런” 같은 말이 있는지 셌어요. {gr("q", "places-dining--" + data[0]["slug"], "GenRank.com 맛집 질문")}, {weeks(data[0])}</p>
  </section>
  <section class="said">
    <h2>AI가 줄 선다고 한 식당</h2>
    <ul>{"".join(row(e, "") for _, e in line)}</ul>
    <p class="src">{weeks(data[0])}. 질문별 보기: {", ".join(link(r["name"], f"r/{r['key']}/") for r in data)}</p>
  </section>''', data=" data-home")
    if "--home" in sys.argv:
        return

    for d in ("p", "q", "r", "og"):
        shutil.rmtree(OUT / d, ignore_errors=True)
    paths = [""]
    picture("", "웨이팅 걸어놓고", "AI는 줄 선다고만 하고\n몇 분인지는 안 알려줘요", "기다리는 동안 다녀올 곳과 일어날 시각")
    for r in data:
        c, root = r["count"], "../../"
        texts = {a["q"]: a["text"] for a in r["asked"]}
        # 식당
        for e in r["eat"]:
            path = f"p/{e['e']}/"
            if path in paths:
                continue
            n = e.get("talk", 0)
            wait = f"그중 {n}편이 줄이 있다고 했어요({', '.join(e['said'])}, {', '.join(map(day, e['tw']))} 주)." if n else "줄이 있다고 한 답은 없었어요."
            if n and not c["minutes"]:
                wait += " 몇 분 기다리는지는 아무도 말하지 않았어요."
            quiet = [a for a in e["by"] if a not in e.get("said", [])]
            hush = f"<p>이 식당을 추천했지만 줄 이야기는 찾지 못한 AI: {esc(', '.join(quiet))}</p>" if n and quiet else ""
            near = sorted((g for g in r["go"] if g.get("about")), key=lambda g: walk(e, g))[:6]
            items = "".join(f"<li><b>{esc(g['name'])}</b><span>{esc(g['about'])}</span><span>{esc(g['kind'])}, 걸어서 약 {walk(e, g)}분</span></li>" for g in near)
            page(path, f"{e['name']} 웨이팅 중에 다녀올 곳 | 웨이팅 걸어놓고", f"{e['name']}에서 기다리는 동안 걸어서 다녀올 곳: {', '.join(g['name'] for g in near[:3])}. 남은 팀 수를 넣으면 일어날 시각이 나옵니다.",
                brand(root) + f'  <h1>{esc(e["name"])} 웨이팅 중에 다녀올 곳</h1>\n  <p class="lead">AI {e["ai"]}곳이 추천한 {esc(r["name"])} 식당이에요. 남은 팀 수를 넣으면 일어날 시각이 나와요.</p>',
                f'''  <section class="said">
    <h2>AI 답에서는</h2>
    <p>최근 4주 동안 AI {e["ai"]}곳이 답 {e["n"]}편에서 {esc(e["name"])} 이름을 말했어요. {wait}</p>
    {hush}
    <ul>{"".join(f"<li><b>{link(texts[q], f'{root}q/{q}/')}</b>답 {k}편에 나옴 ({gr('q', q)})</li>" for q, k in sorted(e["qs"].items(), key=lambda x: -x[1]))}</ul>
    <p class="src">{gr("e", e["e"], f"GenRank.com의 {e['name']}")}, {weeks(r)}. {link(f"{r['name']}에서 AI가 추천한 식당 모두 보기", f"{root}r/{r['key']}/")}</p>
  </section>''', f'<section class="near"><h3>가까운 곳</h3><ul>{items}</ul></section>', f' data-eat="{esc(r["key"] + "|" + e["name"])}"')
            picture(path, "웨이팅 걸어놓고", f"{e['name']}\n기다리는 동안", " · ".join(g["name"] for g in near[:2]) + " 다녀오기")
            paths.append(path)
        # 질문
        for a in r["asked"]:
            path, es = f"q/{a['q']}/", sorted((e for e in r["eat"] if a["q"] in e["qs"]), key=lambda e: -e["qs"][a["q"]])
            if not es:
                es = []
            cafes = sorted((g for g in r["go"] if g.get("q") == a["q"]), key=lambda g: -g["n"])
            items = "".join(row(e, root) for e in es) or "".join(f"<li><b>{esc(g['name'])}</b>{esc(g.get('about', g['kind']))}. AI {g['ai']}곳이 답 {g['n']}편에서 말함 ({gr('e', g['e'])})</li>" for g in cafes)
            page(path, f"“{a['text']}”에 AI가 답한 곳 | 웨이팅 걸어놓고", f"“{a['text']}”에 대한 AI 답 {a['total']}편 중 {a['talk']}편이 웨이팅을 말했습니다. 답에 나온 곳과 기다리는 동안 다녀올 곳을 봅니다.",
                brand(root) + f'  <h1>“{esc(a["text"])}”</h1>\n  <p class="lead">AI 답 {a["total"]}편 중 {a["talk"]}편이 웨이팅을 말했어요. {gr("q", a["q"])} {weeks(r)}</p>',
                f'  <section class="said">\n    <h2>답에 나온 곳</h2>\n    <ul>{items}</ul>\n    <p class="src">공개 지도에서 위치를 찾은 곳만 있어요. {link(r["name"] + " 전체 보기", f"{root}r/{r["key"]}/")}</p>\n  </section>', app=False)
            picture(path, "AI에게 물었더니", re.sub(r" (추천)", r"\n\1", a["text"], count=1), f"답 {a['total']}편 중 {a['talk']}편이 웨이팅을 말함")
            paths.append(path)
        # 동네
        path = f"r/{r['key']}/"
        page(path, f"{r['name']} 웨이팅 맛집과 기다리는 동안 다녀올 곳 | 웨이팅 걸어놓고", f"{r['name']}에서 AI가 추천한 식당 {len(r['eat'])}곳. 줄이 있다고 한 식당부터 봅니다.",
            brand(root) + f'  <h1>{esc(r["name"])}에서 AI가 추천한 식당</h1>\n  <p class="lead">AI 답 {c["total"]}편 중 {c["talk"]}편이 웨이팅을 말했어요. {gr("q", "places-dining--" + r["slug"])} {weeks(r)}</p>',
            f'  <section class="said">\n    <h2>질문</h2>\n    <ul>{"".join(f"<li><b>{link(a["text"], f"{root}q/{a["q"]}/")}</b>답 {a["total"]}편 중 {a["talk"]}편이 웨이팅을 말함</li>" for a in r["asked"])}</ul>\n  </section>\n  <section class="said">\n    <h2>식당</h2>\n    <ul>{"".join(row(e, root) for e in sorted(r["eat"], key=lambda e: (-e.get("talk", 0), -e["n"])))}</ul>\n  </section>', app=False)
        picture(path, "웨이팅 걸어놓고", f"{r['name']}에서\n줄 서는 동안", f"AI가 추천한 식당 {len(r['eat'])}곳")
        paths.append(path)
    today = date.today().isoformat()
    (OUT / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "".join(f"<url><loc>{SITE}{quote(p)}</loc><lastmod>{today}</lastmod></url>\n" for p in paths) + "</urlset>\n", encoding="utf-8")
    print("페이지", len(paths), "그림", len(list((OUT / "og").glob("*.png"))), "그림 크기 MB", round(sum(f.stat().st_size for f in (OUT / "og").glob("*.png")) / 1e6, 1))


if __name__ == "__main__":
    main()
