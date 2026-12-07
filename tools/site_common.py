"""全站共用的常數與片段：頁首、頁尾、GA、結構化資料小工具。

tools/build_html.py（固定頁面）與 tools/guides.py（搜尋頁面 docs/guide/）都從這裡取，避免兩份各自走鐘。
pre：頁面到站台根目錄（docs/）的相對前綴；根目錄的頁面是 ""，docs/guide/ 底下是 "../"，404 用完整網址 BASE。"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
BASE = "https://triplehai.com/temple/"
# 加好友連結用 LINE 官方帳號後台的追蹤連結（lin.ee，可算出從官網來的好友數）；結構化資料 sameAs 用公開的帳號頁與自訂 ID 網址
LINE = "https://lin.ee/OZEiGlGY"
LINE_SAME_AS = ["https://page.line.me/temples", "https://line.me/R/ti/p/@temples"]
OG = BASE + "og-image.jpg"


# 楷書：自架 Penglai Kai（全字庫正楷體的子集，OFL 1.1）。tools/subset_font.py 依頁面用字切成三份：
# kai-hero（首屏用字，預載）、kai-home（首頁其他用字）、kai-site（分頁標題等用字），以 unicode-range 按需下載。
def fonts(pre=""):
    return f'<link rel="preload" href="{pre}fonts/kai-hero.woff2" as="font" type="font/woff2" crossorigin>'


GA_ID = "G-6KMVJK1X1X"
# 點到 LINE 連結時送出事件；cta_position 取最近的 data-cta，沒有就用所在區塊的 id，再沒有就是 other。
#   line_click：加好友連結（line.me、lin.ee）
#   liff_click：直接開 LINE 內產品的連結（liff.line.me；網址也含 line.me，所以用 hostname 分開，不會重複送）
GA = (f'<script async src="https://www.googletagmanager.com/gtag/js?id={GA_ID}"></script>'
      "<script>window.dataLayer=window.dataLayer||[];function gtag(){dataLayer.push(arguments);}gtag('js',new Date());"
      f"gtag('config','{GA_ID}');"
      "document.addEventListener('click',function(e){var a=e.target.closest&&e.target.closest('a[href*=\"line.me\"],a[href*=\"lin.ee\"]');if(!a)return;"
      "var c=a.closest('[data-cta]'),s=a.closest('section,article,header,footer');"
      "gtag('event',a.hostname==='liff.line.me'?'liff_click':'line_click',{link_url:a.href,page_path:location.pathname,cta_position:c?c.getAttribute('data-cta'):(s&&s.id)||'other'});},true);</script>")


def ld(obj):
    return '<script type="application/ld+json">' + json.dumps(obj, ensure_ascii=False, separators=(",", ":")) + "</script>"


def crumbs(path, name, parents=()):
    """BreadcrumbList：首頁 → parents（[(名稱, 路徑)]）→ 本頁。"""
    items = [("蓬萊仙闕", "")] + list(parents) + [(name, path)]
    return ld({"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "name": n, "item": BASE + p} for i, (n, p) in enumerate(items)]})


def _pre(pre, absolute):
    if pre is not None:
        return pre
    return BASE if absolute else ""


def _home(pre):
    return pre if pre else "./"


def head(*, path, title, desc, og_type="website", extra="", noindex=False, absolute=False, body_class="", pre=None):
    url = BASE + path
    pre = _pre(pre, absolute)
    meta = [
        '<!doctype html>', '<html lang="zh-Hant-TW">', '<head>',
        '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">',
        GA,
        f'<title>{title}</title>',
        f'<meta name="description" content="{desc}">',
        '<meta name="theme-color" content="#faedda">',
    ]
    if noindex:
        meta.append('<meta name="robots" content="noindex">')
    else:
        meta += [
            f'<link rel="canonical" href="{url}">',
            f'<meta property="og:type" content="{og_type}">',
            '<meta property="og:site_name" content="蓬萊仙闕">',
            '<meta property="og:locale" content="zh_TW">',
            f'<meta property="og:title" content="{title}">',
            f'<meta property="og:description" content="{desc}">',
            f'<meta property="og:url" content="{url}">',
            f'<meta property="og:image" content="{OG}">',
            '<meta property="og:image:width" content="1200">',
            '<meta property="og:image:height" content="630">',
            '<meta property="og:image:alt" content="蓬萊仙闕：宣紙上的水墨遠山與一輪淡朱色的日，寫著「心裡有事的時候，這裡有一炷香的安靜。」">',
            '<meta name="twitter:card" content="summary_large_image">',
            f'<meta name="twitter:title" content="{title}">',
            f'<meta name="twitter:description" content="{desc}">',
            f'<meta name="twitter:image" content="{OG}">',
        ]
    meta += [
        f'<link rel="icon" href="{pre}favicon.svg" type="image/svg+xml">',
        f'<link rel="icon" href="{pre}favicon-32.png" type="image/png" sizes="32x32">',
        f'<link rel="apple-touch-icon" href="{pre}apple-touch-icon.png">',
        fonts(pre),
        f'<link rel="stylesheet" href="{pre}site.css">',
    ]
    if extra:
        meta.append(extra)
    meta += ['</head>', f'<body class="{body_class}">' if body_class else '<body>', '<a class="skip" href="#main">跳到主要內容</a>']
    return "\n".join(meta)


def header(current="", absolute=False, pre=None):
    pre = _pre(pre, absolute)
    home = _home(pre)

    def a(href, label, key):
        cur = ' aria-current="page"' if key == current else ""
        return f'<a href="{pre}{href}"{cur}>{label}</a>'

    return f"""
