"""搜尋頁面題目佇列（tools/seo/queue.json）的小工具，雲端排程照 tools/seo/PLAYBOOK.md 使用。只用標準函式庫（verify 的日期核對要 lunar_python）。

在 repo 根目錄：
  python tools/seo/seo_queue.py next [--n 3] [--today YYYY-MM-DD]    印出這次要做的題目（JSON），並列出已過期的題目
  python tools/seo/seo_queue.py mark <slug> published|failed|expired [--reason "…"] [--today YYYY-MM-DD]
                                                                 改狀態，並在 tools/seo/log.jsonl 加一行
  python tools/seo/seo_queue.py summary [--since YYYY-MM-DD]          log 統計與佇列剩餘（週報用）
  python tools/seo/seo_queue.py verify                                佇列格式、快照 id、日期（lunar_python）、和內容檔是否一致；退出碼非 0＝有錯

日期一律用台灣時間（Asia/Taipei）的今天。"""
import argparse
import datetime as dt
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import guides  # noqa: E402

QUEUE = ROOT / "tools" / "seo" / "queue.json"
LOG = ROOT / "tools" / "seo" / "log.jsonl"
STATUSES = ("queued", "published", "failed", "expired")
TPE = dt.timezone(dt.timedelta(hours=8))


def today_tpe() -> str:
    return dt.datetime.now(TPE).date().isoformat()


def load() -> dict:
    return json.loads(QUEUE.read_text(encoding="utf-8"))


