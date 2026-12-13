# KaraokeMax Pro — Setup
# Copyright (C) 2026 SongSlipDB Digital Platforms Inc.
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU General Public License version 3 as published
# by the Free Software Foundation.
#
# This program is distributed in the hope that it will be useful, but
# WITHOUT ANY WARRANTY; without even the implied warranty of MERCHANTABILITY
# or FITNESS FOR A PARTICULAR PURPOSE. See the GNU General Public License
# (the LICENSE file) for more details.
#
# Additional term (GPL v3 section 7e): no rights are granted to use the
# names "KaraokeMax Pro" and "SongSlipDB" or their logos.

r"""
KaraokeMax Pro — Setup / Installer (GUI)

Compiled into a single .exe via PyInstaller (see install.spec). Ships in
the downloaded zip next to the uninstaller and the package\ folder:

    <zip folder>/
      |- Install.exe                 <-- this program (compiled from this file)
      |- Remove.exe                  <-- uninstaller (compiled from uninstall.py)
      |- img/                        (optional — installer/uninstaller branding)
      |    |- icon.ico
      |    `- logo.png
      `- package/                    <-- the app itself
           |- KaraokeMaxPro.exe
           `- _internal/ ...

The exact names of Install.exe / Remove.exe don't matter — the uninstaller
is found by looking for any of UNINSTALLER_NAMES next to this program.

INSTALLED LAYOUT — always the same folder, every version:

    C:\KaraokeMax Pro\
      |- KaraokeMaxPro.exe          <-- program files: replaced on every install
      |- _internal\ ...             <--   (deleted first, then copied fresh, so
      |                                    nothing from an older build lingers)
      |- Uninstall.exe              <-- copy of Remove.exe from the zip
      |- img\                       <-- branding for the uninstaller/shortcut
      `- assets\                    <-- the app's OWN data, created at runtime:
           |- library\                  library.db (songs + singer history)
           |- mp4_library\              saved videos
           `- *.json                    queue, venues, sign-in, fonts, window

UPGRADE RULES (what the DJ asked for):
  * A previous install is looked for first — the fixed folder above, plus
    any older per-version folders ("C:\KaraokeMax Pro V2.4" etc.) left by
    earlier installers.
  * If one is found, the DJ is asked whether to keep the library.
      Yes -> assets\ is never touched; only the program files are replaced.
             Data found only in an older per-version folder is moved into
             C:\KaraokeMax Pro\assets, and the file paths stored inside it
             (library.db, queue, settings) are updated to the new folder.
      No  -> every previous install folder is deleted completely (after a
             second confirmation) — a fully fresh start.
  * The new version is then copied in, overwriting what's there.

AUTOMATIC UPDATE MODE (--update):
  KaraokeMax Pro downloads a new release, closes itself and starts this
  program with --update. Setup then runs with no questions: it waits for
  KaraokeMax Pro to finish closing, ALWAYS keeps the library and settings,
  installs the new version, re-opens KaraokeMax Pro and closes itself.
  If anything goes wrong the window stays open with the log and the error.

Requires PyQt6 at build time (pip install PyQt6 before compiling).

IMPORTANT — build with --icon=img\icon.ico (or icon= in install.spec), or
the .exe itself shows a generic icon in Explorer. The window icon set at
runtime below can't fix the file's own icon.
"""

import ctypes
import json
import os
import re
import shutil
import socket
import sqlite3
import subprocess
import sys
import threading
import time
import traceback
import webbrowser
from pathlib import Path

try:
    import winreg
except ImportError:          # not on Windows (only for testing the logic)
    winreg = None

from PyQt6.QtCore import Qt, pyqtSignal, QObject, QTimer
from PyQt6.QtGui import QIcon, QPixmap, QFont, QTextCursor, QTextCharFormat, QColor
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QDialog, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QProgressBar, QTextEdit, QMessageBox, QSizePolicy,
    QFileDialog,
)

# =============================================================================
#  CONFIG — edit these only if they change between releases
# =============================================================================
APP_NAME           = "KaraokeMax Pro"
APP_EXE_NAME       = "KaraokeMaxPro.exe"
APP_INTERNAL_DIR   = "_internal"
PACKAGE_DIR_NAME   = "package"                 # folder in the zip holding the app
FIREWALL_RULE_NAME = "KaraokeMax Pro"
TARGET_DRIVE       = "C:\\"
INSTALL_DIR_NAME   = "KaraokeMax Pro"          # -> C:\KaraokeMax Pro
LEGACY_PREFIX      = "KaraokeMax Pro V"        # old per-version folders
DATA_DIR_NAME      = "assets"                  # the app's own data folder
UNINSTALLER_NAMES  = (                         # looked for next to this program
    "Remove.exe", "Uninstall.exe", "KaraokeMaxProUninstall.exe",
    "KaraokeMax Pro Remove.exe", "remove.exe", "uninstall.exe",
)
INSTALLED_UNINSTALLER = "Uninstall.exe"        # name inside the install folder
SHORTCUT_NAME      = "KaraokeMax Pro.lnk"
THANK_YOU_URL      = "https://www.songslipdb.com/thankyou.html"
CREATE_NO_WINDOW   = 0x08000000


