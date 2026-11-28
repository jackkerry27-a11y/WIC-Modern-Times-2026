from __future__ import annotations

import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent
UI = ROOT / "ui"
ASSETS = UI / "assets"
BACKUPS = sorted(
    [p for p in ROOT.glob("backup_ui_*") if p.is_dir()],
    reverse=True,
)


def main() -> None:
    if not BACKUPS:
        raise SystemExit("UI yedeği bulunamadı.")
    backup = BACKUPS[0]
    index = backup / "index.html"
    if not index.exists():
        raise SystemExit("Yedek index.html bulunamadı.")

    shutil.copy2(index, UI / "index.html")

    src_assets = backup / "assets"
    if src_assets.exists():
        ASSETS.mkdir(parents=True, exist_ok=True)
        wanted = set()
        for item in src_assets.iterdir():
            if item.is_file():
                shutil.copy2(item, ASSETS / item.name)
                wanted.add(item.name)
        for item in ASSETS.iterdir():
            if item.is_file() and item.name not in wanted:
                item.unlink()

    print("UI geri alındı:", backup)


if __name__ == "__main__":
    main()
