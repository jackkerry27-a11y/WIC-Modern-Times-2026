from __future__ import annotations

import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DESKTOP = Path.home() / "Desktop"
BACKUPS = sorted(
    [p for p in (ROOT / "launcher_src").glob("backup_exe_*") if p.is_dir()],
    reverse=True,
)


def main() -> None:
    if not BACKUPS:
        raise SystemExit("EXE yedeği bulunamadı.")
    backup = BACKUPS[0]
    pairs = [
        (backup / "game_WIC_2026_Launcher.exe", ROOT / "WIC_2026_Launcher.exe"),
        (backup / "desktop_WIC_2026_Launcher.exe", DESKTOP / "WIC_2026_Launcher.exe"),
    ]
    for src, dst in pairs:
        if src.exists():
            shutil.copy2(src, dst)
            print("EXE geri alındı:", dst)
    print("Kullanılan yedek:", backup)


if __name__ == "__main__":
    main()