# Firewall: removes EVERY rule for KaraokeMaxPro.exe, whatever its name or
# folder. That covers rules from older installers (old V2.x folders) and the
# ones Windows makes itself when the "Allow access?" box is answered. Those
# can be BLOCK rules, and a block rule beats our allow rule. netsh only.
def remove_app_firewall_rules() -> int:
    """Delete all firewall rules for the app. Returns how many program
    paths had rules removed."""
    exe = APP_EXE_NAME.lower()
    programs = {str(install_dir() / APP_EXE_NAME)}
    try:
        for p in Path(TARGET_DRIVE).iterdir():
            if p.is_dir() and p.name.startswith(LEGACY_PREFIX):
                programs.add(str(p / APP_EXE_NAME))
    except OSError:
        pass
    # Any other folder that has a rule (e.g. a copy run from Downloads).
    try:
        r = subprocess.run(["netsh", "advfirewall", "firewall", "show", "rule",
                            "name=all", "verbose"],
                           capture_output=True, timeout=120,
                           creationflags=CREATE_NO_WINDOW)
        text = r.stdout or b""
        if isinstance(text, bytes):
            try:
                text = text.decode("oem", errors="ignore")
            except LookupError:
                text = text.decode("latin-1", errors="ignore")
        for line in text.splitlines():
            _, sep, value = line.partition(":")
            value = value.strip()
            if sep and value.lower().endswith("\\" + exe):
                programs.add(value)
    except Exception:      # cleanup must never stop the install
        pass
    removed = 0
    for prog in sorted(programs, key=str.lower):
        try:
            r = subprocess.run(["netsh", "advfirewall", "firewall", "delete", "rule",
                                "name=all", f"program={prog}"],
                               capture_output=True, creationflags=CREATE_NO_WINDOW)
            if r.returncode == 0:
                removed += 1
        except (OSError, ValueError):
            pass
    for name in (FIREWALL_RULE_NAME, f"{FIREWALL_RULE_NAME} (Outbound)"):
        try:
            subprocess.run(["netsh", "advfirewall", "firewall", "delete", "rule", f"name={name}"],
                           capture_output=True, creationflags=CREATE_NO_WINDOW)
        except (OSError, ValueError):
            pass
    return removed


_LAYERS_KEY = r"Software\Microsoft\Windows NT\CurrentVersion\AppCompatFlags\Layers"


def remove_run_as_admin_entries(keep: str = "") -> int:
    """Delete every compatibility entry for KaraokeMaxPro.exe (any folder),
    for this user and for all users, except the path in `keep`. Covers old
    V2.x folders, even ones already deleted by hand, and "Run as
    administrator" ticked by the DJ in the file's Properties."""
    if winreg is None:
        return 0
    removed = 0
    suffix = "\\" + APP_EXE_NAME.lower()
    for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        try:
            key = winreg.OpenKey(hive, _LAYERS_KEY, 0,
                                 winreg.KEY_READ | winreg.KEY_SET_VALUE)
        except OSError:
            continue
        try:
            names, i = [], 0
            while True:
                try:
                    names.append(winreg.EnumValue(key, i)[0])
                    i += 1
                except OSError:
                    break
            for name in names:
                if name.lower().endswith(suffix) and name.lower() != keep.lower():
                    try:
                        winreg.DeleteValue(key, name)
                        removed += 1
                    except OSError:
                        pass
        finally:
            winreg.CloseKey(key)
    return removed


# Old desktop shortcuts: earlier installers named them "KaraokeMax Pro V2.x"
# and some DJs keep one on their own (or OneDrive) Desktop. Every .lnk on any
# Desktop that is named "KaraokeMax Pro..." or points at KaraokeMaxPro.exe is
# removed, so only the one fresh shortcut is left. Plain file checks only —
# no scripts — so antivirus has nothing to object to.
def _desktop_folders() -> list:
    dirs = [Path(os.environ.get("PUBLIC", r"C:\Users\Public")) / "Desktop"]
    if os.environ.get("USERPROFILE"):
        dirs.append(Path(os.environ["USERPROFILE"]) / "Desktop")
    try:
        for user in Path(TARGET_DRIVE, "Users").iterdir():
            if not user.is_dir():
                continue
            dirs.append(user / "Desktop")
            try:
                for sub in user.iterdir():
                    if sub.is_dir() and sub.name.lower().startswith("onedrive"):
                        dirs.append(sub / "Desktop")
            except OSError:
                pass
    except OSError:
        pass
    seen, out = set(), []
    for d in dirs:
        k = str(d).lower()
        if k not in seen and d.is_dir():
            seen.add(k)
            out.append(d)
    return out


def _is_app_shortcut(lnk: Path) -> bool:
    if lnk.stem.lower().startswith(INSTALL_DIR_NAME.lower()):
        return True
    try:
        data = lnk.read_bytes()[:65536].lower()
    except OSError:
        return False
    exe = APP_EXE_NAME.lower()
    return exe.encode("ascii") in data or exe.encode("utf-16-le") in data


def remove_app_shortcuts() -> list:
    """Delete every KaraokeMax Pro desktop shortcut. Returns [(ok, path)]."""
    out = []
    for d in _desktop_folders():
        try:
            links = [p for p in d.iterdir() if p.suffix.lower() == ".lnk"]
        except OSError:
            continue
        for lnk in links:
            if _is_app_shortcut(lnk):
                try:
                    lnk.unlink()
                    out.append((True, str(lnk)))
                except OSError:
                    out.append((False, str(lnk)))
    return out
ICON_FILENAME      = "icon.ico"
LOGO_FILENAME      = "logo.png"
TOTAL_STEPS        = 9

BTN_GO_STYLE = (
    "QPushButton{background-color:#2ecc71;color:white;font-weight:bold;padding:4px;}"
    "QPushButton:disabled{background-color:#b7ebcc;color:#f7f7f7;}"
)
BTN_PLAIN_STYLE = "QPushButton:disabled{color:#a0a0a0;}"

SHCNE_ASSOCCHANGED = 0x08000000
SHCNF_IDLIST       = 0x0000
# =============================================================================


def install_dir() -> Path:
    return Path(TARGET_DRIVE) / INSTALL_DIR_NAME


def is_update_mode() -> bool:
    """Started by KaraokeMax Pro's Update Now (silent, keep library, reopen)."""
    return "--update" in sys.argv[1:]


def is_admin() -> bool:
    try:
        return ctypes.windll.shell32.IsUserAnAdmin() != 0
    except Exception:
        return False


def relaunch_as_admin():
    """Restart elevated. The folder setup was launched from is passed along
    as --root=..., and used as the working folder, so the elevated copy
    never has to guess where package\\ is."""
    root = get_app_root()
    exe = sys.executable
    args = [a for a in sys.argv[1:] if not a.startswith("--root=")]
    if not is_compiled():
        # Run as a .py script: python.exe needs the script path too.
        args = [str(Path(sys.argv[0]).resolve())] + args
    args.append(f"--root={root}")
    params = " ".join(f'"{a}"' for a in args)
    ctypes.windll.shell32.ShellExecuteW(None, "runas", exe, params, str(root), 1)


def is_compiled() -> bool:
    """True when running as a built .exe (PyInstaller, Nuitka, cx_Freeze…)."""
    return bool(getattr(sys, "frozen", False) or "__compiled__" in globals())