def save(q: dict) -> None:
    QUEUE.write_text(json.dumps(q, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def append_log(rec: dict) -> None:
    with LOG.open("a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def pick(items: list, today: str, n: int = 3):
    """回傳 (這次要做的, 已過期的)。可做＝queued、not_before ≤ 今天、沒過 expires；
    排序：publish_by 早的先（沒有 publish_by 的排在所有有日期的後面）→ priority 小的先 → 佇列順序。"""
    elig, expired = [], []
    for i, e in enumerate(items):
        if e["status"] != "queued":
            continue
        if e.get("expires") and today > e["expires"]:
            expired.append(e)
            continue
        if e.get("not_before") and today < e["not_before"]:
            continue
        elig.append((e.get("publish_by") or "9999-12-31", e.get("priority", 999), i, e))
    elig.sort(key=lambda t: t[:3])
    return [t[3] for t in elig[:n]], expired


def cmd_next(a):
    q = load()
    today = a.today or today_tpe()
    chosen, expired = pick(q["items"], today, a.n)
    print(json.dumps({"today": today, "pick": chosen, "expired": [e["slug"] for e in expired]}, ensure_ascii=False, indent=2))
    return 0


def cmd_mark(a):
    q = load()
    today = a.today or today_tpe()
    hit = [e for e in q["items"] if e["slug"] == a.slug]
    if not hit:
        print(f"錯誤：佇列裡沒有 {a.slug}")
        return 1
    e = hit[0]
    if a.status in ("failed", "expired") and not a.reason:
        print("錯誤：failed／expired 要附 --reason")
        return 1
    e["status"] = a.status
    if a.status == "published":
        e["published"] = today
        e.pop("reason", None)
    else:
        e["reason"] = a.reason
        e["tried"] = today
    save(q)
    append_log({"date": today, "slug": a.slug, "result": a.status, "reason": a.reason or ""})
    print(f"{a.slug} → {a.status}")
    return 0


def cmd_summary(a):
    q = load()
    since = a.since or "0000-00-00"
    recs = []
    if LOG.exists():
        for line in LOG.read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                if r["date"] >= since:
                    recs.append(r)
    by = {}
    for r in recs:
        by.setdefault(r["result"], []).append(r)
    left = [e for e in q["items"] if e["status"] == "queued"]
    out = {"since": since, "log": recs, "counts": {k: len(v) for k, v in by.items()},
           "queued_left": len(left), "queued_by_type": {}}
    for e in left:
        out["queued_by_type"][e["type"]] = out["queued_by_type"].get(e["type"], 0) + 1
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


def verify() -> list:
    errs = []
    q = load()
    fx = guides.facts()
    try:
        from lunar_python import Solar
    except ImportError:
        Solar = None
        errs.append("沒有安裝 lunar_python，無法核對日期（pip install lunar_python）")
    import check_guides  # noqa: E402
    seen = set()
    content = {p.stem for p in guides.CONTENT.glob("*.json")}
    for e in q["items"]:
        s = e.get("slug", "")
        tag = f"[{s}]"
        if s in seen:
            errs.append(f"{tag} slug 重複")
        seen.add(s)
        if not guides.SLUG_RE.match(s) or len(guides.src_of(s)) > 40:
            errs.append(f"{tag} slug 格式不對（小寫英數與 -，最多 36 字）")
        if e.get("type") not in guides.TYPES:
            errs.append(f"{tag} type 不對：{e.get('type')}")
        if e.get("scene") not in guides.SCENES:
            errs.append(f"{tag} scene 不在允許清單：{e.get('scene')}")
        if e.get("status") not in STATUSES:
            errs.append(f"{tag} status 不對：{e.get('status')}")
        f = e.get("facts") or {}
        for fid in f.get("festivals", []):
            if fid not in fx.festivals:
                errs.append(f"{tag} 快照裡沒有節日 {fid}")
        for did in f.get("deities", []):
            if did not in fx.deities:
                errs.append(f"{tag} 快照裡沒有神明 {did}")
        if "qian" in f and f["qian"] not in fx.qian:
            errs.append(f"{tag} 快照裡沒有第 {f['qian']} 籤")
        if f.get("dates") and Solar is not None:
            errs += [f"{tag} {m}" for m in check_guides.check_dates({"dates": f["dates"]}, Solar, fx)]
        for k in ("event_date", "not_before", "publish_by", "expires"):
            if e.get(k):
                try:
                    dt.date.fromisoformat(e[k])
                except ValueError:
                    errs.append(f"{tag} {k} 不是 YYYY-MM-DD")
        if e.get("not_before") and e.get("publish_by") and e["not_before"] > e["publish_by"]:
            errs.append(f"{tag} not_before 晚於 publish_by")
        if e.get("event_date") and f.get("dates") and e["event_date"] not in {d["date"] for d in f["dates"].values()}:
            errs.append(f"{tag} event_date 不在 facts.dates 裡")
        if e.get("status") == "published" and s not in content:
            errs.append(f"{tag} 標成 published，但 tools/content/guide/{s}.json 不存在")
        if e.get("status") in ("queued", "failed", "expired") and s in content:
            errs.append(f"{tag} 內容檔已存在，狀態卻是 {e.get('status')}（發佈後要 mark published）")
    for s in sorted(content - seen):
        errs.append(f"[{s}] 有內容檔，但佇列裡沒有這一筆")
    return errs


def cmd_verify(a):
    errs = verify()
    for m in errs:
        print("錯誤", m)
    q = load()
    n = {k: sum(e["status"] == k for e in q["items"]) for k in STATUSES}
    print(("不通過" if errs else "通過") + f"：{len(q['items'])} 筆（" + "、".join(f"{k} {v}" for k, v in n.items()) + "）")
    return 1 if errs else 0


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except AttributeError:
        pass
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("next")
    p.add_argument("--n", type=int, default=3)
    p.add_argument("--today")
    p.set_defaults(fn=cmd_next)
    p = sub.add_parser("mark")
    p.add_argument("slug")
    p.add_argument("status", choices=("published", "failed", "expired"))
    p.add_argument("--reason", default="")
    p.add_argument("--today")
    p.set_defaults(fn=cmd_mark)
    p = sub.add_parser("summary")
    p.add_argument("--since")
    p.set_defaults(fn=cmd_summary)
    p = sub.add_parser("verify")
    p.set_defaults(fn=cmd_verify)
    a = ap.parse_args()
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