<header class="site-head">
  <a class="brand" href="{home}" aria-label="蓬萊仙闕首頁"><span class="seal" aria-hidden="true">仙</span><span class="brand-name">蓬萊仙闕</span></a>
  <nav class="nav" aria-label="主選單">
    {a("features.html", "功能", "features")}
    {a("plans.html", "收費", "plans")}
    {a("faq.html", "常見問題", "faq")}
    <a class="btn btn-line nav-cta" href="{LINE}" rel="noopener" data-cta="header">加 LINE 好友</a>
  </nav>
</header>
"""


CTA_TEXT = "加 LINE 好友，進廟靜一靜"
HONEST_FINE = "線上儀式體驗，廟公由 AI 扮演。沒有實體廟宇，與任何真實宮廟或宗教團體無關。"


def footer(absolute=False, dock=False, pre=None):
    pre = _pre(pre, absolute)
    home = _home(pre)
    dock_html = ""
    if dock:
        dock_html = f"""
<div class="dock" aria-hidden="true"><a class="btn btn-line" href="{LINE}" rel="noopener" tabindex="-1" data-cta="dock">{CTA_TEXT}</a></div>
<script>(function(){{var d=document.querySelector(".dock"),t=document.querySelector("[data-hero-cta]");if(!d)return;if(!t||!("IntersectionObserver" in window)){{d.classList.add("show");return}}new IntersectionObserver(function(e){{var r=e[0];d.classList.toggle("show",!r.isIntersecting&&r.boundingClientRect.top<0)}}).observe(t)}})();</script>"""
    return f"""
<footer class="site-foot">
  <div class="foot-in">
    <div class="foot-brand">
      <a class="brand" href="{home}"><span class="seal" aria-hidden="true">仙</span><span class="brand-name">蓬萊仙闕</span></a>
      <p class="fine">{HONEST_FINE}</p>
    </div>
    <nav class="foot-links" aria-label="認識蓬萊仙闕">
      <p class="foot-h">認識蓬萊仙闕</p>
      <a href="{pre}features.html">功能介紹</a><a href="{pre}plans.html">收費方式</a><a href="{pre}faq.html">常見問題</a><a href="{pre}guide/">拜拜指南</a>
    </nav>
    <nav class="foot-links" aria-label="條款與客服">
      <p class="foot-h">條款與客服</p>
      <a href="{pre}terms.html">服務條款</a><a href="{pre}privacy.html">隱私權政策</a><a href="{pre}refunds.html">退款辦法</a><a href="{pre}contact.html">商家與客服</a>
    </nav>
    <p class="foot-co">營業主體：艾鐸有限公司<br>統一編號：62222415<br>客服信箱：<a href="mailto:contact@triplehai.com">contact@triplehai.com</a></p>
    <p class="copy">© 2026 蓬萊仙闕・艾鐸有限公司</p>
  </div>
</footer>{dock_html}
</body>
</html>
"""


def cta(attr="", cls="", pos=""):
    dc = f' data-cta="{pos}"' if pos else ""
    return f'<a class="btn btn-line{(" " + cls) if cls else ""}" href="{LINE}" rel="noopener"{attr}{dc}>{CTA_TEXT}</a>'


def write(name, html):
    """name 是相對 docs/ 的路徑（可含子資料夾，例如 guide/x.html）。站內連結不可用 / 開頭（站在子路徑 /temple/ 底下）。"""
    assert not re.search(r'(href|src|srcset)="/', html), name
    out = DOCS / name
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8", newline="\n")


def faq_html(items):
    return "\n".join(f"    <details>\n      <summary>{q}</summary>\n      <p>{a}</p>\n    </details>" for q, a in items)


def strip_tags(s):
    return re.sub(r"<[^>]+>", "", s)
