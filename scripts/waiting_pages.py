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
CSS = (OUT / "style.css").read_text(encoding="utf-8")
PLAN = (OUT / "plan.js").read_text(encoding="utf-8")
MEAL, TABLES = (int(re.search(rf"const {k} = (\d+);", PLAN)[1]) for k in ("MEAL", "TABLES"))
PER_TABLE = float(re.search(r"const PER_TABLE = ([\d.]+);", PLAN)[1])
tables_of = lambda e: min(60, max(2, int(e["m2"] / PER_TABLE + 0.5))) if e.get("m2") else 0  # plan.js의 tablesOf와 같다
wait_min = lambda e, teams: int(teams * MEAL / (tables_of(e) or TABLES) + 0.5)
hours = lambda m: f"{m // 60}시간{f' {m % 60}분' if m % 60 else ''}" if m >= 60 else f"{m}분"
TEAMS = 30  # 예로 보여 줄 남은 팀 수. app.js의 예와 같다
esc = html.escape
day = lambda w: "{}월 {}일".format(*map(int, w.split("-")[1:]))
weeks = lambda r: f"{day(r['weeks'][0])}~{day(r['weeks'][-1])} 주 측정"
link = lambda text, url: f'<a href="{esc(url)}">{esc(text)}</a>'
gr = lambda kind, slug, text="GenRank.com": f'<a href="{GR}{kind}/{quote(slug)}" target="_blank" rel="noopener">{esc(text)}</a>'


def page(path, title, desc, intro, extra="", show=None, data="", app=True):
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
    for k, v in {"head": head, "root": root, "data": data, "intro": intro, "extra": extra, "css": CSS, "teams": str(TEAMS), **(show or {})}.items():
        t = t.replace("{{" + k + "}}", v)
    d = OUT / path
    d.mkdir(parents=True, exist_ok=True)
    (d / "index.html").write_text(t, encoding="utf-8", newline="\n")


def walk(a, b):
    x = math.radians(b["lon"] - a["lon"]) * math.cos(math.radians(a["lat"]))
    return max(1, math.ceil(math.hypot(x, math.radians(b["lat"] - a["lat"])) * 6371000 * 1.3 / 67))


def example(r, e, home=False):
    """자바스크립트가 돌기 전에도 결과가 보이게, 앞에 30팀이 남았을 때의 답을 페이지에 넣어 둔다.
    지금 시각은 알 수 없어서 "몇 분 뒤"로 적고, 화면이 열리면 app.js가 시각으로 바꾼다. 셈은 plan.js의 waitFor, route와 같다."""
    turn = wait_min(e, TEAMS)
    free, found = turn - (10 if e.get("m2") else 5), []
    for g in r["go"]:
        w = walk(e, g)
        stay = free - 2 * w
        if g["kind"] == "카페" and g.get("about") and not g.get("closed") and stay >= 20 and (g["lat"], g["lon"]) != (e["lat"], e["lon"]):
            worth = 0.5 + (1.5 + g["ai"] * 0.6 if g.get("ai") else 0.8)
            found.append((worth - max(0, stay - 40) / 8 - 2 * w / free * 4, w, stay, g))
    found.sort(key=lambda x: -x[0])
    if top := next((x for x in found if walk(e, x[3]) * 67 / 1.3 > 260), None):  # app.js처럼 조금 떨어진 곳을 예로 든다
        found.remove(top); found.insert(0, top)
    stop = min(r["stations"], key=lambda s: walk(e, s))["name"].replace(" 근처", "")
    booked = f'<div id="booked"{' class="eg"' if home else ""}><div><span>{"예로 보는 곳" if home else "웨이팅 건 곳"}</span><b>{esc(e["name"])}</b><span>{esc(r["name"])}, {esc(stop)} 쪽</span></div></div>'
    big = lambda name, n, cls="": f'<h2 class="time{cls}"><span>{name}</span><b>{n}분 뒤</b></h2>'
    up = big("일어날 시각", free - found[0][1], " up") if found else ""
    where = f"<p>{esc(found[0][3]['name'])}에 다녀올 때예요.</p>" if found else ""
    items = "".join(f"<li><button type=\"button\"><i><b>{w}분</b>걸어서</i><b>{esc(g['name'])}</b><span>{esc(g['about'])}</span><em>{stay}분 머물고 {w + stay}분 뒤에 일어나기{f', AI {g["ai"]}곳' if g.get('ai') else ''}</em></button></li>" for _, w, stay, g in found[:6])
    still = f'''<svg viewBox="0 0 390 330" preserveAspectRatio="xMidYMid slice" role="img" aria-label="{esc(e["name"])}에 묶인 끈을 들고 나간 모습"><path d="M165 140C162 330 250 330 250 210" fill="none" stroke="#0f4d42" stroke-width="11"/><path d="M165 140C162 330 250 330 250 210" fill="none" stroke="#dcebe6" stroke-width="7" stroke-dasharray="3 6"/><circle cx="165" cy="130" r="21" fill="#17191c"/><text x="165" y="135" text-anchor="middle" font-size="13" font-weight="800" fill="#fff">식당</text><circle cx="250" cy="200" r="16" fill="#fff" stroke="#17695a" stroke-width="9"/><text x="250" y="205" text-anchor="middle" font-size="13" font-weight="800">나</text></svg>'''
    return {"booked": booked, "still": still, "find": "" if home else " hidden", "turn": f'<div class="times">{up}{big("내 차례(약)", turn)}</div><p>앞에 {TEAMS}팀이 남았다고 보고 계산한 예예요. 내 숫자로 바꿔 보세요.</p>{where}',
        "near": f"<section><h3>기다리는 동안 어디 들러볼까요?</h3><ul>{items}</ul></section>" if items else ""}


