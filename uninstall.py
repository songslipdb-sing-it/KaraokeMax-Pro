# KaraokeMax Pro — Uninstaller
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
KaraokeMax Pro — Uninstaller (GUI)

Compiled into a single .exe via PyInstaller (see uninstall.spec). The same
program works from two places:

  * Remove.exe in the downloaded zip (next to Install.exe and package\)
      -> removes C:\KaraokeMax Pro, plus any older per-version folders
         ("C:\KaraokeMax Pro V2.4" etc.) left by earlier installers.
  * Uninstall.exe inside C:\KaraokeMax Pro (copied there by install.py)
      -> removes the folder it sits in.

The DJ is asked whether to keep the database files (library, singer
history, saved queue, venues, sign-in and settings — the app's whole
assets\ folder):
      Yes -> everything except assets\ is removed; assets\ stays where it
             is, so installing again picks the library straight back up.
      No  -> the whole folder is removed (after a second confirmation).
Either way the desktop shortcut, firewall rules and run-as-admin setting
are removed.

Requires PyQt6 at build time (pip install PyQt6 before compiling).
IMPORTANT — build with --icon=img\icon.ico (or icon= in uninstall.spec).

TECHNICAL NOTE — self-deletion:
A running .exe can't delete the folder it runs from. So on first run this
program copies itself (and the icon/logo next to it) to %TEMP%, relaunches
that copy with the folder(s) to remove passed as arguments, and exits. The
%TEMP% copy does the work, then schedules its own deletion with a short
delayed batch command once it has exited.
"""

import ctypes
import os
import shutil
import subprocess
import sys
import threading
import time
import traceback
from pathlib import Path

try:
    import winreg
except ImportError:          # not on Windows (only for testing the logic)
    winreg = None

from PyQt6.QtCore import Qt, pyqtSignal, QObject
from PyQt6.QtGui import QIcon, QPixmap, QFont, QTextCursor, QTextCharFormat, QColor
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QDialog, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QTextEdit, QMessageBox, QSizePolicy, QProgressBar,
)

# =============================================================================
#  CONFIG — must match install.py for the same release
# =============================================================================
APP_NAME           = "KaraokeMax Pro"
APP_EXE_NAME       = "KaraokeMaxPro.exe"
FIREWALL_RULE_NAME = "KaraokeMax Pro"
TARGET_DRIVE       = "C:\\"
INSTALL_DIR_NAME   = "KaraokeMax Pro"          # -> C:\KaraokeMax Pro
LEGACY_PREFIX      = "KaraokeMax Pro V"        # old per-version folders
DATA_DIR_NAME      = "assets"                  # the app's own data folder
SHORTCUT_NAME      = "KaraokeMax Pro.lnk"
TEMP_EXE_NAME      = "KaraokeMaxProUninstall_running.exe"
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

# Buttons fade out while disabled — the coloured style alone would keep a
# disabled button looking clickable.
BTN_DANGER_STYLE = (
    "QPushButton{background-color:#c0392b;color:white;font-weight:bold;padding:4px;}"
    "QPushButton:disabled{background-color:#e6b0aa;color:#f7f7f7;}"
)
BTN_PLAIN_STYLE = "QPushButton:disabled{color:#a0a0a0;}"

SHCNE_ASSOCCHANGED = 0x08000000
SHCNF_IDLIST       = 0x0000
# =============================================================================


def install_dir() -> Path:
    return Path(TARGET_DRIVE) / INSTALL_DIR_NAME


def is_admin() -> bool:
    try:
        return ctypes.windll.shell32.IsUserAnAdmin() != 0
    except Exception:
        return False


def is_compiled() -> bool:
    return bool(getattr(sys, "frozen", False) or "__compiled__" in globals())


def get_own_folder() -> Path:
    """The folder this program was launched from (the zip folder, or the
    install folder for Uninstall.exe) — never the folder it was built in."""
    if is_compiled():
        return Path(sys.executable).resolve().parent
    if sys.argv and sys.argv[0]:
        return Path(sys.argv[0]).resolve().parent
    return Path(__file__).resolve().parent


def relaunch_as_admin(args=None):
    exe = sys.executable
    args = list(sys.argv[1:]) if args is None else list(args)
    if not is_compiled():
        args = [str(Path(sys.argv[0]).resolve())] + args
    params = " ".join(f'"{a}"' for a in args)
    ctypes.windll.shell32.ShellExecuteW(None, "runas", exe, params, str(get_own_folder()), 1)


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
        subprocess.run(["taskkill", "/IM", APP_EXE_NAME, "/F"],
                       capture_output=True, creationflags=CREATE_NO_WINDOW)
    except (OSError, ValueError):
        pass
    time.sleep(2)


def has_data(folder: Path) -> bool:
    data = folder / DATA_DIR_NAME
    try:
        return data.is_dir() and any(data.iterdir())
    except OSError:
        return False


def find_targets(own_folder: Path):
    """Folders to remove. Run from inside an install -> just that folder.
    Run from the zip -> C:\\KaraokeMax Pro plus any old per-version folders."""
    if (own_folder / APP_EXE_NAME).is_file():
        return [own_folder]
    targets = []
    if install_dir().is_dir():
        targets.append(install_dir())
    try:
        for p in sorted(Path(TARGET_DRIVE).iterdir()):
            if p.is_dir() and p.name.startswith(LEGACY_PREFIX):
                targets.append(p)
    except OSError:
        pass
    return targets


def _remove_with_retry(path: Path, attempts: int = 10, delay: float = 0.3):
    """Deletes one file, retrying briefly — Windows can hold a lock for a
    moment after the process using it exits."""
    last_err = None
    for _ in range(attempts):
        try:
            try:
                os.chmod(path, 0o666)        # clear read-only
            except OSError:
                pass
            path.unlink()
            return True, None
        except FileNotFoundError:
            return True, None
        except OSError as e:
            last_err = e
            time.sleep(delay)
    return False, last_err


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
                 yes_text: str = "Yes", no_text: str = "No", danger: bool = True):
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
            no_btn.setDefault(True)
        else:
            yes_btn.setDefault(True)
        btn_row.addWidget(no_btn)
        btn_row.addWidget(yes_btn)
        layout.addLayout(btn_row)

        self.adjustSize()
        center_on_parent(self, parent)


class UninstallerSignals(QObject):
    """Worker thread -> GUI thread messaging (see install.py)."""
    log = pyqtSignal(str, str)
    progress = pyqtSignal(int, int, str)      # value, maximum (0 = busy), text
    uninstall_finished = pyqtSignal(bool)
    ask_yes_no_request = pyqtSignal(str, str, str, str, bool)
    show_error_request = pyqtSignal(str, str)


class UninstallerWindow(QMainWindow):
    def __init__(self, targets, icon_dir: Path):
        super().__init__()
        self.targets = [Path(t) for t in targets]
        self.icon_dir = icon_dir
        self.finished_ok = None          # set when a run ends (used by tests)
        self.kept_data = []

        self.setWindowTitle(f"{APP_NAME} — Uninstall")
        self.resize(640, 560)
        self.setMinimumSize(560, 440)

        icon_path = icon_dir / ICON_FILENAME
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
        logo_path = icon_dir / LOGO_FILENAME
        if logo_path.is_file():
            pixmap = QPixmap(str(logo_path))
            if not pixmap.isNull():
                logo_label = QLabel()
                logo_label.setPixmap(
                    pixmap.scaledToHeight(50, Qt.TransformationMode.SmoothTransformation))
                header_layout.addWidget(logo_label)
        title_label = QLabel(f"{APP_NAME} Uninstall")
        title_label.setStyleSheet("color:white;")
        title_label.setFont(QFont("Segoe UI", 16, QFont.Weight.Bold))
        header_layout.addWidget(title_label)
        header_layout.addStretch(1)
        root_layout.addWidget(header)

        # --- Info line -----------------------------------------------------
        info_container = QWidget()
        info_layout = QVBoxLayout(info_container)
        info_layout.setContentsMargins(20, 15, 20, 5)
        folders = "\n".join(str(t) for t in self.targets)
        info_label = QLabel(f"This will remove:\n{folders}")
        info_label.setFont(QFont("Segoe UI", 10))
        info_layout.addWidget(info_label)

        self.status_label = QLabel("Click Uninstall to begin.")
        self.status_label.setFont(QFont("Segoe UI", 10, QFont.Weight.Bold))
        info_layout.addWidget(self.status_label)
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 1)
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(True)
        info_layout.addWidget(self.progress_bar)
        root_layout.addWidget(info_container)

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
        self.close_btn = QPushButton("Cancel")
        self.close_btn.setMinimumWidth(110)
        self.close_btn.setStyleSheet(BTN_PLAIN_STYLE)
        self.close_btn.clicked.connect(self.close)
        footer_layout.addWidget(self.close_btn)
        self.start_btn = QPushButton("Uninstall")
        self.start_btn.setMinimumWidth(110)
        self.start_btn.setStyleSheet(BTN_DANGER_STYLE)
        self.start_btn.clicked.connect(self.start_uninstall)
        footer_layout.addWidget(self.start_btn)
        root_layout.addWidget(footer)

        # --- Cross-thread plumbing ------------------------------------------
        self.signals = UninstallerSignals()
        self.signals.log.connect(self._append_log)
        self.signals.progress.connect(self._set_progress)
        self.signals.uninstall_finished.connect(self._on_finished)
        self.signals.ask_yes_no_request.connect(self._show_confirm_dialog)
        self.signals.show_error_request.connect(self._show_error_dialog)

        self._response_event = threading.Event()
        self._response_value = None

        center_on_screen(self)

    # -- logging ---------------------------------------------------------------

    def log(self, text: str, tag: str = None):
        self.signals.log.emit(text, tag or "")

    def _append_log(self, text: str, tag: str):
        fmt = QTextCharFormat()
        colors = {"ok": "#0a8a3c", "warn": "#b8860b", "err": "#c0392b"}
        if tag in colors:
            fmt.setForeground(QColor(colors[tag]))
        cursor = self.log_box.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        cursor.setCharFormat(fmt)
        cursor.insertText(text + "\n")
        self.log_box.setTextCursor(cursor)
        self.log_box.ensureCursorVisible()

    def set_progress(self, value: int, maximum: int, text: str):
        self.signals.progress.emit(value, maximum, text)

    def _set_progress(self, value: int, maximum: int, text: str):
        if maximum <= 0:                       # busy: moving bar, no number
            self.progress_bar.setRange(0, 0)
        else:
            self.progress_bar.setRange(0, maximum)
            self.progress_bar.setValue(min(value, maximum))
        if text:
            self.status_label.setText(text)

    # -- dialogs (worker thread asks; GUI thread shows) --------------------------

    def ask_yes_no(self, title, message, yes_text="Yes", no_text="No", danger=True) -> bool:
        self._response_event.clear()
        self.signals.ask_yes_no_request.emit(title, message, yes_text, no_text, danger)
        self._response_event.wait()
        return bool(self._response_value)

    def _show_confirm_dialog(self, title, message, yes_text, no_text, danger):
        dlg = ConfirmDialog(self, title, message, yes_text, no_text, danger)
        self._response_value = (dlg.exec() == QDialog.DialogCode.Accepted)
        self._response_event.set()

    def show_error(self, title: str, message: str):
        self.signals.show_error_request.emit(title, message)

    def _show_error_dialog(self, title: str, message: str):
        QMessageBox.critical(self, title, message)

    # -- uninstall flow -------------------------------------------------------

    def start_uninstall(self):
        if not self.start_btn.isEnabled():
            return                             # already running — ignore extra clicks
        self.start_btn.setEnabled(False)
        self.start_btn.setText("Removing…")
        self.close_btn.setEnabled(False)
        thread = threading.Thread(target=self.run_uninstall, daemon=True)
        thread.start()

    def run_uninstall(self):
        succeeded = False
        try:
            folders = "\n".join(f"  {t}" for t in self.targets)
            if not self.ask_yes_no(
                "Confirm Uninstall",
                f"Remove {APP_NAME} from:\n\n{folders}\n\n"
                "You'll be asked next whether to keep your library.",
                "Uninstall", "Cancel"
            ):
                self.log("Uninstall cancelled.", "warn")
                return

            if is_app_running():
                self.log("KaraokeMax Pro is currently running.", "warn")
                if not self.ask_yes_no(
                    "App Is Running",
                    "KaraokeMax Pro is running. It has to be closed before it can "
                    "be removed.\n\nClose it now?",
                    "Close It", "Cancel", danger=False
                ):
                    self.log("Uninstall cancelled — close the app and try again.", "err")
                    return
                close_app()
                if is_app_running():
                    self.log("KaraokeMax Pro is still running — close it and try again.", "err")
                    self.show_error("Uninstall Error",
                                    "KaraokeMax Pro is still running. Close it fully, then try again.")
                    return

            keep = False
            if any(has_data(t) for t in self.targets):
                keep = self.ask_yes_no(
                    "Keep Your Database Files?",
                    "Keep your library and database files?\n\n"
                    "  • Yes — your song library, singer history, saved queue,\n"
                    "    venues, sign-in and settings are kept, so installing\n"
                    "    KaraokeMax Pro again picks them straight back up.\n"
                    "  • No — everything is removed.",
                    "Yes, Keep", "No, Remove All", danger=False
                )
                if not keep:
                    keep = not self.ask_yes_no(
                        "Remove Everything?",
                        "This permanently deletes your library, singer history, "
                        "saved queue, venues, sign-in and settings.\n\nAre you sure?",
                        "Yes, Delete", "No, Keep It", danger=True
                    )
                self.log(f"Database files: {'keep' if keep else 'remove'}",
                         "ok" if keep else "warn")

            self.set_progress(0, 0, "Removing shortcut, firewall rules and settings…")
            self.remove_shortcut()
            self.remove_firewall_rules()
            self.remove_run_as_admin()

            try:
                os.chdir(os.environ.get("TEMP", str(Path.home())))
            except OSError:
                pass

            all_ok = True
            for t in self.targets:
                keep_here = keep and has_data(t)
                if not self._remove_folder(t, keep_here):
                    all_ok = False
                if keep_here:
                    self.kept_data.append(t / DATA_DIR_NAME)
            refresh_shell_icon_cache()

            self.set_progress(1, 1, "Uninstall complete." if all_ok
                              else "Uninstall finished — some files were left (see below).")
            if all_ok:
                self.log("\nUninstall complete.", "ok")
            else:
                self.log("\nUninstall finished, but some files could not be removed "
                         "(see above). They're safe to delete by hand.", "warn")
            for d in self.kept_data:
                self.log(f"Your library and settings are kept in:\n  {d}", "ok")
            if self.kept_data:
                self.log("Installing KaraokeMax Pro again will use them automatically.", "ok")
            succeeded = True
        except Exception as e:
            self.log(f"\nUNEXPECTED ERROR: {e}", "err")
            self.log(traceback.format_exc(), "err")
        finally:
            if not succeeded:
                self.set_progress(0, 1, "Uninstall did not finish — see the log.")
            self.finished_ok = succeeded
            self.schedule_self_delete()
            self.signals.uninstall_finished.emit(succeeded)

    def _on_finished(self, succeeded: bool):
        try:
            self.start_btn.clicked.disconnect()
        except TypeError:
            pass
        self.start_btn.setEnabled(True)
        self.close_btn.setEnabled(not succeeded)
        if succeeded:
            self.start_btn.setText("Done")
            self.start_btn.clicked.connect(self.close)
        else:
            self.start_btn.setText("Uninstall")
            self.start_btn.clicked.connect(self.start_uninstall)
            if self.status_label.text().startswith("Removing"):
                self.status_label.setText("Cancelled.")

    # -- Windows settings -------------------------------------------------------

    def remove_shortcut(self):
        self.log("Removing desktop shortcut…")
        found = remove_app_shortcuts()
        for ok, path in found:
            self.log(f"  {'Removed' if ok else 'Could not remove'}: {path}", "ok" if ok else "warn")
        if not found:
            self.log("  No desktop shortcut found.")

    def remove_firewall_rules(self):
        self.log("Removing firewall rules…")
        remove_app_firewall_rules()
        self.log("  Firewall rules removed.", "ok")

    def remove_run_as_admin(self):
        self.log("Removing run-as-administrator setting…")
        if winreg is None:
            self.log("  Skipped — not running on Windows.", "warn")
            return
        n = remove_run_as_admin_entries()
        self.log(f"  Removed {n} setting(s)." if n else "  No run-as-administrator setting found.",
                 "ok" if n else None)

    # -- files ----------------------------------------------------------------

    def _remove_folder(self, folder: Path, keep_data: bool) -> bool:
        """Removes the folder, or everything in it except assets\\ when
        keeping the database files. Returns False if anything was left."""
        self.log(f"Removing: {folder}" + ("  (keeping assets\\)" if keep_data else ""))
        self.set_progress(0, 0, f"Finding files in {folder}…")
        own_exe = Path(sys.executable).resolve()
        data_dir = (folder / DATA_DIR_NAME).resolve()

        def skipped(p: Path) -> bool:
            if keep_data:
                try:
                    p.resolve().relative_to(data_dir)
                    return True
                except ValueError:
                    pass
            return p.resolve() == own_exe

        # Walk the tree once, skipping assets\\ entirely when keeping it
        # (no per-file path resolving — that made big folders slow to scan).
        files = []
        for dirpath, dirnames, filenames in os.walk(folder):
            if keep_data and Path(dirpath) == folder:
                dirnames[:] = [d for d in dirnames if d.lower() != DATA_DIR_NAME.lower()]
            for name in filenames:
                files.append(Path(dirpath) / name)
        files = [f for f in files if f.name != own_exe.name or f.resolve() != own_exe]

        total, removed, problems = len(files), 0, 0
        last_log = last_ui = 0.0
        self.log(f"  {total} file(s) to remove...")
        self.set_progress(0, max(total, 1), f"Removing files… 0 of {total}")
        for f in files:
            ok, err = _remove_with_retry(f)
            if not ok:
                problems += 1
                self.log(f"  Could not remove {f}: {err}", "warn")
            removed += 1
            now = time.monotonic()
            if now - last_ui > 0.1 or removed == total:
                self.set_progress(removed, max(total, 1), f"Removing files… {removed} of {total}")
                last_ui = now
            if now - last_log > 2.0 or removed == total:
                self.log(f"    ...{removed}/{total} files removed")
                last_log = now

        # Empty folders, deepest first (never assets\ itself when keeping).
        dirs = sorted((d for d in folder.rglob("*") if d.is_dir() and not skipped(d)),
                      key=lambda d: len(d.parts), reverse=True)
        for d in dirs:
            try:
                d.rmdir()
            except OSError:
                pass

        if keep_data:
            self.log("  Program removed; library kept.", "ok")
            return problems == 0

        last = None
        for _ in range(10):
            try:
                folder.rmdir()
                self.log("  Folder removed.", "ok")
                return problems == 0
            except FileNotFoundError:
                return problems == 0
            except OSError as e:
                last = e
                time.sleep(0.3)
        self.log(f"  The folder itself could not be removed ({last}). "
                 "It may be left behind empty — safe to delete by hand.", "warn")
        return False

    def schedule_self_delete(self):
        """Delete this running %TEMP% copy a moment after it exits."""
        own_exe = Path(sys.executable).resolve()
        if not getattr(sys, "frozen", False) or own_exe.name != TEMP_EXE_NAME:
            return
        temp = Path(os.environ.get("TEMP", str(own_exe.parent)))
        batch = (
            "@echo off\n"
            "ping 127.0.0.1 -n 3 > nul\n"
            f'del "{own_exe}"\n'
            f'del "{temp / ICON_FILENAME}" 2>nul\n'
            f'del "{temp / LOGO_FILENAME}" 2>nul\n'
            'del "%~f0"\n'
        )
        batch_path = temp / "kmp_uninstall_cleanup.bat"
        try:
            batch_path.write_text(batch)
            subprocess.Popen(["cmd", "/c", str(batch_path)],
                             creationflags=CREATE_NO_WINDOW | subprocess.DETACHED_PROCESS,
                             close_fds=True)
        except (OSError, ValueError, AttributeError):
            pass


def main():
    if len(sys.argv) > 1:
        # Stage two: running from %TEMP%, folders to remove passed in.
        targets = [Path(a) for a in sys.argv[1:]]
        icon_dir = get_own_folder()
        if not is_admin():
            relaunch_as_admin([str(t) for t in targets])
            sys.exit(0)
        app = QApplication(sys.argv)
        window = UninstallerWindow(targets, icon_dir)
        window.show()
        sys.exit(app.exec())

    # Stage one: running from the zip or from inside the install folder.
    if not is_admin():
        relaunch_as_admin()
        sys.exit(0)

    own_folder = get_own_folder()
    targets = find_targets(own_folder)
    if not targets:
        app = QApplication(sys.argv)
        QMessageBox.information(None, f"{APP_NAME} — Uninstall",
                                f"{APP_NAME} is not installed on this computer.")
        sys.exit(0)

    temp_dir = Path(os.environ["TEMP"])
    temp_copy = temp_dir / TEMP_EXE_NAME
    try:
        shutil.copy2(sys.executable, temp_copy)
    except OSError as e:
        app = QApplication(sys.argv)
        QMessageBox.critical(None, "Uninstall Error", f"Could not prepare the uninstaller: {e}")
        sys.exit(1)

    # Branding next to the %TEMP% copy, so stage two doesn't depend on a
    # folder it's about to delete. Looked for in the install's img\ or the
    # zip's img\ — whichever this copy was run from.
    for img_dir in (own_folder / "img", targets[0] / "img"):
        for filename in (ICON_FILENAME, LOGO_FILENAME):
            src = img_dir / filename
            if src.is_file() and not (temp_dir / filename).exists():
                try:
                    shutil.copy2(src, temp_dir / filename)
                except OSError:
                    pass

    # cwd=%TEMP%: a process whose working directory is inside the folder
    # holds a handle on it, which stops the folder itself being deleted.
    subprocess.Popen([str(temp_copy)] + [str(t) for t in targets], cwd=str(temp_dir))
    sys.exit(0)


if __name__ == "__main__":
    main()
