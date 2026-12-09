"""搜尋頁面（docs/guide/）：一頁一個內容檔 tools/content/guide/<slug>.json → docs/guide/<slug>.html，加上列表頁 docs/guide/index.html。

由 tools/build_html.py 呼叫 build()（同時把網址寫進 sitemap）；tools/check_guides.py 也用這裡的讀檔與渲染。
內容檔格式、怎麼新增一頁見 README「搜尋頁面（guide）」。

內容檔裡引用神明、節日、籤詩時，一律寫代號，由這裡從事實資料快照 tools/source/facts/ 取名稱、農曆日期與籤文：
  {{deity:mazu}}                 → 神明名稱
  {{festival:sending_gods}}      → 節日名稱
  {{festival:sending_gods:lunar}} → 農曆日期（例：農曆十二月廿四）
  {{date:<key>}}                 → 內容檔 dates 裡那一天的國曆（例：2027 年 1 月 31 日（星期日））
  {{date:<key>:md}}              → 只寫月日（例：1 月 31 日）
  {{date:<key>:mdw}}             → 月日加星期（例：1 月 31 日（星期日））
  {{date:<key>:lunar}}           → 那一天對應的農曆（取自它宣稱的節日，或 dates 裡寫的 lunar）
  區塊 {"qian": 12}              → 六十甲子籤第 12 籤的四句原文與底本說明
其他行內標記：[連結文字](站內路徑或 https 網址)、**粗體**。站內路徑以站台根目錄為準（features.html#qian、guide/qiuqian.html）。"""
import datetime as dt
import html
import json
import re
from pathlib import Path
from urllib.parse import urlencode

from site_common import BASE, DOCS, LINE, OG, ROOT, crumbs, footer, head, header, ld, write

CONTENT = ROOT / "tools" / "content" / "guide"
FACTS_DIR = ROOT / "tools" / "source" / "facts"
OUT_DIR = "guide"            # 相對 docs/
PRE = "../"                  # docs/guide/ 到站台根目錄的相對前綴
INDEX_PATH = OUT_DIR + "/"   # 列表頁的網址（canonical、sitemap、頁尾連結都用這個）

# ---------------------------------------------------------------- LINE 內產品的深連結（改網址只改這裡）
LIFF_ID = "2012597121-c6z2s0jI"
SRC_PREFIX = "seo-"
SRC_RE = re.compile(r"^[A-Za-z0-9_-]{1,40}$")   # 產品端記錄來源用的 src：只能英數、-、_，最多 40 字
SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def liff_url(scene: str, src: str) -> str:
    """https://liff.line.me/<LIFF_ID>?scene=<場景>&src=<來源代碼>"""
    if not SRC_RE.match(src):
        raise GuideError(f"來源代碼不合格式：{src!r}")
    return f"https://liff.line.me/{LIFF_ID}?" + urlencode({"scene": scene, "src": src})


def src_of(slug: str) -> str:
    return SRC_PREFIX + slug