def _root_candidates():
    """Folders setup might have been started from, most reliable first.

    Never trusts the folder the code was BUILT in: some packagers (e.g.
    Nuitka, or a stale build) report the original source path via __file__,
    which is the developer's folder, not where the DJ unzipped the download.
    The launch location (the --root passed when elevating, then the .exe's
    own path) always wins."""
    cands = []
    for a in sys.argv[1:]:
        if a.startswith("--root="):
            cands.append(Path(a[len("--root="):].strip('"')))
    if is_compiled():
        cands.append(Path(sys.executable).resolve().parent)
    if sys.argv and sys.argv[0]:
        cands.append(Path(sys.argv[0]).resolve().parent)
    cands.append(Path.cwd())
    if not is_compiled():
        cands.append(Path(__file__).resolve().parent)
    seen, out = set(), []
    for c in cands:
        k = str(c).lower()
        if k not in seen:
            seen.add(k)
            out.append(c)
    return out


def get_app_root() -> Path:
    """The folder the DJ unzipped (holding this program and package\\).
    Picks the first candidate that actually contains package\\ with the
    app in it; if none do, returns the launch folder so the error message
    and the folder picker start from where the DJ actually is."""
    cands = _root_candidates()
    for c in cands:
        if (c / PACKAGE_DIR_NAME / APP_EXE_NAME).is_file():
            return c
    return cands[0]


def refresh_shell_icon_cache():
    try:
        ctypes.windll.shell32.SHChangeNotify(SHCNE_ASSOCCHANGED, SHCNF_IDLIST, None, None)
    except Exception:
        pass


def is_app_running() -> bool:
    try:
        result = subprocess.run(
            ["tasklist", "/FI", f"IMAGENAME eq {APP_EXE_NAME}"],
            capture_output=True, text=True, creationflags=CREATE_NO_WINDOW
        )
        return Path(APP_EXE_NAME).stem.lower() in (result.stdout or "").lower()
    except (OSError, ValueError):
        return False


def close_app():
    try:
        subprocess.run(
            ["taskkill", "/IM", APP_EXE_NAME, "/F"],
            capture_output=True, creationflags=CREATE_NO_WINDOW
        )
    except (OSError, ValueError):
        pass
    time.sleep(2)


def _version_key(folder: Path):
    """'KaraokeMax Pro V2.5' -> (2, 5) so older folders sort first."""
    nums = re.findall(r"\d+", folder.name[len(LEGACY_PREFIX):])
    return tuple(int(n) for n in nums) if nums else (0,)


def find_installs():
    """Returns (current, legacy): the fixed install folder if it exists, and
    any older per-version folders, oldest first / newest last."""
    root = Path(TARGET_DRIVE)
    current = install_dir() if install_dir().is_dir() else None
    legacy = []
    try:
        for p in root.iterdir():
            if p.is_dir() and p.name.startswith(LEGACY_PREFIX):
                legacy.append(p)
    except OSError:
        pass
    legacy.sort(key=lambda p: (_version_key(p), p.stat().st_mtime))
    return current, legacy


def has_data(folder: Path) -> bool:
    data = folder / DATA_DIR_NAME
    return data.is_dir() and any(data.iterdir())


# ── Path rewriting for data moved out of an old per-version folder ──────────

def _path_variants(old_root: Path, new_root: Path):
    """(old_prefix, new_prefix) pairs for both slash styles. A separator is
    included so 'C:\\KaraokeMax Pro V2.5' never matches '...V2.55'."""
    old_b, new_b = str(old_root).rstrip("\\/"), str(new_root).rstrip("\\/")
    old_f, new_f = old_b.replace("\\", "/"), new_b.replace("\\", "/")
    pairs = [(old_b + "\\", new_b + "\\"), (old_f + "/", new_f + "/")]
    return pairs + [("ZIP::" + o, "ZIP::" + n) for o, n in pairs]


def _rewrite_str(value: str, pairs) -> str:
    low = value.lower()
    for old, new in pairs:
        if low.startswith(old.lower()):
            return new + value[len(old):]
    return value


def rewrite_paths_in_db(db_path: Path, old_root: Path, new_root: Path) -> int:
    """Updates every text column in every table of library.db whose value
    starts with the old install folder. Returns the number of values changed."""
    pairs = _path_variants(old_root, new_root)
    changed = 0
    con = sqlite3.connect(str(db_path))
    try:
        tables = [r[0] for r in con.execute(
            "SELECT name FROM sqlite_master WHERE type='table' "
            "AND name NOT LIKE 'sqlite_%'")]
        for table in tables:
            cols = [r[1] for r in con.execute(f'PRAGMA table_info("{table}")')
                    if (r[2] or "").upper() in ("TEXT", "")]
            for col in cols:
                for old, new in pairs:
                    cur = con.execute(
                        f'UPDATE OR IGNORE "{table}" SET "{col}" = ? || substr("{col}", ?) '
                        f'WHERE lower(substr("{col}", 1, ?)) = lower(?)',
                        (new, len(old) + 1, len(old), old)
                    )
                    changed += cur.rowcount if cur.rowcount and cur.rowcount > 0 else 0
        con.commit()
    finally:
        con.close()
    return changed


