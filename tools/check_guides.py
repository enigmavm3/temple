"""搜尋頁面（tools/content/guide/*.json → docs/guide/）發佈前的檢查。退出碼非 0＝不能發佈。

用法（在 repo 根目錄，先跑過 python tools/build_html.py）：python tools/check_guides.py
只用標準函式庫；有裝 lunar_python 時另外核對「國曆日期 ↔ 農曆節日」，沒裝就跳過並印出提醒（pip install lunar_python）。

檢查項目：
  結構：必填欄位、slug 格式與唯一、檔名＝slug、type、cta 場景在允許清單內、來源代碼 src 格式、代號引用的神明／節日／籤號在快照裡
  文字：標題不重複（含既有頁面）、導言與內文最低字數、問答 3–5 題、禁用字與宣稱效果的字眼（清單在 tools/content/rules/words.json）
  事實：內文不可自己寫國曆月日、農曆月日或籤詩原文（要用 {{date:…}}、{{festival:…:lunar}}、{"qian": n}）；
        dates 裡宣稱對應某節日或農曆日的國曆日期要算得出來一致
  連結：站內連結的目標檔存在、related 的 slug 存在、外部連結只收 https
  重複：與其他搜尋頁面、既有頁面的內文相似度（5 字 shingle 的 Jaccard 與包含率）不能過高
  產出：docs/guide/ 的 HTML 與 sitemap 已經用目前的內容檔重跑過"""
import datetime as dt
import html
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import guides  # noqa: E402
from guides import GuideError  # noqa: E402
from site_common import BASE, DOCS, ROOT  # noqa: E402

RULES = ROOT / "tools" / "content" / "rules" / "words.json"

# ---------------------------------------------------------------- 門檻（字數只算中日韓文字與英數）
TITLE_MAX = 40
DESC_MIN, DESC_MAX = 40, 160
INTRO_MIN, INTRO_MAX = 60, 200      # 導言要在第一屏答完，又不能把主按鈕擠出第一屏
BODY_MIN = 600                      # 內文（各節）最少字數：防空殼
TOTAL_WARN = (900, 1800)            # 全文建議範圍：超出只警告
SECTIONS_MIN = 3
FAQ_MIN, FAQ_MAX = 3, 5
CTA_TEXT_MAX = 12
SHINGLE_K = 5
JACCARD_MAX = 0.20                  # 兩頁 5 字 shingle 的 Jaccard 超過這個值＝近重複
CONTAIN_MAX = 0.35                  # 某頁的 shingle 有這麼多比例出現在另一頁＝大段照抄

CHAR_RE = re.compile(r"[\u3400-\u9fff\uf900-\ufaffA-Za-z0-9]")
PUNCT = "，。、；：！？「」『』（）()…—,.;:!?\n "
# 內文自己寫的日期（要改用代號）
RAW_DATE_RES = [
    re.compile(r"\d{4}\s*年\s*\d{1,2}\s*月\s*\d{1,2}\s*日"),
    re.compile(r"(?<!\d)\d{1,2}\s*月\s*\d{1,2}\s*日"),
    re.compile(r"(?<![\d.])\d{4}[/-]\d{1,2}[/-]\d{1,2}(?![\d])"),
    re.compile(r"(?<![\d./])\d{1,2}/\d{1,2}(?![\d/])"),
]
RAW_LUNAR_RE = re.compile(r"(正|一|二|三|四|五|六|七|八|九|十|十一|十二|冬|臘)月"
                          r"(初[一二三四五六七八九十]|十[一二三四五六七八九]|二十[一二三四五六七八九]?|廿[一二三四五六七八九]|三十)")


def count(s: str) -> int:
    return len(CHAR_RE.findall(s))


def strip_markup(s: str) -> str:
    """去掉代號與連結網址，只留作者寫的字（禁用字、日期檢查用）。"""
    s = guides.TOKEN_RE.sub("", s)
    return guides.LINK_RE.sub(lambda m: m.group(1), s)