# 主按鈕可以帶的場景（產品端 religion 的 app/static/liff/boot.js enter() 與 app/core/keeper.py 的 SCENE_* 實際支援、
# 而且任何廟都打得開的那幾個）。金爐 gold_furnace、龍柱 pillars 要廟到一定等級才開，購買頁 buy、訂單 order、建廟 adopt、
# 廟藝 art 不適合當搜尋入口，所以不列。
SCENES = {
    "censer":    {"name": "上香",   "verb": "上一炷香",           "feature": ("features.html#incense", "線上上香怎麼進行"),
                  "note": "上香不用錢。"},
    "main_hall": {"name": "擲筊",   "verb": "擲筊請示",           "feature": ("features.html#jiao", "線上擲筊怎麼進行"),
                  "note": "擲筊不用錢。"},
    "qian":      {"name": "求籤",   "verb": "求一支六十甲子籤",    "feature": ("features.html#qian", "線上求籤與解籤怎麼進行"),
                  "note": "求籤不用錢；籤詩的白話解說由 AI 產生，僅供參考。"},
    "lamp":      {"name": "光明燈", "verb": "看看光明燈的燈牆",    "feature": ("features.html#lamp", "線上光明燈怎麼點"),
                  "note": "燈牆不用錢就能進去看；點燈是付費項目，價金自己決定，最低 100 元。"},
    "calendar":  {"name": "參拜曆", "verb": "翻開參拜曆",         "feature": ("features.html#calendar", "參拜曆記些什麼"),
                  "note": "參拜曆不用錢。"},
    "pick":      {"name": "選主神", "verb": "選一位主神",         "feature": ("features.html#deities", "三十尊主神"),
                  "note": "進廟、選主神不用錢。"},
}
# 頁面類型：代號 → （顯示名稱, 朱印字）
TYPES = {
    "festival": ("年節檔期", "節"),
    "howto": ("拜拜問答", "問"),
    "qian": ("六十甲子籤", "籤"),
    "deity": ("主神", "神"),
    "birthday": ("節日聖誕", "壽"),
}
REQUIRED = ["slug", "type", "title", "description", "published", "updated", "intro", "cta", "sections", "faq"]
HONEST = ("蓬萊仙闕是開在 LINE 裡的線上服務，由艾鐸有限公司經營。廟公由 AI 扮演；沒有實體廟宇，與任何實體宮廟或宗教團體無關。"
          f'進廟、上香、擲筊、求籤都不用錢；蓋廟費、線香、金紙、問事費與光明燈是付費項目，見<a href="{PRE}plans.html">收費方式</a>，'
          "付費與否不影響擲筊、求籤的結果。本文整理的是台灣民間常見的做法，各地、各廟不同，實際請以你去的廟宇說明為準。")
WEEK = "一二三四五六日"


class GuideError(Exception):
    pass


# ---------------------------------------------------------------- 事實資料快照
class Facts:
    def __init__(self, folder: Path = FACTS_DIR):
        self.deities = {d["id"]: d for d in json.loads((folder / "deities.json").read_text(encoding="utf-8"))}
        self.festivals = {f["id"]: f for f in json.loads((folder / "festivals.json").read_text(encoding="utf-8"))["items"]}
        self.qian = {q["no"]: q for q in json.loads((folder / "qian_60jiazi.json").read_text(encoding="utf-8"))}


_FACTS = None


def facts() -> Facts:
    global _FACTS
    if _FACTS is None:
        _FACTS = Facts()
    return _FACTS


MONTHS = ["", "正月", "二月", "三月", "四月", "五月", "六月", "七月", "八月", "九月", "十月", "十一月", "十二月"]
DIG = "一二三四五六七八九"


def lunar_day(d) -> str:
    if d == "last":
        return "最後一天"
    d = int(d)
    if d <= 10:
        return "初" + ("十" if d == 10 else DIG[d - 1])
    if d < 20:
        return "十" + DIG[d - 11]
    if d == 20:
        return "二十"
    if d < 30:
        return "廿" + DIG[d - 21]
    return "三十"


def lunar_text(month, day) -> str:
    if month is None:
        return "農曆每月" + lunar_day(day)
    return "農曆" + MONTHS[int(month)] + lunar_day(day)


def festival_lunar(f: dict) -> str:
    if f.get("solar_term"):
        raise GuideError(f"{f['id']} 是節氣（{f['solar_term']}），沒有固定的農曆日期；請改用 {{{{date:…}}}} 寫國曆日期")
    return lunar_text(f["lunar_month"], f["lunar_day"])


def parse_date(s: str) -> dt.date:
    try:
        return dt.date.fromisoformat(s)
    except (TypeError, ValueError):
        raise GuideError(f"日期格式要是 YYYY-MM-DD：{s!r}")


# ---------------------------------------------------------------- 行內文字
TOKEN_RE = re.compile(r"\{\{\s*([a-z_]+)\s*:\s*([A-Za-z0-9_-]+)\s*(?::\s*([a-z]+)\s*)?\}\}")
LINK_RE = re.compile(r"\[([^\]\n]+)\]\(([^)\s]+)\)")
BOLD_RE = re.compile(r"\*\*(.+?)\*\*")
CJK_RE = re.compile(r"[\u3400-\u9fff\uf900-\ufaff]")