def rewrite_paths_in_json(json_path: Path, old_root: Path, new_root: Path) -> int:
    pairs = _path_variants(old_root, new_root)
    count = [0]

    def walk(v):
        if isinstance(v, str):
            nv = _rewrite_str(v, pairs)
            if nv != v:
                count[0] += 1
            return nv
        if isinstance(v, list):
            return [walk(x) for x in v]
        if isinstance(v, dict):
            return {k: walk(x) for k, x in v.items()}
        return v

    try:
        data = json.loads(json_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return 0
    new_data = walk(data)
    if count[0]:
        tmp = json_path.with_suffix(json_path.suffix + ".tmp")
        tmp.write_text(json.dumps(new_data, indent=2), encoding="utf-8")
        os.replace(tmp, json_path)
    return count[0]


def center_on_screen(window: QWidget):
    screen = QApplication.primaryScreen()
    if screen is None:
        return
    geo = window.frameGeometry()
    geo.moveCenter(screen.availableGeometry().center())
    window.move(geo.topLeft())


def center_on_parent(dialog: QWidget, parent: QWidget):
    if parent is not None and parent.isVisible():
        geo = dialog.frameGeometry()
        geo.moveCenter(parent.frameGeometry().center())
        dialog.move(geo.topLeft())
    else:
        center_on_screen(dialog)


class ConfirmDialog(QDialog):
    """A real, separate, centered Yes/No dialog."""

    def __init__(self, parent: QWidget, title: str, message: str,
                 yes_text: str = "Yes", no_text: str = "No", danger: bool = False):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setModal(True)
        self.setMinimumWidth(440)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 16)
        layout.setSpacing(16)

        label = QLabel(message)
        label.setWordWrap(True)
        label.setFont(QFont("Segoe UI", 10))
        layout.addWidget(label)

        btn_row = QHBoxLayout()
        btn_row.addStretch(1)
        no_btn = QPushButton(no_text)
        no_btn.setMinimumWidth(110)
        no_btn.clicked.connect(self.reject)
        yes_btn = QPushButton(yes_text)
        yes_btn.setMinimumWidth(110)
        colour = "#c0392b" if danger else "#2ecc71"
        yes_btn.setStyleSheet(f"background-color:{colour}; color:white; font-weight:bold;")
        yes_btn.clicked.connect(self.accept)
        if danger:
            no_btn.setDefault(True)      # a destructive answer is never the default
        else:
            yes_btn.setDefault(True)
        btn_row.addWidget(no_btn)
        btn_row.addWidget(yes_btn)
        layout.addLayout(btn_row)

        self.adjustSize()
        center_on_parent(self, parent)


class InstallerSignals(QObject):
    """Cross-thread messaging: the install work runs on a background thread
    so the GUI never freezes; these signals carry updates AND dialog
    requests back to the GUI thread. (QTimer.singleShot from the worker
    thread never fires — it has no event loop — so signals are the only
    cross-thread pattern used here.)"""
    log = pyqtSignal(str, str)
    step = pyqtSignal(int, str)
    install_finished = pyqtSignal(bool)
    ask_yes_no_request = pyqtSignal(str, str, str, str, bool)
    ask_folder_request = pyqtSignal(str, str)
    show_error_request = pyqtSignal(str, str)