# ---------------------------------------------------------------- 禁用字
def load_rules(path: Path = RULES) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def word_issues(text: str, rules: dict) -> list:
    out = []
    for w in rules["strict"]:
        if w in text:
            out.append(f"禁用字「{w}」")
    allow = rules.get("allow_phrases", [])
    win = rules.get("negation_window", 4)
    for w in rules["claims"]:
        for m in re.finditer(re.escape(w), text):
            i = m.start()
            if any(a in text and _covers(text, a, i, len(w)) for a in allow if w in a):
                continue
            before = text[max(0, i - win):i]
            cut = max(before.rfind(c) for c in PUNCT)
            before = before[cut + 1:]
            if any(n in before for n in rules["negations"]):
                continue
            out.append(f"宣稱效果的字眼「{w}」：…{text[max(0, i - 12):i + len(w) + 12]}…")
    return out


def _covers(text, phrase, i, n):
    for m in re.finditer(re.escape(phrase), text):
        if m.start() <= i and i + n <= m.end():
            return True
    return False


# ---------------------------------------------------------------- 相似度
def norm(s: str) -> str:
    return "".join(CHAR_RE.findall(s))


def shingles(s: str, k: int = SHINGLE_K) -> set:
    s = norm(s)
    return {s[i:i + k] for i in range(max(0, len(s) - k + 1))}


def similarity(a: set, b: set):
    """回傳 (Jaccard, a 被 b 包含的比例)。"""
    if not a or not b:
        return 0.0, 0.0
    inter = len(a & b)
    return inter / len(a | b), inter / len(a)


def existing_page_texts(docs: Path = DOCS) -> dict:
    """既有固定頁面 <main> 的文字（不含 docs/guide/）。"""
    out = {}
    for p in sorted(docs.glob("*.html")):
        s = p.read_text(encoding="utf-8")
        m = re.search(r"<main.*?</main>", s, re.S)
        if m:
            t = re.sub(r"<script.*?</script>|<style.*?</style>", " ", m.group(0), flags=re.S)
            out[p.name] = html.unescape(re.sub(r"<[^>]+>", " ", t))
    return out


def existing_titles(docs: Path = DOCS) -> dict:
    out = {}
    for p in sorted(docs.glob("*.html")):
        m = re.search(r"<title>(.*?)</title>", p.read_text(encoding="utf-8"))
        if m:
            out[html.unescape(m.group(1))] = p.name
    return out


# ---------------------------------------------------------------- 日期核對
def lunar_module():
    try:
        import lunar_python  # noqa: F401
        from lunar_python import Solar
        return Solar
    except ImportError:
        return None


def check_dates(page: dict, Solar, fx) -> list:
    errs = []
    for key, ent in (page.get("dates") or {}).items():
        if not isinstance(ent, dict) or "date" not in ent:
            errs.append(f"dates.{key} 要是 {{\"date\": \"YYYY-MM-DD\", …}}")
            continue
        try:
            d = dt.date.fromisoformat(ent["date"])
        except ValueError:
            errs.append(f"dates.{key} 的日期格式要是 YYYY-MM-DD：{ent['date']!r}")
            continue
        claims = [k for k in ("festival", "lunar", "solar_term") if ent.get(k)]
        want_lm = want_ld = want_term = None
        if ent.get("festival"):
            f = fx.festivals.get(ent["festival"])
            if not f:
                errs.append(f"dates.{key}：快照裡沒有節日 {ent['festival']}")
                continue
            if f.get("solar_term"):
                want_term = f["solar_term"]
            else:
                want_lm, want_ld = f["lunar_month"], f["lunar_day"]
        if ent.get("lunar"):
            lv = ent["lunar"]
            if not (isinstance(lv, list) and len(lv) == 2 and isinstance(lv[0], int) and 1 <= lv[0] <= 12
                    and (lv[1] == "last" or (isinstance(lv[1], int) and 1 <= lv[1] <= 30))):
                errs.append(f"dates.{key}.lunar 要寫成 [月, 日]，例如 [1, 4]；最後一天寫 \"last\"")
                continue
            if want_lm is not None and [want_lm, want_ld] != lv:
                errs.append(f"dates.{key}：lunar {lv} 和節日 {ent['festival']} 在快照裡的農曆日期不同")
            want_lm, want_ld = lv
        if ent.get("solar_term"):
            want_term = ent["solar_term"]
        if not claims or Solar is None:
            continue
        lun = Solar.fromYmd(d.year, d.month, d.day).getLunar()
        if want_term is not None:
            got = lun.getJieQi()
            if got != want_term:
                errs.append(f"dates.{key}：{d} 不是節氣「{want_term}」（那天是「{got or '非節氣'}」）")
        if want_ld is not None:
            got_m, got_d = lun.getMonth(), lun.getDay()
            if got_m < 0:
                errs.append(f"dates.{key}：{d} 落在閏月（閏{abs(got_m)}月{got_d}），請確認節日要用哪一天")
                continue
            if want_lm is not None and got_m != want_lm:
                errs.append(f"dates.{key}：{d} 是農曆 {got_m} 月 {got_d} 日，不是 {want_lm} 月")
                continue
            if want_ld == "last":
                nxt = Solar.fromYmd(*(lambda x: (x.year, x.month, x.day))(d + dt.timedelta(days=1))).getLunar()
                if nxt.getDay() != 1:
                    errs.append(f"dates.{key}：{d} 不是農曆該月最後一天")
            elif got_d != want_ld:
                errs.append(f"dates.{key}：{d} 是農曆 {got_m} 月 {got_d} 日，不是 {want_lm} 月 {want_ld} 日")
    return errs


