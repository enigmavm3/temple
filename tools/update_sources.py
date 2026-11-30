"""從產品 repo（religion）更新本 repo 的兩份快照，讓產生器與檢查器只靠本 repo 就能跑（雲端排程沒有 ../religion）。

  事實資料：religion/data/{deities,festivals,qian_60jiazi}.json → tools/source/facts/（原樣複製，不改內容）
  楷書來源字型：religion/app/static/fonts/penglai-kai-base.ttf（＋OFL.txt、NOTICE）→ tools/source/fonts/

只讀 religion，不在裡面執行任何東西。預設找本 repo 旁邊的 ../religion，可用環境變數 RELIGION_DIR 指定。
用法（在 repo 根目錄）：python tools/update_sources.py [--facts] [--font]（都不給＝兩樣都更新）
更新事實資料後要重跑 python tools/build_html.py 與 python tools/check_guides.py；更新字型後重跑 python tools/subset_font.py。"""
import hashlib
import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RELIGION = Path(os.environ.get("RELIGION_DIR", ROOT.parent / "religion"))
FACTS = [("data/deities.json", "tools/source/facts/deities.json"),
         ("data/festivals.json", "tools/source/facts/festivals.json"),
         ("data/qian_60jiazi.json", "tools/source/facts/qian_60jiazi.json")]
FONT = [("app/static/fonts/penglai-kai-base.ttf", "tools/source/fonts/penglai-kai-base.ttf"),
        ("app/static/fonts/OFL.txt", "tools/source/fonts/OFL.txt"),
        ("app/static/fonts/NOTICE", "tools/source/fonts/NOTICE")]


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()[:16] if p.exists() else "（無）"


def copy(pairs) -> None:
    for src_rel, dst_rel in pairs:
        src, dst = RELIGION / src_rel, ROOT / dst_rel
        if not src.exists():
            sys.exit(f"找不到 {src}（用環境變數 RELIGION_DIR 指定產品 repo 的位置）")
        before = sha(dst)
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
        after = sha(dst)
        print(f"{dst_rel}：{'沒有變' if before == after else f'{before} → {after}'}")


def main() -> None:
    args = set(sys.argv[1:])
    if not args or "--facts" in args:
        copy(FACTS)
    if not args or "--font" in args:
        copy(FONT)


if __name__ == "__main__":
    main()