class InstallerWindow(QMainWindow):
    def __init__(self, auto_start: bool = True):
        super().__init__()
        self.setWindowTitle(f"{APP_NAME} — Updating" if is_update_mode()
                            else f"{APP_NAME} — Setup")
        self.resize(700, 680)
        self.setMinimumSize(600, 480)

        app_root = get_app_root()
        icon_path = app_root / "img" / ICON_FILENAME
        self._window_icon = QIcon(str(icon_path)) if icon_path.is_file() else QIcon()
        if not self._window_icon.isNull():
            self.setWindowIcon(self._window_icon)
            QApplication.instance().setWindowIcon(self._window_icon)

        central = QWidget()
        self.setCentralWidget(central)
        root_layout = QVBoxLayout(central)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # --- Header -----------------------------------------------------
        header = QWidget()
        header.setFixedHeight(70)
        header.setStyleSheet("background-color:#1a1a2e;")
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(20, 10, 20, 10)

        logo_path = app_root / "img" / LOGO_FILENAME
        if logo_path.is_file():
            pixmap = QPixmap(str(logo_path))
            if not pixmap.isNull():
                logo_label = QLabel()
                logo_label.setPixmap(
                    pixmap.scaledToHeight(50, Qt.TransformationMode.SmoothTransformation)
                )
                header_layout.addWidget(logo_label)

        title_label = QLabel(f"Updating {APP_NAME}" if is_update_mode() else f"{APP_NAME} Setup")
        title_label.setStyleSheet("color:white;")
        title_label.setFont(QFont("Segoe UI", 16, QFont.Weight.Bold))
        header_layout.addWidget(title_label)
        header_layout.addStretch(1)
        root_layout.addWidget(header)

        # --- Progress -----------------------------------------------------
        progress_container = QWidget()
        progress_layout = QVBoxLayout(progress_container)
        progress_layout.setContentsMargins(20, 15, 20, 5)
        self.step_label = QLabel("Starting installation…")
        self.step_label.setFont(QFont("Segoe UI", 10, QFont.Weight.Bold))
        progress_layout.addWidget(self.step_label)
        self.progress = QProgressBar()
        self.progress.setRange(0, TOTAL_STEPS)
        self.progress.setTextVisible(False)
        progress_layout.addWidget(self.progress)
        root_layout.addWidget(progress_container)

        # --- Log ----------------------------------------------------------
        log_container = QWidget()
        log_layout = QVBoxLayout(log_container)
        log_layout.setContentsMargins(20, 10, 20, 10)
        self.log_box = QTextEdit()
        self.log_box.setReadOnly(True)
        self.log_box.setFont(QFont("Consolas", 9))
        self.log_box.setStyleSheet("background-color:#f5f5f5;")
        self.log_box.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        log_layout.addWidget(self.log_box)
        root_layout.addWidget(log_container, 1)

        # --- Footer ---------------------------------------------------------
        footer = QWidget()
        footer_layout = QHBoxLayout(footer)
        footer_layout.setContentsMargins(20, 0, 20, 15)
        footer_layout.addStretch(1)
        self.close_btn = QPushButton("Close")
        self.close_btn.setMinimumWidth(110)
        self.close_btn.setStyleSheet(BTN_PLAIN_STYLE)
        self.close_btn.clicked.connect(self.close)
        footer_layout.addWidget(self.close_btn)
        self.start_btn = QPushButton("Install")
        self.start_btn.setMinimumWidth(110)
        self.start_btn.setStyleSheet(BTN_GO_STYLE)
        self.start_btn.clicked.connect(self.start_install)
        footer_layout.addWidget(self.start_btn)
        root_layout.addWidget(footer)

        # --- Cross-thread plumbing ------------------------------------------
        self.signals = InstallerSignals()
        self.signals.log.connect(self._append_log)
        self.signals.step.connect(self._set_step_ui)
        self.signals.install_finished.connect(self._on_finished)
        self.signals.ask_yes_no_request.connect(self._show_confirm_dialog)
        self.signals.ask_folder_request.connect(self._show_folder_dialog)
        self.signals.show_error_request.connect(self._show_error_dialog)

        self._response_event = threading.Event()
        self._response_value = None
        self._running = False
        self.finished_ok = None          # set when a run ends (used by tests)

        center_on_screen(self)
        if auto_start:
            QTimer.singleShot(400, self.start_install)

    # -- logging / progress (safe to call from either thread) ---------------

    def log(self, text: str, tag: str = None):
        self.signals.log.emit(text, tag or "")

    def _append_log(self, text: str, tag: str):
        fmt = QTextCharFormat()
        colors = {"ok": "#0a8a3c", "warn": "#b8860b", "err": "#c0392b"}
        if tag in colors:
            fmt.setForeground(QColor(colors[tag]))
        if tag == "head":
            fmt.setFontWeight(QFont.Weight.Bold)
        cursor = self.log_box.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        cursor.setCharFormat(fmt)
        cursor.insertText(text + "\n")
        self.log_box.setTextCursor(cursor)
        self.log_box.ensureCursorVisible()

    def set_step(self, n: int, title: str):
        self.signals.step.emit(n, title)
        self.log(f"\n=== Step {n} of {TOTAL_STEPS} — {title} ===", "head")

    def _set_step_ui(self, n: int, title: str):
        self.step_label.setText(f"Step {n} of {TOTAL_STEPS} — {title}" if n else title)
        self.progress.setValue(n)

    def check_line(self, label: str, ok: bool, detail: str = ""):
        tag = "ok" if ok else "warn"
        status = "[  OK  ]" if ok else "[MISSING]"
        self.log(f"  {status}  {label}", tag)
        if detail:
            self.log(f"             {detail}")

    # -- dialogs (called from the worker thread; block until answered) ------

    def ask_yes_no(self, title: str, message: str, yes_text: str = "Yes",
                   no_text: str = "No", danger: bool = False) -> bool:
        self._response_event.clear()
        self.signals.ask_yes_no_request.emit(title, message, yes_text, no_text, danger)
        self._response_event.wait()
        return bool(self._response_value)

    def _show_confirm_dialog(self, title, message, yes_text, no_text, danger):
        dlg = ConfirmDialog(self, title, message, yes_text, no_text, danger)
        self._response_value = (dlg.exec() == QDialog.DialogCode.Accepted)
        self._response_event.set()

    def ask_folder(self, title: str, start_dir: str) -> str:
        self._response_event.clear()
        self.signals.ask_folder_request.emit(title, start_dir)
        self._response_event.wait()
        return self._response_value or ""

    def _show_folder_dialog(self, title: str, start_dir: str):
        self._response_value = QFileDialog.getExistingDirectory(self, title, start_dir)
        self._response_event.set()

    def show_error(self, title: str, message: str):
        self.signals.show_error_request.emit(title, message)

    def _show_error_dialog(self, title: str, message: str):
        QMessageBox.critical(self, title, message)

    def fail(self, title: str, message: str):
        self.log(f"  ERROR: {message}", "err")
        self.show_error(title, message)
        raise SystemExit(1)

    # -- install flow ---------------------------------------------------------

    def start_install(self):
        if self._running:
            return
        self._running = True
        self.start_btn.setEnabled(False)
        self.start_btn.setText("Installing…")
        self.close_btn.setEnabled(False)
        thread = threading.Thread(target=self.run_install, daemon=True)
        thread.start()

    def run_install(self):
        succeeded = False
        try:
            app_root = get_app_root()
            source = self.find_package(app_root)                       # step 1
            # Remove.exe and img\ sit beside package\ — follow the folder
            # actually found (it may have been chosen by the DJ).
            app_root = source.parent

            target = install_dir()
            current, legacy = find_installs()
            previous = ([current] if current else []) + legacy

            if previous:
                found = "\n".join(f"  {p}" for p in previous)
                msg = (f"This will install {APP_NAME} to:\n  {target}\n\n"
                       f"A previous version was found:\n{found}\n\nContinue?")
            else:
                msg = f"This will install {APP_NAME} to:\n  {target}\n\nContinue?"
            if is_update_mode():
                self.log("Automatic update — no questions; your library and settings are kept.", "ok")
            elif not self.ask_yes_no("Confirm Installation", msg, "Install", "Cancel"):
                self.log("\nSetup cancelled by user.", "warn")
                self.signals.step.emit(0, "Cancelled.")
                return

            self.check_prerequisites()                                  # step 2
            self.close_running_app()                                    # step 3

            keep = self.ask_keep_library(current, legacy)               # step 4
            self.prepare_target(target, current, legacy, keep)          # step 5
            self.copy_program(source, target)                           # step 6
            self.copy_uninstaller_and_branding(app_root, target)        # step 7

            exe_path = target / APP_EXE_NAME
            admin_set = self.set_run_as_admin(exe_path, legacy)         # step 8
            firewall_set = self.configure_firewall(exe_path)
            shortcut_set = self.create_desktop_shortcut(exe_path, target)
            refresh_shell_icon_cache()

            self.set_step(9, "Setup Complete")
            self.log(f"  Installed to:  {target}", "ok")
            self.log(f"  Library:       {'Kept' if keep else 'Fresh start'}", "ok")
            self.log(f"  Run as admin:  {'Enabled' if admin_set else 'NOT SET — see above'}",
                     "ok" if admin_set else "warn")
            self.log(f"  Firewall:      {'Configured' if firewall_set else 'NOT SET — see above'}",
                     "ok" if firewall_set else "warn")
            self.log(f"  Shortcut:      {'Created on Desktop' if shortcut_set else 'NOT CREATED — see above'}",
                     "ok" if shortcut_set else "warn")
            succeeded = True
        except SystemExit:
            pass
        except Exception as e:
            self.log(f"\nUNEXPECTED ERROR: {e}", "err")
            self.log(traceback.format_exc(), "err")
        finally:
            self.finished_ok = succeeded
            self.signals.install_finished.emit(succeeded)

    def _on_finished(self, succeeded: bool):
        self._running = False
        self.close_btn.setEnabled(True)
        self.start_btn.setEnabled(True)
        try:
            self.start_btn.clicked.disconnect()
        except TypeError:
            pass
        if succeeded and is_update_mode():
            self.step_label.setText("Update complete — opening KaraokeMax Pro…")
            self.start_btn.setText("Finish")
            self.start_btn.clicked.connect(self.close)
            self.launch_app()
            QTimer.singleShot(1500, self.close)
        elif succeeded:
            self.step_label.setText("Setup complete!")
            self.start_btn.setText("Finish")
            self.start_btn.clicked.connect(self.finish)
        else:
            self.start_btn.setText("Retry")
            self.start_btn.clicked.connect(self.start_install)

    def launch_app(self):
        exe = install_dir() / APP_EXE_NAME
        try:
            subprocess.Popen([str(exe)], cwd=str(install_dir()), close_fds=True)
            self.log(f"  Started {APP_EXE_NAME}.", "ok")
        except (OSError, ValueError) as e:
            self.log(f"  Could not start {APP_EXE_NAME}: {e} — open it from the desktop shortcut.", "warn")

    def finish(self):
        try:
            webbrowser.open(THANK_YOU_URL)
        except Exception:
            pass
        self.close()

    # -- steps ----------------------------------------------------------------

    def find_package(self, app_root: Path) -> Path:
        self.set_step(1, "Locating the App to Install")
        source = app_root / PACKAGE_DIR_NAME
        if not (source / APP_EXE_NAME).is_file():
            self.log(f"  '{PACKAGE_DIR_NAME}' folder not found. Looked in:", "warn")
            for c in _root_candidates():
                self.log(f"    {c}")
            # Let the DJ point at the unzipped folder rather than just stopping.
            while True:
                if not self.ask_yes_no(
                    "Can't Find the Program Files",
                    f"Setup couldn't find the '{PACKAGE_DIR_NAME}' folder next to it.\n\n"
                    f"Looked in:\n  {app_root}\n\n"
                    "Choose the folder you unzipped (the one containing "
                    f"'{PACKAGE_DIR_NAME}')?",
                    "Choose Folder", "Cancel"
                ):
                    self.fail("Setup Error",
                              f"The '{PACKAGE_DIR_NAME}' folder was not found.\n\n"
                              "Extract the whole zip first, then run setup from the extracted folder.")
                chosen = self.ask_folder("Choose the unzipped KaraokeMax Pro folder", str(app_root))
                if not chosen:
                    continue
                chosen = Path(chosen)
                # Accept either the unzipped folder or the package folder itself.
                for cand in (chosen / PACKAGE_DIR_NAME, chosen):
                    if (cand / APP_EXE_NAME).is_file():
                        source = cand
                        break
                else:
                    self.log(f"  Not in: {chosen}", "warn")
                    continue
                break
        if not (source / APP_EXE_NAME).is_file():
            self.fail("Setup Error",
                      f"{APP_EXE_NAME} was not found inside:\n{source}\n\n"
                      "Make sure nothing was moved out of the extracted zip.")
        if not (source / APP_INTERNAL_DIR).is_dir():
            self.fail("Setup Error",
                      f"The {APP_INTERNAL_DIR} folder was not found inside:\n{source}\n\n"
                      "Make sure nothing was moved out of the extracted zip.")
        self.log(f"  Found: {source}", "ok")
        return source

    def check_prerequisites(self):
        self.set_step(2, "Checking Prerequisites")

        vc_installed, vc_version = False, None
        if winreg is not None:
            for hive_path in (
                r"SOFTWARE\WOW6432Node\Microsoft\VisualStudio\14.0\VC\Runtimes\X64",
                r"SOFTWARE\Microsoft\VisualStudio\14.0\VC\Runtimes\X64",
            ):
                try:
                    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, hive_path) as key:
                        installed, _ = winreg.QueryValueEx(key, "Installed")
                        if installed == 1:
                            vc_installed = True
                            vc_version, _ = winreg.QueryValueEx(key, "Version")
                            break
                except OSError:
                    continue
        self.check_line(
            "Visual C++ Redistributable (x64)", vc_installed,
            f"Version: {vc_version}" if vc_version else
            "Get it: https://aka.ms/vs/17/release/vc_redist.x64.exe"
        )

        network_ok = False
        try:
            socket.create_connection(("8.8.8.8", 53), timeout=3).close()
            network_ok = True
        except OSError:
            pass
        self.check_line("Internet connectivity", network_ok,
                        "" if network_ok else "Needed for SongSlipDB requests — not for installing.")

        if not vc_installed and not is_update_mode():
            if not self.ask_yes_no(
                "Missing Component",
                "The Visual C++ Redistributable (x64) was not found — KaraokeMax Pro "
                "may not start without it (link in the log).\n\nContinue anyway?",
                "Continue", "Cancel"
            ):
                self.log("Setup cancelled by user.", "warn")
                raise SystemExit(0)

    def close_running_app(self):
        self.set_step(3, "Checking KaraokeMax Pro Is Closed")
        if is_update_mode():
            # KaraokeMax Pro closes itself right after starting the update;
            # give it time to save and exit, then make sure it is gone.
            for _ in range(60):
                if not is_app_running():
                    break
                time.sleep(0.5)
            if is_app_running():
                self.log("  Still running after 30 s — closing it.", "warn")
                close_app()
            if is_app_running():
                self.fail("Update Error",
                          "KaraokeMax Pro is still running. Close it, then run the update again.")
            self.log("  Closed.", "ok")
            return
        if not is_app_running():
            self.log("  Not running.", "ok")
            return
        self.log("  KaraokeMax Pro is currently running.", "warn")
        if not self.ask_yes_no(
            "App Is Running",
            "KaraokeMax Pro is running. It has to be closed so its files can be "
            "replaced.\n\nClose it now?",
            "Close It", "Cancel"
        ):
            self.log("Setup cancelled — close the app and run setup again.", "err")
            raise SystemExit(0)
        close_app()
        if is_app_running():
            self.fail("Setup Error",
                      "KaraokeMax Pro is still running. Close it fully, then run setup again.")
        self.log("  Closed.", "ok")

    def ask_keep_library(self, current, legacy) -> bool:
        self.set_step(4, "Previous Version")
        previous = ([current] if current else []) + legacy
        if not previous:
            self.log(f"  No previous version found on {TARGET_DRIVE} — fresh install.")
            return False

        for p in previous:
            self.log(f"  Found: {p}  ({'has library' if has_data(p) else 'no library data'})")

        if not any(has_data(p) for p in previous):
            self.log("  No library or settings to keep.")
            return False

        if is_update_mode():
            self.log("  Library: keep (automatic update)", "ok")
            return True

        keep = self.ask_yes_no(
            "Keep Your Library?",
            "A previous version of KaraokeMax Pro was found.\n\n"
            "Keep your library and settings?\n\n"
            "  • Yes — your song library, singer history, saved queue, venues,\n"
            "    sign-in and settings stay exactly as they are.\n"
            "  • No — everything is removed and KaraokeMax Pro starts fresh.",
            "Yes, Keep", "No, Start Fresh"
        )
        if not keep:
            keep = not self.ask_yes_no(
                "Remove Everything?",
                "This permanently deletes your library, singer history, saved "
                "queue, venues, sign-in and settings.\n\nAre you sure?",
                "Yes, Delete", "No, Keep It", danger=True
            )
        self.log(f"  Library: {'keep' if keep else 'remove everything'}",
                 "ok" if keep else "warn")
        return keep

    def prepare_target(self, target: Path, current, legacy, keep: bool):
        self.set_step(5, "Preparing the Install Folder")

        if not keep:
            for folder in ([current] if current else []) + legacy:
                self.log(f"  Removing: {folder}")
                self._remove_tree(folder, 5, "Removing previous version")
            target.mkdir(parents=True, exist_ok=True)
            return

        target.mkdir(parents=True, exist_ok=True)
        data_target = target / DATA_DIR_NAME

        # Library lives only in an old per-version folder -> move it over.
        if not has_data(target):
            source_old = next((p for p in reversed(legacy) if has_data(p)), None)
            if source_old is not None:
                self.log(f"  Moving your library from: {source_old}")
                try:
                    if data_target.exists():
                        shutil.rmtree(data_target)
                    copied = self._copytree_with_progress(
                        source_old / DATA_DIR_NAME, data_target, 5, "Moving your library")
                    self.log(f"  Moved {copied} files.", "ok")
                    self._update_stored_paths(source_old, target)
                except (OSError, sqlite3.Error) as e:
                    self.fail("Setup Error",
                              f"Could not move your library into {target}:\n{e}\n\n"
                              f"Nothing was deleted — your library is still in:\n{source_old}")

        # Old per-version folders are replaced by the fixed folder.
        for folder in legacy:
            self.log(f"  Removing old version folder: {folder}")
            self._remove_tree(folder, 5, "Removing old version")

        # Program files only — assets\ is never touched when keeping.
        for name in (APP_INTERNAL_DIR, APP_EXE_NAME, INSTALLED_UNINSTALLER):
            p = target / name
            if p.exists():
                self.log(f"  Replacing: {p.name}")
                if p.is_dir():
                    self._remove_tree(p, 5, "Removing old program files")
                else:
                    self._unlink_retry(p)
        self.log(f"  Your library is kept in: {data_target}", "ok")

    def _update_stored_paths(self, old_root: Path, new_root: Path):
        data = new_root / DATA_DIR_NAME
        db = data / "library" / "library.db"
        if db.is_file():
            n = rewrite_paths_in_db(db, old_root, new_root)
            self.log(f"  Updated {n} file location(s) in the library database.", "ok")
        for js in data.glob("*.json"):
            n = rewrite_paths_in_json(js, old_root, new_root)
            if n:
                self.log(f"  Updated {n} file location(s) in {js.name}.", "ok")

    def copy_program(self, source: Path, target: Path):
        self.set_step(6, "Copying KaraokeMax Pro")
        self.log(f"  From: {source}")
        self.log(f"  To:   {target}")
        try:
            copied = self._copytree_with_progress(source, target, 6, "Copying KaraokeMax Pro",
                                                  dirs_exist_ok=True)
        except OSError as e:
            self.fail("Setup Error", f"Could not copy KaraokeMax Pro:\n{e}")
        if not (target / APP_EXE_NAME).is_file():
            self.fail("Setup Error", f"{APP_EXE_NAME} is missing after copying to {target}.")
        self.log(f"  Copy complete — {copied} files.", "ok")

    def copy_uninstaller_and_branding(self, app_root: Path, target: Path):
        self.set_step(7, "Adding the Uninstaller")
        own = Path(sys.executable).resolve() if getattr(sys, "frozen", False) else None
        src = None
        for name in UNINSTALLER_NAMES:
            cand = app_root / name
            if cand.is_file() and (own is None or cand.resolve() != own):
                src = cand
                break
        if src is None:
            self.log("  Remove/Uninstall program not found next to setup — skipped. "
                     "DJs can still run Remove from the zip.", "warn")
        else:
            try:
                shutil.copy2(src, target / INSTALLED_UNINSTALLER)
                self.log(f"  Uninstaller ready: {target / INSTALLED_UNINSTALLER}", "ok")
            except OSError as e:
                self.log(f"  ERROR copying the uninstaller: {e}", "err")

        img_source_dir = app_root / "img"
        if img_source_dir.is_dir():
            img_dest_dir = target / "img"
            for filename in (ICON_FILENAME, LOGO_FILENAME):
                s = img_source_dir / filename
                if s.is_file():
                    try:
                        img_dest_dir.mkdir(parents=True, exist_ok=True)
                        shutil.copy2(s, img_dest_dir / filename)
                    except OSError as e:
                        self.log(f"  ERROR copying {filename}: {e}", "warn")

    def set_run_as_admin(self, exe_path: Path, legacy) -> bool:
        self.set_step(8, "Windows Settings (Admin, Firewall, Shortcut)")
        if winreg is None:
            self.log("  Skipped — not running on Windows.", "warn")
            return False
        key_path = r"Software\Microsoft\Windows NT\CurrentVersion\AppCompatFlags\Layers"
        try:
            # Clean up entries left for old folders (any V2.x, this user or all users).
            n = remove_run_as_admin_entries(keep=str(exe_path))
            if n:
                self.log(f"  Removed {n} old run-as-admin setting(s).", "ok")
            key = winreg.CreateKey(winreg.HKEY_CURRENT_USER, key_path)
            winreg.SetValueEx(key, str(exe_path), 0, winreg.REG_SZ, "~ RUNASADMIN")
            winreg.CloseKey(key)
            self.log(f"  {APP_EXE_NAME} will always run as administrator.", "ok")
            return True
        except OSError as e:
            self.log(f"  ERROR setting run-as-admin: {e}", "err")
            return False

    def configure_firewall(self, exe_path: Path) -> bool:
        try:
            remove_app_firewall_rules()
            self.log("  Old firewall rules cleared.", "ok")
            r1 = subprocess.run(
                ["netsh", "advfirewall", "firewall", "add", "rule",
                 f"name={FIREWALL_RULE_NAME}", "dir=in", "action=allow",
                 f"program={exe_path}", "enable=yes"],
                capture_output=True, text=True, creationflags=CREATE_NO_WINDOW)
            r2 = subprocess.run(
                ["netsh", "advfirewall", "firewall", "add", "rule",
                 f"name={FIREWALL_RULE_NAME} (Outbound)", "dir=out", "action=allow",
                 f"program={exe_path}", "enable=yes"],
                capture_output=True, text=True, creationflags=CREATE_NO_WINDOW)
            if r1.returncode == 0 and r2.returncode == 0:
                self.log("  Inbound and outbound firewall rules created.", "ok")
                return True
            self.log(f"  ERROR creating firewall rules: {r1.stderr or r2.stderr}", "err")
            return False
        except (OSError, ValueError) as e:
            self.log(f"  ERROR creating firewall rules: {e}", "err")
            return False

    def create_desktop_shortcut(self, exe_path: Path, target: Path) -> bool:
        # Public\Desktop: this program runs elevated, and under UAC "current
        # user" can be a different profile from whoever is at the machine.
        desktop_path = Path(os.environ.get("PUBLIC", r"C:\Users\Public")) / "Desktop"
        shortcut_path = desktop_path / SHORTCUT_NAME
        icon_file = target / "img" / ICON_FILENAME
        icon_location = f"{icon_file},0" if icon_file.is_file() else f"{exe_path},0"

        for ok, old in remove_app_shortcuts():
            self.log(f"  {'Removed old shortcut' if ok else 'Could not remove old shortcut'}: {old}",
                     "ok" if ok else "warn")

        def q(s):  # PowerShell single-quoted string
            return "'" + str(s).replace("'", "''") + "'"

        ps_command = (
            "$s = New-Object -ComObject WScript.Shell; "
            f"$sc = $s.CreateShortcut({q(shortcut_path)}); "
            f"$sc.TargetPath = {q(exe_path)}; "
            f"$sc.WorkingDirectory = {q(target)}; "
            f"$sc.IconLocation = {q(icon_location)}; "
            f"$sc.Description = {q(APP_NAME)}; "
            "$sc.Save()"
        )
        try:
            result = subprocess.run(
                ["powershell", "-NoProfile", "-Command", ps_command],
                capture_output=True, text=True, creationflags=CREATE_NO_WINDOW)
            if result.returncode == 0 and shortcut_path.exists():
                self.log(f"  Shortcut created: {shortcut_path}", "ok")
                return True
            self.log(f"  ERROR creating desktop shortcut: {result.stderr}", "err")
            return False
        except (OSError, ValueError) as e:
            self.log(f"  ERROR creating desktop shortcut: {e}", "err")
            return False

    # -- file helpers ---------------------------------------------------------

    @staticmethod
    def _unlink_retry(path: Path, attempts: int = 10, delay: float = 0.3):
        for i in range(attempts):
            try:
                path.unlink()
                return
            except FileNotFoundError:
                return
            except OSError:
                if i == attempts - 1:
                    raise
                time.sleep(delay)

    def _remove_tree(self, root: Path, step_num: int, step_title: str):
        """Deletes a folder file-by-file with progress. Any file that can't be
        deleted (locked, in use) stops setup with a clear message rather than
        leaving a half-replaced install behind."""
        total = sum(1 for f in root.rglob("*") if f.is_file())
        removed, last_ui, last_log = 0, 0.0, 0.0
        for dirpath, dirnames, filenames in os.walk(root, topdown=False):
            dirpath = Path(dirpath)
            for name in filenames:
                p = dirpath / name
                try:
                    try:
                        os.chmod(p, 0o666)      # clear read-only so it can be deleted
                    except OSError:
                        pass
                    self._unlink_retry(p)
                except OSError as e:
                    self.fail("Setup Error",
                              f"Could not delete:\n{p}\n\n{e}\n\n"
                              "Make sure KaraokeMax Pro is fully closed, then run setup again.")
                removed += 1
                now = time.monotonic()
                if now - last_ui > 0.15 or removed == total:
                    self.signals.step.emit(step_num, f"{step_title} ({removed}/{total} files)")
                    last_ui = now
                if now - last_log > 2.0 or removed == total:
                    self.log(f"    ...{removed}/{total} files removed")
                    last_log = now
            for name in dirnames:
                try:
                    (dirpath / name).rmdir()
                except OSError:
                    pass
        for _ in range(10):
            try:
                root.rmdir()
                return
            except FileNotFoundError:
                return
            except OSError:
                time.sleep(0.3)
        self.fail("Setup Error",
                  f"Could not remove the folder:\n{root}\n\n"
                  "Close any window showing that folder, then run setup again.")

    def _copytree_with_progress(self, source: Path, destination: Path,
                                step_num: int, step_title: str,
                                dirs_exist_ok: bool = False) -> int:
        total = sum(1 for f in source.rglob("*") if f.is_file())
        state = {"copied": 0, "last_ui": 0.0, "last_log": 0.0}

        def _copy_one(src, dst):
            shutil.copy2(src, dst)
            state["copied"] += 1
            now = time.monotonic()
            if now - state["last_ui"] > 0.15 or state["copied"] == total:
                self.signals.step.emit(step_num, f"{step_title} ({state['copied']}/{total} files)")
                state["last_ui"] = now
            if now - state["last_log"] > 2.0 or state["copied"] == total:
                self.log(f"    ...{state['copied']}/{total} files copied")
                state["last_log"] = now
            return dst

        shutil.copytree(source, destination, copy_function=_copy_one,
                        dirs_exist_ok=dirs_exist_ok)
        return state["copied"]


def main():
    if not is_admin():
        relaunch_as_admin()
        sys.exit(0)

    app = QApplication(sys.argv)
    window = InstallerWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