def expand_tokens(text: str, page: dict) -> str:
    fx = facts()

    def rep(m):
        kind, key, fmt = m.group(1), m.group(2), m.group(3) or ""
        if kind == "deity":
            if key not in fx.deities:
                raise GuideError(f"快照裡沒有這位神明：{key}")
            if fmt:
                raise GuideError(f"{{{{deity:{key}:{fmt}}}}} 不支援格式 {fmt}")
            return fx.deities[key]["name"]
        if kind == "festival":
            if key not in fx.festivals:
                raise GuideError(f"快照裡沒有這個節日：{key}")
            f = fx.festivals[key]
            if fmt == "":
                return f["name"]
            if fmt == "lunar":
                return festival_lunar(f)
            raise GuideError(f"{{{{festival:{key}:{fmt}}}}} 不支援格式 {fmt}")
        if kind == "date":
            dates = page.get("dates") or {}
            if key not in dates:
                raise GuideError(f"內容檔的 dates 裡沒有 {key}")
            ent = dates[key]
            d = parse_date(ent.get("date"))
            if fmt == "":
                return f"{d.year} 年 {d.month} 月 {d.day} 日（星期{WEEK[d.weekday()]}）"
            if fmt == "md":
                return f"{d.month} 月 {d.day} 日"
            if fmt == "mdw":
                return f"{d.month} 月 {d.day} 日（星期{WEEK[d.weekday()]}）"
            if fmt == "lunar":
                if ent.get("festival"):
                    if ent["festival"] not in fx.festivals:
                        raise GuideError(f"快照裡沒有這個節日：{ent['festival']}")
                    return festival_lunar(fx.festivals[ent["festival"]])
                if ent.get("lunar"):
                    m_, d_ = ent["lunar"]
                    return lunar_text(m_, d_)
                raise GuideError(f"dates.{key} 沒有宣稱對應的農曆日期（festival 或 lunar），不能用 :lunar")
            raise GuideError(f"{{{{date:{key}:{fmt}}}}} 不支援格式 {fmt}")
        raise GuideError(f"不認得的代號：{m.group(0)}")

    def spaced(m):
        # 全站寫法：中文和數字之間空一格（「最低 100 元」）；代號展開成數字開頭時，前面是中文就補一個空格
        r = rep(m)
        if r[:1].isdigit() and m.start() > 0 and CJK_RE.match(text[m.start() - 1]):
            r = " " + r
        return r

    out = TOKEN_RE.sub(spaced, text)
    if "{{" in out or "}}" in out:
        raise GuideError(f"有寫錯的代號：{text[:60]}…")
    return out


def link_href(target: str) -> str:
    """內容檔裡的連結目標 → 頁面上的 href。站內路徑以站台根目錄為準。"""
    if target.startswith("https://"):
        return target
    if re.match(r"^[a-z]+:", target) or target.startswith(("/", "../", "./")):
        raise GuideError(f"連結請寫站內路徑（features.html#qian、guide/xxx.html）或 https 網址：{target}")
    if target.startswith(OUT_DIR + "/"):
        rest = target[len(OUT_DIR) + 1:]
        return rest or "./"
    return PRE + target


def inline(text: str, page: dict) -> str:
    s = html.escape(expand_tokens(text, page), quote=False)

    def a(m):
        label, target = m.group(1), html.unescape(m.group(2))
        href = html.escape(link_href(target))
        ext = ' rel="noopener"' if target.startswith("https://") else ""
        return f'<a href="{href}"{ext}>{label}</a>'

    s = LINK_RE.sub(a, s)
    return BOLD_RE.sub(r"<strong>\1</strong>", s)


def plain(text: str, page: dict) -> str:
    """去掉標記的純文字（meta description、結構化資料、字數與檢查用）。"""
    s = expand_tokens(text, page)
    s = LINK_RE.sub(lambda m: m.group(1), s)
    return BOLD_RE.sub(r"\1", s)


def links_in(text: str):
    return [m.group(2) for m in LINK_RE.finditer(text)]