def row(e, root):
    talk = f"줄이 있다고 한 답 {e['talk']}편, " if e.get("talk") else ""
    return f"<li><b>{link(e['name'], f'{root}p/{quote(e['e'])}/')}</b>{talk}AI {e['ai']}곳이 답 {e['n']}편에서 추천 ({gr('e', e['e'])})</li>"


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
    line = [(r, e) for r in data for e in r["eat"] if e.get("talk")]
    line.sort(key=lambda x: (-x[1]["talk"], -x[1]["n"]))
    # 같은 10팀이라도 가게 크기에 따라 다르다. AI가 줄 선다고 한 식당 중 면적을 아는 곳
    sized = sorted((e for _, e in line if e.get("m2")), key=lambda e: wait_min(e, 10))
    head = f"똑같이 앞에 10팀, {sized[0]['name']}은 {hours(wait_min(sized[0], 10))}, {sized[-1]['name']}은 {hours(wait_min(sized[-1], 10))}" if len(sized) > 1 else "AI가 줄 선다고 한 식당"
    page("", f"웨이팅 걸어놓고: {areas}에서 기다리는 동안 다녀올 곳", f"맛집·카페를 물은 AI 답 {total}편 중 {talk}편이 웨이팅을 말했지만 몇 분인지 말한 답은 {minutes}편. 남은 팀 수를 넣으면 다녀올 곳과 일어날 시각을 알려 줍니다.",
        brand("") + f'  <h1>줄을 들고 나가세요</h1>\n  <p class="lead">웨이팅 건 식당에 끈을 묶어 드려요. 차례가 다가오면 짧아지고, 팽팽해지면 돌아갈 때예요. 초록 고리를 끌어 보세요.</p>',
        f'''  <section class="said">
    <h2>{esc(head)}</h2>
    <p>AI 답 {total}편 중 {talk}편이 웨이팅을 말했지만, 몇 분인지 말한 답은 {said}. 그래서 AI가 줄 선다고 한 식당의 크기를 서울시 자료에서 찾아 계산했어요.</p>
    <ul class="size">{"".join(f'<li><b>{link(e["name"], f"p/{quote(e['e'])}/")}</b><i>{hours(wait_min(e, 10))}</i><span>{e["m2"]:.0f}㎡, 테이블 약 {tables_of(e)}개</span></li>' for e in sized)}</ul>
    {f'<p>크기를 찾지 못한 곳: {", ".join(link(e["name"], f"p/{quote(e['e'])}/") for _, e in line if not e.get("m2"))}</p>' if len(sized) < len(line) else ""}
    <p class="src">어림값이에요. 식당과 줄 이야기는 {gr("q", "places-dining--" + data[0]["slug"])}({weeks(data[0])}), 면적은 <a href="https://data.seoul.go.kr/" target="_blank" rel="noopener">서울 열린데이터광장</a>. 동네별로 보기: {", ".join(link(r["name"], f"r/{r['key']}/") for r in data)}</p>
  </section>''', show=example(data[0], next(e for e in data[0]["eat"] if e["name"] == data[0]["first"]), True), data=' data-home class="on"')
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
            show = example(r, e)
            show["near"] = show["near"] or f'<section class="near"><h3>가까운 곳</h3><ul>{items}</ul></section>'
            page(path, f"{e['name']} 웨이팅 중에 다녀올 곳 | 웨이팅 걸어놓고", f"{e['name']}에서 기다리는 동안 걸어서 다녀올 곳: {', '.join(g['name'] for g in near[:3])}. 남은 팀 수를 넣으면 일어날 시각이 나옵니다.",
                brand(root) + f'  <h1>{esc(e["name"])} 웨이팅 중에 다녀올 곳</h1>\n  <p class="lead">AI {e["ai"]}곳이 추천한 {esc(r["name"])} 식당이에요. 남은 팀 수를 넣으면 일어날 시각이 나와요.</p>',
                f'''  <section class="said">
    <h2>AI 답에서는</h2>
    <p>최근 4주 동안 AI {e["ai"]}곳이 답 {e["n"]}편에서 {esc(e["name"])} 이름을 말했어요. {wait}</p>
    {hush}
    {f"<p>서울시에 신고된 면적은 {e['m2']:.0f}㎡예요. 테이블을 약 {tables_of(e)}개로 보면 앞에 10팀일 때 약 {hours(wait_min(e, 10))} 기다려요.</p>" if e.get("m2") else ""}
    <ul>{"".join(f"<li><b>{link(texts[q], f'{root}q/{q}/')}</b>답 {k}편에 나옴 ({gr('q', q)})</li>" for q, k in sorted(e["qs"].items(), key=lambda x: -x[1]))}</ul>
    <p class="src">{gr("e", e["e"], f"GenRank.com의 {e['name']}")}, {weeks(r)}. {link(f"{r['name']}에서 AI가 추천한 식당 모두 보기", f"{root}r/{r['key']}/")}</p>
  </section>''', show, f' data-eat="{esc(r["key"] + "|" + e["name"])}" class="on"')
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
