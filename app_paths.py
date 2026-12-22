"""Resolve resource and writable-data paths in dev and in the frozen release.

The release is a PyInstaller onefile build: read-only resources
(reference images, windows_ocr.ps1, bundled engine) live under
``sys._MEIPASS`` while running, while writable state (log, board profile,
session) must not be written into the install folder, which may be read-only
for the user.  Nothing here may depend on the current working directory:
double-clicking the .exe from a Desktop shortcut changes it.
"""
import os
import sys
from pathlib import Path

APP_NAME = "StockfishPhoneLink"
ENGINE_RELATIVE = Path("engine") / "stockfish" / "stockfish-windows-x86-64-universal.exe"
REQUIRED_RESOURCES = ("reference_opening.png", "reference_checkmate.png", "windows_ocr.ps1")


def is_frozen():
    return bool(getattr(sys, "frozen", False))


def resource_root():
    """Folder holding read-only bundled resources."""
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        return Path(meipass)
    if is_frozen():
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def app_root():
    """Folder holding the executable (frozen) or the source tree (dev)."""
    if is_frozen():
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def data_dir():
    """Writable folder for log/profile/session state.

    Dev keeps the historical behaviour (state next to the code, already
    git-ignored).  The frozen release writes under %APPDATA% so it also works
    when installed in a read-only location.
    """
    if is_frozen():
        base = os.environ.get("APPDATA") or str(Path.home() / "AppData" / "Roaming")
        folder = Path(base) / APP_NAME
    else:
        folder = Path(__file__).resolve().parent
    try:
        folder.mkdir(parents=True, exist_ok=True)
    except OSError:
        pass
    return folder


def resource_path(*parts):
    return resource_root().joinpath(*parts)


def engine_candidates():
    """Places the Stockfish binary may live, most specific first."""
    seen = []
    for root in (app_root(), resource_root(), data_dir()):
        # engine/stockfish/... is the dev/bootstrap layout and the layout
        # bundled inside the .exe; stockfish/... is the folder shipped
        # next to the .exe in the release zip.
        for relative in (ENGINE_RELATIVE,
                         Path("stockfish") / ENGINE_RELATIVE.name):
            candidate = root / relative
            if candidate not in seen:
                seen.append(candidate)
    return seen


def find_engine():
    for candidate in engine_candidates():
        if candidate.is_file():
            return candidate
    return None


def missing_resources():
    return [name for name in REQUIRED_RESOURCES if not resource_path(name).is_file()]


def startup_problems():
    """Human-readable list of things that would stop scanning/analysis."""
    problems = []
    for name in missing_resources():
        problems.append(
            "Thiếu tệp tài nguyên %s (đã tìm ở %s). Hãy tải lại bản release đầy đủ."
            % (name, resource_root()))
    if find_engine() is None:
        searched = "; ".join(str(path) for path in engine_candidates())
        problems.append(
            "Chưa thấy Stockfish engine. Đã tìm ở: %s. "
            "Chạy Setup.cmd (bản mã nguồn) hoặc tải lại bản release kèm thư mục engine."
            % searched)
    return problems