# ---------------------------------------------------------------- 讀內容檔
def load(path: Path) -> dict:
    try:
        page = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise GuideError(f"{path.name}：JSON 格式錯誤（第 {e.lineno} 行第 {e.colno} 欄）：{e.msg}")
    if not isinstance(page, dict):
        raise GuideError(f"{path.name}：最外層要是物件 {{…}}")
    missing = [k for k in REQUIRED if k not in page]
    if missing:
        raise GuideError(f"{path.name}：缺少欄位 {', '.join(missing)}")
    if path.stem != page["slug"]:
        raise GuideError(f"{path.name}：檔名要和 slug 一樣（slug 是 {page['slug']!r}）")
    if not SLUG_RE.match(page["slug"]) or len(src_of(page["slug"])) > 40:
        raise GuideError(f"{path.name}：slug 只能用小寫英數與 -，最多 {40 - len(SRC_PREFIX)} 字")
    if page["type"] not in TYPES:
        raise GuideError(f"{path.name}：type 要是 {', '.join(TYPES)} 其中之一")
    if not isinstance(page["cta"], dict) or page["cta"].get("scene") not in SCENES or not page["cta"].get("text"):
        raise GuideError(f"{path.name}：cta 要有 text 與 scene（{', '.join(SCENES)}）")
    page["_file"] = path.name
    return page


def load_all(folder: Path = CONTENT) -> list:
    pages = [load(p) for p in sorted(folder.glob("*.json"))]
    seen = set()
    for p in pages:
        if p["slug"] in seen:
            raise GuideError(f"slug 重複：{p['slug']}")
        seen.add(p["slug"])
    # 新的在前
    return sorted(pages, key=lambda p: (p["published"], p["slug"]), reverse=True)


# ---------------------------------------------------------------- 區塊
def qian_block(no, page) -> str:
    fx = facts()
    if not isinstance(no, int) or no not in fx.qian:
        raise GuideError(f"快照裡沒有第 {no!r} 籤（六十甲子籤是 1–60）")
    q = fx.qian[no]
    lines = [x for x in re.split(r"[，。]", q["poem"]) if x]
    hosts = []
    for u in q.get("sources", []):
        h = re.sub(r"^https?://(www\.)?", "", u).split("/")[0]
        if h not in hosts:
            hosts.append(h)
    poem = "".join(f"<p>{html.escape(x)}</p>" for x in lines)
    return (f'<figure class="qian-poem"><figcaption>六十甲子籤　第 {no} 籤（{q["ganzhi"]}）</figcaption>'
            f'<blockquote>{poem}</blockquote>'
            f'<p class="fine">籤詩原文以蓬萊仙闕整理的底本為準（參照：{"、".join(hosts)}）；各廟流傳的版本用字略有不同。</p></figure>')


def block_html(b, page) -> str:
    if isinstance(b, str):
        return f"<p>{inline(b, page)}</p>"
    if not isinstance(b, dict) or len(b) != 1:
        raise GuideError(f"看不懂的區塊：{str(b)[:60]}")
    (kind, val), = b.items()
    if kind in ("ul", "ol"):
        return f"<{kind}>" + "".join(f"<li>{inline(x, page)}</li>" for x in val) + f"</{kind}>"
    if kind == "note":
        return f'<p class="guide-note">{inline(val, page)}</p>'
    if kind == "qian":
        return qian_block(val, page)
    if kind == "table":
        cap = f'<caption>{inline(val["caption"], page)}</caption>' if val.get("caption") else ""
        th = "".join(f'<th scope="col">{inline(x, page)}</th>' for x in val["head"])
        rows = "".join("<tr>" + "".join(f"<td>{inline(x, page)}</td>" for x in r) + "</tr>" for r in val["rows"])
        return f'<div class="guide-table"><table>{cap}<thead><tr>{th}</tr></thead><tbody>{rows}</tbody></table></div>'
    raise GuideError(f"不支援的區塊類型：{kind}（可用 段落字串、ul、ol、table、note、qian）")


def block_texts(b):
    """區塊裡作者寫的文字（檢查用）。"""
    if isinstance(b, str):
        return [b]
    (kind, val), = b.items()
    if kind in ("ul", "ol"):
        return list(val)
    if kind == "note":
        return [val]
    if kind == "table":
        return ([val["caption"]] if val.get("caption") else []) + list(val["head"]) + [c for r in val["rows"] for c in r]
    return []


def author_texts(page) -> dict:
    """作者寫的文字，分欄位（檢查器用）：meta、intro、body、faq。"""
    body = []
    for s in page["sections"]:
        body.append(s["h2"])
        for b in s["blocks"]:
            body += block_texts(b)
    faq = [x for f in page["faq"] for x in (f["q"], f["a"])]
    return {"meta": [page["title"], page["description"], page["cta"]["text"]], "intro": [page["intro"]], "body": body, "faq": faq}