# ---------------------------------------------------------------- 單頁
def link_issues(page: dict, texts: list, slugs: set, docs: Path) -> list:
    errs = []
    for t in texts:
        for target in guides.links_in(t):
            if target.startswith("https://"):
                continue
            try:
                guides.link_href(target)
            except GuideError as e:
                errs.append(str(e))
                continue
            path = target.split("#", 1)[0]
            m = re.match(r"^guide/([a-z0-9-]+)\.html$", path)
            if m:
                if m.group(1) not in slugs:
                    errs.append(f"站內連結 {target}：沒有這個搜尋頁面的內容檔")
            elif path in ("guide/", ""):
                continue
            elif not (docs / path).is_file():
                errs.append(f"站內連結 {target}：docs/{path} 不存在")
    for s in page.get("related", []):
        if s not in slugs:
            errs.append(f"related 裡的 {s} 沒有對應的內容檔")
    return errs


def check_page(page: dict, *, slugs: set, rules: dict, Solar, fx, docs: Path = DOCS) -> tuple:
    errs, warns = [], []
    # 日期欄位
    try:
        pub, upd = dt.date.fromisoformat(page["published"]), dt.date.fromisoformat(page["updated"])
        if upd < pub:
            errs.append("updated 早於 published")
        if pub > dt.date.today() + dt.timedelta(days=1):
            warns.append(f"published 是未來的日期（{pub}）")
    except (TypeError, ValueError):
        errs.append("published／updated 要是 YYYY-MM-DD")
    # 場景與來源代碼
    src = guides.src_of(page["slug"])
    if not guides.SRC_RE.match(src):
        errs.append(f"來源代碼 {src} 不合格式（英數、-、_，最多 40 字）")
    if page["cta"]["scene"] not in guides.SCENES:
        errs.append(f"cta.scene 不在允許清單：{page['cta']['scene']}")
    if count(page["cta"]["text"]) > CTA_TEXT_MAX:
        errs.append(f"主按鈕文字太長（最多 {CTA_TEXT_MAX} 字）")
    # 結構
    if not isinstance(page["sections"], list) or len(page["sections"]) < SECTIONS_MIN:
        errs.append(f"內文至少要 {SECTIONS_MIN} 節")
    for i, s in enumerate(page["sections"] if isinstance(page["sections"], list) else []):
        if not isinstance(s, dict) or not s.get("h2") or not isinstance(s.get("blocks"), list) or not s["blocks"]:
            errs.append(f"第 {i + 1} 節要有 h2 與 blocks")
    if not isinstance(page["faq"], list) or not FAQ_MIN <= len(page["faq"]) <= FAQ_MAX:
        errs.append(f"問答要 {FAQ_MIN}–{FAQ_MAX} 題")
    elif any(not isinstance(f, dict) or not f.get("q") or not f.get("a") for f in page["faq"]):
        errs.append("每一題問答都要有 q 與 a")
    if errs:
        return errs, warns
    # 渲染一次：代號、區塊、連結格式有錯會在這裡抓到
    try:
        texts = guides.author_texts(page)
        guides.render_page({**page, "related": []}, [page])   # related 另外檢查（要看全部內容檔）
    except GuideError as e:
        return errs + [str(e)], warns
    except (KeyError, TypeError, ValueError) as e:
        return errs + [f"內容結構有誤：{e!r}"], warns
    # 字數
    title = guides.page_title(page)
    if count(title) > TITLE_MAX:
        errs.append(f"標題太長（{count(title)} 字，最多 {TITLE_MAX}）")
    n_desc = count(guides.plain(page["description"], page))
    if not DESC_MIN <= n_desc <= DESC_MAX:
        errs.append(f"description {n_desc} 字，要在 {DESC_MIN}–{DESC_MAX} 字")
    n_intro = count(guides.plain(page["intro"], page))
    if not INTRO_MIN <= n_intro <= INTRO_MAX:
        errs.append(f"導言 {n_intro} 字，要在 {INTRO_MIN}–{INTRO_MAX} 字")
    n_body = count("".join(guides.plain(t, page) for t in texts["body"]))
    if n_body < BODY_MIN:
        errs.append(f"內文只有 {n_body} 字，至少 {BODY_MIN}")
    total = n_intro + n_body + count("".join(guides.plain(t, page) for t in texts["faq"]))
    if not TOTAL_WARN[0] <= total <= TOTAL_WARN[1]:
        warns.append(f"全文 {total} 字，建議 {TOTAL_WARN[0]}–{TOTAL_WARN[1]}")
    # 禁用字、自己寫的日期與籤文
    all_texts = [t for v in texts.values() for t in v]
    for t in all_texts:
        raw = strip_markup(t)
        errs += word_issues(raw, rules)
        for rx in RAW_DATE_RES:
            for m in rx.finditer(raw):
                errs.append(f"內文自己寫了日期「{m.group(0)}」：請在 dates 登記後用 {{{{date:…}}}}")
        for m in RAW_LUNAR_RE.finditer(raw):
            errs.append(f"內文自己寫了農曆日期「{m.group(0)}」：請用 {{{{festival:…:lunar}}}} 或 {{{{date:…:lunar}}}}")
        flat = norm(raw)
        for q in fx.qian.values():
            for line in re.split(r"[，。]", q["poem"]):
                if len(line) >= 5 and line in flat:
                    errs.append(f"內文自己寫了籤詩原文「{line}」（第 {q['no']} 籤）：請用 {{\"qian\": {q['no']}}} 區塊引用")
    # 連結
    errs += link_issues(page, all_texts, slugs, docs)
    # 日期核對
    errs += check_dates(page, Solar, fx)
    return errs, warns