# ---------------------------------------------------------------- 頁面
def related_pages(page, pages, n=4):
    by = {p["slug"]: p for p in pages}
    out = []
    for s in page.get("related", []):
        if s not in by:
            raise GuideError(f"{page['_file']}：related 裡的 {s} 沒有對應的內容檔")
        out.append(by[s])
    out += [p for p in pages if p["type"] == page["type"]]
    out += pages
    seen, res = {page["slug"]}, []
    for p in out:
        if p["slug"] not in seen:
            seen.add(p["slug"])
            res.append(p)
    return res[:n]


def date_line(page) -> str:
    pub, upd = page["published"], page["updated"]
    s = f'發佈 <time datetime="{pub}">{pub}</time>'
    if upd != pub:
        s += f'・更新 <time datetime="{upd}">{upd}</time>'
    return s


def cta_pair(page, pos) -> str:
    c = page["cta"]
    url = html.escape(liff_url(c["scene"], src_of(page["slug"])))
    return (f'<div class="guide-cta" data-cta="{pos}">'
            f'<a class="btn btn-line" href="{url}" rel="noopener">{html.escape(c["text"])}</a>'
            f'<a class="more" href="{LINE}" rel="noopener">或先加 LINE 好友</a></div>')


def page_title(page) -> str:
    return plain(page["title"], page)


def render_page(page, pages) -> str:
    slug = page["slug"]
    path = f"{OUT_DIR}/{slug}.html"
    url = BASE + path
    title = page_title(page)
    desc = plain(page["description"], page)
    tname, tseal = TYPES[page["type"]]
    sc = SCENES[page["cta"]["scene"]]
    article = ld({"@context": "https://schema.org", "@type": "Article", "headline": title, "description": desc,
                  "datePublished": page["published"], "dateModified": page["updated"], "inLanguage": "zh-Hant-TW",
                  "mainEntityOfPage": url, "image": OG,
                  "author": {"@type": "Organization", "name": "蓬萊仙闕", "url": BASE},
                  "publisher": {"@type": "Organization", "name": "艾鐸有限公司",
                                "logo": {"@type": "ImageObject", "url": BASE + "logo-512.png"}}})
    extra = article + "\n" + crumbs(path, title, parents=[("拜拜指南", INDEX_PATH)])
    sections = []
    for i, s in enumerate(page["sections"], 1):
        sid = s.get("id") or f"s{i}"
        body = "\n    ".join(block_html(b, page) for b in s["blocks"])
        sections.append(f'  <section aria-labelledby="{sid}">\n    <h2 id="{sid}">{inline(s["h2"], page)}</h2>\n    {body}\n  </section>')
    faq = "\n".join(f"    <details>\n      <summary>{inline(f['q'], page)}</summary>\n      <p>{inline(f['a'], page)}</p>\n    </details>"
                    for f in page["faq"])
    rel = "".join(f'<li><a href="{p["slug"]}.html">{html.escape(page_title(p))}</a><span class="fine">{TYPES[p["type"]][0]}</span></li>'
                  for p in related_pages(page, pages))
    feat_href, feat_label = sc["feature"]
    return head(path=path, title=f"{title}｜蓬萊仙闕", desc=html.escape(desc), og_type="article", extra=extra, pre=PRE) \
        + header(pre=PRE) + f"""
<main id="main">
<article class="guide">
<header class="page-head guide-head">
  <div class="wrap page-head-in">
    <div class="page-head-copy">
      <nav class="crumbs" aria-label="所在位置"><a href="{PRE}">蓬萊仙闕</a><span aria-hidden="true">／</span><a href="./">拜拜指南</a></nav>
      <p class="kicker"><span class="seal sm" aria-hidden="true">{tseal}</span>{tname}</p>
      <h1>{inline(page["title"], page)}</h1>
      <p class="guide-date">{date_line(page)}</p>
      <p class="lead">{inline(page["intro"], page)}</p>
      {cta_pair(page, "guide-top")}
      <p class="cta-note">開在 LINE 裡的線上服務・廟公由 AI 扮演・沒有實體廟宇。{sc["note"]}</p>
    </div>
  </div>
</header>
<div class="wrap guide-body">
{chr(10).join(sections)}
  <section class="guide-faq" aria-labelledby="faq-t">
    <h2 id="faq-t">常見問題</h2>
    <div class="faq">
{faq}
    </div>
  </section>
  <section class="guide-next" aria-labelledby="next-t">
    <h2 id="next-t">想現在{sc["verb"]}？</h2>
    <p>不用下載 App，在 LINE 裡點開就能{sc["verb"]}。{sc["note"]}</p>
    {cta_pair(page, "guide-bottom")}
  </section>
  <nav class="guide-related" aria-labelledby="rel-t">
    <h2 id="rel-t">延伸閱讀</h2>
    <ul>{rel}</ul>
    <p class="guide-more"><a class="more" href="{PRE}{feat_href}">{feat_label}</a><a class="more" href="./">看全部拜拜指南</a></p>
  </nav>
  <aside class="guide-honest" aria-label="關於蓬萊仙闕">
    <p class="foot-h">關於蓬萊仙闕</p>
    <p>{HONEST}</p>
  </aside>
</div>
</article>
</main>
""" + footer(pre=PRE)


INDEX_TITLE = "拜拜指南｜擲筊、求籤、安太歲與年節拜拜怎麼做｜蓬萊仙闕"
INDEX_DESC = "第一次自己去拜拜，或年節前不知道怎麼準備？這裡用白話整理擲筊、求籤、安太歲、點光明燈與年節拜拜的常見做法，各地各廟不同之處也一併寫明。"


def render_index(pages) -> str:
    groups = []
    for t, (tname, _) in TYPES.items():
        ps = [p for p in pages if p["type"] == t]
        if not ps:
            continue
        items = "\n".join(
            f'      <li><h3><a href="{p["slug"]}.html">{html.escape(page_title(p))}</a></h3>'
            f'<p>{html.escape(plain(p["description"], p))}</p><p class="fine">{date_line(p)}</p></li>' for p in ps)
        groups.append(f'    <h2 class="h-sub">{tname}</h2>\n    <ul class="guide-list">\n{items}\n    </ul>')
    body = "\n".join(groups)
    return head(path=INDEX_PATH, title=INDEX_TITLE, desc=INDEX_DESC, extra=crumbs(INDEX_PATH, "拜拜指南"), pre=PRE) \
        + header("guide", pre=PRE) + f"""
<main id="main">
<header class="page-head">
  <div class="wrap page-head-in">
    <div class="page-head-copy">
      <p class="kicker"><span class="seal sm" aria-hidden="true">指</span>拜拜指南</p>
      <h1><span class="nw">拜拜指南：</span><span class="nw">擲筊、求籤與年節拜拜</span></h1>
      <p class="lead">第一次自己去拜拜，或年節前不知道怎麼準備，可以先在這裡看看常見的做法。各地、各廟做法不同，實際請以你去的廟宇說明為準。</p>
    </div>
  </div>
</header>
<section class="sec" aria-label="文章列表">
  <div class="wrap">
{body}
  </div>
</section>
<section class="sec guide-index-end" aria-label="關於蓬萊仙闕">
  <div class="wrap">
    <p class="guide-honest-short">{HONEST}</p>
    <div class="guide-cta" data-cta="guide-index"><a class="btn btn-line" href="{LINE}" rel="noopener">加 LINE 好友，進廟靜一靜</a></div>
  </div>
</section>
</main>
""" + footer(pre=PRE)


def build(folder: Path = CONTENT) -> list:
    """輸出 docs/guide/，回傳 sitemap 用的 [(路徑, lastmod)]。內容檔有結構錯誤就丟 GuideError（不輸出半套）。"""
    pages = load_all(folder)
    out = {f"{p['slug']}.html": render_page(p, pages) for p in pages}
    if pages:
        out["index.html"] = render_index(pages)
    gdir = DOCS / OUT_DIR
    if gdir.exists():
        for old in gdir.glob("*.html"):
            if old.name not in out:
                old.unlink()
    for name, page_html in out.items():
        write(f"{OUT_DIR}/{name}", page_html)
    if not pages:
        return []
    return [(INDEX_PATH, max(p["updated"] for p in pages))] + [(f"{OUT_DIR}/{p['slug']}.html", p["updated"]) for p in pages]