def page_text(page: dict) -> str:
    t = guides.author_texts(page)
    return "".join(guides.plain(x, page) for x in t["intro"] + t["body"] + t["faq"])


# ---------------------------------------------------------------- 全部
def run(content: Path = guides.CONTENT, docs: Path = DOCS, check_output: bool = True) -> tuple:
    """回傳 (errors: {檔名: [訊息]}, warnings: {檔名: [訊息]}, notes: [訊息])。"""
    errors, warnings, notes = {}, {}, []
    rules = load_rules()
    fx = guides.facts()
    Solar = lunar_module()
    if Solar is None:
        notes.append("沒有安裝 lunar_python，跳過國曆↔農曆日期核對（pip install lunar_python 後再跑一次）")
    pages = []
    for p in sorted(content.glob("*.json")):
        try:
            pages.append(guides.load(p))
        except GuideError as e:
            errors.setdefault(p.name, []).append(str(e))
    slugs = {}
    for p in pages:
        if p["slug"] in slugs:
            errors.setdefault(p["_file"], []).append(f"slug 和 {slugs[p['slug']]} 重複")
        slugs[p["slug"]] = p["_file"]
    titles = existing_titles(docs)
    seen_titles = {}
    for p in pages:
        e, w = check_page(p, slugs=set(slugs), rules=rules, Solar=Solar, fx=fx, docs=docs)
        try:
            t = guides.page_title(p)
            full = f"{t}｜蓬萊仙闕"
            if t in seen_titles:
                e.append(f"標題和 {seen_titles[t]} 重複")
            seen_titles[t] = p["_file"]
            if full in titles:
                e.append(f"標題和既有頁面 {titles[full]} 重複")
        except GuideError:
            pass
        if e:
            errors.setdefault(p["_file"], []).extend(e)
        if w:
            warnings.setdefault(p["_file"], []).extend(w)
    # 相似度（所有讀得進來、代號展得開的頁面都比，不管有沒有其他錯誤）
    sh = {}
    for p in pages:
        try:
            sh[p["_file"]] = shingles(page_text(p))
        except (GuideError, KeyError, TypeError, ValueError):
            pass
    others = {f"docs/{k}": shingles(v) for k, v in existing_page_texts(docs).items()}
    files = sorted(sh)
    for i, a in enumerate(files):
        for b in files[i + 1:]:
            j, ca = similarity(sh[a], sh[b])
            _, cb = similarity(sh[b], sh[a])
            if j > JACCARD_MAX or max(ca, cb) > CONTAIN_MAX:
                errors.setdefault(a if ca >= cb else b, []).append(
                    f"和 {b if ca >= cb else a} 太像（Jaccard {j:.2f}，包含率 {max(ca, cb):.2f}；門檻 {JACCARD_MAX}／{CONTAIN_MAX}）")
        for name, s in others.items():
            j, ca = similarity(sh[a], s)
            if j > JACCARD_MAX or ca > CONTAIN_MAX:
                errors.setdefault(a, []).append(f"和既有頁面 {name} 太像（Jaccard {j:.2f}，包含率 {ca:.2f}）")
    # 產出是否已經重跑
    if check_output and not errors and pages:
        all_pages = guides.load_all(content)
        sitemap = (docs / "sitemap.xml").read_text(encoding="utf-8") if (docs / "sitemap.xml").exists() else ""
        for p in all_pages:
            out = docs / guides.OUT_DIR / f"{p['slug']}.html"
            if not out.exists() or out.read_text(encoding="utf-8") != guides.render_page(p, all_pages):
                errors.setdefault(p["_file"], []).append(f"docs/{guides.OUT_DIR}/{p['slug']}.html 不是最新的：請先跑 python tools/build_html.py")
            loc = f"<loc>{BASE}{guides.OUT_DIR}/{p['slug']}.html</loc><lastmod>{p['updated']}</lastmod>"
            if loc not in sitemap:
                errors.setdefault(p["_file"], []).append("sitemap.xml 沒有這一頁（或 lastmod 不對）：請先跑 python tools/build_html.py")
        idx = docs / guides.OUT_DIR / "index.html"
        if not idx.exists() or idx.read_text(encoding="utf-8") != guides.render_index(all_pages):
            errors.setdefault("index.html", []).append(f"docs/{guides.OUT_DIR}/index.html 不是最新的：請先跑 python tools/build_html.py")
    return errors, warnings, notes


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except AttributeError:
        pass
    errors, warnings, notes = run()
    n = len(list(guides.CONTENT.glob("*.json")))
    for m in notes:
        print(f"提醒：{m}")
    for f, ws in sorted(warnings.items()):
        for w in ws:
            print(f"警告 {f}：{w}")
    for f, es in sorted(errors.items()):
        for e in es:
            print(f"錯誤 {f}：{e}")
    if errors:
        print(f"不通過：{sum(len(v) for v in errors.values())} 個錯誤（共 {n} 個內容檔）")
        return 1
    print(f"通過：{n} 個內容檔")
    return 0


if __name__ == "__main__":
    sys.exit(main())
