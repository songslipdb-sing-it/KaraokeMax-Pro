#!/usr/bin/env python3
# KaraokeMax Pro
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

"""
KaraokeMax Pro 
==============
"""

import os
import sys

if getattr(sys, 'frozen', False):
    _bundled_vlc_dir = getattr(sys, '_MEIPASS', os.path.dirname(os.path.abspath(sys.executable)))
    _bundled_libvlc  = os.path.join(_bundled_vlc_dir, 'libvlc.dll')
    _bundled_plugins = os.path.join(_bundled_vlc_dir, 'plugins')
    if os.path.isfile(_bundled_libvlc):
        os.environ['PYTHON_VLC_MODULE_PATH'] = _bundled_vlc_dir
        os.environ['PYTHON_VLC_LIB_PATH']    = _bundled_libvlc
        print(f'[VLC] Forcing bundled libvlc.dll: {_bundled_libvlc}')
    else:
        print(f'[VLC] WARNING: bundled libvlc.dll not found at {_bundled_libvlc} — '
              f'may fall back to a system-installed VLC if present')
    if os.path.isdir(_bundled_plugins):
        os.environ['VLC_PLUGIN_PATH'] = _bundled_plugins
        print(f'[VLC] Forcing bundled plugins dir: {_bundled_plugins}')

# ── Fast start (V2.7) ─────────────────────────────────────────────────────────
# Before V2.7 the splash only appeared after every heavy import (yt_dlp,
# scipy, numpy, VLC) and several helper-program probes had finished, so a DJ
# saw nothing for several seconds and often double- or triple-clicked the
# shortcut, starting two or three copies. Now, before anything heavy loads:
#   1. a Windows named mutex makes sure only ONE copy runs — a second click
#      just brings the copy that is already open (or still loading) forward;
#   2. QApplication and the splash screen are created and shown right away.
APP_VERSION   = "2.9.2"
KMP_VARIANT   = ""            # "yt" = YouTube build, "" = standard build
_EARLY_APP    = None
_EARLY_SPLASH = None
_SINGLE_INSTANCE_HANDLE = None


def _claim_single_instance() -> bool:
    """True if this is the only running copy (always True off Windows)."""
    if sys.platform != 'win32':
        return True
    try:
        import ctypes
        k32 = ctypes.WinDLL('kernel32', use_last_error=True)
        k32.CreateMutexW.restype = ctypes.c_void_p
        name = 'Local\\KaraokeMaxPro_' + (KMP_VARIANT or 'std') + '_SingleInstance'
        h = k32.CreateMutexW(None, False, name)
        if ctypes.get_last_error() == 183:      # ERROR_ALREADY_EXISTS
            return False
        global _SINGLE_INSTANCE_HANDLE
        _SINGLE_INSTANCE_HANDLE = h             # held until the process exits
    except Exception as e:
        print(f'[Startup] Single-instance check skipped: {e}')
    return True


def _bring_existing_window_to_front() -> bool:
    """Raise the main window of the copy that is already running."""
    try:
        import ctypes
        from ctypes import wintypes
        user32 = ctypes.windll.user32
        found = []
        proc_t = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

        def _cb(hwnd, _lp):
            if not user32.IsWindowVisible(hwnd):
                return True
            n = user32.GetWindowTextLengthW(hwnd)
            if n <= 0:
                return True
            buf = ctypes.create_unicode_buffer(n + 1)
            user32.GetWindowTextW(hwnd, buf, n + 1)
            title = buf.value
            if title.startswith('KaraokeMax Pro V') and 'Audience' not in title:
                found.append(hwnd)
                return False
            return True

        user32.EnumWindows(proc_t(_cb), 0)
        if found:
            if user32.IsIconic(found[0]):
                user32.ShowWindow(found[0], 9)   # SW_RESTORE
            user32.SetForegroundWindow(found[0])
            return True
    except Exception:
        pass
    return False


def _splash_img_dir():
    if getattr(sys, 'frozen', False):
        from pathlib import Path as _P
        return _P(getattr(sys, '_MEIPASS', os.path.dirname(sys.executable))) / 'assets' / 'img'
    from pathlib import Path as _P
    return _P(os.path.dirname(os.path.abspath(__file__))) / 'assets' / 'img'


def _make_splash():
    """
    Build and return a QSplashScreen with the app logo, title, tagline and
    a loading message. Only needs PyQt6, so it can be shown before the heavy
    imports below.
    """
    from PyQt6.QtWidgets import QSplashScreen
    from PyQt6.QtGui import QPixmap, QPainter, QColor, QFont, QFontMetrics
    from PyQt6.QtCore import Qt

    # SongSlipDB neon green (matches the web platform palette)
    SSDB_GREEN  = "#02df87"
    SPLASH_BG   = "#080B12"
    SPLASH_W    = 520
    SPLASH_H    = 340

    pm = QPixmap(SPLASH_W, SPLASH_H)
    pm.fill(QColor(SPLASH_BG))

    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)

    y_offset = 30
    img_dir  = _splash_img_dir()

    logo_drawn = False
    for logo_path in [img_dir / "logo.png", img_dir / "logo.jpg",
                      img_dir / "icon.png", img_dir / "icon.ico"]:
        if logo_path.exists():
            logo_pm = QPixmap(str(logo_path))
            if not logo_pm.isNull():
                scaled = logo_pm.scaledToHeight(
                    90, Qt.TransformationMode.SmoothTransformation
                )
                x = (SPLASH_W - scaled.width()) // 2
                p.drawPixmap(x, y_offset, scaled)
                y_offset += scaled.height() + 16
                logo_drawn = True
                break

    if not logo_drawn:
        y_offset += 20

    f_title = QFont("Segoe UI", 26, QFont.Weight.Bold)
    p.setFont(f_title)
    p.setPen(QColor("#e8e8e8"))
    fm = QFontMetrics(f_title)
    title_text = f"KaraokeMax Pro V{APP_VERSION}"
    x = (SPLASH_W - fm.horizontalAdvance(title_text)) // 2
    p.drawText(x, y_offset + fm.ascent(), title_text)
    y_offset += fm.height() + 10

    f_tag = QFont("Segoe UI", 13, QFont.Weight.Normal)
    p.setFont(f_tag)
    p.setPen(QColor(SSDB_GREEN))
    fm2 = QFontMetrics(f_tag)
    tag_text = "SongSlipDB — Visit www.songslipdb.com for more."
    x2 = (SPLASH_W - fm2.horizontalAdvance(tag_text)) // 2
    p.drawText(x2, y_offset + fm2.ascent(), tag_text)
    y_offset += fm2.height() + 4

    donate_text = "Please click donate to keep this project alive!"
    p.setPen(QColor("#f0a500"))
    x3 = (SPLASH_W - fm2.horizontalAdvance(donate_text)) // 2
    p.drawText(x3, y_offset + fm2.ascent(), donate_text)
    y_offset += fm2.height() + 18

    p.setPen(QColor(SSDB_GREEN))
    margin = 60
    p.drawLine(margin, y_offset, SPLASH_W - margin, y_offset)
    y_offset += 16

    f_load = QFont("Segoe UI", 10, QFont.Weight.Normal)
    p.setFont(f_load)
    p.setPen(QColor("#888888"))
    fm3 = QFontMetrics(f_load)
    load_text = "Loading, please wait…"
    x4 = (SPLASH_W - fm3.horizontalAdvance(load_text)) // 2
    p.drawText(x4, y_offset + fm3.ascent(), load_text)

    p.end()

    splash = QSplashScreen(pm, Qt.WindowType.WindowStaysOnTopHint)
    return splash


def _pump_splash():
    """Let the splash repaint between heavy imports (no 'Not responding')."""
    if _EARLY_APP is not None:
        try:
            _EARLY_APP.processEvents()
        except Exception:
            pass


def _early_boot():
    global _EARLY_APP, _EARLY_SPLASH
    if not _claim_single_instance():
        # Already running (or still starting) — raise it and quit quietly.
        _bring_existing_window_to_front()
        sys.exit(0)
    try:
        from PyQt6.QtWidgets import QApplication
        _EARLY_APP = QApplication(sys.argv)
        _EARLY_SPLASH = _make_splash()
        if _EARLY_SPLASH:
            _EARLY_SPLASH.show()
            _EARLY_APP.processEvents()
    except Exception as e:
        print(f'[Startup] Early splash failed: {e}')


if __name__ == "__main__":
    _early_boot()

import vlc
import zipfile
import tempfile
import shutil
import subprocess
import time
import re
from pathlib import Path
from typing import Optional, List, Dict

from PyQt6.QtCore import (
    QObject, pyqtSignal, QTimer, QRunnable, QThreadPool, pyqtSlot
)
_pump_splash()
import numpy as np
_pump_splash()


class _LazyScipySignal:
    """scipy.signal is only needed once a DJ moves an EQ slider, and
    importing it costs about a second at launch. Loaded on first use (and
    warmed up in the background shortly after startup, see
    _warm_up_heavy_modules, so the audio thread never waits on it)."""
    _mod = None

    def __getattr__(self, name):
        if _LazyScipySignal._mod is None:
            from scipy import signal as _sig
            _LazyScipySignal._mod = _sig
        return getattr(_LazyScipySignal._mod, name)


scipy_signal = _LazyScipySignal()


def _warm_up_heavy_modules():
    """Import scipy.signal on a plain background thread once the main window
    is showing, so launch stays fast and the first EQ change never stalls
    the audio thread. Pure import only — no subprocesses, no Qt objects."""
    def _run():
        try:
            scipy_signal.lfilter   # triggers the lazy scipy.signal import
        except Exception:
            pass
    import threading as _th
    _th.Thread(target=_run, name='kmp-warmup', daemon=True).start()

try:
    import sounddevice as sd
    import soundfile as sf
    _pump_splash()
except ImportError:
    print('[KaraokeDeck] ERROR: audio engine (sounddevice/soundfile) not available')
    sys.exit(1)

# =============================================================================
#  Log Capture — intercepts all print() and stderr so errors are viewable
#  by the end user without needing a console window.
# =============================================================================
import io

class _LogCapture(io.TextIOBase):
    """
    Replaces sys.stdout and sys.stderr so every print() and uncaught
    exception lands in a scrollable in-app log the user can copy and
    email to support. Thread-safe via threading.Lock.
    """
    MAX_LINES = 500

    def __init__(self, original):
        super().__init__()
        self._original  = original
        self._lines     = []
        self._callbacks = []
        self._lock      = __import__('threading').Lock()

    def write(self, s):
        if s and s != '\n':
            from datetime import datetime
            ts   = datetime.now().strftime('%H:%M:%S')
            line = f"[{ts}]  {s.rstrip()}"
            with self._lock:
                self._lines.append(line)
                if len(self._lines) > self.MAX_LINES:
                    self._lines.pop(0)
            for cb in self._callbacks:
                try: cb(line)
                except Exception: pass
        try: self._original.write(s)
        except Exception: pass
        return len(s) if s else 0

    def flush(self):
        try: self._original.flush()
        except Exception: pass

    def get_log(self) -> str:
        with self._lock:
            return '\n'.join(self._lines)

    def register(self, cb):
        self._callbacks.append(cb)


# Install capture immediately at module level so nothing is missed
_log_capture        = _LogCapture(sys.stdout)
sys.stdout          = _log_capture
_orig_stderr        = sys.stderr
sys.stderr          = _log_capture          # funnel stderr into same log
_err_capture        = _log_capture          # alias kept for compatibility

# Set by main() once the QMainWindow exists, so the exception hook can
# attempt a graceful deck.cleanup() before exiting.
_main_window_ref = None


def _global_excepthook(exc_type, exc_value, exc_tb):
    import traceback
    tb_text = ''.join(traceback.format_exception(exc_type, exc_value, exc_tb))
    print(f'[FATAL] Uncaught exception:\n{tb_text}')

    try:
        win = _main_window_ref
        if win is not None and hasattr(win, 'deck'):
            win.deck.cleanup()
    except Exception as cleanup_err:
        print(f'[FATAL] Cleanup during crash handling failed: {cleanup_err}')

    try:
        from PyQt6.QtWidgets import QApplication, QMessageBox
        app = QApplication.instance()
        if app is not None:
            box = QMessageBox()
            box.setWindowTitle("KaraokeMax Pro — Unexpected Error")
            box.setIcon(QMessageBox.Icon.Critical)
            box.setText(
                "KaraokeMax Pro hit an unexpected error and needs to close.\n\n"
                f"{exc_type.__name__}: {exc_value}\n\n"
                "Your queue and playback position were saved automatically "
                "and will be offered for recovery next time you launch."
            )
            box.setStandardButtons(QMessageBox.StandardButton.Ok)
            box.exec()
    except Exception as dialog_err:
        print(f'[FATAL] Could not show crash dialog: {dialog_err}')

    sys.exit(1)


sys.excepthook = _global_excepthook

# =============================================================================
# UTILITY FUNCTIONS
# =============================================================================

def find_ffmpeg() -> Optional[str]:
    """Find FFmpeg executable (PyInstaller _internal safe)"""

    if getattr(sys, 'frozen', False):
        base = os.path.join(os.path.dirname(sys.executable), '_internal')
    else:
        base = os.path.dirname(os.path.abspath(__file__))

    locations = [
        os.path.join(base, 'ffmpeg.exe'),                 # PRIMARY
        os.path.join(base, 'ffmpeg', 'ffmpeg.exe'),
        'ffmpeg.exe',
        'ffmpeg',
        r'C:\ffmpeg\bin\ffmpeg.exe',
        r'C:\Program Files\ffmpeg\bin\ffmpeg.exe',
    ]

    for loc in locations:
        try:
            if not os.path.exists(loc):
                continue

            creationflags = subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
            env = os.environ.copy()
            env['PATH'] = base + os.pathsep + env.get('PATH', '')

            result = subprocess.run(
                [loc, '-version'],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=5,
                cwd=base,
                env=env,
                creationflags=creationflags
            )

            if result.returncode == 0:
                return loc

        except Exception:
            pass

    return None


def check_ffmpeg_has_rubberband(ffmpeg_path: str) -> bool:
    """Check if FFmpeg has rubberband filter support"""
    try:
        creationflags = subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
        result = subprocess.run(
            [ffmpeg_path, '-filters'],
            capture_output=True,
            timeout=10,
            creationflags=creationflags
        )
        output = result.stdout.decode('utf-8', errors='ignore')
        has_rubberband = 'rubberband' in output
        print(f'[FFmpeg] Rubberband filter: {"YES" if has_rubberband else "NO"}')
        return has_rubberband
    except Exception as e:
        print(f'[FFmpeg] Error checking filters: {e}')
        return False


def detect_key_from_filename(filepath: str) -> int:
    """
    Detect key change from filename patterns.
    Supported patterns:
    - "Song Name +3.mp3" or "Song Name -2.mp3" (space + number at end)
    - "Song Name (+3).mp3" (in parentheses)
    - "Song Name [+3].mp3" (in brackets)
    - "Song_key+2.mp3" or "Song-pitch-3.mp3" (with key/pitch prefix)
    Does NOT match track numbers like "TU207-02" or "Track-03"
    Returns: int (-12 to +12) or 0 if not detected
    """
    name = os.path.splitext(os.path.basename(filepath))[0]

    match = re.search(r'\s([+-]\d{1,2})$', name)
    if match:
        key = int(match.group(1))
        if -12 <= key <= 12:
            return key

    match = re.search(r'\(([+-]\d{1,2})\)', name)
    if match:
        key = int(match.group(1))
        if -12 <= key <= 12:
            return key

    match = re.search(r'\[([+-]\d{1,2})\]', name)
    if match:
        key = int(match.group(1))
        if -12 <= key <= 12:
            return key

    match = re.search(r'[_\-](?:key|pitch)([+-]?\d{1,2})', name, re.IGNORECASE)
    if match:
        key_str = match.group(1)
        key = int(key_str) if key_str.startswith(('+', '-')) else int(key_str)
        if -12 <= key <= 12:
            return key

    return 0


# =============================================================================
# PITCH PROCESSING WORKER (QRunnable for QThreadPool)
# =============================================================================

class PitchWorkerSignals(QObject):
    """Signals for communicating from worker thread to main thread"""
    started   = pyqtSignal(int)
    completed = pyqtSignal(int, object)
    failed    = pyqtSignal(int, str)
    progress  = pyqtSignal(int, int)


class PitchWorker(QRunnable):
    """
    Worker that processes pitch shift in background thread.

    """

    def __init__(self, ffmpeg_path: str, audio_path: str, semitones: int,
                 sample_rate: int, channels: int, temp_dir: str,
                 has_rubberband: bool = False):
        super().__init__()
        self.setAutoDelete(False)

        self.ffmpeg_path    = ffmpeg_path
        self.audio_path     = audio_path
        self.semitones      = semitones
        self.sample_rate    = sample_rate
        self.channels       = channels
        self.temp_dir       = temp_dir
        self.has_rubberband = has_rubberband
        self.signals        = PitchWorkerSignals()
        self._cancelled     = False

    def cancel(self):
        self._cancelled = True

    @pyqtSlot()
    def run(self):
        if self._cancelled:
            return

        try:
            self.signals.started.emit(self.semitones)
            start_time = time.time()

            pitch_ratio = 2 ** (self.semitones / 12.0)

            output_path = os.path.join(
                self.temp_dir,
                f'pitch_{self.semitones:+d}.wav'
            )

            if os.path.exists(output_path):
                try:
                    os.remove(output_path)
                except Exception:
                    pass

            if self._cancelled:
                return

            # ── Build the FFmpeg filter chain ─────────────────────────────────
            #
            # PREFERRED: rubberband — pitch only, tempo/duration unchanged.
            #   rubberband=pitch=RATIO:pitchq=speed  (speed mode is faster)
            #
            # FALLBACK: asetrate + aresample + atempo chain.
            #   asetrate(new_rate)  — changes pitch AND speed (duration shifts)
            #   aresample(orig)     — restores the sample rate
            #   atempo(1/ratio)     — stretches/compresses time back to the
            #                         original duration so tempo is preserved.
            #   atempo range [0.5, 2.0]; ±12 semitones = ratio 0.5 / 2.0 exactly,
            #   both within the supported range.
            #
            # Both paths produce output whose frame count matches the source,
            # keeping the VLC CDG video in perfect sync at all key settings.

            if self.has_rubberband:
                filter_chain = f'rubberband=pitch={pitch_ratio:.8f}:pitchq=speed'
                print(f'[PitchWorker] Key {self.semitones:+d}: rubberband filter')
            else:
                new_rate   = int(self.sample_rate * pitch_ratio)
                tempo_comp = max(0.5, min(2.0, 1.0 / pitch_ratio))
                filter_chain = (
                    f'asetrate={new_rate},'
                    f'aresample={self.sample_rate},'
                    f'atempo={tempo_comp:.8f}'
                )
                print(f'[PitchWorker] Key {self.semitones:+d}: asetrate+atempo fallback')

            cmd = [
                self.ffmpeg_path,
                '-y',
                '-i', self.audio_path,
                '-af', filter_chain,
                '-ac', str(self.channels),
                '-c:a', 'pcm_s16le',
                '-f', 'wav',
                output_path
            ]

            creationflags = 0
            if os.name == 'nt':
                creationflags = (
                    subprocess.CREATE_NO_WINDOW |
                    subprocess.IDLE_PRIORITY_CLASS   # lowest possible — audio
                                                      # callback and main thread
                                                      # always preempt FFmpeg.
                                                      # BELOW_NORMAL_PRIORITY_CLASS
                                                      # is not low enough when
                                                      # rubberband saturates cores.
                )

            if getattr(sys, 'frozen', False):
                internal_root = sys._MEIPASS
            else:
                internal_root = os.getcwd()

            env = os.environ.copy()
            env['PATH'] = internal_root + os.pathsep + env.get('PATH', '')

            process = subprocess.Popen(
                cmd,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                cwd=internal_root,
                env=env,
                creationflags=creationflags
            )

            poll_count = 0
            while process.poll() is None:
                if self._cancelled:
                    # kill() calls Windows TerminateProcess — immediate.
                    # Do NOT call wait() here; returning straight away frees
                    # the QThreadPool slot so the next worker starts instantly.
                    try:
                        process.kill()
                    except Exception:
                        pass
                    print(f'[PitchWorker] Key {self.semitones:+d} killed — cancelled')
                    return
                time.sleep(0.05)
                poll_count += 1
                if poll_count % 200 == 0:
                    print(f'[PitchWorker] Key {self.semitones:+d} still processing ({poll_count * 0.05:.0f}s)...')

            if self._cancelled:
                return

            if process.returncode != 0:
                self.signals.failed.emit(
                    self.semitones,
                    f'FFmpeg error (code {process.returncode})'
                )
                return

            if not os.path.exists(output_path):
                self.signals.failed.emit(self.semitones, 'FFmpeg produced no output file')
                return

            file_size = os.path.getsize(output_path)
            if file_size < 1000:
                self.signals.failed.emit(self.semitones, f'FFmpeg produced empty file ({file_size} bytes)')
                return

            audio_data, _ = sf.read(output_path, dtype='float32', always_2d=True)

            self.signals.completed.emit(self.semitones, audio_data)

        except Exception as e:
            print(f'[PitchWorker] EXCEPTION for key {self.semitones:+d}: {e}')
            import traceback
            traceback.print_exc()
            self.signals.failed.emit(self.semitones, str(e))


# =============================================================================
# PARAMETRIC EQ
# =============================================================================

class ParametricEQ:
    """3-band parametric equalizer (Low shelf, Mid peak, High shelf)"""

    def __init__(self, sample_rate: int = 44100, channels: int = 2):
        self.sample_rate = sample_rate
        self.channels    = channels
        self.low_gain    = 0.0
        self.mid_gain    = 0.0
        self.high_gain   = 0.0

        self.low_state  = [np.zeros(2) for _ in range(channels)]
        self.mid_state  = [np.zeros(2) for _ in range(channels)]
        self.high_state = [np.zeros(2) for _ in range(channels)]

        self._update_coefficients()

    def set_gains(self, low_db: float, mid_db: float, high_db: float):
        self.low_gain  = max(-12.0, min(12.0, low_db))
        self.mid_gain  = max(-12.0, min(12.0, mid_db))
        self.high_gain = max(-12.0, min(12.0, high_db))
        self._update_coefficients()

    def _update_coefficients(self):
        self.low_b,  self.low_a  = self._shelf_coeffs(100,  self.low_gain,  'low')
        self.mid_b,  self.mid_a  = self._peak_coeffs(1000,  self.mid_gain)
        self.high_b, self.high_a = self._shelf_coeffs(8000, self.high_gain, 'high')

    def _shelf_coeffs(self, freq: float, gain_db: float, shelf_type: str):
        if abs(gain_db) < 0.1:
            return np.array([1.0, 0.0, 0.0]), np.array([1.0, 0.0, 0.0])

        A      = 10 ** (gain_db / 40.0)
        w0     = 2.0 * np.pi * freq / self.sample_rate
        cos_w0 = np.cos(w0)
        sin_w0 = np.sin(w0)
        alpha  = sin_w0 / 2.0 * np.sqrt((A + 1.0/A) * (1.0/0.7 - 1.0) + 2.0)
        sqrt_A = np.sqrt(A)

        if shelf_type == 'low':
            b0 = A * ((A + 1) - (A - 1) * cos_w0 + 2 * sqrt_A * alpha)
            b1 = 2 * A * ((A - 1) - (A + 1) * cos_w0)
            b2 = A * ((A + 1) - (A - 1) * cos_w0 - 2 * sqrt_A * alpha)
            a0 = (A + 1) + (A - 1) * cos_w0 + 2 * sqrt_A * alpha
            a1 = -2 * ((A - 1) + (A + 1) * cos_w0)
            a2 = (A + 1) + (A - 1) * cos_w0 - 2 * sqrt_A * alpha
        else:
            b0 = A * ((A + 1) + (A - 1) * cos_w0 + 2 * sqrt_A * alpha)
            b1 = -2 * A * ((A - 1) + (A + 1) * cos_w0)
            b2 = A * ((A + 1) + (A - 1) * cos_w0 - 2 * sqrt_A * alpha)
            a0 = (A + 1) - (A - 1) * cos_w0 + 2 * sqrt_A * alpha
            a1 = 2 * ((A - 1) - (A + 1) * cos_w0)
            a2 = (A + 1) - (A - 1) * cos_w0 - 2 * sqrt_A * alpha

        return np.array([b0/a0, b1/a0, b2/a0]), np.array([1.0, a1/a0, a2/a0])

    def _peak_coeffs(self, freq: float, gain_db: float):
        if abs(gain_db) < 0.1:
            return np.array([1.0, 0.0, 0.0]), np.array([1.0, 0.0, 0.0])

        A      = 10 ** (gain_db / 40.0)
        w0     = 2.0 * np.pi * freq / self.sample_rate
        cos_w0 = np.cos(w0)
        sin_w0 = np.sin(w0)
        alpha  = sin_w0 / 2.0

        b0 = 1.0 + alpha * A
        b1 = -2.0 * cos_w0
        b2 = 1.0 - alpha * A
        a0 = 1.0 + alpha / A
        a1 = -2.0 * cos_w0
        a2 = 1.0 - alpha / A

        return np.array([b0/a0, b1/a0, b2/a0]), np.array([1.0, a1/a0, a2/a0])

    def process(self, audio: np.ndarray) -> np.ndarray:
        if self.low_gain == 0 and self.mid_gain == 0 and self.high_gain == 0:
            return audio

        out = audio.copy()
        for ch in range(min(audio.shape[1], self.channels)):
            if abs(self.low_gain) > 0.1:
                out[:, ch], self.low_state[ch] = scipy_signal.lfilter(
                    self.low_b, self.low_a, out[:, ch], zi=self.low_state[ch])
            if abs(self.mid_gain) > 0.1:
                out[:, ch], self.mid_state[ch] = scipy_signal.lfilter(
                    self.mid_b, self.mid_a, out[:, ch], zi=self.mid_state[ch])
            if abs(self.high_gain) > 0.1:
                out[:, ch], self.high_state[ch] = scipy_signal.lfilter(
                    self.high_b, self.high_a, out[:, ch], zi=self.high_state[ch])

        return out.astype(np.float32)

    def reset(self):
        for ch in range(self.channels):
            self.low_state[ch]  = np.zeros(2)
            self.mid_state[ch]  = np.zeros(2)
            self.high_state[ch] = np.zeros(2)


# =============================================================================
# V2.9.3 LIVE KEY CHANGE (kmp_keyshift.dll - Signalsmith Stretch, MIT licence)
# =============================================================================

import ctypes   # V2.9.3 live key change


def _load_keyshift_lib():
    """Find kmp_keyshift.dll (Windows) / libkmp_keyshift.so next to the
    app, in PyInstaller's _internal folder, or next to this script."""
    names = ['kmp_keyshift.dll'] if sys.platform == 'win32' else ['libkmp_keyshift.so']
    dirs = []
    if getattr(sys, 'frozen', False):
        dirs += [getattr(sys, '_MEIPASS', ''), os.path.dirname(sys.executable),
                 os.path.join(os.path.dirname(sys.executable), '_internal')]
    try:
        dirs.append(os.path.dirname(os.path.abspath(__file__)))
    except Exception:
        pass
    dirs.append(os.getcwd())
    for d in dirs:
        for n in names:
            p = os.path.join(d, n)
            if d and os.path.isfile(p):
                try:
                    lib = ctypes.CDLL(p)
                    vp, fp, i = ctypes.c_void_p, ctypes.POINTER(ctypes.c_float), ctypes.c_int
                    lib.ks_create.restype = vp;  lib.ks_create.argtypes = [i, i]
                    lib.ks_destroy.argtypes = [vp]
                    lib.ks_input_latency.restype = i;  lib.ks_input_latency.argtypes = [vp]
                    lib.ks_output_latency.restype = i; lib.ks_output_latency.argtypes = [vp]
                    lib.ks_reset.argtypes = [vp]
                    lib.ks_set_semitones.argtypes = [vp, ctypes.c_float]
                    lib.ks_seek.argtypes = [vp, fp, i]
                    lib.ks_process.argtypes = [vp, fp, fp, i]
                    print(f'[KeyShift] Live key change library loaded: {p}')
                    return lib
                except Exception as e:
                    print(f'[KeyShift] Could not load {p}: {e}')
    print('[KeyShift] Live key change library not found - using the older key change method')
    return None


_KS_LIB = _load_keyshift_lib()


class LiveKeyShifter:
    """V2.9.3: live key change - pitch only, the song's speed never changes.
    Runs inside the audio callback. Input is read ahead of the playhead by
    the library's latency, so the shifted sound lines up exactly with the
    playhead and the lyrics stay in sync. Turning the key on or off
    crossfades over one block, so there is no click."""

    def __init__(self, sample_rate: int):
        self._lib = _KS_LIB
        self._h = self._lib.ks_create(2, int(sample_rate))
        self._in_lat = int(self._lib.ks_input_latency(self._h))
        self._out_lat = int(self._lib.ks_output_latency(self._h))
        self.latency = self._in_lat + self._out_lat
        self._key = 0
        self._primed_at = None   # playhead frame expected next (None = must prime)
        self._active = False     # last block came out of the shifter
        self._out = np.zeros((2, 0), dtype=np.float32)

    @staticmethod
    def available() -> bool:
        return _KS_LIB is not None

    def close(self):
        h, self._h = self._h, None
        if h:
            try:
                self._lib.ks_destroy(h)
            except Exception:
                pass

    def __del__(self):
        self.close()

    def invalidate(self):
        """Call after any jump in the song (seek, sync nudge)."""
        self._primed_at = None

    @staticmethod
    def _read_planar(audio, start, n):
        out = np.zeros((2, n), dtype=np.float32)
        total = audio.shape[0]
        a, b = max(0, start), min(total, start + n)
        if b > a:
            seg = audio[a:b]
            if seg.ndim == 1:
                out[0, a - start:b - start] = seg
                out[1, a - start:b - start] = seg
            else:
                out[0, a - start:b - start] = seg[:, 0]
                out[1, a - start:b - start] = seg[:, 1] if seg.shape[1] > 1 else seg[:, 0]
        return out

    @staticmethod
    def _ptr(a):
        return a.ctypes.data_as(ctypes.POINTER(ctypes.c_float))

    def _shift(self, audio, playhead, n):
        P = playhead + self._out_lat               # processing time
        if self._primed_at != playhead:
            self._lib.ks_reset(self._h)
            self._lib.ks_set_semitones(self._h, float(self._key))
            pre_len = 2 * self.latency
            pre = self._read_planar(audio, P + self._in_lat - pre_len, pre_len)
            self._lib.ks_seek(self._h, self._ptr(pre), pre_len)
        src = self._read_planar(audio, P + self._in_lat, n)
        dst = np.empty((2, n), dtype=np.float32)
        self._lib.ks_process(self._h, self._ptr(src), self._ptr(dst), n)
        self._primed_at = playhead + n
        return np.ascontiguousarray(dst.T)

    def process(self, audio, playhead: int, dry: np.ndarray, key: int) -> np.ndarray:
        """dry = the unshifted stereo block for [playhead, playhead+n).
        Returns the block to play (same length)."""
        n = dry.shape[0]
        if n <= 0:
            return dry
        if key != self._key:
            self._key = key
            if key != 0 and self._primed_at is not None:
                self._lib.ks_set_semitones(self._h, float(key))
        if key == 0 and not self._active:
            self._primed_at = None
            return dry
        if key == 0:
            # turning off: let the shifter's last block fade out at its old key
            wet = self._shift(audio, playhead, n)
            ramp = np.linspace(0.0, 1.0, n, dtype=np.float32)[:, None]
            self._active = False
            self._primed_at = None
            return wet * (1 - ramp) + dry * ramp
        wet = self._shift(audio, playhead, n)
        if self._active:
            return wet
        self._active = True                         # turning on: dry -> wet
        ramp = np.linspace(0.0, 1.0, n, dtype=np.float32)[:, None]
        return dry * (1 - ramp) + wet * ramp


# =============================================================================
# MAIN KARAOKE DECK CLASS
# =============================================================================

class KaraokeDeck(QObject):
    """
    Main karaoke playback engine with pitch shifting and CDG video support.
    """

    position_changed   = pyqtSignal(int)
    duration_changed   = pyqtSignal(int)
    playback_finished  = pyqtSignal()
    state_changed      = pyqtSignal(str)
    pitch_processing   = pyqtSignal(bool)
    key_changed        = pyqtSignal(int)
    audio_device_error = pyqtSignal(str)

    def __init__(self):
        super().__init__()

        self._ffmpeg_path = find_ffmpeg()
        if self._ffmpeg_path:
            print(f'[KaraokeDeck] FFmpeg found: {self._ffmpeg_path}')
            self._has_rubberband = check_ffmpeg_has_rubberband(self._ffmpeg_path)
        else:
            print('[KaraokeDeck] WARNING: FFmpeg not found - pitch shifting disabled')
            self._has_rubberband = False

        self._thread_pool = QThreadPool.globalInstance()
        self._thread_pool.setMaxThreadCount(2)
        print(f'[KaraokeDeck] Thread pool: max {self._thread_pool.maxThreadCount()} threads')

        self._original_audio:      Optional[np.ndarray] = None
        self._original_audio_path: str                  = ''
        self._playback_audio:      Optional[np.ndarray] = None
        self._sample_rate:         int                  = 44100
        self._channels:            int                  = 2
        self._current_frame:       int                  = 0
        self._sync_ms:             int                  = 0     # V2.9.2: + = lyrics later
        self._total_frames:        int                  = 0

        self._pitch_cache:    Dict[int, np.ndarray] = {}
        self._pitch_temp_dir: Optional[str]         = None
        self._active_workers: Dict[int, PitchWorker] = {}
        self._pending_keys:   List[int]              = []
        self._processing_keys: set                   = set()

        self._current_key:         int  = 0
        self._target_key:          int  = 0
        self._initial_key:         int  = 0
        self._applying_initial_key: bool = False

        # Debounce timer — key change only fires FFmpeg after the user stops
        # clicking for 300ms. Rapid clicks update the display instantly but
        # only the final resting value actually starts FFmpeg processing.
        self._key_debounce_timer = QTimer()
        self._key_debounce_timer.setSingleShot(True)
        self._key_debounce_timer.setInterval(300)
        self._key_debounce_timer.timeout.connect(self._on_key_debounce_fired)
        self._debounced_key = 0

        self._equalizer: Optional[ParametricEQ] = None

        # V2.9.3: live key change. When kmp_keyshift.dll is present the key
        # is shifted inside the audio stream (instant, speed unchanged) and
        # the older FFmpeg render method is not used at all.
        self._live_ok      = LiveKeyShifter.available()
        self._key_shifter: Optional[LiveKeyShifter] = None
        self._live_key     = 0

        
        self._stream:      Optional[sd.OutputStream] = None
        self._stop_event   = False
        self._pause_event  = False
        self._block_size   = 2048

        # ── Audio device disconnect/failure detection ──────────────────────
        
        self._stream_stop_intentional = True

        self._last_device_poll_ok = True
        self._device_poll_timer   = QTimer()
        self._device_poll_timer.setInterval(5000)
        self._device_poll_timer.timeout.connect(self._poll_audio_devices)
        self._device_poll_timer.start()

        self._video_instance = vlc.Instance(['--no-xlib', '--no-audio', '--quiet', '--avcodec-hw=none'])
        self._video_players: Dict[int, vlc.MediaPlayer] = {}
        self._current_video_media = None

        self.is_playing   = False
        self.is_paused    = False
        self.position     = 0
        self.duration     = 0
        self.volume       = 80
        self.speed        = 1.0
        self.eq_low       = 0
        self.eq_mid       = 0
        self.eq_high      = 0
        self.filepath     = ''
        self.current_file = None
        self.temp_dir     = None
        self.is_loaded    = False
        self.cue_list:    List[dict] = []

        self._position_timer = QTimer()
        self._position_timer.timeout.connect(self._update_position)
        self._position_timer.setInterval(100)

        # ── V2.7 ──────────────────────────────────────────────────────────
        self._gain              = 1.0    # click-free ramp gain (audio thread)
        self._end_ratio         = 1.0    # < 1.0 when trailing silence is cut
        self._tail_fade_frames  = 0
        self._first_sound_frame = 0
        self._last_sound_frame  = -1
        self.peak_l             = 0.0    # output peaks for the VU meter
        self.peak_r             = 0.0
        self.waveform           = None   # song overview envelope (numpy)
        self.silence_end        = True   # stop at long trailing silence
        self.auto_cue_enabled   = False  # skip a long silent intro

        print('[KaraokeDeck] Initialized')

    # =========================================================================
    # PITCH PROCESSING
    # =========================================================================

    def _ensure_pitch_temp_dir(self):
        if not self._pitch_temp_dir or not os.path.exists(self._pitch_temp_dir):
            self._pitch_temp_dir = tempfile.mkdtemp(prefix='karaoke_pitch_')
            print(f'[KaraokeDeck] Pitch temp dir: {self._pitch_temp_dir}')

    def _start_pitch_processing(self, semitones: int):
        if not self._ffmpeg_path:
            return
        if not self._original_audio_path:
            return
        if semitones in self._pitch_cache:
            return
        if semitones in self._processing_keys:
            return

        self._ensure_pitch_temp_dir()

        worker = PitchWorker(
            ffmpeg_path=self._ffmpeg_path,
            audio_path=self._original_audio_path,
            semitones=semitones,
            sample_rate=self._sample_rate,
            channels=self._channels,
            temp_dir=self._pitch_temp_dir,
            has_rubberband=self._has_rubberband
        )

        worker.signals.started.connect(self._on_worker_started)
        worker.signals.completed.connect(self._on_worker_completed)
        worker.signals.failed.connect(self._on_worker_failed)

        self._active_workers[semitones] = worker
        self._processing_keys.add(semitones)

        self._thread_pool.start(worker)

    @pyqtSlot(int)
    def _on_worker_started(self, semitones: int):
        pass

    @pyqtSlot(int, object)
    def _on_worker_completed(self, semitones: int, audio_data):
        self._pitch_cache[semitones] = audio_data

        self._processing_keys.discard(semitones)
        if semitones in self._active_workers:
            del self._active_workers[semitones]

        # Primary path: this is the key the user is waiting for
        if semitones == self._target_key and semitones != self._current_key:
            self._switch_to_key(semitones)
            self.pitch_processing.emit(False)
            if semitones == self._initial_key:
                self._applying_initial_key = False

        # Secondary path: initial key arrived but target may have changed
        elif semitones == self._initial_key and semitones != self._current_key:
            if self._current_key == 0:
                self._target_key = semitones
                self._switch_to_key(semitones)
                self.pitch_processing.emit(False)
                self._applying_initial_key = False

        # Always try to start the next queued key (e.g. precache neighbours)
        self._process_next_pending()

    @pyqtSlot(int, str)
    def _on_worker_failed(self, semitones: int, error: str):
        self._processing_keys.discard(semitones)
        if semitones in self._active_workers:
            del self._active_workers[semitones]

        if semitones == self._target_key:
            self.pitch_processing.emit(False)

        self._process_next_pending()

    def _process_next_pending(self):
        # With maxThreadCount=1 there can only ever be one active worker.
        # Don't start another if one is already running.
        if len(self._processing_keys) >= self._thread_pool.maxThreadCount():
            return

        while self._pending_keys:
            semitones = self._pending_keys.pop(0)
            if semitones in self._pitch_cache:
                # Already done — skip and try next
                continue
            if semitones in self._processing_keys:
                # Already running — skip
                continue
            # Good — start it
            self._start_pitch_processing(semitones)
            return

    def _switch_to_key(self, semitones: int):
        if semitones not in self._pitch_cache:
            return

        new_audio = self._pitch_cache[semitones]

        if self._total_frames > 0:
            ratio = self._current_frame / self._total_frames
        else:
            ratio = 0

        new_total = len(new_audio)
        new_frame = int(ratio * new_total)

        self._playback_audio = new_audio
        self._total_frames   = new_total
        self._current_frame  = max(0, min(new_frame, new_total - 1))
        self._current_key    = semitones

        # Always emit — the UI pre-emitted the target key at load time,
        # but this confirms the audio buffer is now actually shifted.
        self.key_changed.emit(semitones)

    def _queue_precache_keys(self, priority_key: int = 0):
        self._pending_keys.clear()

        # Priority key (pre-set from the slip) goes first so it gets a
        # worker slot before anything else.
        if priority_key != 0 and priority_key not in self._pitch_cache:
            self._pending_keys.append(priority_key)

        # The four keys hosts reach for most often — always precached.
        popular = [1, -1, 2, -2]
        for k in popular:
            if k != 0 and k not in self._pitch_cache and k not in self._pending_keys:
                self._pending_keys.append(k)

        # Neighbours ±3 only — ±4 and ±5 take too long under rubberband
        # and bog down the CPU during playback.  They are only precached
        # if explicitly requested via priority_key (preset on the slip).
        for offset in [3, -3]:
            if offset not in self._pitch_cache and offset not in self._pending_keys:
                self._pending_keys.append(offset)

    # =========================================================================
    # AUDIO CALLBACK
    # =========================================================================

    def _audio_callback(self, outdata: np.ndarray, frames: int, time_info, status):
        try:
            if self._stop_event:
                outdata.fill(0)
                self.peak_l = self.peak_r = 0.0
                return

            # V2.7: on Pause, play one last block that ramps down to silence
            # instead of cutting straight to zero (that cut is the "click").
            fading_out = False
            if self._pause_event:
                if self._gain <= 0.0:
                    outdata.fill(0)
                    self.peak_l = self.peak_r = 0.0
                    return
                fading_out = True

            audio = self._playback_audio
            if audio is None:
                outdata.fill(0)
                return

            total   = self._total_frames
            current = self._current_frame
            # V2.7: when a long silent tail was found, the song ends at
            # _end_ratio of its length (with a short fade) instead of
            # playing the silence out.
            end = total
            if self._end_ratio < 1.0:
                end = max(1, min(total, int(total * self._end_ratio)))

            remaining = end - current
            if remaining <= 0:
                outdata.fill(0)
                self.peak_l = self.peak_r = 0.0
                if fading_out:
                    self._gain = 0.0
                else:
                    self._stop_event = True
                    QTimer.singleShot(0, self._on_playback_finished)
                return

            n     = min(frames, remaining)
            chunk = audio[current:current + n].copy()

            if len(chunk.shape) == 1:
                chunk = np.column_stack([chunk, chunk])
            elif chunk.shape[1] == 1:
                chunk = np.column_stack([chunk[:, 0], chunk[:, 0]])

            # V2.9.3: live key change (pitch only, lyrics stay in sync)
            ks = self._key_shifter
            if ks is not None and (self._live_key or ks._active):
                try:
                    chunk = ks.process(audio, current, chunk, self._live_key)
                except Exception as e:
                    self._key_shifter = None
                    print(f'[KeyShift] Live key change stopped: {e}')

            if self._equalizer:
                chunk = self._equalizer.process(chunk)

            # Fade over the last moments before an early (silence) stop.
            tf = self._tail_fade_frames
            if end < total and tf > 0 and (end - current) < (tf + n):
                pos = np.arange(current, current + n, dtype=np.float32)
                chunk = chunk * np.clip((end - pos) / float(tf), 0.0, 1.0)[:, None]

            # Click-free ramp after play / resume / seek, and into pause.
            g0 = self._gain
            g1 = 0.0 if fading_out else 1.0
            if g0 != 1.0 or g1 != 1.0:
                chunk = chunk * np.linspace(g0, g1, n, dtype=np.float32)[:, None]
            self._gain = g1

            chunk = np.clip(chunk * (self.volume / 100.0), -1.0, 1.0)

            if n:
                pk = np.abs(chunk).max(axis=0)
                self.peak_l = float(pk[0])
                self.peak_r = float(pk[1]) if pk.shape[0] > 1 else float(pk[0])

            if chunk.shape[0] < frames:
                pad = np.zeros((frames, 2), dtype=np.float32)
                pad[:chunk.shape[0]] = chunk
                chunk = pad

            outdata[:] = chunk.astype(np.float32)
            self._current_frame = current + n

        except Exception:
            outdata.fill(0)

    def _on_playback_finished(self):
        self.is_playing = False
        self.is_paused  = False
        self._position_timer.stop()
        self.state_changed.emit('stopped')
        self.playback_finished.emit()

    # =========================================================================
    # AUDIO DEVICE DISCONNECT / FAILURE DETECTION
    # =========================================================================

    def _on_stream_finished(self):
        """
        CLASS: KaraokeDeck

        
        """
        if not self._stream_stop_intentional and (self.is_playing or self.is_paused):
            print(
                '[KaraokeDeck] Output stream ended unexpectedly — likely a '
                'disconnected or disabled audio device'
            )
            self.audio_device_error.emit(
                'The audio output device was disconnected or became '
                'unavailable during playback.\n\nPlease reconnect your '
                'speakers/audio interface, then press Play to resume.'
            )

    def _poll_audio_devices(self):
        """
        CLASS: KaraokeDeck

        
        """
        try:
            devices    = sd.query_devices()
            has_output = any(
                (d.get('max_output_channels', 0) or 0) > 0 for d in devices
            )
            if not has_output:
                raise RuntimeError('No output-capable audio devices found')

            if not self._last_device_poll_ok:
                self._last_device_poll_ok = True
                print('[KaraokeDeck] Audio subsystem recovered')

        except Exception as e:
            if self._last_device_poll_ok:
                self._last_device_poll_ok = False
                print(f'[KaraokeDeck] Audio subsystem check failed: {e}')
                self.audio_device_error.emit(
                    'No audio output device could be found.\n\nPlease check '
                    'that your speakers/audio interface are connected and '
                    'enabled in Windows Sound settings.'
                )

    # =========================================================================
    # FILE LOADING
    # =========================================================================

    def load_file(self, filepath: str, initial_key: int = None) -> bool:
        try:
            self.stop()

            self.filepath     = filepath
            self.current_file = filepath
            self.is_loaded    = False

            if not os.path.exists(filepath):
                print(f'[KaraokeDeck] File not found: {filepath}')
                return False

            if initial_key is not None:
                self._initial_key = max(-12, min(12, int(initial_key)))
            else:
                self._initial_key = detect_key_from_filename(filepath)
                if self._initial_key != 0:
                    print(f'[KaraokeDeck] Detected key from filename: {self._initial_key:+d}')

            for worker in self._active_workers.values():
                worker.cancel()
            self._active_workers.clear()
            self._processing_keys.clear()
            self._pending_keys.clear()

            self._cleanup_temp_dirs()
            self._pitch_cache.clear()

            self._current_key = 0
            self._target_key  = self._initial_key

            ext = Path(filepath).suffix.lower()
            if ext == '.zip':
                ok = self._load_zip(filepath)
            elif ext == '.cdg':
                ok = self._load_cdg(filepath)
            elif ext in ['.mp3', '.wav', '.ogg', '.m4a', '.flac', '.aac']:
                ok = self._load_audio(filepath)
            else:
                print(f'[KaraokeDeck] Unsupported format: {ext}')
                return False

            if ok:
                self.is_loaded = True

                self._equalizer = ParametricEQ(self._sample_rate, self._channels)
                self._equalizer.set_gains(                 # V2.7: keep the EQ the sliders show
                    max(-12, min(12, int(getattr(self, 'eq_low', 0) or 0))),
                    max(-12, min(12, int(getattr(self, 'eq_mid', 0) or 0))),
                    max(-12, min(12, int(getattr(self, 'eq_high', 0) or 0))))

                self._playback_audio = self._original_audio
                self._total_frames   = len(self._original_audio) if self._original_audio is not None else 0

                self._pitch_cache[0] = self._original_audio

                # ── V2.7: end-of-song silence + auto-cue ──────────────────
                sr = max(1, self._sample_rate)
                self._end_ratio        = 1.0
                self._tail_fade_frames = int(1.5 * sr)
                if (self.silence_end and self._last_sound_frame >= 0
                        and self._total_frames > 0):
                    tail = self._total_frames - 1 - self._last_sound_frame
                    if tail > int(3.0 * sr):
                        stop_at = self._last_sound_frame + int(1.0 * sr)
                        self._end_ratio = min(1.0, stop_at / float(self._total_frames))
                        print(f'[KaraokeDeck] {tail / sr:.1f}s of silence at the end — '
                              f'song will stop {(1 - self._end_ratio) * self.duration / 1000:.1f}s early')
                if self.auto_cue_enabled and self._first_sound_frame > int(1.5 * sr):
                    self._current_frame = max(0, self._first_sound_frame - int(0.5 * sr))
                    self.position = int(self._current_frame / sr * 1000)
                    print(f'[KaraokeDeck] Auto-cue: starting at {self.position / 1000:.1f}s')

                if self._live_ok:
                    # V2.9.3: live key change - no FFmpeg renders, no waiting
                    old = self._key_shifter
                    self._key_shifter = None
                    if old is not None:
                        old.close()
                    try:
                        self._key_shifter = LiveKeyShifter(self._sample_rate)
                    except Exception as e:
                        print(f'[KeyShift] Could not start live key change: {e}')
                        self._live_ok = False
                if self._key_shifter is not None:
                    self._live_key    = self._initial_key
                    self._current_key = self._initial_key
                    self._target_key  = self._initial_key
                    self._applying_initial_key = False
                    if self._initial_key != 0:
                        self.key_changed.emit(self._initial_key)
                    self.pitch_processing.emit(False)
                elif self._ffmpeg_path:
                    self._queue_precache_keys(self._initial_key)

                    if self._initial_key != 0:
                        self._target_key = self._initial_key
                        self.key_changed.emit(self._initial_key)
                        self.pitch_processing.emit(True)

                    # Start up to maxThreadCount workers immediately so +1 -1 +2 -2
                    # all begin processing in parallel right after load.
                    for _ in range(self._thread_pool.maxThreadCount()):
                        self._process_next_pending()

            return ok

        except Exception as e:
            print(f'[KaraokeDeck] Load error: {e}')
            import traceback
            traceback.print_exc()
            return False

    def _cleanup_temp_dirs(self):
        for d in [self.temp_dir, self._pitch_temp_dir]:
            if d and os.path.exists(d):
                try:
                    shutil.rmtree(d)
                except Exception:
                    pass
        self.temp_dir        = None
        self._pitch_temp_dir = None

    def _load_zip(self, path: str) -> bool:
        try:
            self.temp_dir = tempfile.mkdtemp(prefix='karaoke_')

            try:
                with zipfile.ZipFile(path, 'r') as z:
                    z.extractall(self.temp_dir)
            except Exception as zip_error:
                print(f'[KaraokeDeck] Standard zip extraction failed: {zip_error}, attempting 7-Zip fallback')

                seven_zip_paths = ([SEVENZIP] if SEVENZIP else []) + [
                    r"C:\Program Files\7-Zip\7z.exe",
                    r"C:\Program Files (x86)\7-Zip\7z.exe",
                    "7z",
                    "7za"
                ]

                seven_zip_exe = None
                for exe_path in seven_zip_paths:
                    try:
                        result = subprocess.run(
                            [exe_path, "--help"],
                            capture_output=True,
                            text=True,
                            timeout=5,
                            creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
                        )
                        if result.returncode == 0:
                            seven_zip_exe = exe_path
                            break
                    except (FileNotFoundError, subprocess.TimeoutExpired, PermissionError):
                        continue

                if not seven_zip_exe:
                    print('[KaraokeDeck] 7-Zip executable not found. Please install 7-Zip.')
                    return False

                result = subprocess.run(
                    [seven_zip_exe, "x", f"-o{self.temp_dir}", path, "-y"],
                    capture_output=True,
                    text=True,
                    timeout=30,
                    creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
                )
                if result.returncode != 0:
                    print(f"[KaraokeDeck] 7-Zip extraction failed: {result.stderr}")
                    return False

            cdg   = None
            audio = None

            for f in Path(self.temp_dir).rglob('*'):
                ext = f.suffix.lower()
                if ext == '.cdg' and not cdg:
                    cdg = str(f)
                elif ext in ['.mp3', '.wav', '.ogg', '.m4a', '.flac'] and not audio:
                    audio = str(f)

            if not audio:
                extracted_files = [str(p) for p in Path(self.temp_dir).rglob('*')]
                print('[KaraokeDeck] No audio found in ZIP')
                print(f'[KaraokeDeck] Extracted files: {extracted_files}')
                return False

            if not self._load_audio_data(audio):
                return False

            if cdg:
                self._load_video(cdg)

            return True

        except Exception as e:
            print(f'[KaraokeDeck] ZIP error: {e}')
            return False

    def _load_cdg(self, path: str) -> bool:
        base      = Path(path).stem
        directory = Path(path).parent

        audio = None
        for ext in ['.mp3', '.MP3', '.wav', '.WAV', '.ogg', '.OGG', '.m4a', '.M4A', '.flac', '.FLAC']:
            candidate = directory / f'{base}{ext}'
            if candidate.exists():
                audio = str(candidate)
                break

        if not audio:
            print(f'[KaraokeDeck] No matching audio for CDG: {path}')
            return False

        if not self._load_audio_data(audio):
            return False

        self._load_video(path)
        return True

    def _load_audio(self, path: str) -> bool:
        return self._load_audio_data(path)

    def _load_audio_data(self, path: str) -> bool:
        try:
            self._original_audio_path = path
            data, sr = sf.read(path, dtype='float32', always_2d=True)

            self._original_audio  = data
            self._sample_rate     = sr
            self._channels        = data.shape[1]
            self._total_frames    = data.shape[0]
            self._current_frame   = 0
            self._sync_ms         = 0          # every song starts in sync

            self.duration = int((self._total_frames / self._sample_rate) * 1000)
            self.position = 0
            self._analyze_loaded_audio(data)
            self.duration_changed.emit(self.duration)

            return True

        except Exception as e:
            print(f'[KaraokeDeck] Audio load error: {e}')
            return False

    def _analyze_loaded_audio(self, data):
        """V2.7: find where the sound starts and ends (for auto-cue and the
        early stop at trailing silence) and build the song overview shown
        under the seek bar. About 30 ms for a typical song."""
        self._first_sound_frame = 0
        self._last_sound_frame  = -1
        self.waveform           = None
        try:
            mono = np.abs(data).max(axis=1)
            idx  = np.flatnonzero(mono > 0.0035)       # ≈ -49 dBFS
            if idx.size:
                self._first_sound_frame = int(idx[0])
                self._last_sound_frame  = int(idx[-1])
            bins = 800
            n    = len(mono)
            if n >= bins:
                self.waveform = mono[: n - n % bins].reshape(bins, -1).max(axis=1)
            elif n:
                self.waveform = mono
        except Exception as e:
            print(f'[KaraokeDeck] Audio analysis skipped: {e}')

    def effective_duration(self) -> int:
        """Length in ms the song will actually play (shorter when the
        trailing silence is cut)."""
        return int(self.duration * self._end_ratio) if self.duration else 0

    def _load_video(self, path: str):
        try:
            media = self._video_instance.media_new(path)
            if media:
                self._current_video_media = media
                for vp in self._video_players.values():
                    vp.set_media(media)
                    vp.audio_set_mute(True)
                print(f'[KaraokeDeck] Video loaded: {os.path.basename(path)}')
        except Exception as e:
            print(f'[KaraokeDeck] Video load error: {e}')

    # =========================================================================
    # PLAYBACK CONTROL
    # =========================================================================

    def play(self):
        if not self.is_loaded or self._playback_audio is None:
            return

        try:
            if self.is_paused:
                self._gain        = 0.0      # V2.7: ramp back in, no click
                self._pause_event = False
                self.is_paused    = False
                self.is_playing   = True

                for vp in self._video_players.values():
                    vp.play()
            else:
                self._gain        = 0.0      # V2.7: ramp in, no click
                self._stop_event  = False
                self._pause_event = False

                if self._equalizer:
                    self._equalizer.reset()

                if self._stream:
                    # Replacing an existing stream is an INTENTIONAL stop —
                    # arm the flag first so the outgoing stream's
                    # finished_callback does not report a false "device
                    # disconnected" error for what is just a normal reload.
                    self._stream_stop_intentional = True
                    try:
                        self._stream.stop()
                        self._stream.close()
                    except Exception:
                        pass

                self._stream = sd.OutputStream(
                    samplerate=self._sample_rate,
                    blocksize=self._block_size,
                    channels=2,
                    dtype=np.float32,
                    callback=self._audio_callback,
                    finished_callback=self._on_stream_finished,
                    latency='high'
                )
                # Disarmed BEFORE start() — from this point on, the stream
                # ending on its own (device unplugged, driver failure, etc.)
                # is treated as unexpected until our own stop() explicitly
                # re-arms this flag to True.
                self._stream_stop_intentional = False
                self._stream.start()

                self.is_playing = True
                self.is_paused  = False

                QTimer.singleShot(100, self._start_videos)

            self._position_timer.start()
            self.state_changed.emit('playing')

        except Exception as e:
            print(f'[KaraokeDeck] Play error: {e}')
            import traceback
            traceback.print_exc()
            self.is_playing = False
            self.is_paused  = False
            self.state_changed.emit('stopped')
            self.audio_device_error.emit(
                'Could not start audio playback.\n\n'
                f'Details: {e}\n\n'
                'This usually means no audio output device is available. '
                'Please check that your speakers/audio interface are '
                'connected and enabled in Windows Sound settings, then '
                'try again.'
            )

    def _video_ratio(self) -> float:
        """Where the CDG picture should be: the audio position minus the
        sync offset (V2.9.2)."""
        if self._total_frames <= 0 or self._sample_rate <= 0:
            return 0.0
        f = self._current_frame - int(self._sync_ms / 1000.0 * self._sample_rate)
        return max(0.0, min(1.0, f / self._total_frames))

    def nudge_sync(self, delta_ms: int):
        """V2.9.2: move the lyrics later (+) or earlier (-) by jumping the
        karaoke AUDIO the other way. The CDG picture is never seeked (that
        garbles CDG lyrics); the sync offset is also used by the picture
        drift check so it doesn't fight this."""
        if self._playback_audio is None or self._sample_rate <= 0 or not delta_ms:
            return
        self._sync_ms += int(delta_ms)
        n = int(delta_ms / 1000.0 * self._sample_rate)
        self._current_frame = max(0, min(self._current_frame + n, self._total_frames - 1))
        self._gain = 0.0                         # short fade, no click

    def _start_videos(self):
        for vp in self._video_players.values():
            vp.audio_set_mute(True)
            vp.play()
            if self._total_frames > 0:
                vp.set_position(self._video_ratio())

    def pause(self):
        if self.is_playing:
            self._pause_event = True
            self.is_paused    = True
            self.is_playing   = False
            self._position_timer.stop()

            for vp in self._video_players.values():
                vp.pause()

            self.state_changed.emit('paused')

    def stop(self):
        """
        CLASS: KaraokeDeck
    
        """
        self._stop_event  = True
        self._pause_event = False
        self._position_timer.stop()

        # Arm the intentional-stop flag BEFORE touching the stream so its
        # finished_callback (which fires on PortAudio's own thread) does
        # not mistake this deliberate stop for an unexpected device loss.
        self._stream_stop_intentional = True

        # Cancel every active FFmpeg worker and wipe the pending queue so
        # rubberband processes do not keep consuming CPU after playback ends.
        for worker in self._active_workers.values():
            try:
                worker.cancel()
            except Exception:
                pass
        self._active_workers.clear()
        self._processing_keys.clear()
        self._pending_keys.clear()

        if self._stream:
            try:
                self._stream.stop()
                self._stream.close()
            except Exception:
                pass
            self._stream = None

        # Detach HWND *first*, then stop each VLC player.
        # set_hwnd(0) / set_nsobject(0) / set_xwindow(0) tells VLC to
        # release the window handle before the output module shuts down.
        # Without this, D3D9 attempts a final Present() call on an HWND
        # that may already be in an invalid state, triggering the fallback
        # that opens a standalone native VLC window on Win11.
        for vp in self._video_players.values():
            try:
                if sys.platform == 'win32':
                    vp.set_hwnd(0)
                elif sys.platform == 'darwin':
                    vp.set_nsobject(0)
                else:
                    vp.set_xwindow(0)
            except Exception:
                pass
            try:
                vp.stop()
            except Exception:
                pass

        self._current_frame = 0
        self.position       = 0
        self.is_playing     = False
        self.is_paused      = False

        self.position_changed.emit(0)
        self.state_changed.emit('stopped')

    def seek(self, ms: int):
        if self.duration <= 0 or self._playback_audio is None:
            return

        ms = max(0, min(ms, self.duration))
        self._current_frame = int((ms / 1000.0) * self._sample_rate)
        self._current_frame = max(0, min(self._current_frame, self._total_frames - 1))

        if self._equalizer:
            self._equalizer.reset()

        self._gain    = 0.0                  # V2.7: ramp in after a jump
        self.position = ms
        self.position_changed.emit(ms)

        for vp in self._video_players.values():
            if self.duration > 0:
                vp.set_position(self._video_ratio())

    def _update_position(self):
        if self.is_playing and self._sample_rate > 0:
            self.position = int((self._current_frame / self._sample_rate) * 1000)
            self.position_changed.emit(self.position)

            if self._total_frames > 0:
                ratio = self._video_ratio()
                for vp in self._video_players.values():
                    if abs(vp.get_position() - ratio) > 0.02:
                        vp.set_position(ratio)

    # =========================================================================
    # KEY CHANGE
    # =========================================================================

    def set_key_change(self, semitones: int):
        new_key = max(-12, min(12, semitones))

        if self._applying_initial_key and new_key == 0 and self._target_key != 0:
            print(f'[KaraokeDeck] IGNORED reset to 0 during initial key application')
            return

        if new_key == self._current_key and new_key == self._target_key:
            return

        # V2.9.3: live key change - instant, nothing to render
        if self._key_shifter is not None:
            self._key_debounce_timer.stop()
            self._live_key    = new_key
            self._current_key = new_key
            self._target_key  = new_key
            self.key_changed.emit(new_key)
            self.pitch_processing.emit(False)
            return

        self._target_key    = new_key
        self._debounced_key = new_key

        # ── Instant cases — no FFmpeg needed, switch immediately ──────────
        if new_key == 0:
            self._key_debounce_timer.stop()
            if self._original_audio is not None:
                ratio     = self._current_frame / self._total_frames if self._total_frames > 0 else 0
                new_total = len(self._original_audio)
                self._playback_audio = self._original_audio
                self._total_frames   = new_total
                self._current_frame  = max(0, min(int(ratio * new_total), new_total - 1))
                self._current_key    = 0
                self.key_changed.emit(0)
            self.pitch_processing.emit(False)
            return

        if new_key in self._pitch_cache:
            self._key_debounce_timer.stop()
            self._switch_to_key(new_key)
            self.pitch_processing.emit(False)
            return

        # ── FFmpeg needed — update display instantly, debounce the start ──
        # The host sees the correct key number right away. FFmpeg only starts
        # once the user pauses clicking for 300ms, so rapid +1 +2 +3 does
        # not spawn and kill three separate FFmpeg processes.
        self.key_changed.emit(new_key)
        self.pitch_processing.emit(True)

        # Restart the debounce window — previous pending start is discarded
        self._key_debounce_timer.stop()
        self._key_debounce_timer.start()

    def _on_key_debounce_fired(self):
        """
        Called 300ms after the last key-change click. Start FFmpeg for the
        settled key — but ONLY if it is not already being processed. Killing
        an already-running worker for the exact key we want would just restart
        it from scratch and add delay, not remove it.
        """
        new_key = self._debounced_key

        # Already cached — switch instantly, nothing to do
        if new_key in self._pitch_cache:
            self._switch_to_key(new_key)
            self.pitch_processing.emit(False)
            return

        if new_key == 0:
            return

        # Already running for this exact key — do NOT cancel it.
        # Just wait; _on_worker_completed will call _switch_to_key when done.
        if new_key in self._processing_keys:
            print(f'[KaraokeDeck] Key {new_key:+d} already processing — waiting for completion')
            return

        # Cancel any workers running for keys OTHER than the target.
        # Do not cancel workers that are processing the popular keys (+1 -1 +2 -2)
        # UNLESS they are blocking the slot needed for our target key AND
        # the pool is full. Since maxThreadCount=4 there is almost always a
        # free slot, so we only cancel if every slot is occupied by a key
        # the user definitely does not want.
        active_count = len(self._processing_keys)
        if active_count >= self._thread_pool.maxThreadCount():
            # All slots occupied — cancel the least useful one (furthest from target)
            candidates = sorted(
                self._active_workers.keys(),
                key=lambda k: abs(k - new_key),
                reverse=True  # furthest first
            )
            for k in candidates:
                if k != new_key:
                    w = self._active_workers.pop(k, None)
                    if w:
                        w.cancel()
                    self._processing_keys.discard(k)
                    print(f'[KaraokeDeck] Freed slot: cancelled key {k:+d} for {new_key:+d}')
                    break  # only cancel one — just need one free slot

        # Remove from pending if it was queued but not started yet
        if new_key in self._pending_keys:
            self._pending_keys.remove(new_key)

        # Insert at front and start
        self._pending_keys.insert(0, new_key)
        self._process_next_pending()

    def get_key_change(self) -> int:
        return self._current_key

    def get_target_key(self) -> int:
        return self._target_key

    def apply_key_from_ui(self, semitones: int):
        semitones = max(-12, min(12, semitones))

        if semitones != 0 and self._key_shifter is None:   # V2.9.3: live needs no guard
            self._applying_initial_key = True
            self._initial_key = semitones

        self.set_key_change(semitones)

        if semitones != 0:
            QTimer.singleShot(2000, self._clear_initial_key_protection)

    def set_initial_key_after_load(self, semitones: int):
        semitones = max(-12, min(12, semitones))

        if semitones == 0:
            self._applying_initial_key = False
            if self._key_shifter is not None and self._live_key != 0:
                self.set_key_change(0)
            return

        if self._key_shifter is not None:           # V2.9.3: live, instant
            self._initial_key = semitones
            self._live_key    = semitones
            self._current_key = semitones
            self._target_key  = semitones
            self._applying_initial_key = False
            self.key_changed.emit(semitones)
            self.pitch_processing.emit(False)
            return

        self._initial_key          = semitones
        self._target_key           = semitones
        self._applying_initial_key = True

        if semitones in self._pitch_cache:
            self._switch_to_key(semitones)
            self._applying_initial_key = False
        else:
            if semitones in self._pending_keys:
                self._pending_keys.remove(semitones)
            self._pending_keys.insert(0, semitones)

            self.pitch_processing.emit(True)
            self._process_next_pending()

        QTimer.singleShot(2000, self._clear_initial_key_protection)

    def _clear_initial_key_protection(self):
        self._applying_initial_key = False

    # =========================================================================
    # VOLUME AND EQ
    # =========================================================================

    def set_volume(self, v: int):
        self.volume = max(0, min(100, v))

    def set_speed(self, s: float):
        self.speed = max(0.5, min(2.0, s))
        for vp in self._video_players.values():
            vp.set_rate(self.speed)

    def set_eq(self, low: int, mid: int, high: int):
        self.eq_low  = low
        self.eq_mid  = mid
        self.eq_high = high

        if self._equalizer:
            self._equalizer.set_gains(
                max(-12, min(12, low)),
                max(-12, min(12, mid)),
                max(-12, min(12, high))
            )

    # =========================================================================
    # VIDEO WINDOWS
    # =========================================================================

    def get_video_window_id(self):
        return 0

    def set_video_window(self, wid):
        """
        CLASS: KaraokeDeck

        Attach a native window handle to a VLC media player.

        """
        if not wid or wid <= 0:
            print(
                f'[KaraokeDeck] set_video_window: invalid wid {wid} — '
                'skipped (widget not yet realised)'
            )
            return

        if wid in self._video_players:
            # Re-attach HWND on an existing player (e.g. after stop() zeroed it).
            # Also refresh media in case _load_video updated _current_video_media.
            vp = self._video_players[wid]
            try:
                if sys.platform == 'win32':
                    vp.set_hwnd(wid)
                elif sys.platform == 'darwin':
                    vp.set_nsobject(wid)
                else:
                    vp.set_xwindow(wid)
                vp.audio_set_mute(True)
                if self._current_video_media:
                    vp.set_media(self._current_video_media)
                    vp.audio_set_mute(True)
            except Exception as ex:
                print(f'[KaraokeDeck] set_video_window re-attach error: {ex}')
            return

        # Brand-new HWND — create a fresh media player for it.
        try:
            vp = self._video_instance.media_player_new()
            vp.audio_set_mute(True)
            vp.video_set_mouse_input(False)
            vp.video_set_key_input(False)

            if sys.platform == 'win32':
                vp.set_hwnd(wid)
            elif sys.platform == 'darwin':
                vp.set_nsobject(wid)
            else:
                vp.set_xwindow(wid)

            self._video_players[wid] = vp

            if self._current_video_media:
                vp.set_media(self._current_video_media)
                vp.audio_set_mute(True)

                if self.is_playing:
                    vp.play()
                    if self._total_frames > 0:
                        vp.set_position(
                            self._current_frame / self._total_frames
                        )

        except Exception as e:
            print(f'[KaraokeDeck] set_video_window error: {e}')

    def remove_video_window(self, wid):
        """
        CLASS: KaraokeDeck

        """
        if wid in self._video_players:
            try:
                if sys.platform == 'win32':
                    self._video_players[wid].set_hwnd(0)
                elif sys.platform == 'darwin':
                    self._video_players[wid].set_nsobject(0)
                else:
                    self._video_players[wid].set_xwindow(0)
            except Exception:
                pass
            try:
                self._video_players[wid].stop()
                self._video_players[wid].release()
            except Exception:
                pass
            del self._video_players[wid]

    # =========================================================================
    # CUE LIST
    # =========================================================================

    def add_to_cue(self, track: dict):
        self.cue_list.append(track)

    def load_next_from_cue(self) -> bool:
        if self.cue_list:
            track = self.cue_list.pop(0)
            path  = (
                track.get('file_path') or
                track.get('Filepath') or
                track.get('filepath', '')
            )
            key = track.get('key') or track.get('Key') or track.get('key_change') or 0
            try:
                key = int(key)
            except (ValueError, TypeError):
                key = 0

            return self.load_file(path, initial_key=key)
        return False

    # =========================================================================
    # CLEANUP
    # =========================================================================

    def cleanup(self):
        try:
            self._device_poll_timer.stop()
        except Exception:
            pass

        self.stop()

        for worker in self._active_workers.values():
            worker.cancel()
        self._active_workers.clear()

        self._thread_pool.waitForDone(1000)

        for vp in self._video_players.values():
            try:
                vp.release()
            except Exception:
                pass
        self._video_players.clear()

        self._cleanup_temp_dirs()

        if self._video_instance:
            try:
                self._video_instance.release()
            except Exception:
                pass


# ─── Availability flags ───────────────────────────────────────────────────────
try:
    import vlc as _vlc_test
    VLC_AVAILABLE = True
except ImportError:
    VLC_AVAILABLE = False

try:
    import sounddevice as _sd_test
    SOUNDDEVICE_AVAILABLE = True
except ImportError:
    SOUNDDEVICE_AVAILABLE = False

# ─── App imports ─────────────────────────────────────────────────────────────
import sys, os, re, subprocess, json, sqlite3, shutil, threading, random, weakref
from pathlib import Path
from datetime import datetime, timezone

from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QSplitter, QLineEdit, QPushButton, QListWidget, QListWidgetItem,
    QLabel, QFrame, QSlider, QComboBox, QTabWidget, QFileDialog,
    QMessageBox, QProgressBar, QDialog, QDialogButtonBox,
    QFormLayout, QSpinBox, QGroupBox, QSizePolicy, QLayout,
    QMenu, QAbstractItemView, QStatusBar, QStyledItemDelegate,
    QStyleOptionViewItem, QStyle, QSplashScreen,
    QTableWidget, QTableWidgetItem, QHeaderView, QFontComboBox,
    QGraphicsOpacityEffect, QCheckBox,
    QListView, QTableView, QToolTip, QCompleter, QInputDialog, QProgressDialog,
    QToolBar, QDoubleSpinBox
)
from PyQt6.QtCore import (
    Qt, QTimer, QThread, pyqtSignal, QSize, QPoint, QRect, QRectF, QObject,
    QProcess, QEvent, QPointF
)
from PyQt6.QtGui import (
    QColor, QPainter, QPixmap, QFont, QFontMetrics,
    QPen, QBrush, QIcon, QAction, QKeySequence,
    QPalette, QPolygon, QTextLayout, QTextOption, QGuiApplication
)

# ─── Colours ─────────────────────────────────────────────────────────────────
DARK_BG        = "#0d0d0d"
PANEL_BG       = "#141414"
CARD_BG        = "#1a1a1a"
ACCENT         = "#c8102e"
NOT_IN_LIB_COLOR = "#f0a500"   # "Not in library" requests (guest typed the song in)


def _is_not_in_library(entry: dict) -> bool:
    """A "Not Found?" request from the guest app/website: the guest typed the song in, so it
    has no SongSlipDB library id (SongId 0) and its Version reads NOT IN LIBRARY."""
    if not isinstance(entry, dict):
        return False
    sid = entry.get('SongId', '')
    return ((str(sid).strip() == '0' if sid is not None else False)   # "0" or 0
            or str(entry.get('DiscName', '') or '').strip().upper() == 'NOT IN LIBRARY')
ACCENT2        = "#ff4d6d"
TEXT_PRIMARY   = "#e8e8e8"
TEXT_SECONDARY = "#888888"
BORDER         = "#2a2a2a"
HIGHLIGHT_BG   = "#2a0a0f"


# ── Global font settings (mutable at runtime via the font panel) ──────────────
FONT_SETTINGS_FILE = None   # assigned once APP_DIR exists (see Paths section note)
DEFAULT_FONT_FAMILY = "Segoe UI"
DEFAULT_FONT_PT     = 13

# These are updated live by the font panel and read by _build_stylesheet().
CURRENT_FONT_FAMILY = DEFAULT_FONT_FAMILY
CURRENT_FONT_PT     = DEFAULT_FONT_PT


def _build_stylesheet(family: str = None, base_pt: int = None) -> str:
    """
    Build the master application stylesheet using the given font family and
    base point size. All font-size values in the sheet are expressed relative
    to base_pt so the whole UI scales when the user changes the size.
    """
    fam = family  or CURRENT_FONT_FAMILY
    bp  = base_pt or CURRENT_FONT_PT

    # Relative sizes derived from the base point size.
    f_base   = bp
    f_small  = max(9,  bp - 2)
    f_tiny   = max(8,  bp - 3)
    f_title  = bp + 2
    f_key    = bp + 2

    return f"""
QMainWindow, QDialog {{ background:{DARK_BG}; }}
QWidget {{ background:{DARK_BG}; color:{TEXT_PRIMARY}; font-family:'{fam}','Segoe UI',Arial,sans-serif; font-size:{f_base}px; }}
QLineEdit {{ background:{CARD_BG}; border:1px solid {BORDER}; border-radius:4px; padding:6px 10px; color:{TEXT_PRIMARY}; }}
QLineEdit:focus {{ border:1px solid {ACCENT}; }}
QPushButton {{ background:{CARD_BG}; border:1px solid {BORDER}; border-radius:4px; padding:5px 12px; color:{TEXT_PRIMARY}; }}
QPushButton:hover {{ background:#252525; border-color:{ACCENT}; }}
QPushButton:pressed {{ background:{HIGHLIGHT_BG}; }}
QPushButton#accent {{ background:{ACCENT}; border:none; color:white; font-weight:bold; border-radius:4px; padding:7px 16px; }}
QPushButton#accent:hover {{ background:{ACCENT2}; }}
QPushButton#key {{ background:#222; border:1px solid #444; border-radius:4px; padding:4px 14px; color:{TEXT_PRIMARY}; font-size:{f_key}px; font-weight:bold; min-width:32px; }}
QPushButton#key:hover {{ background:#333; border-color:{ACCENT}; color:{ACCENT2}; }}
QPushButton#keyreset {{ background:#1a1a1a; border:1px solid #444; border-radius:4px; padding:4px 10px; color:{TEXT_SECONDARY}; font-size:{f_small}px; }}
QPushButton#keyreset:hover {{ border-color:{ACCENT}; color:{ACCENT2}; }}
QListWidget {{ background:{PANEL_BG}; border:1px solid {BORDER}; border-radius:4px; outline:none; }}
QListWidget::item {{ padding:6px 8px; border-bottom:1px solid #1e1e1e; }}
QListWidget::item:selected {{ background:{HIGHLIGHT_BG}; color:{ACCENT2}; border-left:2px solid {ACCENT}; }}
QListWidget::item:hover:!selected {{ background:#1e1e1e; }}
QTabWidget::pane {{ border:1px solid {BORDER}; background:{PANEL_BG}; border-radius:0 4px 4px 4px; }}
QTabBar::tab {{ background:{CARD_BG}; color:{TEXT_SECONDARY}; border:1px solid {BORDER}; padding:6px 10px; border-bottom:none; border-radius:4px 4px 0 0; margin-right:2px; font-size:{f_small}px; }}
QTabBar::tab:selected {{ background:{PANEL_BG}; color:{ACCENT2}; }}
QSlider::groove:horizontal {{ height:4px; background:#2a2a2a; border-radius:2px; }}
QSlider::handle:horizontal {{ background:{ACCENT}; width:14px; height:14px; border-radius:7px; margin:-5px 0; }}
QSlider::sub-page:horizontal {{ background:{ACCENT}; border-radius:2px; }}
QLabel {{ color:{TEXT_PRIMARY}; background:transparent; }}
QLabel#title {{ font-size:{f_title}px; font-weight:bold; }}
QLabel#sub {{ font-size:{f_tiny}px; color:{TEXT_SECONDARY}; }}
QLabel#keylabel {{ font-size:{f_base}px; font-weight:bold; color:{ACCENT2}; min-width:72px; text-align:center; padding:0 4px; }}
QScrollBar:vertical {{ background:{DARK_BG}; width:8px; margin:0; }}
QScrollBar:horizontal {{ background:{DARK_BG}; height:8px; margin:0; }}
QScrollBar::handle:horizontal {{ background:#333; border-radius:4px; min-width:30px; }}
QScrollBar::handle:horizontal:hover {{ background:#555; }}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width:0; }}
QScrollBar::handle:vertical {{ background:#333; border-radius:4px; min-height:30px; }}
QScrollBar::handle:vertical:hover {{ background:#555; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height:0; }}
QStatusBar {{ background:{DARK_BG}; color:{TEXT_SECONDARY}; font-size:{f_tiny}px; border-top:1px solid {BORDER}; }}
QProgressBar {{ background:#2a2a2a; border-radius:3px; height:6px; }}
QProgressBar::chunk {{ background:{ACCENT}; border-radius:3px; }}
QMenu {{ background:#161616; border:1px solid #2e2e2e; border-radius:8px; padding:6px; }}
QMenu::item {{ padding:8px 26px 8px 12px; border-radius:6px; margin:1px 0; background:transparent; }}
QMenu::item:selected {{ background:#242424; color:{ACCENT2}; }}
QMenu::item:disabled {{ color:#555555; }}
QMenu::icon {{ padding-left:10px; }}
QMenu::separator {{ height:1px; background:#2a2a2a; margin:6px 10px; }}
QMenu::indicator {{ width:16px; height:16px; margin-left:8px; border:1px solid #3a3a3a; border-radius:4px; background:{CARD_BG}; }}
QMenu::indicator:checked {{ background:{ACCENT}; border-color:{ACCENT}; }}
QTableWidget {{ background:{PANEL_BG}; border:1px solid {BORDER}; border-radius:4px; outline:none; }}
QTableWidget::item {{ padding:3px 8px; border:none; color:{TEXT_PRIMARY}; }}
QTableWidget::item:selected {{ background:{HIGHLIGHT_BG}; color:{ACCENT2}; border-left:2px solid {ACCENT}; }}
QTableWidget::item:hover:!selected {{ background:#1e1e1e; }}
QHeaderView::section {{ background:{CARD_BG}; color:{TEXT_SECONDARY}; border:none; border-right:1px solid {BORDER}; border-bottom:1px solid {BORDER}; padding:4px 8px; font-size:{f_tiny}px; font-family:'{fam}','Segoe UI',Arial,sans-serif; }}
QHeaderView::section:hover {{ background:#252525; color:{TEXT_PRIMARY}; }}
QHeaderView::section:pressed {{ background:{HIGHLIGHT_BG}; color:{ACCENT2}; }}
QHeaderView::section:first {{ border-left:none; }}
QCheckBox {{ spacing:8px; }}
QCheckBox::indicator {{ width:16px; height:16px; border:1px solid {BORDER}; border-radius:3px; background:{CARD_BG}; }}
QCheckBox::indicator:hover {{ border-color:{ACCENT}; }}
QCheckBox::indicator:checked {{ background:{ACCENT}; border-color:{ACCENT}; }}
"""


# Module-level SS kept for backward compatibility. Every dialog that does
# setStyleSheet(SS) reads this name at call time, so rebuilding it in-place
# (see KaraokeMaxPro._apply_font) updates newly-opened dialogs too.
SS = _build_stylesheet()

def _fscale() -> float:
    """Scale factor for dialog dimensions relative to the default base font.
    Only ever scales up (never below 1.0) so a smaller font never shrinks a
    dialog below its designed size and clips its content."""
    try:
        return max(1.0, CURRENT_FONT_PT / DEFAULT_FONT_PT)
    except Exception:
        return 1.0


def SZ(w: int, h: int) -> QSize:
    """Return a QSize scaled by the current font factor, for setFixedSize()
    and resize() calls in dialogs so popups grow with the chosen font."""
    s = _fscale()
    return QSize(int(round(w * s)), int(round(h * s)))

# ─── Paths ───────────────────────────────────────────────────────────────────
if getattr(sys, 'frozen', False):
    BUNDLE_DIR = Path(sys._MEIPASS)              # read-only: bundled assets, ffmpeg, vlc
    DATA_DIR   = Path(sys.executable).parent     # writable: user data next to the .exe
else:
    BUNDLE_DIR = Path(__file__).parent
    DATA_DIR   = Path(__file__).parent

APP_DIR   = DATA_DIR
DB_DIR    = APP_DIR / "assets" / "library"
DB_PATH   = DB_DIR / "library.db"
CACHE_DIR = DB_DIR / "cache"
IMG_DIR   = BUNDLE_DIR / "assets" / "img"

QUEUE_FILE           = APP_DIR / "assets" / "queue_state.json"
QUEUE_SETTINGS_FILE  = APP_DIR / "assets" / "queue_settings.json"
MP4_LIB_DIR          = APP_DIR / "assets" / "mp4_library"
FONT_SETTINGS_FILE   = APP_DIR / "assets" / "font_settings.json"
APP_SETTINGS_FILE    = APP_DIR / "assets" / "app_settings.json"
NOWPLAYING_FILE      = APP_DIR / "assets" / "nowplaying_state.json"
VENUE_SETTINGS_FILE  = APP_DIR / "assets" / "venue_settings.json"

for _d in (DB_DIR, CACHE_DIR, IMG_DIR, APP_DIR / "assets", MP4_LIB_DIR):
    try: _d.mkdir(parents=True, exist_ok=True)
    except Exception: pass

# ─── YouTube removed (V2.5) ──────────────────────────────────────────────────
# YouTube search, playback and download were taken out of KaraokeMax Pro.
# Earlier versions left these behind in the assets folder: the pre-buffer
# cache and an exported browser-cookie file (a Google sign-in session).
# Delete both once so no YouTube data or sign-in session stays on the PC.
# Old yt_settings.json / ytdlp_version.json files are simply ignored.
try:
    _old_yt_cache = APP_DIR / "assets" / "yt_cache"
    if _old_yt_cache.is_dir():
        shutil.rmtree(str(_old_yt_cache), ignore_errors=True)
        print(f'[Cleanup] Removed old YouTube cache: {_old_yt_cache}')
except Exception:
    pass
try:
    _old_yt_cookies = APP_DIR / "assets" / "yt_cookies.txt"
    if _old_yt_cookies.is_file():
        _old_yt_cookies.unlink()
        print(f'[Cleanup] Removed old YouTube cookie file: {_old_yt_cookies}')
except Exception:
    pass

# ─── 7-zip detection ─────────────────────────────────────────────────────────
def find_7zip():
    # V2.7: the bundled copy (_internal\7z\7z.exe) is checked first by file
    # existence only — no process start — so PCs without 7-Zip installed
    # still get the fallback extractor, and launch does not wait on it.
    for bundled in (BUNDLE_DIR / '7z' / '7z.exe', BUNDLE_DIR / '7z.exe'):
        try:
            if bundled.is_file():
                return str(bundled)
        except Exception:
            pass
    candidates = ['7z','7za']
    if sys.platform == 'win32':
        candidates += [r'C:\\Program Files\\7-Zip\\7z.exe', r'C:\\Program Files (x86)\\7-Zip\\7z.exe']
    for c in candidates:
        try:
            r = subprocess.run([c,'i'], capture_output=True, timeout=5,
                               creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
            if r.returncode in (0,1): return c
        except Exception: pass
    return ''
SEVENZIP = find_7zip()


# =============================================================================
#  SSDB Helper — subprocess bridge for all SongSlipDB operations.
#  Since V2.5 the helper no longer touches MySQL: it sends each action over
#  HTTPS to the SongSlipDB web API (kmapi.php), which reaches MySQL
#  from inside the server. The subprocess bridge itself is kept unchanged —
#  it is the proven, crash-safe pattern for network work in this app — and
#  runs ssdb_helper.py with the bundled python.exe. Results come back as
#  JSON on stdout.
# =============================================================================

SSDB_CREDS_FILE = DATA_DIR / "assets" / "ssdb_creds.json"

# ── SongSlipDB web API (V2.5) ────────────────────────────────────────────────
# KaraokeMax no longer opens a MySQL connection at all. ssdb_helper.py sends
# each action over HTTPS to this address, and the server decides which DJ's
# tables to touch from the sign-in token below — so port 3306 can be closed
# on the router and no database password ships inside the app.
SSDB_API_URL = 'https://www.songslipdb.com/kmapi.php'

# Sign-in token issued by the API at login. Held in memory only (never
# written to disk) — a fresh one is issued every time the DJ signs in.
# Set from SsdbLoginWorker's thread and read from many worker threads, so a
# lock keeps it simple and safe.
_SSDB_TOKEN_LOCK = threading.Lock()
_SSDB_TOKEN      = ''


def _set_ssdb_token(token: str):
    global _SSDB_TOKEN
    with _SSDB_TOKEN_LOCK:
        _SSDB_TOKEN = token or ''


def _get_ssdb_token() -> str:
    with _SSDB_TOKEN_LOCK:
        return _SSDB_TOKEN


def _find_ssdb_python() -> str:
    """
    Find a real Python interpreter that can run ssdb_helper.py.
    In development: sys.executable is the real Python.
    In a frozen build: sys.executable is the compiled exe — useless for
    running .py files. Look for python.exe bundled in _internal/.
    """
    if not getattr(sys, 'frozen', False):
        return sys.executable

    internal = Path(sys.executable).parent / '_internal'
    candidates = [
        internal / 'python.exe',
        Path(sys.executable).parent / 'python.exe',
    ]
    for c in candidates:
        if c.exists():
            print(f'[ssdb] Found bundled python.exe: {c}')
            return str(c)

    # Last resort — a normal per-user Python 3.12 install (when run from source)
    fallback = Path(os.environ.get('LOCALAPPDATA', '')) / 'Programs' / 'Python' / 'Python312' / 'python.exe'
    if fallback.exists():
        print(f'[ssdb] Using fallback python.exe: {fallback}')
        return str(fallback)

    print('[ssdb] WARNING: No python.exe found — SongSlipDB helper will fail')
    return ''


def _find_ssdb_helper() -> str:
    """Locate ssdb_helper.py at runtime."""
    if getattr(sys, 'frozen', False):
        p = Path(sys._MEIPASS) / 'ssdb_helper.py'
        if p.exists():
            return str(p)
        p2 = Path(sys.executable).parent / '_internal' / 'ssdb_helper.py'
        if p2.exists():
            return str(p2)
    else:
        p = Path(__file__).parent / 'ssdb_helper.py'
        if p.exists():
            return str(p)
    print('[ssdb] WARNING: ssdb_helper.py not found')
    return ''


SSDB_PYTHON = _find_ssdb_python()
SSDB_HELPER = _find_ssdb_helper()


# ── Live ssdb_helper child-process registry ─────────────────────────────────
# THIS IS THE FIX FOR "something is still running after close, locking the
# compiled folder".
#
# Every one of the many SsdbXxxWorker QThread classes (login, status,
# fetch requests, fetch ticker, update ticker, delete, fix/dismiss error
# tracks, fetch errors, batch library insert...) ultimately calls
# _run_helper(), which spawns SSDB_PYTHON (a real python.exe bundled in the
# app's _internal folder) to run ssdb_helper.py as a child process and talk
# to SongSlipDB over the network.
#
# The old code used subprocess.run(cmd, timeout=timeout), which BLOCKS the
# calling QThread until the child exits. closeEvent's cleanup only knew how
# to terminate() a couple of these QThreads (e.g. RequestsTab._fetch_worker)
# — several others (_status_worker, _ticker_fetch_worker, _ticker_add_worker,
# _delete_worker, the To-Fix tab's own fetch/fix/dismiss workers) were never
# referenced in closeEvent at all. But even for the ones that WERE
# terminate()'d: QThread.terminate() is a raw, abrupt kill of the Qt/OS
# thread — it does NOT touch a child OS process that thread's blocking
# subprocess.run() call had already spawned via CreateProcess. That child
# python.exe keeps running completely independently, still holding a handle
# to the bundled interpreter/DLLs inside the compiled folder, which is
# exactly what blocks deleting it — even though KaraokeMaxPro.exe itself has
# already fully exited.
#
# Fix: _run_helper() now uses Popen (not run()) and registers the live
# Popen object here the instant it's spawned, from whichever thread called
# it. _kill_all_live_helper_procs() — called first thing in closeEvent,
# before any per-tab QThread teardown — force-kills every child still in
# this registry, no matter which worker/tab spawned it and independent of
# that worker's own thread-cancellation logic.
_LIVE_HELPER_PROCS_LOCK = threading.Lock()
_LIVE_HELPER_PROCS      = {}

def _kill_all_live_helper_procs():
    """Force-kill every still-running ssdb_helper child process."""
    with _LIVE_HELPER_PROCS_LOCK:
        procs = list(_LIVE_HELPER_PROCS.values())
    for p in procs:
        try:
            if p.poll() is None:
                p.kill()
                try:
                    p.wait(1.0)
                except Exception:
                    pass
        except Exception:
            pass


def _run_helper(*args, timeout: int = 15, extra_env: dict = None) -> dict:
    """
    Call ssdb_helper.py with the given args via subprocess.
    Returns parsed JSON dict. Never raises — always returns a dict with
    'success' key so callers can check cleanly.

    The sign-in token, API address and HTTP timeout are handed to the
    helper through environment variables (not the command line), so they
    never show up in the log or in a process listing. extra_env is applied
    last — used by the login call to pass the password the same way, and by
    workers that captured a token at creation time (sign-out / go-offline)
    so a token cleared a moment later can't break their final call.

    Uses Popen (not subprocess.run) so the live child process can be
    registered in _LIVE_HELPER_PROCS and force-killed on app close even if
    the QThread that called this function gets terminate()'d — see the
    registry docstring above for the full explanation.
    """
    if not SSDB_PYTHON:
        return {'success': False, 'error': 'Python interpreter not found. Check your installation.'}
    if not SSDB_HELPER:
        return {'success': False, 'error': 'ssdb_helper.py not found. Please reinstall KaraokeMax Pro.'}

    cf  = subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
    cmd = [SSDB_PYTHON, SSDB_HELPER] + [str(a) for a in args]
    print(f'[ssdb] {" ".join(cmd[2:][:3])}…')

    proc = None
    key  = None
    try:
        env = os.environ.copy()
        if getattr(sys, 'frozen', False):
            # Point the bundled python.exe at its own stdlib inside _internal
            # so it can run ssdb_helper.py on any machine without a Python install.
            internal = os.path.join(os.path.dirname(sys.executable), '_internal')
            env['PYTHONHOME'] = internal
            env['PYTHONPATH'] = internal

        env['SSDB_API_URL']      = SSDB_API_URL
        env['SSDB_TOKEN']        = _get_ssdb_token()
        # The helper's own HTTP wait must finish BEFORE this function's
        # communicate() timeout, so a slow server produces the helper's
        # clear "could not reach SongSlipDB" message instead of a kill.
        env['SSDB_HTTP_TIMEOUT'] = str(max(3, int(timeout) - 2))
        if extra_env:
            env.update({k: str(v) for k, v in extra_env.items()})

        proc = subprocess.Popen(
            cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, creationflags=cf, env=env
        )
        key = id(proc)
        with _LIVE_HELPER_PROCS_LOCK:
            _LIVE_HELPER_PROCS[key] = proc

        try:
            stdout, stderr = proc.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            proc.kill()
            try:
                proc.communicate(timeout=2)
            except Exception:
                pass
            return {'success': False, 'error': 'Connection timed out. Check your network.'}

        stdout = (stdout or '').strip()
        stderr = (stderr or '').strip()

        if stderr:
            print(f'[ssdb] stderr: {stderr[:300]}')
        if not stdout:
            return {'success': False,
                    'error': f'Helper returned no output (exit {proc.returncode}). {stderr[:120]}'}
        try:
            return json.loads(stdout)
        except json.JSONDecodeError:
            return {'success': False, 'error': f'Bad JSON from helper: {stdout[:120]}'}

    except FileNotFoundError:
        return {'success': False, 'error': f'Could not find Python at: {SSDB_PYTHON}'}
    except Exception as e:
        return {'success': False, 'error': str(e)}
    finally:
        if key is not None:
            with _LIVE_HELPER_PROCS_LOCK:
                _LIVE_HELPER_PROCS.pop(key, None)


def _run_helper_batch(user_id: str, username: str, tracks: list,
                      timeout: int = 90) -> dict:
    """
    Pass a large list of track dicts to ssdb_helper insert_library_batch.
    Uses a temp JSON file instead of a command-line argument so we never
    hit the ~32 KB Windows command-line length limit with large libraries.
    The temp file is deleted by ssdb_helper after reading.
    """
    import tempfile
    tmp = None
    try:
        with tempfile.NamedTemporaryFile(
            mode='w', suffix='.json', delete=False, encoding='utf-8'
        ) as fh:
            json.dump(tracks, fh)
            tmp = fh.name
    except Exception as e:
        return {'success': False, 'error': f'Could not write batch temp file: {e}'}

    result = _run_helper(
        'insert_library_batch', user_id, username, tmp, timeout=timeout
    )

    # Belt-and-suspenders cleanup in case ssdb_helper crashed before deleting
    try:
        if tmp and os.path.exists(tmp):
            os.remove(tmp)
    except Exception:
        pass

    return result


def _sanitize_for_filename(text: str) -> str:
    """
    Strip or replace characters forbidden in Windows filenames.
    Keep: & ' ( ) [ ] ! @ # $ % ^ + = ` ~ , .
    Replace: " → '
    Remove:  < > : / \\ | ? *  and control chars
    """
    text = text.replace('"', "'")
    text = re.sub(r'[<>:/\\|?*]', '', text)
    text = ''.join(c for c in text if ord(c) >= 32)
    return text.strip()


def _build_zip_filename(disc: str, track_no: str,
                        artist: str, title: str) -> str:
    """
    Build a standard karaoke ZIP filename stem.

    With disc + track : DK76-01 - Artist - Title
    With disc only    : BDK90345 - Artist - Title
    No disc           : Artist - Title
    """
    disc     = _sanitize_for_filename((disc     or '').strip())
    artist   = _sanitize_for_filename((artist   or '').strip())
    title    = _sanitize_for_filename((title    or '').strip())
    track_no = (track_no or '').strip()

    prefix = ''
    if disc and track_no:
        try:
            prefix = f"{disc}-{int(track_no):02d}"
        except (ValueError, TypeError):
            prefix = f"{disc}-{track_no}"
    elif disc:
        prefix = disc

    parts = [p for p in [prefix, artist, title] if p]
    return ' - '.join(parts) + '.zip'


def _build_media_filename(disc: str, track_no: str,
                          artist: str, title: str, ext: str) -> str:
    """
    Build a standard karaoke filename stem with an arbitrary extension.

    With disc + track : DK76-01 - Artist - Title<ext>
    With disc only    : BDK90345 - Artist - Title<ext>
    No disc           : Artist - Title<ext>

    ext must include the leading dot, e.g. '.mp4'.
    """
    disc     = _sanitize_for_filename((disc     or '').strip())
    artist   = _sanitize_for_filename((artist   or '').strip())
    title    = _sanitize_for_filename((title    or '').strip())
    track_no = (track_no or '').strip()

    prefix = ''
    if disc and track_no:
        try:
            prefix = f"{disc}-{int(track_no):02d}"
        except (ValueError, TypeError):
            prefix = f"{disc}-{track_no}"
    elif disc:
        prefix = disc

    parts = [p for p in [prefix, artist, title] if p]
    if not ext.startswith('.'):
        ext = '.' + ext
    return ' - '.join(parts) + ext

def _resolve_rename_path_silent(old_path: str, new_stem: str) -> str:
    """
    Same logic as _resolve_rename_path, but for bulk background operations
    (like the Swap Title/Artist worker) where showing a QMessageBox per
    conflicting file isn't practical — this runs on a background thread
    across potentially 20+ files. Auto-suffixes silently on conflict
    rather than asking; there is no 'cancel' path here.
    """
    folder   = os.path.dirname(old_path)
    new_path = os.path.join(folder, new_stem)

    if os.path.normcase(old_path) == os.path.normcase(new_path):
        return old_path
    if not os.path.exists(new_path):
        return new_path

    base, ext = os.path.splitext(new_stem)
    n = 2
    while True:
        candidate = os.path.join(folder, f"{base} ({n}){ext}")
        if not os.path.exists(candidate):
            return candidate
        n += 1


def _resolve_rename_path(old_zip_path: str,
                         new_stem: str,
                         parent_widget) -> str:
    """
    Given an existing file path and a desired new stem (with extension),
    determine the final destination path.

    - If old path == new path: returns old_zip_path (no rename needed).
    - If new path does not exist: returns new_path.
    - If new path exists: shows a warning dialog.
      - If user cancels: returns ''.
      - If user proceeds: auto-suffixes (2), (3) … until free and returns that.

    Extension-agnostic: the suffix loop reuses whatever extension new_stem
    carries, so it works for .zip and .mp4 (and any other) alike.
    """
    folder   = os.path.dirname(old_zip_path)
    new_path = os.path.join(folder, new_stem)

    # No change
    if os.path.normcase(old_zip_path) == os.path.normcase(new_path):
        return old_zip_path

    if not os.path.exists(new_path):
        return new_path

    # Conflict
    reply = QMessageBox.warning(
        parent_widget,
        "File Already Exists",
        f"A file named:\n\n<b>{new_stem}</b>\n\nalready exists in this folder.\n\n"
        "Click Yes to save with an auto-suffix  (e.g. Title (2)),\n"
        "or No to cancel the rename.",
        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
    )
    if reply != QMessageBox.StandardButton.Yes:
        return ''

    base, ext = os.path.splitext(new_stem)
    n = 2
    while True:
        candidate = os.path.join(folder, f"{base} ({n}){ext}")
        if not os.path.exists(candidate):
            return candidate
        n += 1


def _atomic_write_json(path, data, **json_kwargs):
    """
    Write JSON to `path` atomically.

    Writes to a temp file in the SAME directory first, flushes and fsyncs
    it to disk, then os.replace()'s it over the real file. os.replace() is
    atomic on both Windows and POSIX — the target path is therefore always
    either the complete previous file or the complete new file, and NEVER
    a half-written / truncated / corrupt JSON blob.

    This matters specifically because of this app's known Win11 crash
    history (heap corruption, exit 3221226505) and its live-performance
    use case: every persisted state file here (queue, app settings/window
    geometry, the crash-recovery now-playing snapshot, font settings,
    queue settings, SSDB credentials,
    audience window settings) needs to survive an abrupt process kill
    without becoming unreadable — a corrupt queue.json or a corrupt
    crash-recovery file would defeat the entire point of persisting state
    in the first place. Every writer in this app goes through this helper
    rather than calling open()/json.dump() directly.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    fd, tmp_path = tempfile.mkstemp(
        prefix=f'.{path.name}.', suffix='.tmp', dir=str(path.parent)
    )
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as fh:
            json.dump(data, fh, **json_kwargs)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_path, str(path))
    except Exception:
        try:
            os.remove(tmp_path)
        except Exception:
            pass
        raise


def _atomic_read_json(path):
    """
    Read JSON from `path`, returning {} if the file is missing, empty, or
    corrupt rather than raising. Pairs with _atomic_write_json — used where
    a fresh, self-contained read (rather than an inline try/except) keeps
    call sites shorter.
    """
    path = Path(path)
    try:
        if not path.exists():
            return {}
        with open(str(path), 'r', encoding='utf-8') as fh:
            content = fh.read().strip()
        if not content:
            return {}
        return json.loads(content)
    except Exception as e:
        print(f'[AtomicJSON] Read error for {path}: {e}')
        return {}


def _set_progress_ghost(widget, visible: bool):
    
    effect = widget.graphicsEffect()
    if not isinstance(effect, QGraphicsOpacityEffect):
        effect = QGraphicsOpacityEffect(widget)
        widget.setGraphicsEffect(effect)
    effect.setOpacity(1.0 if visible else 0.0)


# ── Saved sign-in ("Remember me") ───────────────────────────────────────────
# The password is encrypted with Windows DPAPI (CryptProtectData), so only
# the same Windows user on the same PC can decrypt it. Another Windows
# account on this PC, or a copy of the assets folder taken to another
# computer (backups, USB sticks, cloud sync, support zips), can't read it —
# they just get the email pre-filled and must type the password.
# Older versions saved the password as plain text; that file is converted
# to the encrypted form the first time this version reads it.
_DPAPI_ENTROPY = b'KaraokeMaxPro-SongSlipDB-v1'


def _dpapi_protect(data: bytes) -> bytes:
    import ctypes
    from ctypes import wintypes

    class DATA_BLOB(ctypes.Structure):
        _fields_ = [('cbData', wintypes.DWORD),
                    ('pbData', ctypes.POINTER(ctypes.c_char))]

    def blob(b):
        buf = ctypes.create_string_buffer(b, len(b))
        return DATA_BLOB(len(b), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char))), buf

    crypt32, kernel32 = ctypes.windll.crypt32, ctypes.windll.kernel32
    data_in, _b1 = blob(data)
    ent, _b2 = blob(_DPAPI_ENTROPY)
    out = DATA_BLOB()
    # 0x1 = CRYPTPROTECT_UI_FORBIDDEN (never show a prompt)
    if not crypt32.CryptProtectData(ctypes.byref(data_in), 'KaraokeMax Pro sign-in',
                                    ctypes.byref(ent), None, None, 0x1,
                                    ctypes.byref(out)):
        raise OSError(f'CryptProtectData failed ({ctypes.GetLastError()})')
    try:
        return ctypes.string_at(out.pbData, out.cbData)
    finally:
        kernel32.LocalFree(out.pbData)


def _dpapi_unprotect(data: bytes) -> bytes:
    import ctypes
    from ctypes import wintypes

    class DATA_BLOB(ctypes.Structure):
        _fields_ = [('cbData', wintypes.DWORD),
                    ('pbData', ctypes.POINTER(ctypes.c_char))]

    def blob(b):
        buf = ctypes.create_string_buffer(b, len(b))
        return DATA_BLOB(len(b), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char))), buf

    crypt32, kernel32 = ctypes.windll.crypt32, ctypes.windll.kernel32
    data_in, _b1 = blob(data)
    ent, _b2 = blob(_DPAPI_ENTROPY)
    out = DATA_BLOB()
    if not crypt32.CryptUnprotectData(ctypes.byref(data_in), None,
                                      ctypes.byref(ent), None, None, 0x1,
                                      ctypes.byref(out)):
        raise OSError(f'CryptUnprotectData failed ({ctypes.GetLastError()})')
    try:
        return ctypes.string_at(out.pbData, out.cbData)
    finally:
        kernel32.LocalFree(out.pbData)


def _load_ssdb_creds() -> dict:
    """Returns {'email': ..., 'password': ...}. The password is '' when it
    can't be decrypted (different Windows user or PC) — the DJ then just
    types it once and it's saved again for this PC."""
    try:
        if not SSDB_CREDS_FILE.exists():
            return {}
        with open(str(SSDB_CREDS_FILE), 'r', encoding='utf-8') as fh:
            saved = json.load(fh)
    except Exception:
        return {}
    if not isinstance(saved, dict):
        return {}
    email = str(saved.get('email', '') or '')

    # Old plain-text file from an earlier version -> encrypt it now.
    if 'password' in saved:
        pwd = str(saved.get('password', '') or '')
        print('[ssdb] Converting saved sign-in to encrypted form')
        _save_ssdb_creds(email, pwd)
        return {'email': email, 'password': pwd}

    pwd = ''
    enc = saved.get('password_dpapi', '')
    if enc:
        try:
            import base64
            pwd = _dpapi_unprotect(base64.b64decode(enc)).decode('utf-8')
        except Exception as e:
            print(f'[ssdb] Saved password could not be decrypted on this PC/user ({e}) '
                  f'— please type it once')
    return {'email': email, 'password': pwd}


def _save_ssdb_creds(email: str, password: str):
    """Saves the email, and the password encrypted with DPAPI. If encryption
    isn't available the password is NOT saved (never written as plain text);
    only the email is remembered."""
    data = {'version': 2, 'email': email}
    try:
        import base64
        data['password_dpapi'] = base64.b64encode(
            _dpapi_protect(password.encode('utf-8'))).decode('ascii')
    except Exception as e:
        print(f'[ssdb] Could not encrypt the password — only the email is remembered ({e})')
    try:
        _atomic_write_json(SSDB_CREDS_FILE, data)
    except Exception as e:
        print(f'[ssdb] Could not save credentials: {e}')


def _migrate_ssdb_creds():
    """Run once at startup: removes a plain-text password left by an older
    version even if the DJ never opens the sign-in box."""
    try:
        if SSDB_CREDS_FILE.exists():
            with open(str(SSDB_CREDS_FILE), 'r', encoding='utf-8') as fh:
                if 'password' in (json.load(fh) or {}):
                    _load_ssdb_creds()
    except Exception as e:
        print(f'[ssdb] Saved sign-in check failed: {e}')


def _clear_ssdb_creds():
    try:
        if SSDB_CREDS_FILE.exists():
            SSDB_CREDS_FILE.unlink()
    except Exception:
        pass


# =============================================================================
#  SSDB QThread Workers
# =============================================================================

class SsdbLoginWorker(QThread):
    success = pyqtSignal(str, str, str)   # user_id, username, email
    failed  = pyqtSignal(str)             # human-readable error message

    def __init__(self, email: str, password: str):
        super().__init__()
        self._email    = email
        self._password = password

    def run(self):
        # Password goes to the helper through the environment ('-' on the
        # command line), so it never appears in the log or a process list.
        result = _run_helper(
            'login', self._email, '-',
            timeout=20,
            extra_env={'SSDB_LOGIN_PASSWORD': self._password},
        )
        if result.get('success') and not result.get('token'):
            result = {
                'success': False, 'reason': 'connection',
                'error': 'SongSlipDB did not return a session.',
            }
        if result.get('success'):
            # Store the token BEFORE emitting, so every worker started by
            # the success handlers already sends it.
            _set_ssdb_token(result.get('token', ''))
            self.success.emit(
                result.get('user_id',  ''),
                result.get('username', ''),
                result.get('email',    self._email),
            )
        else:
            reason = result.get('reason', '')
            error  = result.get('error',  '')
            if reason == 'email':
                self.failed.emit('Email address not found in SongSlipDB.')
            elif reason == 'password':
                self.failed.emit('Incorrect password.')
            elif reason == 'throttled':
                self.failed.emit(
                    error or 'Too many failed sign-ins. Please wait and try again.'
                )
            elif reason == 'connection' or error:
                self.failed.emit(
                    f"Could not connect to SongSlipDB.\n\n"
                    f"Details: {error or 'Connection refused'}\n\n"
                    "Check your internet connection and try again."
                )
            else:
                self.failed.emit(
                    'Login failed. Check the View Log for details.'
                )


class SsdbStatusWorker(QThread):
    """
    Writes the DJ's online/offline status. Going 'offline' also withdraws
    the DJ's published venue location on the server.

    The sign-in token is captured when the worker is CREATED, not when it
    runs, so signing out right after stopping a show (which clears the
    token) can't stop this final "go offline" write from going through.
    """
    done = pyqtSignal(bool, str)   # success, error_msg

    def __init__(self, user_id: str, status: str):
        super().__init__()
        self._user_id = user_id
        self._status  = status
        self._token   = _get_ssdb_token()

    def run(self):
        result = _run_helper(
            'update_status', self._user_id, self._status,
            extra_env={'SSDB_TOKEN': self._token},
        )
        self.done.emit(result.get('success', False), result.get('error', ''))


class SsdbLocationWorker(QThread):
    """
    Publishes (lat/lon given) or withdraws (lat is None) the DJ's venue
    location on SongSlipDB — stored in passworddb.login's latitude,
    longitude and location_updated columns, for the guest request app.
    Token captured at creation for the same reason as SsdbStatusWorker.
    """
    done = pyqtSignal(bool, str)   # success, error_msg

    def __init__(self, user_id: str, lat=None, lon=None, radius=None):
        super().__init__()
        self._user_id = user_id
        self._lat     = lat
        self._lon     = lon
        self._radius  = radius
        self._token   = _get_ssdb_token()

    def run(self):
        env = {'SSDB_TOKEN': self._token}
        if self._lat is None or self._lon is None:
            result = _run_helper('clear_location', self._user_id, extra_env=env)
        else:
            args = ['set_location', self._user_id,
                    f'{float(self._lat):.6f}', f'{float(self._lon):.6f}']
            if self._radius is not None:
                args.append(str(_clean_radius(self._radius)))
            result = _run_helper(*args, extra_env=env)
            if result.get('success') and self._radius is not None \
                    and result.get('radius_saved') is False:
                print('[Requests] Warning: location published, but this '
                      'SongSlipDB database has no location_radius column yet '
                      '— radius not saved')
        self.done.emit(result.get('success', False), result.get('error', ''))


class SsdbLogoutWorker(QThread):
    """
    Revokes the sign-in token on the server. The token is captured at
    creation and the caller clears the in-memory copy straight away, so a
    quick sign-in again can never be undone by this worker finishing late.
    """
    done = pyqtSignal(bool, str)

    def __init__(self, token: str):
        super().__init__()
        self._token = token

    def run(self):
        if not self._token:
            self.done.emit(True, '')
            return
        result = _run_helper('logout', timeout=8, extra_env={'SSDB_TOKEN': self._token})
        self.done.emit(result.get('success', False), result.get('error', ''))


class SsdbFetchWorker(QThread):
    results = pyqtSignal(list)
    error   = pyqtSignal(str)

    def __init__(self, user_id: str, username: str):
        super().__init__()
        self._user_id  = user_id
        self._username = username

    def run(self):
        """
        CLASS: SsdbFetchWorker

        Fetch live requests from SongSlipDB via ssdb_helper subprocess.

        Timeout reduced from 15 s (the _run_helper default) to 8 s so the
        QThread itself exits well within the 10 s watchdog window.  This
        gives the watchdog a 2 s gap to fire and clean up before the next
        refresh-timer tick, preventing any overlap between a slow network
        response and a fresh fetch attempt.
        """
        result = _run_helper(
            'fetch',
            self._user_id,
            self._username,
            timeout=8       # 8 s — must be less than the 10 s watchdog
        )
        if result.get('success'):
            self.results.emit(result.get('requests', []))
        else:
            self.error.emit(
                result.get('error', 'Could not fetch requests.')
            )


class SsdbDeleteWorker(QThread):
    done  = pyqtSignal(bool, str)

    def __init__(self, user_id: str, username: str, request_id):
        super().__init__()
        self._user_id    = user_id
        self._username   = username
        self._request_id = str(request_id)

    def run(self):
        result = _run_helper('delete', self._user_id, self._username, self._request_id)
        self.done.emit(result.get('success', False), result.get('error', ''))


class SsdbUpdateWorker(QThread):
    done  = pyqtSignal(bool, str)

    def __init__(self, user_id: str, username: str, request_id, fields: dict):
        super().__init__()
        self._user_id    = user_id
        self._username   = username
        self._request_id = str(request_id)
        self._fields     = fields

    def run(self):
        result = _run_helper(
            'update', self._user_id, self._username,
            self._request_id, json.dumps(self._fields)
        )
        self.done.emit(result.get('success', False), result.get('error', ''))

class SsdbFetchTickerWorker(QThread):
    result  = pyqtSignal(str)    # the message string
    error   = pyqtSignal(str)

    def __init__(self, user_id: str, username: str):
        super().__init__()
        self._user_id  = user_id
        self._username = username

    def run(self):
        result = _run_helper('fetch_ticker', self._user_id, self._username)
        if result.get('success'):
            self.result.emit(result.get('message', ''))
        else:
            self.error.emit(result.get('error', 'Could not fetch ticker.'))


class SsdbUpdateTickerWorker(QThread):
    done  = pyqtSignal(bool, str)

    def __init__(self, user_id: str, message: str):
        super().__init__()
        self._user_id = user_id
        self._message = message

    def run(self):
        result = _run_helper('update_ticker', self._user_id, self._message)
        self.done.emit(result.get('success', False), result.get('error', ''))


class SsdbFixAndDismissWorker(QThread):
    """Updates karaoke tracks remote DB and removes the error report in one helper call."""
    done = pyqtSignal(bool, str, str)   # success, error_msg, file_path

    def __init__(self, user_id: str, username: str,
                 song_id: str, error_id: str,
                 artist: str, title: str, disc: str, track_no: str,
                 file_path: str = ''):
        super().__init__()
        self._user_id   = user_id
        self._username  = username
        self._song_id   = song_id
        self._error_id  = error_id
        self._artist    = artist
        self._title     = title
        self._disc      = disc
        self._track_no  = track_no
        self._file_path = file_path

    def run(self):
        result = _run_helper(
            'fix_and_dismiss',
            self._user_id, self._username,
            self._song_id, self._error_id,
            self._artist, self._title, self._disc, self._track_no,
            timeout=25
        )
        if result.get('success'):
            self.done.emit(True, '', self._file_path)
        else:
            self.done.emit(False, result.get('error', 'Unknown error'), '')


class SsdbDismissErrorWorker(QThread):
    done = pyqtSignal(bool, str)

    def __init__(self, user_id: str, username: str, error_id: str):
        super().__init__()
        self._user_id  = user_id
        self._username = username
        self._error_id = error_id

    def run(self):
        result = _run_helper('dismiss_error', self._user_id, self._username,
                             self._error_id, timeout=15)
        self.done.emit(result.get('success', False), result.get('error', ''))


# =============================================================================
#  LocalLibraryEditWorker
#  Updates artist/title/disc/track in local SQLite then optionally in the
#  remote karaoke tracks table matched by FilePath.
#  Module-level — Win11 safe, no inner pyqtSignal.
# =============================================================================
class LocalLibraryEditWorker(QThread):
    done = pyqtSignal(bool, bool, int, str)
    # done(local_ok, remote_ok, remote_rows_affected, error_msg)

    def __init__(self, entry: dict,
                 artist: str, title: str, disc: str, track_no: str,
                 remote_user_id: str = '', remote_username: str = ''):
        super().__init__()
        self._entry          = entry
        self._artist         = artist
        self._title          = title
        self._disc           = disc
        self._track_no       = track_no
        self._remote_user_id = remote_user_id
        self._remote_username= remote_username

    def run(self):
        cdg_path  = self._entry.get('cdg_path',   '') or ''
        zip_src   = self._entry.get('zip_source',  '') or ''
        audio_path= self._entry.get('audio_path',  '') or ''

        # ── Local SQLite ──────────────────────────────────────────────────
        local_ok = False
        try:
            con = get_db()
            # Update by every path column that could identify this row
            con.execute(
                "UPDATE songs SET artist=?, title=?, disc=?, track=? "
                "WHERE cdg_path=?",
                (self._artist, self._title, self._disc,
                 self._track_no, cdg_path)
            )
            # Also catch ZIP-only entries keyed by zip_source
            if zip_src:
                con.execute(
                    "UPDATE songs SET artist=?, title=?, disc=?, track=? "
                    "WHERE zip_source=? AND cdg_path!=?",
                    (self._artist, self._title, self._disc,
                     self._track_no, zip_src, cdg_path)
                )
            con.commit()
            con.close()
            local_ok = True
        except Exception as e:
            print(f'[LocalLibraryEdit] SQLite error: {e}')
            self.done.emit(False, False, 0, str(e))
            return

        # ── Remote karaoke tracks (optional) ─────────────────────────────
        if not self._remote_user_id:
            self.done.emit(local_ok, True, 0, '')
            return

        # Determine the FilePath to match on remote:
        # ZIP entries → use the zip file path (zip_source without ZIP:: prefix)
        # CDG entries → use the cdg_path
        if zip_src:
            remote_filepath = zip_src
        elif cdg_path and not cdg_path.startswith('ZIP::'):
            remote_filepath = cdg_path
        else:
            # Virtual ZIP:: entry — strip prefix
            remote_filepath = cdg_path[5:] if cdg_path.startswith('ZIP::') else cdg_path

        result = _run_helper(
            'update_track_by_filepath',
            self._remote_user_id,
            self._remote_username,
            remote_filepath,
            self._artist,
            self._title,
            self._disc,
            self._track_no,
            timeout=25
        )

        if result.get('success'):
            self.done.emit(
                local_ok, True,
                result.get('rows_affected', 0), ''
            )
        else:
            self.done.emit(
                local_ok, False, 0,
                result.get('error', 'Unknown remote error')
            )


# =============================================================================
#  SwapTitleArtistWorker
#  Swaps Title <-> Artist for one or many selected local library tracks in
#  a single batch — local SQLite for every row, remote SongSlipDB for every
#  row too if signed in. Runs entirely on one background QThread so a large
#  batch (20+ tracks, each needing its own remote round trip) never blocks
#  the UI, and reports one combined result when the whole batch is done.
#
#  Win11 safety note: the remote call goes through _run_helper(), which
#  spawns a subprocess (Popen) from this background thread — the SAME
#  established, pre-existing pattern already used by LocalLibraryEditWorker
#  just above, DeleteTrackWorker, and every SsdbXxxWorker in this app. This
#  is NOT a QProcess-based treatment (that was only ever needed for the old
#  YouTube download path, removed in V2.5) — it's this app's existing,
#  accepted convention for the SongSlipDB bridge, applied consistently rather than introducing
#  a third pattern just for this feature.
# =============================================================================
class SwapTitleArtistWorker(QThread):
    """
    Swaps Title and Artist for one or more selected local library tracks.

    ZIP and video files are renamed on disk to match (same convention as
    Edit Track Info), so a rescan doesn't undo the swap by re-reading the
    old order from the filename. Bare CDG+audio pairs stay metadata-only
    (same as Edit Track Info's own scope). Renamed tracks sync remotely
    via rename_and_update_track; non-renamed tracks sync via a single
    batched upsert.
    """
    progress     = pyqtSignal(int, int)   # (done_count, total_count)
    finished_all = pyqtSignal(dict)
    # finished_all({'total': int, 'local_ok': int, 'local_failed': int,
    #               'remote_ok': int, 'remote_failed': int,
    #               'remote_requested': bool, 'errors': [str, ...],
    #               'renamed': int})

    def __init__(self, entries: list,
                 remote_user_id: str = '', remote_username: str = ''):
        super().__init__()
        self._entries         = entries
        self._remote_user_id  = remote_user_id
        self._remote_username = remote_username

    def _rename_on_disk(self, old_path: str, new_stem: str) -> tuple:
        """Attempt the rename with retry for transient Windows file locks
        (a track that was just playing can still be held for a moment) —
        same 5-attempt pattern ZipRenameWorker/Mp4RenameWorker already
        use. Returns (new_path, error_or_empty)."""
        new_path = _resolve_rename_path_silent(old_path, new_stem)
        if os.path.normcase(new_path) == os.path.normcase(old_path):
            return old_path, ''   # no change needed

        last_err = None
        for attempt in range(5):
            try:
                os.rename(old_path, new_path)
                return new_path, ''
            except PermissionError as e:
                last_err = e
                time.sleep(0.4)
            except Exception as e:
                last_err = e
                break
        return old_path, str(last_err) if last_err else 'rename failed'

    def run(self):
        total  = len(self._entries)
        result = {
            'total': total, 'local_ok': 0, 'local_failed': 0,
            'remote_ok': 0, 'remote_failed': 0,
            'remote_requested': bool(self._remote_user_id), 'errors': [],
            'renamed': 0,
        }

        remote_batch = []   # non-renamed (bare CDG) entries, sent in one call

        for i, e in enumerate(self._entries, start=1):
            cdg_path   = e.get('cdg_path',   '') or ''
            zip_src    = e.get('zip_source', '') or ''
            old_title  = e.get('title',  '') or ''
            old_artist = e.get('artist', '') or ''
            disc       = e.get('disc',  '') or ''
            track_no   = e.get('track', '') or ''
            # The swap itself.
            new_title, new_artist = old_artist, old_title

            is_zip   = bool(zip_src or cdg_path.startswith('ZIP::'))
            is_video = _is_video_file(cdg_path) or _is_video_file(zip_src)

            if is_zip or is_video:
                old_path = (
                    zip_src if zip_src else
                    (cdg_path[5:] if cdg_path.startswith('ZIP::') else cdg_path)
                )
                if is_zip:
                    new_stem = _build_zip_filename(
                        disc, track_no, new_artist, new_title
                    )
                else:
                    ext = os.path.splitext(old_path)[1] or '.mp4'
                    new_stem = _build_media_filename(
                        disc, track_no, new_artist, new_title, ext
                    )

                new_path, rename_err = self._rename_on_disk(old_path, new_stem)
                renamed = (os.path.normcase(new_path) != os.path.normcase(old_path))
                if rename_err:
                    result['local_failed'] += 1
                    result['errors'].append(
                        f"{old_title or old_artist}: file rename — {rename_err}"
                    )
                    self.progress.emit(i, total)
                    continue
                if renamed:
                    result['renamed'] += 1

                local_ok = False
                try:
                    con = get_db()
                    if is_zip:
                        new_virtual = f'ZIP::{new_path}'
                        con.execute(
                            "UPDATE songs SET cdg_path=?, audio_path=?, "
                            "zip_source=?, artist=?, title=? "
                            "WHERE cdg_path=? OR zip_source=?",
                            (new_virtual, new_virtual, new_path,
                             new_artist, new_title, cdg_path, zip_src)
                        )
                    else:
                        con.execute(
                            "UPDATE songs SET cdg_path=?, audio_path=?, "
                            "folder=?, artist=?, title=? "
                            "WHERE cdg_path=? OR audio_path=?",
                            (new_path, new_path, os.path.dirname(new_path),
                             new_artist, new_title, cdg_path, cdg_path)
                        )
                    con.commit()
                    con.close()
                    local_ok = True
                    result['local_ok'] += 1
                except Exception as ex:
                    result['local_failed'] += 1
                    result['errors'].append(f"{old_title or old_artist}: local — {ex}")

                if self._remote_user_id and local_ok:
                    r = _run_helper(
                        'rename_and_update_track',
                        self._remote_user_id, self._remote_username,
                        old_path, new_path,
                        new_artist, new_title, disc, track_no,
                        timeout=25
                    )
                    rows_affected = r.get('rows_affected', 0)
                    if r.get('success') and rows_affected > 0:
                        result['remote_ok'] += 1
                    elif r.get('success') and rows_affected == 0:
                        # rows_affected==0: track was never pushed remotely
                        # before, so the UPDATE matched nothing — insert
                        # it fresh at the new path instead.
                        r2 = _run_helper_batch(
                            self._remote_user_id, self._remote_username,
                            [{
                                'artist': new_artist, 'title': new_title,
                                'disc': disc, 'track': track_no,
                                'filepath': new_path,
                            }],
                            timeout=30
                        )
                        if r2.get('success') and r2.get('inserted', 0) > 0:
                            result['remote_ok'] += 1
                        else:
                            result['remote_failed'] += 1
                            result['errors'].append(
                                f"{new_title}: online — could not create "
                                f"remote record: "
                                f"{r2.get('error', 'unknown error')}"
                            )
                    else:
                        result['remote_failed'] += 1
                        result['errors'].append(
                            f"{new_title}: online — "
                            f"{r.get('error', 'unknown error')}"
                        )

                self.progress.emit(i, total)
                continue

            # ── Bare CDG+audio pair — metadata only, same as Edit Track
            # Info's own scope for these (no rename option there either) ──
            local_ok = False
            try:
                con = get_db()
                con.execute(
                    "UPDATE songs SET artist=?, title=? WHERE cdg_path=?",
                    (new_artist, new_title, cdg_path)
                )
                con.commit()
                con.close()
                local_ok = True
                result['local_ok'] += 1
            except Exception as ex:
                result['local_failed'] += 1
                result['errors'].append(f"{old_title or old_artist}: local — {ex}")

            if self._remote_user_id and local_ok:
                remote_batch.append({
                    'artist':   new_artist,
                    'title':    new_title,
                    'disc':     disc,
                    'track':    track_no,
                    'filepath': cdg_path,
                })

            self.progress.emit(i, total)

        # ── One batched remote upsert covering the non-renamed entries ─────
        if remote_batch:
            r = _run_helper_batch(
                self._remote_user_id, self._remote_username, remote_batch,
                timeout=90
            )
            if r.get('success'):
                result['remote_ok']     = r.get('inserted', 0)
                row_errors               = r.get('errors', 0)
                result['remote_failed'] = row_errors
                if row_errors:
                    # ssdb_helper now returns the actual per-row exception
                    # text for up to 10 failed rows (error_details) instead
                    # of silently swallowing it — surface it directly here
                    # so the result popup shows the real reason, not just a
                    # count with "see console log" (which used to have
                    # nothing useful in it either).
                    details = r.get('error_details', [])
                    if details:
                        for d in details:
                            result['errors'].append(f"online — {d}")
                    else:
                        result['errors'].append(
                            f"{row_errors} track(s) failed to sync online "
                            f"(no detail returned)"
                        )
            else:
                result['remote_failed'] = len(remote_batch)
                result['errors'].append(
                    f"Online sync failed: {r.get('error', 'unknown error')}"
                )

        self.finished_all.emit(result)


# =============================================================================
#  ZipRenameWorker
#  Renames a ZIP on disk, updates local SQLite paths + metadata, then
#  optionally calls rename_and_update_track on the remote karaoke tracks DB.
#
#  If old_path == new_path (no rename needed, metadata-only change):
#    - Skips os.rename()
#    - Still updates local SQLite metadata fields
#    - Still updates remote metadata (uses update_track_by_filepath, not rename)
#
#  Module-level — Win11 safe.
# =============================================================================
class ZipRenameWorker(QThread):
    done = pyqtSignal(bool, bool, int, str, str, str)
    # done(local_ok, remote_ok, remote_rows, new_path, old_path, error_msg)

    def __init__(self, entry: dict,
                 new_path: str,
                 artist: str, title: str, disc: str, track_no: str,
                 remote_user_id: str = '',
                 remote_username: str = ''):
        super().__init__()
        self._entry           = entry
        self._new_path        = new_path       # fully resolved, conflict-free
        self._artist          = artist
        self._title           = title
        self._disc            = disc
        self._track_no        = track_no
        self._remote_user_id  = remote_user_id
        self._remote_username = remote_username

    def run(self):
        old_zip  = self._entry.get('zip_source', '') or ''
        old_cdg  = self._entry.get('cdg_path',   '') or ''

        # Derive old physical zip path
        if old_zip:
            old_path = old_zip
        elif old_cdg.startswith('ZIP::'):
            old_path = old_cdg[5:]
        else:
            old_path = old_cdg

        new_path   = self._new_path
        same_path  = (os.path.normcase(old_path) == os.path.normcase(new_path))

        # ── Step 1: Rename on disk (with retry for transient Win locks) ────
        if not same_path:
            renamed_ok = False
            last_err   = None
            # A ZIP just played/extracted can still be held for a moment while
            # VLC / the extractor releases its handle. Retry a few times with a
            # short pause so a transient WinError 5 (Access is denied) doesn't
            # fail the rename outright.
            for attempt in range(5):
                try:
                    os.rename(old_path, new_path)
                    renamed_ok = True
                    print(f'[ZipRename] Renamed: {os.path.basename(old_path)}'
                          f' → {os.path.basename(new_path)}'
                          f'{" (attempt " + str(attempt+1) + ")" if attempt else ""}')
                    break
                except PermissionError as e:
                    last_err = e
                    print(f'[ZipRename] Locked (attempt {attempt+1}/5) — '
                          f'retrying in 0.4s: {e}')
                    time.sleep(0.4)
                except Exception as e:
                    last_err = e
                    break   # non-lock error — do not retry
            if not renamed_ok:
                print(f'[ZipRename] os.rename failed after retries: {last_err}')
                self.done.emit(
                    False, False, 0, new_path, old_path,
                    f"The file is in use and could not be renamed.\n\n"
                    f"If the song was just playing, wait a moment and try "
                    f"again.\n\nDetails: {last_err}"
                )
                return

        # ── Step 2: Update local SQLite ───────────────────────────────────
        local_ok = False
        try:
            con          = get_db()
            new_virtual  = f'ZIP::{new_path}'
            new_audio    = f'ZIP::{new_path}'

            if same_path:
                # Metadata only — paths unchanged
                con.execute(
                    "UPDATE songs SET artist=?, title=?, disc=?, track=? "
                    "WHERE cdg_path=? OR zip_source=?",
                    (self._artist, self._title, self._disc, self._track_no,
                     old_cdg, old_zip)
                )
            else:
                # Full path update + metadata
                con.execute(
                    "UPDATE songs "
                    "SET cdg_path=?, audio_path=?, zip_source=?, "
                    "    artist=?, title=?, disc=?, track=? "
                    "WHERE cdg_path=? OR zip_source=?",
                    (new_virtual, new_audio, new_path,
                     self._artist, self._title, self._disc, self._track_no,
                     old_cdg, old_zip)
                )
            con.commit()
            con.close()
            local_ok = True
            print(f'[ZipRename] Local SQLite updated OK')
        except Exception as e:
            print(f'[ZipRename] SQLite error: {e}')
            self.done.emit(False, False, 0, new_path, old_path, str(e))
            return

        # ── Step 3: Remote update (optional) ─────────────────────────────
        if not self._remote_user_id:
            self.done.emit(local_ok, True, 0, new_path, old_path, '')
            return

        if same_path:
            # Metadata only on remote — match by existing FilePath
            result = _run_helper(
                'update_track_by_filepath',
                self._remote_user_id, self._remote_username,
                old_path,
                self._artist, self._title, self._disc, self._track_no,
                timeout=25
            )
        else:
            # Full rename on remote — update FilePath + metadata
            result = _run_helper(
                'rename_and_update_track',
                self._remote_user_id, self._remote_username,
                old_path, new_path,
                self._artist, self._title, self._disc, self._track_no,
                timeout=25
            )

        if result.get('success'):
            rows = result.get('rows_affected', 0)
            print(f'[ZipRename] Remote updated OK — {rows} row(s)')
            self.done.emit(local_ok, True, rows, new_path, old_path, '')
        else:
            err = result.get('error', 'Unknown remote error')
            print(f'[ZipRename] Remote error: {err}')
            self.done.emit(local_ok, False, 0, new_path, old_path, err)


#==============================================================================

class Mp4RenameWorker(QThread):
    """
    Renames a standalone media file (MP4 etc.) on disk, updates its local
    SQLite paths + metadata, then optionally updates the remote SongSlipDB
    karaoke tracks row via rename_and_update_track / update_track_by_filepath.

    Signal signature matches ZipRenameWorker.done so the same main-window
    handler (_on_zip_rename_done) can be reused:
        done(local_ok, remote_ok, remote_rows, new_path, old_path, error_msg)
    """
    done = pyqtSignal(bool, bool, int, str, str, str)

    def __init__(self, entry: dict,
                 new_path: str,
                 artist: str, title: str, disc: str, track_no: str,
                 remote_user_id: str = '',
                 remote_username: str = ''):
        super().__init__()
        self._entry           = entry
        self._new_path        = new_path
        self._artist          = artist
        self._title           = title
        self._disc            = disc
        self._track_no        = track_no
        self._remote_user_id  = remote_user_id
        self._remote_username = remote_username

    def run(self):
        old_cdg = self._entry.get('cdg_path',   '') or ''
        old_zs  = self._entry.get('zip_source', '') or ''
        # For a plain video the file path is the cdg_path (no ZIP:: prefix).
        old_path = old_cdg if old_cdg and not old_cdg.startswith('ZIP::') \
            else (old_zs or old_cdg)

        new_path  = self._new_path
        same_path = (os.path.normcase(old_path) == os.path.normcase(new_path))

        # ── Step 1: rename on disk (with retry for transient Win locks) ────
        if not same_path:
            renamed_ok = False
            last_err   = None
            # A video that was just played can still be held for a moment while
            # VLC releases its handle. Retry a few times with a short pause so a
            # transient WinError 5 (Access is denied) doesn't fail the rename.
            for attempt in range(5):
                try:
                    os.rename(old_path, new_path)
                    renamed_ok = True
                    print(f'[Mp4Rename] Renamed: {os.path.basename(old_path)}'
                          f' → {os.path.basename(new_path)}'
                          f'{" (attempt " + str(attempt+1) + ")" if attempt else ""}')
                    break
                except PermissionError as e:
                    last_err = e
                    print(f'[Mp4Rename] Locked (attempt {attempt+1}/5) — '
                          f'retrying in 0.4s: {e}')
                    time.sleep(0.4)
                except Exception as e:
                    last_err = e
                    break   # non-lock error — do not retry
            if not renamed_ok:
                print(f'[Mp4Rename] os.rename failed after retries: {last_err}')
                self.done.emit(
                    False, False, 0, new_path, old_path,
                    f"The file is in use and could not be renamed.\n\n"
                    f"If the video was just playing, wait a moment and try "
                    f"again.\n\nDetails: {last_err}"
                )
                return

        # ── Step 2: local SQLite ──────────────────────────────────────────
        local_ok = False
        try:
            con = get_db()
            new_folder = os.path.dirname(new_path)
            if same_path:
                con.execute(
                    "UPDATE songs SET artist=?, title=?, disc=?, track=? "
                    "WHERE cdg_path=? OR audio_path=?",
                    (self._artist, self._title, self._disc, self._track_no,
                     old_path, old_path)
                )
            else:
                con.execute(
                    "UPDATE songs "
                    "SET cdg_path=?, audio_path=?, folder=?, "
                    "    artist=?, title=?, disc=?, track=? "
                    "WHERE cdg_path=? OR audio_path=?",
                    (new_path, new_path, new_folder,
                     self._artist, self._title, self._disc, self._track_no,
                     old_path, old_path)
                )
            con.commit()
            con.close()
            local_ok = True
        except Exception as e:
            print(f'[Mp4Rename] SQLite error: {e}')
            self.done.emit(False, False, 0, new_path, old_path, str(e))
            return

        # ── Step 3: remote (optional) ─────────────────────────────────────
        if not self._remote_user_id:
            self.done.emit(local_ok, True, 0, new_path, old_path, '')
            return

        if same_path:
            result = _run_helper(
                'update_track_by_filepath',
                self._remote_user_id, self._remote_username,
                old_path,
                self._artist, self._title, self._disc, self._track_no,
                timeout=25
            )
        else:
            result = _run_helper(
                'rename_and_update_track',
                self._remote_user_id, self._remote_username,
                old_path, new_path,
                self._artist, self._title, self._disc, self._track_no,
                timeout=25
            )

        if result.get('success'):
            self.done.emit(
                local_ok, True, result.get('rows_affected', 0),
                new_path, old_path, ''
            )
        else:
            self.done.emit(
                local_ok, False, 0, new_path, old_path,
                result.get('error', 'Unknown remote error')
            )


# =============================================================================
#  LOCAL TRACK EDIT DIALOG
#  Opened from the Local CDG tab context menu.
#  Shows current metadata pre-filled with the filepath read-only at the bottom.
# =============================================================================
class LocalTrackEditDialog(QDialog):
    def __init__(self, entry: dict, parent=None):
        super().__init__(parent)
        self._entry = entry

        self.setWindowTitle("Edit Track Info")
        self.setWindowFlag(Qt.WindowType.Window)
        self.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint, False)
        self.setWindowModality(Qt.WindowModality.ApplicationModal)
        self.setFixedSize(520, 420)
        self.setStyleSheet(SS)

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 18)
        root.setSpacing(10)

        heading = QLabel("Edit Track Info")
        heading.setStyleSheet(
            f"font-size:15px;font-weight:bold;color:{TEXT_PRIMARY};"
            "background:transparent;"
        )
        root.addWidget(heading)

        sub = QLabel(
            "Correct the metadata below. "
            "Changes update your local library and, if you are signed in, "
            "your online SongSlipDB library."
        )
        sub.setStyleSheet(
            f"font-size:11px;color:{TEXT_SECONDARY};background:transparent;"
        )
        sub.setWordWrap(True)
        root.addWidget(sub)

        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet(f"color:{BORDER};")
        root.addWidget(sep)

        # ── Editable fields ───────────────────────────────────────────────
        form = QFormLayout()
        form.setSpacing(14)
        form.setContentsMargins(0, 6, 0, 6)
        form.setLabelAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        form.setFieldGrowthPolicy(
            QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow
        )

        def _lbl(text: str) -> QLabel:
            l = QLabel(text)
            l.setStyleSheet(
                f"color:{TEXT_SECONDARY};background:transparent;"
            )
            l.setMinimumWidth(80)
            return l

        self.artist_ed = QLineEdit(entry.get('artist', '') or '')
        self.title_ed  = QLineEdit(entry.get('title',  '') or '')
        self.disc_ed   = QLineEdit(entry.get('disc',   '') or '')
        self.track_ed  = QLineEdit(str(entry.get('track', '') or ''))

        for ed in (self.artist_ed, self.title_ed,
                   self.disc_ed,   self.track_ed):
            ed.setFixedHeight(36)
            ed.setStyleSheet(
                f"QLineEdit {{"
                f"background:{CARD_BG};"
                f"border:1px solid {BORDER};"
                f"border-radius:4px;"
                f"padding:4px 10px;"
                f"color:{TEXT_PRIMARY};"
                f"font-size:13px;"
                f"}}"
                f"QLineEdit:focus {{ border:1px solid {ACCENT}; }}"
            )

        form.addRow(_lbl("Artist:"),     self.artist_ed)
        form.addRow(_lbl("Track Name:"), self.title_ed)
        form.addRow(_lbl("Disc:"),       self.disc_ed)
        form.addRow(_lbl("Track #:"),    self.track_ed)
        root.addLayout(form)

        # ── Rename checkbox (ZIP entries and standalone video files) ──────
        cdg_path = entry.get('cdg_path',  '') or ''
        zip_src  = entry.get('zip_source','') or ''
        self._is_zip = bool(
            zip_src or cdg_path.startswith('ZIP::')
        )
        # A standalone video file (downloaded MP4 or scanned video) can also
        # be renamed on disk to match its corrected metadata.
        self._is_video = _is_video_file(cdg_path) or _is_video_file(zip_src)

        if self._is_zip:
            _noun = "ZIP file"
        elif self._is_video:
            _noun = "video file"
        else:
            _noun = ""

        if self._is_zip or self._is_video:
            self.rename_chk = QPushButton(
                f"Rename {_noun} on disk to match new info"
            )
            self.rename_chk.setCheckable(True)
            _box_toggle(self.rename_chk)
            self.rename_chk.setChecked(True)
            self.rename_chk.setFixedHeight(28)
            self.rename_chk.setStyleSheet(
                "QPushButton{background:transparent;border:none;"
                f"color:#02df87;font-size:11px;"
                "font-weight:bold;text-align:left;padding:0;}"
                "QPushButton:!checked{"
                f"color:{TEXT_SECONDARY};font-weight:normal;}}"
                f"QPushButton:hover{{color:{ACCENT2};}}"
            )
            self.rename_chk.toggled.connect(
                lambda chk, noun=_noun: self.rename_chk.setText(
                    f"Rename {noun} on disk to match new info"
                    if chk else
                    f"Rename {noun} on disk to match new info"
                )
            )
            root.addWidget(self.rename_chk)
        else:
            self.rename_chk = None
            self._is_video  = False

        # ── FilePath (read-only) ──────────────────────────────────────────
        fp_frame = QFrame()
        fp_frame.setStyleSheet(
            f"background:#111;border:1px solid {BORDER};border-radius:4px;"
        )
        fp_lo = QVBoxLayout(fp_frame)
        fp_lo.setContentsMargins(8, 5, 8, 5)
        fp_lo.setSpacing(1)

        fp_hdr = QLabel("File path (read-only)")
        fp_hdr.setStyleSheet(
            f"font-size:9px;color:{TEXT_SECONDARY};"
            "background:transparent;border:none;"
        )

        # Show zip_source if available, else cdg_path
        display_path = (
            entry.get('zip_source', '') or
            entry.get('cdg_path',   '') or
            entry.get('audio_path', '') or
            ''
        )
        # Strip ZIP:: prefix for display
        if display_path.startswith('ZIP::'):
            display_path = display_path[5:]

        fp_val = QLabel(display_path)
        fp_val.setStyleSheet(
            f"font-size:10px;color:{TEXT_PRIMARY};"
            "background:transparent;border:none;"
        )
        fp_val.setWordWrap(True)

        fp_lo.addWidget(fp_hdr)
        fp_lo.addWidget(fp_val)
        root.addWidget(fp_frame)

        root.addStretch()

        btn_sep = QFrame()
        btn_sep.setFrameShape(QFrame.Shape.HLine)
        btn_sep.setStyleSheet(f"color:{BORDER};")
        root.addWidget(btn_sep)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        btn_row.addStretch()

        cancel_btn = QPushButton("Cancel")
        cancel_btn.setFixedHeight(34)
        cancel_btn.setMinimumWidth(90)
        cancel_btn.clicked.connect(self.reject)

        self.save_btn = QPushButton("Save Changes")
        self.save_btn.setObjectName("accent")
        self.save_btn.setFixedHeight(34)
        self.save_btn.setMinimumWidth(130)
        self.save_btn.clicked.connect(self._on_save)

        btn_row.addWidget(cancel_btn)
        btn_row.addWidget(self.save_btn)
        root.addLayout(btn_row)

    def showEvent(self, event):
        super().showEvent(event)
        p = self.parent()
        if p and hasattr(p, 'geometry'):
            g = p.geometry()
            self.move(
                g.x() + (g.width()  - self.width())  // 2,
                g.y() + (g.height() - self.height()) // 2,
            )
        self.artist_ed.setFocus()
        self.artist_ed.selectAll()

    def _on_save(self):
        if not self.title_ed.text().strip():
            self.title_ed.setPlaceholderText("Required")
            self.title_ed.setFocus()
            return
        self.accept()

    def get_result(self) -> dict:
        return {
            'artist':   self.artist_ed.text().strip(),
            'title':    self.title_ed.text().strip(),
            'disc':     self.disc_ed.text().strip(),
            'track_no': self.track_ed.text().strip(),
        }
    def get_rename(self) -> bool:
        """True if the host wants the ZIP file renamed on disk."""
        if self.rename_chk is None:
            return False
        return self.rename_chk.isChecked()    

# =============================================================================
#  Track Error QThread Workers  (module-level — Win11 safe, no inner classes)
# =============================================================================

class SsdbFetchErrorsWorker(QThread):
    results = pyqtSignal(list)
    error   = pyqtSignal(str)

    def __init__(self, user_id: str, username: str):
        super().__init__()
        self._user_id  = user_id
        self._username = username

    def run(self):
        result = _run_helper('fetch_errors', self._user_id, self._username, timeout=20)
        if result.get('success'):
            self.results.emit(result.get('errors', []))
        else:
            self.error.emit(result.get('error', 'Could not fetch track errors.'))


# =============================================================================
#  TRACK EDIT DIALOG
#  Pure UI — caller reads .get_result() after accept().
#  TrackErrorsDialog owns all workers; this dialog only collects field values.
# =============================================================================
class TrackEditDialog(QDialog):
    def __init__(self, error_row: dict, parent=None):
        super().__init__(parent)
        self._row = error_row

        self.setWindowTitle("Edit Track Info")
        self.setWindowFlag(Qt.WindowType.Window)
        self.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint, False)
        self.setWindowModality(Qt.WindowModality.ApplicationModal)
        self.setFixedSize(500, 320)
        self.setStyleSheet(SS)

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 18)
        root.setSpacing(12)

        heading = QLabel("Edit Track Info")
        heading.setStyleSheet(
            f"font-size:15px;font-weight:bold;color:{TEXT_PRIMARY};"
            "background:transparent;"
        )
        root.addWidget(heading)

        sub = QLabel(
            "Correct the track metadata below. "
            "Changes will be saved to the remote library and your local database, "
            "and the error report will be dismissed."
        )
        sub.setStyleSheet(
            f"font-size:11px;color:{TEXT_SECONDARY};background:transparent;"
        )
        sub.setWordWrap(True)
        root.addWidget(sub)

        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet(f"color:{BORDER};")
        root.addWidget(sep)

        form = QFormLayout()
        form.setSpacing(10)
        form.setLabelAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )

        def _lbl(text: str) -> QLabel:
            l = QLabel(text)
            l.setStyleSheet(
                f"color:{TEXT_SECONDARY};background:transparent;"
            )
            return l

        self.artist_ed = QLineEdit(error_row.get('ArtistName', '') or '')
        self.title_ed  = QLineEdit(error_row.get('TrackName',  '') or '')
        self.disc_ed   = QLineEdit(error_row.get('DiscName',   '') or '')
        self.track_ed  = QLineEdit(str(error_row.get('TrackNo', '') or ''))

        for ed in (self.artist_ed, self.title_ed, self.disc_ed, self.track_ed):
            ed.setFixedHeight(34)

        form.addRow(_lbl("Artist:"),      self.artist_ed)
        form.addRow(_lbl("Track Name:"),  self.title_ed)
        form.addRow(_lbl("Disc:"),        self.disc_ed)
        form.addRow(_lbl("Track #:"),     self.track_ed)
        root.addLayout(form)

        root.addStretch()

        btn_sep = QFrame()
        btn_sep.setFrameShape(QFrame.Shape.HLine)
        btn_sep.setStyleSheet(f"color:{BORDER};")
        root.addWidget(btn_sep)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        btn_row.addStretch()

        cancel_btn = QPushButton("Cancel")
        cancel_btn.setFixedHeight(34)
        cancel_btn.setMinimumWidth(90)
        cancel_btn.clicked.connect(self.reject)

        self.save_btn = QPushButton("Save & Fix")
        self.save_btn.setObjectName("accent")
        self.save_btn.setFixedHeight(34)
        self.save_btn.setMinimumWidth(120)
        self.save_btn.clicked.connect(self._on_save)

        btn_row.addWidget(cancel_btn)
        btn_row.addWidget(self.save_btn)
        root.addLayout(btn_row)

    def showEvent(self, event):
        super().showEvent(event)
        p = self.parent()
        if p and hasattr(p, 'geometry'):
            g = p.geometry()
            self.move(
                g.x() + (g.width()  - self.width())  // 2,
                g.y() + (g.height() - self.height()) // 2,
            )
        self.artist_ed.setFocus()
        self.artist_ed.selectAll()

    def _on_save(self):
        if not self.title_ed.text().strip():
            self.title_ed.setPlaceholderText("Required")
            self.title_ed.setFocus()
            return
        self.accept()

    def get_result(self) -> dict:
        return {
            'artist':   self.artist_ed.text().strip(),
            'title':    self.title_ed.text().strip(),
            'disc':     self.disc_ed.text().strip(),
            'track_no': self.track_ed.text().strip(),
        }

# =============================================================================
#  TRACK ERRORS DIALOG
#  Opened when host clicks "🔧 To Fix" in the Requests tab.
#  One fetch when the dialog opens; manual ↺ Refresh available.
#  Double-click or Edit & Fix → TrackEditDialog → SsdbFixAndDismissWorker.
#  Right-click Dismiss → SsdbDismissErrorWorker (no metadata change).
# =============================================================================
class TrackErrorsDialog(QDialog):
    def __init__(self, user_id: str, username: str, parent=None):
        super().__init__(parent)
        self._user_id  = user_id
        self._username = username
        self._errors   = []
        self._pending_fix: dict = {}

        self._fetch_worker        = None
        self._fix_worker          = None
        self._dismiss_worker      = None
        self._zip_rename_worker   = None
        self._pending_error_id    = ''     # error_id to dismiss after rename
        self._pending_tbl_row     = -1     # table row to remove after rename

        self.setWindowTitle("Track Error Reports")
        self.setWindowFlag(Qt.WindowType.Window)
        self.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint, False)
        self.setWindowModality(Qt.WindowModality.ApplicationModal)
        self.resize(780, 500)
        self.setStyleSheet(SS)

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 12, 14, 12)
        root.setSpacing(8)

        # ── Header ────────────────────────────────────────────────────────
        hdr = QHBoxLayout()
        title_lbl = QLabel("Guest-Reported Track Errors")
        title_lbl.setStyleSheet(
            f"font-size:14px;font-weight:bold;color:{TEXT_PRIMARY};"
            "background:transparent;"
        )
        hdr.addWidget(title_lbl)
        hdr.addStretch()

        refresh_btn = QPushButton("Refresh")
        refresh_btn.setFixedHeight(28)
        refresh_btn.clicked.connect(self._fetch)
        hdr.addWidget(refresh_btn)
        root.addLayout(hdr)

        hint = QLabel(
            "Double-click a row to edit and fix the track info. "
            "Right-click for options. "
            "Fixing saves the corrected metadata to the remote library and your local database."
        )
        hint.setStyleSheet(
            f"font-size:11px;color:{TEXT_SECONDARY};background:transparent;"
        )
        hint.setWordWrap(True)
        root.addWidget(hint)

        # ── Status label ──────────────────────────────────────────────────
        self.status_lbl = QLabel("Loading…")
        self.status_lbl.setStyleSheet(
            f"font-size:11px;color:{TEXT_SECONDARY};background:transparent;"
        )
        root.addWidget(self.status_lbl)

        # ── Table ─────────────────────────────────────────────────────────
        self.table = QTableWidget()
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels(
            ['Disc', 'Track #', 'Artist', 'Track Name', 'FilePath']
        )
        self.table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        self.table.setSelectionMode(
            QAbstractItemView.SelectionMode.SingleSelection
        )
        self.table.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )
        self.table.setSortingEnabled(True)
        self.table.setAlternatingRowColors(True)
        self.table.setShowGrid(False)
        self.table.setWordWrap(False)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(28)
        self.table.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
        )
        self.table.setHorizontalScrollMode(
            QAbstractItemView.ScrollMode.ScrollPerPixel
        )
        self.table.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
        )
        self.table.setVerticalScrollMode(
            QAbstractItemView.ScrollMode.ScrollPerPixel
        )
        self.table.setStyleSheet(
            f"QTableWidget::item:alternate{{background:#161616;}}"
        )

        hh = self.table.horizontalHeader()
        hh.setSortIndicatorShown(True)
        hh.setHighlightSections(False)
        hh.setStretchLastSection(False)
        hh.setMinimumSectionSize(50)
        for col in range(5):
            hh.setSectionResizeMode(col, QHeaderView.ResizeMode.Interactive)
        hh.setDefaultAlignment(
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        )

        self.table.setColumnWidth(0, 80)
        self.table.setColumnWidth(1, 65)
        self.table.setColumnWidth(2, 165)
        self.table.setColumnWidth(3, 210)
        self.table.setColumnWidth(4, 210)

        self.table.cellDoubleClicked.connect(self._on_dbl_click)
        self.table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self._ctx_menu)
        self.table.selectionModel().selectionChanged.connect(
            self._on_sel_changed
        )

        root.addWidget(self.table, 1)

        # ── Busy progress bar ─────────────────────────────────────────────
        self.busy_bar = QProgressBar()
        self.busy_bar.setRange(0, 0)
        self.busy_bar.setFixedHeight(4)
        root.addWidget(self.busy_bar)
        _set_progress_ghost(self.busy_bar, False)

        # ── Action buttons ────────────────────────────────────────────────
        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)

        self.edit_btn = QPushButton("Edit & Fix")
        self.edit_btn.setObjectName("accent")
        self.edit_btn.setFixedHeight(30)
        self.edit_btn.setEnabled(False)
        self.edit_btn.clicked.connect(
            lambda: self._on_edit_row(self.table.currentRow())
        )

        self.dismiss_btn = QPushButton("Dismiss")
        self.dismiss_btn.setFixedHeight(30)
        self.dismiss_btn.setEnabled(False)
        self.dismiss_btn.setToolTip("Remove this error report without changing the track")
        self.dismiss_btn.clicked.connect(
            lambda: self._on_dismiss(self.table.currentRow())
        )

        close_btn = QPushButton("Close")
        close_btn.setFixedHeight(30)
        close_btn.setMinimumWidth(80)
        close_btn.clicked.connect(self.accept)

        btn_row.addWidget(self.edit_btn)
        btn_row.addWidget(self.dismiss_btn)
        btn_row.addStretch()
        btn_row.addWidget(close_btn)
        root.addLayout(btn_row)

    # ── Center ────────────────────────────────────────────────────────────────

    def showEvent(self, event):
        super().showEvent(event)
        self._center()
        QTimer.singleShot(80, self._fetch)

    def done(self, r):
        """
        Overrides QDialog.done() rather than closeEvent.
        """
        for w in (self._fetch_worker, self._fix_worker,
                  self._dismiss_worker, self._zip_rename_worker):
            if w is None:
                continue
            try:
                if w.isRunning():
                    w.quit()
                    if not w.wait(3000):
                        w.terminate()
                        w.wait(1000)
            except Exception as ex:
                print(f'[TrackErrorsDialog] Worker stop error: {ex}')
        super().done(r)

    def _center(self):
        p = self.parent()
        if p and hasattr(p, 'geometry'):
            g = p.geometry()
            self.move(
                g.x() + (g.width()  - self.width())  // 2,
                g.y() + (g.height() - self.height()) // 2,
            )

    # ── Selection ─────────────────────────────────────────────────────────────

    def _on_sel_changed(self):
        has = self.table.currentRow() >= 0
        self.edit_btn.setEnabled(has)
        self.dismiss_btn.setEnabled(has)

    def _row_data(self, row: int) -> dict:
        if row < 0:
            return {}
        item = self.table.item(row, 0)
        return item.data(Qt.ItemDataRole.UserRole) if item else {}

    # ── Fetch ─────────────────────────────────────────────────────────────────

    def _fetch(self):
        if self._fetch_worker and self._fetch_worker.isRunning():
            return
        self.status_lbl.setText("Fetching error reports…")
        self.status_lbl.setStyleSheet(
            "font-size:11px;color:#f0a500;background:transparent;"
        )
        _set_progress_ghost(self.busy_bar, True)
        self.edit_btn.setEnabled(False)
        self.dismiss_btn.setEnabled(False)
        self._fetch_worker = SsdbFetchErrorsWorker(self._user_id, self._username)
        self._fetch_worker.results.connect(self._on_fetch_results)
        self._fetch_worker.error.connect(self._on_fetch_error)
        self._fetch_worker.start()

    def _on_fetch_results(self, rows: list):
        _set_progress_ghost(self.busy_bar, False)
        self._errors = rows
        self._populate(rows)
        n = len(rows)
        if n == 0:
            self.status_lbl.setText("No error reports — all tracks correct.")
            self.status_lbl.setStyleSheet(
                "font-size:11px;color:#02df87;background:transparent;"
            )
        else:
            self.status_lbl.setText(
                f"{n} error report{'s' if n != 1 else ''} awaiting review."
            )
            self.status_lbl.setStyleSheet(
                f"font-size:11px;color:{TEXT_SECONDARY};background:transparent;"
            )

    def _on_fetch_error(self, err: str):
        _set_progress_ghost(self.busy_bar, False)
        self.status_lbl.setText(f"{err}")
        self.status_lbl.setStyleSheet(
            f"font-size:11px;color:{ACCENT2};background:transparent;"
        )

    # ── Populate table ────────────────────────────────────────────────────────

    def _populate(self, rows: list):
        self.table.setSortingEnabled(False)
        self.table.setUpdatesEnabled(False)
        self.table.clearContents()
        self.table.setRowCount(len(rows))

        for i, row in enumerate(rows):
            disc_item = _NumericTableItem(str(row.get('DiscName', '')   or ''))
            disc_item.setData(Qt.ItemDataRole.UserRole, row)
            disc_item.setForeground(QColor(TEXT_SECONDARY))

            track_item = _NumericTableItem(str(row.get('TrackNo', '') or ''))
            track_item.setForeground(QColor(TEXT_SECONDARY))

            artist_item = QTableWidgetItem(str(row.get('ArtistName', '') or ''))
            artist_item.setForeground(QColor(TEXT_PRIMARY))

            title_item = QTableWidgetItem(str(row.get('TrackName', '') or ''))
            title_item.setForeground(QColor(TEXT_PRIMARY))

            path_item = QTableWidgetItem(str(row.get('FilePath', '') or ''))
            path_item.setForeground(QColor(TEXT_SECONDARY))

            self.table.setItem(i, 0, disc_item)
            self.table.setItem(i, 1, track_item)
            self.table.setItem(i, 2, artist_item)
            self.table.setItem(i, 3, title_item)
            self.table.setItem(i, 4, path_item)

        self.table.setUpdatesEnabled(True)
        self.table.setSortingEnabled(True)

    # ── Context menu ──────────────────────────────────────────────────────────

    def _ctx_menu(self, pos):
        row = self.table.rowAt(pos.y())
        if row < 0:
            return
        self.table.selectRow(row)
        menu     = QMenu(self)
        edit_act = menu.addAction("Edit & Fix Track Info")
        menu.addSeparator()
        dis_act  = menu.addAction("Dismiss  (No Fix)")
        act = menu.exec(self.table.mapToGlobal(pos))
        if act == edit_act:
            self._on_edit_row(row)
        elif act == dis_act:
            self._on_dismiss(row)

    # ── Double-click ──────────────────────────────────────────────────────────

    def _on_dbl_click(self, row: int, _col: int):
        self._on_edit_row(row)

    # ── Edit & Fix ────────────────────────────────────────────────────────────

    def _on_edit_row(self, row: int):
        if row < 0:
            return
        error_row = self._row_data(row)
        if not error_row:
            return

        # ── Block if currently playing ────────────────────────────────────
        main      = self.parent()
        file_path = str(error_row.get('FilePath', '') or '')
        if (hasattr(main, '_mode') and main._mode == 'cdg'
                and hasattr(main, '_current') and main._current):
            cur_cdg = getattr(main._current, 'cdg',     '') or ''
            cur_zip = getattr(main._current, 'zip_src', '') or ''
            if file_path and (
                file_path == cur_zip or
                f'ZIP::{file_path}' == cur_cdg
            ):
                QMessageBox.warning(
                    self,
                    "Track Currently Playing",
                    "This track is currently playing and cannot be edited.\n\n"
                    "Stop playback first, then try again."
                )
                return

        # ── Open edit dialog ──────────────────────────────────────────────
        # Build a minimal entry dict compatible with LocalTrackEditDialog
        entry_for_dlg = {
            'artist':     error_row.get('ArtistName', '') or '',
            'title':      error_row.get('TrackName',  '') or '',
            'disc':       error_row.get('DiscName',   '') or '',
            'track':      str(error_row.get('TrackNo', '') or ''),
            'cdg_path':   f"ZIP::{file_path}" if file_path.lower().endswith(
                              ('.zip', '.7z')) else file_path,
            'zip_source': file_path if file_path.lower().endswith(
                              ('.zip', '.7z')) else '',
            'audio_path': '',
        }

        dlg = LocalTrackEditDialog(entry_for_dlg, parent=self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return

        result    = dlg.get_result()
        do_rename = dlg.get_rename()
        is_zip    = dlg._is_zip

        # Remote creds from main window's signed-in state
        user_id   = getattr(main, 'req_tab', None)
        user_id   = getattr(user_id, '_user_id',  '') if user_id else ''
        username  = getattr(main, 'req_tab', None)
        username  = getattr(username, '_username', '') if username else ''
        signed_in = bool(user_id and username)

        error_id = str(error_row.get('id', '') or '')
        song_id  = str(error_row.get('SongId', '') or '')

        # ── Resolve rename path before starting worker ────────────────────
        new_path = ''
        if is_zip and do_rename:
            new_stem = _build_zip_filename(
                result['disc'], result['track_no'],
                result['artist'], result['title']
            )
            new_path = _resolve_rename_path(file_path, new_stem, self)
            if new_path == '':
                return   # user cancelled conflict dialog

        _set_progress_ghost(self.busy_bar, True)
        self.edit_btn.setEnabled(False)
        self.dismiss_btn.setEnabled(False)
        self.status_lbl.setText("Saving fix…")
        self.status_lbl.setStyleSheet(
            "font-size:11px;color:#f0a500;background:transparent;"
        )

        # Stash for post-rename dismiss
        self._pending_error_id = error_id
        self._pending_tbl_row  = row

        if is_zip and do_rename:
            # ── ZIP path: ZipRenameWorker + dismiss error report after ────
            self._zip_rename_worker = ZipRenameWorker(
                entry_for_dlg,
                new_path,
                result['artist'], result['title'],
                result['disc'],   result['track_no'],
                remote_user_id  = user_id  if signed_in else '',
                remote_username = username if signed_in else '',
            )
            self._zip_rename_worker.done.connect(
                lambda lok, rok, rrows, np, op, err:
                    self._on_zip_rename_done_for_error(
                        lok, rok, rrows, np, op, err,
                        result, signed_in, username
                    )
            )
            self._zip_rename_worker.start()
        else:
            # ── Non-ZIP or rename unchecked: existing metadata-only fix ───
            self._pending_fix = {
                'artist':   result['artist'],
                'title':    result['title'],
                'disc':     result['disc'],
                'track_no': result['track_no'],
                '_row':     row,
            }
            self._fix_worker = SsdbFixAndDismissWorker(
                user_id  if signed_in else '',
                username if signed_in else '',
                song_id, error_id,
                result['artist'], result['title'],
                result['disc'],   result['track_no'],
                file_path
            )
            self._fix_worker.done.connect(self._on_fix_done)
            self._fix_worker.start()

    def _on_fix_done(self, ok: bool, err: str, file_path: str):
        _set_progress_ghost(self.busy_bar, False)

        if not ok:
            self.status_lbl.setText(f"Fix failed: {err}")
            self.status_lbl.setStyleSheet(
                f"font-size:11px;color:{ACCENT2};background:transparent;"
            )
            self.edit_btn.setEnabled(self.table.currentRow() >= 0)
            self.dismiss_btn.setEnabled(self.table.currentRow() >= 0)
            QMessageBox.critical(
                self,
                "Fix Failed",
                f"The remote library could not be updated.\n\n"
                f"Details: {err}\n\n"
                "No changes have been made. Please check your connection and try again."
            )
            return

        # ── Update local SQLite — try zip_source first, then cdg_path, then audio_path
        fix        = self._pending_fix
        artist     = fix.get('artist',   '')
        title      = fix.get('title',    '')
        disc       = fix.get('disc',     '')
        track_no   = fix.get('track_no', '')
        tbl_row    = fix.get('_row',     -1)

        local_ok      = False
        local_col     = ''
        local_err_msg = ''

        if file_path:
            try:
                con = get_db()
                for col in ('zip_source', 'cdg_path', 'audio_path'):
                    updated = con.execute(
                        f"UPDATE songs SET artist=?, title=?, disc=?, track=? "
                        f"WHERE {col}=?",
                        (artist, title, disc, track_no, file_path)
                    ).rowcount
                    if updated:
                        local_ok  = True
                        local_col = col
                        print(
                            f'[TrackErrors] Local library updated via {local_col}: {file_path}'
                        )
                        break
                if not local_ok:
                    print(
                        f'[TrackErrors] No local match found for FilePath: {file_path}'
                    )
                con.commit()
                con.close()
            except Exception as e:
                local_err_msg = str(e)
                print(f'[TrackErrors] Local SQLite update error: {e}')
        else:
            local_err_msg = 'No FilePath stored on this error report.'

        # ── Build confirmation message ─────────────────────────────────────
        remote_line = "Remote library (karaoke tracks) — updated successfully."

        if local_ok:
            local_line = f"Local library (songs) — updated successfully via {local_col}."
        elif local_err_msg:
            local_line = (
                f"Local library — update failed.\n"
                f"     Details: {local_err_msg}"
            )
        else:
            local_line = (
                "Local library — no matching record found for this file path.\n"
                "     The remote library is fixed; rescan your folder to sync locally."
            )

        all_ok = local_ok  # remote already confirmed ok by this point

        msg_box = QMessageBox(self)
        msg_box.setWindowTitle("Fix Confirmed")
        msg_box.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, False)
        msg_box.setIcon(
            QMessageBox.Icon.Information if all_ok else QMessageBox.Icon.Warning
        )
        msg_box.setText(
            f"<b>{artist}  —  {title}</b><br><br>"
            f"{remote_line}<br>"
            f"{local_line.replace(chr(10), '<br>')}"
        )
        msg_box.setStandardButtons(QMessageBox.StandardButton.Ok)
        # Center on this dialog
        msg_box.show()
        g = self.geometry()
        msg_box.move(
            g.x() + (g.width()  - msg_box.width())  // 2,
            g.y() + (g.height() - msg_box.height()) // 2,
        )
        msg_box.exec()

        # ── Remove the fixed row from the table ───────────────────────────
        if tbl_row >= 0:
            self.table.removeRow(tbl_row)

        n = self.table.rowCount()
        status_text  = (
            f"Track fixed.  {n} error report{'s' if n != 1 else ''} remaining."
            if all_ok else
            f"Remote fixed, local may need rescan.  "
            f"{n} report{'s' if n != 1 else ''} remaining."
        )
        status_color = "#02df87" if all_ok else "#f0a500"
        self.status_lbl.setText(status_text)
        self.status_lbl.setStyleSheet(
            f"font-size:11px;color:{status_color};background:transparent;"
        )
        self.edit_btn.setEnabled(self.table.currentRow() >= 0)
        self.dismiss_btn.setEnabled(self.table.currentRow() >= 0)
        self._pending_fix = {}

    
    def _on_zip_rename_done_for_error(
            self, local_ok: bool, remote_ok: bool,
            remote_rows: int, new_path: str, old_path: str,
            remote_err: str,
            result: dict, signed_in: bool, username: str):
        """
        Called after ZipRenameWorker finishes for a To Fix entry.
        Shows confirmation then dismisses the error report.
        """
        _set_progress_ghost(self.busy_bar, False)

        if not local_ok:
            self.status_lbl.setText(f"Rename failed — local update error.")
            self.status_lbl.setStyleSheet(
                f"font-size:11px;color:{ACCENT2};background:transparent;"
            )
            self.edit_btn.setEnabled(self.table.currentRow() >= 0)
            self.dismiss_btn.setEnabled(self.table.currentRow() >= 0)
            QMessageBox.critical(
                self,
                "Rename Failed",
                "The file could not be renamed or the local library could "
                "not be updated.\n\nNo changes have been made to the remote "
                "database. Please check the log for details."
            )
            return

        renamed   = (os.path.normcase(old_path) != os.path.normcase(new_path))
        old_name  = os.path.basename(old_path)
        new_name  = os.path.basename(new_path)

        local_line = (
            f"Local library updated.<br>"
            f"{'File renamed: <b>' + old_name + '</b> → <b>' + new_name + '</b>' if renamed else 'Metadata updated (file path unchanged).'}"
        )

        if not signed_in:
            remote_line = (
                f"<i style='color:{TEXT_SECONDARY};'>"
                "Sign in via the Requests tab to also update your online library.</i>"
            )
        elif remote_ok and remote_rows > 0:
            remote_line = (
                f"Online library updated (<b>{username}</b> — "
                f"{remote_rows} row{'s' if remote_rows != 1 else ''} updated)."
            )
        elif remote_ok and remote_rows == 0:
            remote_line = (
                f"Online library: no matching FilePath found for "
                f"<b>{username}</b>.<br>"
                "Rescan your folder with online sync enabled to upload."
            )
        else:
            remote_line = f"Online library update failed: {remote_err}"

        all_ok = local_ok and (remote_ok if signed_in else True)

        mb = QMessageBox(self)
        mb.setWindowTitle("Track Fixed")
        mb.setIcon(
            QMessageBox.Icon.Information if all_ok
            else QMessageBox.Icon.Warning
        )
        mb.setText(
            f"<b>{result.get('artist', '')}  —  {result.get('title', '')}</b>"
            f"<br><br>{local_line}<br>{remote_line}"
        )
        mb.setStandardButtons(QMessageBox.StandardButton.Ok)
        g = self.geometry()
        mb.show()
        mb.move(
            g.x() + (g.width()  - mb.width())  // 2,
            g.y() + (g.height() - mb.height()) // 2,
        )
        mb.exec()

        # ── Dismiss the error report from the DB ──────────────────────────
        error_id = self._pending_error_id
        tbl_row  = self._pending_tbl_row
        self._pending_error_id = ''
        self._pending_tbl_row  = -1

        if error_id:
            user_id  = getattr(
                getattr(self.parent(), 'req_tab', None), '_user_id', ''
            ) or ''
            username_d = getattr(
                getattr(self.parent(), 'req_tab', None), '_username', ''
            ) or ''
            self._dismiss_worker = SsdbDismissErrorWorker(
                user_id, username_d, error_id
            )
            self._dismiss_worker.done.connect(
                lambda ok, err, r=tbl_row:
                    self._on_dismissed_after_rename(ok, err, r)
            )
            self._dismiss_worker.start()
        else:
            if tbl_row >= 0:
                self.table.removeRow(tbl_row)
            self._update_status_after_fix()

    def _on_dismissed_after_rename(self, ok: bool, err: str, row: int):
        if not ok:
            print(f'[TrackErrors] Dismiss after rename failed: {err}')
        if row >= 0:
            self.table.removeRow(row)
        self._update_status_after_fix()

    def _update_status_after_fix(self):
        n = self.table.rowCount()
        self.status_lbl.setText(
            f"Track fixed.  "
            f"{n} error report{'s' if n != 1 else ''} remaining."
            if n > 0 else
            "All error reports resolved."
        )
        self.status_lbl.setStyleSheet(
            "font-size:11px;color:#02df87;background:transparent;"
        )
        self.edit_btn.setEnabled(self.table.currentRow() >= 0)
        self.dismiss_btn.setEnabled(self.table.currentRow() >= 0)    


    # ── Dismiss ───────────────────────────────────────────────────────────────

    def _on_dismiss(self, row: int):
        if row < 0:
            return
        error_row = self._row_data(row)
        if not error_row:
            return

        artist = str(error_row.get('ArtistName', '') or '')
        title  = str(error_row.get('TrackName',  '') or '')
        reply  = QMessageBox.question(
            self,
            "Dismiss Error Report",
            f"Dismiss without fixing?\n\n"
            f"<b>{artist}  —  {title}</b>\n\n"
            "The track metadata will remain unchanged in your library.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        error_id = str(error_row.get('id', ''))
        if not error_id:
            return

        _set_progress_ghost(self.busy_bar, True)
        self.edit_btn.setEnabled(False)
        self.dismiss_btn.setEnabled(False)
        self.status_lbl.setText("Dismissing error report…")
        self.status_lbl.setStyleSheet(
            "font-size:11px;color:#f0a500;background:transparent;"
        )

        self._dismiss_worker = SsdbDismissErrorWorker(
            self._user_id, self._username, error_id
        )
        self._dismiss_worker.done.connect(
            lambda ok, err, r=row: self._on_dismiss_done(ok, err, r)
        )
        self._dismiss_worker.start()

    def _on_dismiss_done(self, ok: bool, err: str, row: int):
        _set_progress_ghost(self.busy_bar, False)
        if ok:
            self.table.removeRow(row)
            n = self.table.rowCount()
            self.status_lbl.setText(
                f"Dismissed.  "
                f"{n} error report{'s' if n != 1 else ''} remaining."
            )
            self.status_lbl.setStyleSheet(
                f"font-size:11px;color:{TEXT_SECONDARY};background:transparent;"
            )
        else:
            self.status_lbl.setText(f"Dismiss failed: {err}")
            self.status_lbl.setStyleSheet(
                f"font-size:11px;color:{ACCENT2};background:transparent;"
            )
        self.edit_btn.setEnabled(self.table.currentRow() >= 0)
        self.dismiss_btn.setEnabled(self.table.currentRow() >= 0)

# =============================================================================
#  CDG video widget
# =============================================================================
class CDGWidget(QWidget):
    """
    Native surface that VLC renders CDG video into via set_hwnd().
    
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(320, 240)
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding
        )
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent)
        # WA_NativeWindow: guarantee a stable, immediately-created Win32 HWND.
        # This eliminates the race where winId() returns different values
        # between _start_cdg (HWND removal) and _attach_cdg_and_play (HWND
        # attachment), which previously caused VLC to open a native window.
        self.setAttribute(Qt.WidgetAttribute.WA_NativeWindow)
        self._attached = False

    def attach(self, deck: 'KaraokeDeck'):
        wid = int(self.winId())
        if wid <= 0:
            print(f'[CDGWidget] attach: invalid winId {wid} — skipped')
            return
        deck.set_video_window(wid)
        self._attached = True

    def detach(self, deck: 'KaraokeDeck'):
        wid = int(self.winId())
        deck.remove_video_window(wid)
        self._attached = False

class CDGOverlay(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._alpha    = 0
        self._timer    = QTimer(self)
        self._timer.setInterval(30)
        self._timer.timeout.connect(self._tick)
        self._fading_in  = False
        self._fading_out = False
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.hide()

    def fade_in(self):
        """Go opaque instantly — mask the blank frame immediately."""
        self._fading_in  = False
        self._fading_out = False
        self._timer.stop()
        self._alpha = 220
        self.show()
        self.raise_()
        self.update()

    def fade_out(self):
        """Gradually reveal VLC output."""
        self._fading_in  = False
        self._fading_out = True
        self._timer.start()

    def _tick(self):
        if self._fading_out:
            self._alpha = max(0, self._alpha - 18)
            self.update()
            if self._alpha == 0:
                self._timer.stop()
                self._fading_out = False
                self.hide()

    def paintEvent(self, _):
        if self._alpha <= 0:
            return
        p = QPainter(self)
        p.fillRect(
            self.rect(),
            QColor(0, 0, 0, self._alpha)
        )
        p.end()

# =============================================================================
#  VLC video widget — plays local MP4s and video ZIPs.
#  (Still named YouTubeWidget / yt_w from when it was the YouTube player;
#  YouTube itself was removed in V2.5. Names kept to avoid touching every
#  playback code path.)
# =============================================================================
class YouTubeWidget(QWidget):
    ended = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(320, 240)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent)
        self.setAttribute(Qt.WidgetAttribute.WA_PaintOnScreen)
        self._instance = None; self._player = None; self._playing = False; self._end_done = False
        self._pend_vol = 80
        self._stop_thread = None
        self._vt1 = QTimer(self); self._vt1.setSingleShot(True); self._vt1.setInterval(300); self._vt1.timeout.connect(self._apply_vol)
        self._vt2 = QTimer(self); self._vt2.setSingleShot(True); self._vt2.setInterval(900); self._vt2.timeout.connect(self._apply_vol)

    def paintEngine(self): return None
    def paintEvent(self, _): pass

    # V2.7: 3-band EQ for MP4 / YouTube through VLC's 10-band equalizer.
    # Weights per VLC band (31 62 125 250 500 1k 2k 4k 8k 16k Hz) shape the
    # bands like the karaoke EQ: low shelf 100 Hz, mid 1 kHz, high shelf 8 kHz.
    _EQ_W = {
        'low':  (1.0, 1.0, 0.5, 0.15, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0),
        'mid':  (0.0, 0.0, 0.0, 0.15, 0.5, 1.0, 0.5, 0.15, 0.0, 0.0),
        'high': (0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.15, 0.6, 1.0),
    }

    def set_audio_delay_ms(self, ms: int):
        """V2.9.2 sync: + = sound later. VLC resets this on every new media."""
        try:
            if self._player is not None:
                self._player.audio_set_delay(int(ms) * 1000)
        except Exception as ex:
            print(f'[VLC] audio delay: {ex}')

    def set_eq(self, low: int, mid: int, high: int):
        self._eq_gains = (int(low), int(mid), int(high))
        # VLC drops a little audio each time an equalizer is set, so while a
        # slider is being dragged wait until it stops for 250 ms.
        t = getattr(self, '_eq_timer', None)
        if t is None:
            t = self._eq_timer = QTimer(self)
            t.setSingleShot(True)
            t.setInterval(120)
            t.timeout.connect(self.apply_eq)
        t.start()

    def apply_eq(self):
        p = self._player
        if p is None:
            return
        low, mid, high = getattr(self, '_eq_gains', (0, 0, 0))
        key = (id(p), low, mid, high)
        if key == getattr(self, '_eq_applied', None):
            return                              # nothing changed — no gap
        self._eq_applied = key
        try:
            # Never set_equalizer(None): switching the equalizer on/off
            # restarts VLC's audio output and can kill the sound.
            eq = vlc.AudioEqualizer()
            gains = []
            for i in range(10):
                g = (low * self._EQ_W['low'][i] + mid * self._EQ_W['mid'][i]
                     + high * self._EQ_W['high'][i])
                g = max(-20.0, min(20.0, g))
                gains.append(g)
                eq.set_amp_at_index(float(g), i)
            # headroom so boosts don't clip
            eq.set_preamp(float(-max(0.0, max(gains)) * 0.5) if (low or mid or high) else 0.0)
            p.set_equalizer(eq)
            self._vlc_eq = eq                   # keep it alive
        except Exception as ex:
            print(f'[VLC EQ] {ex}')

    def _ensure(self):
        if self._instance: return
        args = [
            '--no-video-title-show',
            '--no-osd',
            '--avcodec-hw=none',    # no D3D11VA hardware decode
            '--vout=direct3d9',     # use D3D9 renderer — D3D11 vout calls
                                    # SetThumbNailClip on stop which fails on
                                    # GTX 745 with 0x800706f4; D3D9 does not.
            '--verbose=2',
        ]
        if sys.platform == 'win32': args.append('--aout=directsound')
        self._instance = vlc.Instance(*args)
        self._player   = self._instance.media_player_new()
        self._eq_applied = None
        self.apply_eq()          # V2.7: equalizer in the chain from the start (flat)
        try:
            vlc_log_dir = os.path.join(tempfile.gettempdir(), 'KaraokeMaxPro_Logs')
            os.makedirs(vlc_log_dir, exist_ok=True)
            vlc_log_path = os.path.join(vlc_log_dir, 'vlc_debug.log')
            # V2.9.2: it is appended to on every start — roll it over at 5 MB
            # (one older copy kept) so it can't grow forever.
            try:
                if os.path.getsize(vlc_log_path) > 5 * 2**20:
                    os.replace(vlc_log_path, vlc_log_path[:-4] + '_old.log')
            except OSError:
                pass
            # V2.7: libVLC needs a C "FILE*", not a Python file object (that
            # raised "expected LP_FILE instance" every time, so this log was
            # never written). Open it with the C runtime that VLC uses.
            if sys.platform == 'win32':
                import ctypes
                crt = ctypes.cdll.msvcrt
                crt.fopen.restype  = ctypes.POINTER(vlc.FILE)
                crt.fopen.argtypes = [ctypes.c_char_p, ctypes.c_char_p]
                fp = crt.fopen(vlc_log_path.encode('mbcs'), b'a')
                if fp:
                    self._vlc_log_file = fp          # keep it open for VLC
                    self._instance.log_set_file(fp)
                    print(f'[VLC] Native debug log: {vlc_log_path}')
        except Exception as e:
            print(f'[VLC] Debug log not available: {e}')

    def _attach(self):
        wid = int(self.winId())
        if sys.platform == 'win32':    self._player.set_hwnd(wid)
        elif sys.platform == 'darwin': self._player.set_nsobject(wid)
        else:                           self._player.set_xwindow(wid)

    def load(self, url, opts=None):
        self._ensure(); self._end_done = False
        if self._stop_thread is not None and self._stop_thread.is_alive():
            self._stop_thread.join(2.0)
        m = self._instance.media_new(url)
        m.add_option(':no-video-title-show')
        m.add_option(':network-caching=1500')
        for o in (opts or []): m.add_option(o)
        self._player.set_media(m)

    def play(self):
        self._ensure(); self._end_done = False; self._attach()
        self._player.play(); self._playing = True
        self._vt1.start(); self._vt2.start()

    def load_and_play(self, url, opts=None):
        """
        Load new media and start playback WITHOUT ever blocking the UI thread.

        THIS IS THE FIX FOR THE MP4-TO-MP4 INSTANT-SWITCH FREEZE.

        Root cause: stop() detaches the HWND and then runs the actual
        libvlc_media_player_stop() call on a background thread
        (self._stop_thread), because that call itself can block for
        anywhere from a few hundred ms up to several seconds on Win11.
        The OLD load() guarded against racing that in-flight stop by
        calling `self._stop_thread.join(2.0)` — but join() blocks
        whatever thread calls it, and load() is always called from the
        UI thread. So the sequence was:

            _stop_now() -> yt_w.stop()      # spawns background stop thread
            _play_item() -> yt_w.load(...)  # UI thread JOINS that thread -> FREEZE
                          -> yt_w.play()

        This only happens when the PREVIOUS item was also playing
        through yt_w (an MP4) and the NEXT item ALSO plays through
        yt_w (another MP4) — i.e. an MP4-to-MP4 instant switch. Switching to a
        zipped CDG never touches yt_w.load()/play() at all (it uses
        self.deck instead), so that path was never affected — which
        matches exactly what you're seeing.

        Fix: instead of joining on the calling thread, POLL for the
        stop thread to finish with a short QTimer and re-enter this
        same method once it's done. The UI stays fully responsive
        while we wait, and once the old libvlc stop() call has
        actually completed we do the real load + attach + play. If no
        stop is in flight (the common/cold-start case) this runs
        immediately, with zero added delay — identical to the old
        load()+play() pair.
        """
        self._media_src = str(url or "")      # V2.7: for the VU / waveform
        self._ensure()
        self._end_done = False

        if self._stop_thread is not None and self._stop_thread.is_alive():
            QTimer.singleShot(25, lambda: self.load_and_play(url, opts))
            return
        self._stop_thread = None

        m = self._instance.media_new(url)
        m.add_option(':no-video-title-show')
        m.add_option(':network-caching=1500')
        for o in (opts or []):
            m.add_option(o)
        self._player.set_media(m)

        self._attach()
        self._player.play()
        self._playing = True
        self._vt1.start(); self._vt2.start()

    def switch_media(self, url, opts=None):
        """
        Swap to a new item on an ALREADY-PLAYING surface — no stop(),
        no HWND detach/reattach, no background thread at all.

        THIS IS THE FIX FOR THE FREEZE YOU'RE STILL SEEING.

        load_and_play() fixed the join()-on-the-UI-thread freeze, but
        there's a second, deeper blocking point: even once the
        background stop-thread is confirmed finished, re-attaching the
        HWND (_attach()) and calling play() again on the SAME player
        immediately after its D3D9 video output was just torn down is
        itself a blocking call on Windows — the GPU driver hasn't
        necessarily finished releasing/reallocating that D3D9 surface
        yet, and play() stalls waiting on it. That's also why the old
        frame stayed stuck on screen: the surface was never cleanly
        released before we tried to reuse it.

        The robust fix: don't tear the surface down at all for an
        instant switch. libVLC supports calling set_media() directly on
        a player that is still playing/attached — it swaps the input
        internally without releasing the vout/HWND binding, so there is
        nothing to detach, nothing to reattach, and no stop() call to
        block on. This is the same "never call
        libvlc_media_player_stop() for a switch" pattern already used
        elsewhere for this exact class of Win11 D3D freeze.
        """
        self._media_src = str(url or "")      # V2.7: for the VU / waveform
        self._ensure()
        self._end_done = False

        # Mute first so there's no audio glitch while the input swaps.
        try:
            self._player.audio_set_mute(True)
        except Exception:
            pass

        m = self._instance.media_new(url)
        m.add_option(':no-video-title-show')
        m.add_option(':network-caching=1500')
        for o in (opts or []):
            m.add_option(o)

        # No stop(), no set_hwnd(0), no thread — the HWND/D3D9 surface
        # stays bound throughout, so there's nothing for the driver to
        # race or block on.
        self._player.set_media(m)
        self._player.play()
        self._playing = True

        try:
            self._player.audio_set_mute(False)
        except Exception:
            pass
        self._vt1.start(); self._vt2.start()

    def _apply_vol(self):
        try: self._player.audio_set_volume(self._pend_vol)
        except Exception: pass

    def pause(self):
        if self._player: self._player.pause(); self._playing = not self._playing

    def stop(self):
        self._playing = False; self._end_done = True
        self._vt1.stop(); self._vt2.stop()
        if self._player:
            # Detach the native window handle before stopping so VLC's D3D11
            # vout releases cleanly without attempting the taskbar thumbnail
            # API (SetThumbNailClip) which fails on this GPU with 0x800706f4.
            try:
                if sys.platform == 'win32':
                    self._player.set_hwnd(0)
                elif sys.platform == 'darwin':
                    self._player.set_nsobject(0)
                else:
                    self._player.set_xwindow(0)
            except Exception:
                pass
            self._stop_thread = threading.Thread(target=self._player.stop, daemon=True)
            self._stop_thread.start()

    def release(self):
        """
        Fully tear down this widget's libVLC engine. stop() only halts
        playback — the MediaPlayer and Instance objects themselves (and
        their native DirectSound/D3D9 handles) are never released anywhere
        else in this class, so without this call the VLC engine only goes
        away once Python happens to garbage-collect it, which a frozen
        build can defer past normal process exit.
        """
        st = getattr(self, '_stop_thread', None)
        if st is not None and st.is_alive():
            st.join(2.0)
        if self._player:
            try:
                self._player.stop()
            except Exception:
                pass
            try:
                self._player.release()
            except Exception:
                pass
            self._player = None
        if self._instance:
            try:
                self._instance.release()
            except Exception:
                pass
            self._instance = None

    def seek(self, ms):
        if self._player: self._player.set_time(ms)

    def position(self):
        if self._player: t = self._player.get_time(); return t if t >= 0 else 0
        return 0

    def duration(self):
        if self._player: d = self._player.get_length(); return d if d > 0 else 0
        return 0

    def set_volume(self, v):
        self._pend_vol = max(0, min(100, v))
        if self._player:
            try: self._player.audio_set_volume(self._pend_vol)
            except Exception: pass
        self._vt1.start(); self._vt2.start()

    def check_ended(self):
        if self._end_done or not self._playing or not self._player: return False
        try:
            s = self._player.get_state()
            if s in (vlc.State.Ended, vlc.State.Error):
                self._end_done = True; self._playing = False; self.ended.emit(); return True
        except Exception: pass
        return False


# =============================================================================
#  ZIP / Library helpers
# =============================================================================
AUDIO_EXTS = ['.mp3','.MP3','.ogg','.OGG','.wav','.WAV','.flac','.FLAC','.m4a','.M4A']
VIDEO_EXTS = ('.mp4', '.MP4', '.mkv', '.MKV', '.avi', '.AVI',
              '.mov', '.MOV', '.webm', '.WEBM', '.m4v', '.M4V')


def _is_video_file(path: str) -> bool:
    """True if the given path points at a standalone video file (MP4 etc.),
    as opposed to a CDG or a ZIP:: virtual entry."""
    if not path:
        return False
    if path.startswith('ZIP::'):
        return False
    return path.lower().endswith(tuple(e.lower() for e in VIDEO_EXTS))


def _entry_to_qitem(e: dict, singer: str = '', key: int = 0):
    """
    Build the correct QItem kind from a local library row dict.

    A row whose cdg_path is a real video file becomes a QItem.MP4 that plays
    through the VLC video surface. Everything else becomes a QItem.CDG.
    Returns a QItem instance.
    """
    cdg_path  = e.get('cdg_path', '') or ''
    raw_title = e.get('title', '') or Path(cdg_path).stem
    artist    = e.get('artist', '') or ''
    title     = f"{artist} — {raw_title}" if artist else raw_title
    if _is_video_file(cdg_path):
        return QItem(
            QItem.MP4, title,
            singer  = singer,
            url     = cdg_path,          # VLC plays the local file path as its media
            audio   = e.get('audio_path', '') or cdg_path,
            disc    = e.get('disc',  '') or '',
            track   = e.get('track', '') or '',
            key     = key,
        )
    return QItem(
        QItem.CDG, title,
        singer  = singer,
        cdg     = cdg_path,
        audio   = e.get('audio_path', '') or '',
        zip_src = e.get('zip_source', '') or '',
        disc    = e.get('disc',  '') or '',
        track   = e.get('track', '') or '',
        key     = key,
    )


def find_audio_for_cdg(cdg_path):
    base   = Path(cdg_path).with_suffix('')
    for ext in AUDIO_EXTS:
        c = str(base) + ext
        if os.path.isfile(c): return c
    stem_l = Path(cdg_path).stem.lower()
    for e in Path(cdg_path).parent.iterdir():
        if e.stem.lower() == stem_l and e.suffix.lower() in {a.lower() for a in AUDIO_EXTS}:
            return str(e)
    return ''

def _parse_disc_track(token: str):
    """
    Parse the leading disc/track token from a filename into (disc, track).

    Handles every real-world pattern:

      KK076-01        letters+digits  HYPHEN  short-digits  -> disc=KK076,    track=01
      ASK14028-02     letters+digits  HYPHEN  short-digits  -> disc=ASK14028, track=02
      BKD-19157       letters-only    HYPHEN  digits        -> disc=BKD-19157, track=''
      BKD2981         letters+digits  (no hyphen)           -> disc=BKD2981,  track=''
      BEST02-1-04     letters+digits  HYPHEN  vol  HYPHEN   -> disc=BEST02-1, track=04
      BEST02-2-04     letters+digits  HYPHEN  vol  HYPHEN   -> disc=BEST02-2, track=04
      01              digits only                           -> disc='',        track=01
    """
    t = token.strip()

    # Pure digits — track number only, no disc
    if re.match(r'^\d+$', t):
        return '', t

    # letters-only prefix + hyphen + digits = disc code with hyphen in the name
    # e.g. BKD-19157  (no leading digits after the letters before the hyphen)
    if re.match(r'^[A-Za-z]+-\d+$', t):
        return t.upper(), ''

    # Three-part: letters+digits HYPHEN volume HYPHEN track
    # e.g. BEST02-1-04 -> disc=BEST02-1  track=04
    m = re.match(r'^([A-Za-z]+\d+-\d+)-(\d+)$', t)
    if m:
        return m.group(1).upper(), m.group(2)

    # Two-part: letters+digits HYPHEN track
    # e.g. KK076-01, ASK14028-02
    m = re.match(r'^([A-Za-z]+\d+)-(\d+)$', t)
    if m:
        return m.group(1).upper(), m.group(2)

    # letters+digits only — disc code, no track
    # e.g. BKD2981
    m = re.match(r'^([A-Za-z]+\d+)$', t)
    if m:
        return m.group(1).upper(), ''

    # Unrecognised — treat entire token as disc code
    return t.upper(), ''


def parse_zip_filename(stem: str):
    """
    Parse a ZIP filename stem into (disc, track, artist, title).

    Splits on ' - ' first, then passes the leading token through
    _parse_disc_track so all disc/track variants are handled correctly.

    Examples:
      KK076-01 - Bon Jovi - Bed of Roses       disc=KK076    track=01  artist=Bon Jovi    title=Bed of Roses
      BKD-19157 - Zack Brown - Quittin Time     disc=BKD-19157 track='' artist=Zack Brown  title=Quittin Time
      ASK14028-02 - Eagles - Hotel California   disc=ASK14028 track=02  artist=Eagles      title=Hotel California
      BKD2981 - Garth Brooks - Friends          disc=BKD2981  track=''  artist=Garth Brooks title=Friends
      BEST02-1-04 - Shania Twain - Feel Like    disc=BEST02-1 track=04  artist=Shania Twain title=Feel Like
      BEST02-2-04 - Shania Twain - Man I Feel   disc=BEST02-2 track=04  artist=Shania Twain title=Man I Feel
      Bon Jovi - Bed of Roses                   disc=''       track=''  artist=Bon Jovi    title=Bed of Roses
    """
    parts = [p.strip() for p in stem.split(' - ')]

    if len(parts) == 0:
        return '', '', '', stem.strip()

    # Check whether the first part looks like a disc/track token
    first = parts[0]
    disc, track = _parse_disc_track(first)

    # If _parse_disc_track returned anything useful, consume the first part
    if disc or track:
        remaining = parts[1:]
    else:
        # No disc/track prefix — treat as plain artist - title
        disc = ''; track = ''
        remaining = parts

    if len(remaining) >= 2:
        artist = remaining[0].strip()
        title  = ' - '.join(remaining[1:]).strip()
    elif len(remaining) == 1:
        artist = ''
        title  = remaining[0].strip()
    else:
        artist = ''; title = stem.strip()

    return disc, track, artist, title


def parse_artist_title(stem: str):
    """
    Parse a CDG filename stem into (disc, track, artist, title).

    Uses the same _parse_disc_track helper as parse_zip_filename so
    behaviour is identical for both CDG and ZIP libraries.

    Examples:
      KK076-01 - Bon Jovi - Bed of Roses       disc=KK076    track=01
      BKD-19157 - Zack Brown - Quittin Time     disc=BKD-19157 track=''
      ASK14028-02 - Eagles - Hotel California   disc=ASK14028 track=02
      BKD2981 - Garth Brooks - Friends          disc=BKD2981  track=''
      BEST02-1-04 - Shania Twain - Feel Like    disc=BEST02-1 track=04
      BEST02-2-04 - Shania Twain - Man I Feel   disc=BEST02-2 track=04
      01 - Bon Jovi - Bed of Roses              disc=''       track=01
      Bon Jovi - Bed of Roses                   disc=''       track=''
    """
    s = stem.strip()

    # Split on any common separator and try to extract disc/track from part[0]
    # We try splitting on ' - ' first since that is the canonical karaoke format
    disc = ''; track = ''
    rest = s

    parts = [p.strip() for p in s.split(' - ')]
    if len(parts) >= 2:
        first = parts[0]
        d, t  = _parse_disc_track(first)
        if d or t:
            disc  = d
            track = t
            rest  = ' - '.join(parts[1:]).strip()
        # else: no recognised prefix, treat whole stem as artist - title
    else:
        # No ' - ' separator at all — try matching disc/track at start of string
        m = re.match(
            r'^([A-Za-z]+\d+-\d+-\d+|[A-Za-z]+-\d+|[A-Za-z]+\d+-\d+|[A-Za-z]+\d+|\d+)'
            r'\s*[-–—.\s]\s*',
            s
        )
        if m:
            d, t = _parse_disc_track(m.group(1))
            if d or t:
                disc  = d
                track = t
                rest  = s[m.end():].strip()

    # rest is now "Artist - Title" or just "Title"
    artist = ''; title = rest
    for sep in (' - ', ' – ', ' — ', '_-_', ' | '):
        if sep in rest:
            p      = rest.split(sep, 1)
            artist = p[0].strip()
            title  = p[1].strip()
            break

    return disc, track, artist, title

def get_db():
    """
    Open and initialise the local SQLite library database.

    Performance settings for a 300k+ track library:
      WAL mode     — readers never block writers and writers never
                     block readers; essential when the search QThread
                     reads while the scan worker writes simultaneously.
      cache_size   — 64 MB page cache so repeated LIKE scans hit RAM
                     rather than disk.
      temp_store   — keep temp tables in memory (avoids disk I/O for
                     intermediate sort/filter operations on large result sets).
      mmap_size    — memory-map up to 256 MB of the DB file; on Win11
                     with fast NVMe storage this eliminates most syscall
                     overhead on large sequential reads.
    """
    DB_DIR.mkdir(exist_ok=True)
    con = sqlite3.connect(str(DB_PATH), check_same_thread=False)
    con.row_factory = sqlite3.Row

    con.executescript("""
        PRAGMA journal_mode = WAL;
        PRAGMA synchronous  = NORMAL;
        PRAGMA cache_size   = -65536;
        PRAGMA temp_store   = MEMORY;
        PRAGMA mmap_size    = 268435456;

        CREATE TABLE IF NOT EXISTS songs (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            title      TEXT NOT NULL,
            artist     TEXT NOT NULL DEFAULT '',
            disc       TEXT NOT NULL DEFAULT '',
            track      TEXT NOT NULL DEFAULT '',
            cdg_path   TEXT NOT NULL UNIQUE,
            audio_path TEXT NOT NULL DEFAULT '',
            folder     TEXT NOT NULL DEFAULT '',
            zip_source TEXT NOT NULL DEFAULT '',
            added_at   TEXT NOT NULL DEFAULT (datetime('now'))
        );
        CREATE INDEX IF NOT EXISTS idx_title  ON songs(title  COLLATE NOCASE);
        CREATE INDEX IF NOT EXISTS idx_artist ON songs(artist COLLATE NOCASE);
        CREATE INDEX IF NOT EXISTS idx_disc   ON songs(disc   COLLATE NOCASE);

        CREATE TABLE IF NOT EXISTS singer_history (
            id               INTEGER PRIMARY KEY AUTOINCREMENT,
            singer_name      TEXT NOT NULL,
            singer_name_lower TEXT NOT NULL,
            song_title       TEXT NOT NULL,
            song_title_lower TEXT NOT NULL,
            song_source      TEXT NOT NULL DEFAULT '',
            song_url         TEXT NOT NULL DEFAULT '',
            cdg_path         TEXT NOT NULL DEFAULT '',
            audio_path       TEXT NOT NULL DEFAULT '',
            zip_source       TEXT NOT NULL DEFAULT '',
            disc             TEXT NOT NULL DEFAULT '',
            track            TEXT NOT NULL DEFAULT '',
            played_at        TEXT NOT NULL DEFAULT (datetime('now'))
        );
        CREATE INDEX IF NOT EXISTS idx_sh_singer
            ON singer_history(singer_name_lower);
        CREATE INDEX IF NOT EXISTS idx_sh_cdg ON singer_history(cdg_path);
        CREATE INDEX IF NOT EXISTS idx_sh_url ON singer_history(song_url);

        CREATE TABLE IF NOT EXISTS track_meta (
            key         TEXT PRIMARY KEY,
            duration_ms INTEGER NOT NULL DEFAULT 0,
            comment     TEXT    NOT NULL DEFAULT '',
            favorite    INTEGER NOT NULL DEFAULT 0,
            updated_at  TEXT    NOT NULL DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS rename_log (
            id       INTEGER PRIMARY KEY AUTOINCREMENT,
            old_path TEXT NOT NULL,
            new_path TEXT NOT NULL,
            at       TEXT NOT NULL DEFAULT (datetime('now'))
        );

        -- V2.9: a renamed / fixed library track renames its history too,
        -- keeps its track note, and is logged so the queue can follow.
        DROP TRIGGER IF EXISTS trg_songs_rename_history;
        CREATE TRIGGER IF NOT EXISTS trg_songs_rename_v2
        AFTER UPDATE ON songs
        WHEN OLD.title IS NOT NEW.title OR OLD.artist IS NOT NEW.artist
          OR OLD.disc IS NOT NEW.disc OR OLD.track IS NOT NEW.track
          OR OLD.cdg_path IS NOT NEW.cdg_path OR OLD.audio_path IS NOT NEW.audio_path
          OR OLD.zip_source IS NOT NEW.zip_source
        BEGIN
            UPDATE singer_history SET
                song_title = CASE WHEN NEW.artist <> ''
                                  THEN NEW.artist || ' — ' || NEW.title
                                  ELSE NEW.title END,
                song_title_lower = lower(CASE WHEN NEW.artist <> ''
                                  THEN NEW.artist || ' — ' || NEW.title
                                  ELSE NEW.title END),
                disc  = NEW.disc,
                track = NEW.track,
                cdg_path   = CASE WHEN cdg_path = OLD.cdg_path THEN NEW.cdg_path ELSE cdg_path END,
                song_url   = CASE WHEN song_url = OLD.cdg_path THEN NEW.cdg_path ELSE song_url END,
                audio_path = CASE WHEN OLD.audio_path <> '' AND audio_path = OLD.audio_path
                                  THEN NEW.audio_path ELSE audio_path END,
                zip_source = CASE WHEN OLD.zip_source <> '' AND zip_source = OLD.zip_source
                                  THEN NEW.zip_source ELSE zip_source END
            WHERE OLD.cdg_path <> ''
              AND (cdg_path = OLD.cdg_path OR song_url = OLD.cdg_path);
            UPDATE OR IGNORE track_meta SET key = NEW.cdg_path
            WHERE OLD.cdg_path <> NEW.cdg_path AND key = OLD.cdg_path;
            INSERT INTO rename_log (old_path, new_path)
            SELECT OLD.cdg_path, NEW.cdg_path WHERE OLD.cdg_path <> '';
        END;

    """)

    try:                                   # V2.9.2: per-song sync offset
        if 'sync_ms' not in {r[1] for r in con.execute("PRAGMA table_info(track_meta)")}:
            con.execute("ALTER TABLE track_meta ADD COLUMN sync_ms INTEGER NOT NULL DEFAULT 0")
    except Exception:
        pass
    existing_sh = {r[1] for r in con.execute("PRAGMA table_info(singer_history)")}
    for col, sql in [
        ('disc',       "ALTER TABLE singer_history ADD COLUMN disc       TEXT NOT NULL DEFAULT ''"),
        ('track',      "ALTER TABLE singer_history ADD COLUMN track      TEXT NOT NULL DEFAULT ''"),
        ('key_change', "ALTER TABLE singer_history ADD COLUMN key_change INTEGER NOT NULL DEFAULT 0"),
    ]:
        if col not in existing_sh:
            try:
                con.execute(sql)
            except Exception:
                pass
    con.commit()
    _sync_history_names_once(con)
    return con


_HISTORY_NAMES_SYNCED = False


def _sync_history_names_once(con):
    """V2.9: once per launch, give history rows the current library name of
    their track (renames made before the trigger existed)."""
    global _HISTORY_NAMES_SYNCED
    if _HISTORY_NAMES_SYNCED:
        return
    _HISTORY_NAMES_SYNCED = True
    try:
        con.execute("DELETE FROM rename_log WHERE at < datetime('now', '-2 days')")
    except Exception:
        pass
    try:
        cur = con.execute("""
            UPDATE singer_history AS h SET
                song_title = n.name, song_title_lower = lower(n.name),
                disc = n.disc, track = n.track
            FROM (SELECT cdg_path, disc, track,
                         CASE WHEN artist <> '' THEN artist || ' — ' || title
                              ELSE title END AS name
                  FROM songs) AS n
            WHERE h.song_source IN ('cdg', 'mp4')
              AND n.cdg_path <> ''
              AND (h.cdg_path = n.cdg_path OR h.song_url = n.cdg_path)
              AND (h.song_title IS NOT n.name OR h.disc IS NOT n.disc
                   OR h.track IS NOT n.track)
        """)
        if cur.rowcount:
            print(f'[History] Updated {cur.rowcount} renamed song(s) in singer history')
        con.commit()
    except Exception as e:
        print(f'[History] Name sync skipped: {e}')

def _search_library_rows(term: str, limit: int = 200) -> list:
    """
    Search the local library DB for tracks matching `term` (artist or title).
    Returns a list of row dicts shaped like the Local tab uses. Used by the
    missing-file 'Locate' dialog so the user can pick a replacement track.
    """
    rows = []
    try:
        con = get_db()
        term = (term or '').strip()
        if term:
            like = f'%{term}%'
            cur = con.execute(
                "SELECT title, artist, disc, track, cdg_path, audio_path, "
                "folder, zip_source FROM songs "
                "WHERE title LIKE ? OR artist LIKE ? "
                "ORDER BY artist, title LIMIT ?",
                (like, like, limit)
            )
        else:
            cur = con.execute(
                "SELECT title, artist, disc, track, cdg_path, audio_path, "
                "folder, zip_source FROM songs "
                "ORDER BY artist, title LIMIT ?",
                (limit,)
            )
        for r in cur.fetchall():
            rows.append({
                'title':      r[0] or '',
                'artist':     r[1] or '',
                'disc':       r[2] or '',
                'track':      r[3] or '',
                'cdg_path':   r[4] or '',
                'audio_path': r[5] or '',
                'folder':     r[6] or '',
                'zip_source': r[7] or '',
            })
        con.close()
    except Exception as e:
        print(f'[LibSearch] error: {e}')
    return rows

def extract_zip(zip_path):
    tmp = tempfile.mkdtemp(prefix='karaoke_')
    try:
        zf = zipfile.ZipFile(zip_path, 'r'); zf.extractall(tmp); zf.close(); return tmp
    except Exception:
        pass
    if SEVENZIP:
        cf = subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
        r = subprocess.run([SEVENZIP,'x',zip_path,f'-o{tmp}','-y','-bso0','-bsp0'],
                           capture_output=True, timeout=120, creationflags=cf)
        if r.returncode == 0: return tmp
    shutil.rmtree(tmp, ignore_errors=True); raise RuntimeError(f"Cannot extract {Path(zip_path).name}")


# =============================================================================
#  Background workers
# =============================================================================

# =============================================================================
#  Numeric-sort QTableWidgetItem
#  Sorts track numbers (and disc codes) correctly instead of lexicographically.
#  "2" < "10" numerically but "10" < "2" lexicographically.
# =============================================================================
class _NumericTableItem(QTableWidgetItem):
    """
    QTableWidgetItem subclass whose __lt__ sorts numerically when the
    cell text is an integer, falling back to case-insensitive string
    comparison for disc codes like 'DK76'.
    """
    def __lt__(self, other: QTableWidgetItem) -> bool:
        try:
            return int(self.text()) < int(other.text())
        except (ValueError, TypeError):
            return self.text().lower() < other.text().lower()


# =============================================================================
#  Wrapped text helpers (list / table rows)
#  Breaks lines between words, and only splits a word that is longer than
#  the whole line (e.g. a long file name). Measuring and drawing use the
#  same layout, so a row's height always matches what is drawn in it.
# =============================================================================
def _wrapped_layout(text: str, font: QFont, width: float, h_align=None):
    lay = QTextLayout(str(text), font)
    opt = QTextOption()
    opt.setWrapMode(QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere)
    if h_align is not None:
        opt.setAlignment(h_align)
    lay.setTextOption(opt)
    lay.beginLayout()
    y = 0.0
    width = max(10.0, float(width))
    while True:
        line = lay.createLine()
        if not line.isValid():
            break
        line.setLineWidth(width)
        line.setPosition(QPointF(0.0, y))
        y += line.height()
    lay.endLayout()
    return lay, y


def _wrapped_height(text: str, font: QFont, width: float) -> int:
    if not text:
        return QFontMetrics(font).height()
    _, h = _wrapped_layout(text, font, width)
    return int(h + 0.999)


def _draw_wrapped(painter, rect: QRect, text: str, font: QFont,
                  v_center: bool = False, h_align=None):
    """Draw wrapped text with the painter's current pen, clipped to rect."""
    if not text:
        return
    lay, h = _wrapped_layout(text, font, rect.width(), h_align)
    top = rect.y()
    if v_center and h < rect.height():
        top = rect.y() + (rect.height() - h) / 2.0
    painter.save()
    painter.setClipRect(rect)
    lay.draw(painter, QPointF(rect.x(), top))
    painter.restore()


# =============================================================================
#  Auto-sized table columns (Live Requests, Local CDG)
#  Every column is sized to its longest entry, so nothing is cut off; the
#  horizontal scroll bar then reaches the end of the widest row. When the
#  columns are narrower than the table, the last column stretches to fill
#  the spare width — but it is never squeezed below its own content.
# =============================================================================
def _fill_last_column(table):
    last = table.columnCount() - 1
    if last < 0:
        return
    natural = table.property('_km_last_natural')
    natural = int(natural) if natural else table.columnWidth(last)
    others  = sum(table.columnWidth(c) for c in range(last))
    target  = max(natural, table.viewport().width() - others)
    if table.columnWidth(last) != target:
        table.setColumnWidth(last, target)


def _autosize_columns(table):
    table.resizeColumnsToContents()
    last = table.columnCount() - 1
    if last >= 0:
        table.setProperty('_km_last_natural', table.columnWidth(last))
    _fill_last_column(table)


class _FillLastColumnFilter(QObject):
    """Keeps the last column filling the table when the window is resized."""

    def __init__(self, table):
        super().__init__(table)
        self._table = table
        table.viewport().installEventFilter(self)

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Type.Resize:
            QTimer.singleShot(0, lambda: _fill_last_column(self._table))
        return False


class _RequestRowDelegate(QStyledItemDelegate):
    """
    Live Requests cell: one line, never cut with "…". sizeHint reports the
    text's full width so the columns can be sized to fit their longest
    entry (see _autosize_columns).
    """
    _ROW_H = 28
    _PAD_X = 8

    def paint(self, painter, option, index):
        painter.save()

        bg = index.data(Qt.ItemDataRole.BackgroundRole)
        fg = index.data(Qt.ItemDataRole.ForegroundRole)

        if option.state & QStyle.StateFlag.State_Selected:
            painter.fillRect(option.rect, QColor(HIGHLIGHT_BG))
            text_color = QColor(ACCENT2)
        elif bg is not None:
            # setBackground(QColor) stores a QBrush — must handle QBrush not QColor
            if isinstance(bg, QBrush):
                painter.fillRect(option.rect, bg)
                text_color = fg.color() if isinstance(fg, QBrush) else QColor(TEXT_PRIMARY)
            else:
                painter.fillRect(option.rect, QColor(bg))
                text_color = QColor(fg) if fg else QColor(TEXT_PRIMARY)
        else:
            painter.fillRect(option.rect, QColor('#1a1a1a'))
            text_color = QColor(TEXT_PRIMARY)

        text      = str(index.data(Qt.ItemDataRole.DisplayRole) or '')
        alignment = index.data(Qt.ItemDataRole.TextAlignmentRole)
        painter.setFont(option.font)
        painter.setPen(text_color)
        text_rect = option.rect.adjusted(self._PAD_X, 0, -self._PAD_X, 0)
        painter.drawText(
            text_rect,
            alignment if alignment else
            (Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
            text
        )
        painter.restore()

    def sizeHint(self, option, index):
        text = str(index.data(Qt.ItemDataRole.DisplayRole) or '')
        w = QFontMetrics(option.font).horizontalAdvance(text) + 2 * self._PAD_X + 4
        return QSize(w, self._ROW_H)


# =============================================================================
#  LIBRARY SYNC OPTIONS DIALOG
#  Shown before scan/add-zips so the host can opt in to remote DB sync.
#  Reads sign-in state from the credentials passed in — no workers here.
# =============================================================================
class LibrarySyncOptionsDialog(QDialog):
    def __init__(self, user_id: str, username: str, parent=None):
        super().__init__(parent)
        self._user_id  = user_id
        self._username = username
        self._sync     = False

        self.setWindowTitle("Scan Options")
        self.setWindowFlag(Qt.WindowType.Window)
        self.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint, False)
        self.setWindowModality(Qt.WindowModality.ApplicationModal)
        self.setFixedSize(420, 300)
        self.setStyleSheet(SS)

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 18)
        root.setSpacing(10)

        heading = QLabel("Scan / Add to Library")
        heading.setStyleSheet(
            f"font-size:14px;font-weight:bold;color:{TEXT_PRIMARY};"
            "background:transparent;"
        )
        root.addWidget(heading)

        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet(f"color:{BORDER};")
        root.addWidget(sep)

        # ── Online sync checkbox ──────────────────────────────────────────
        self.sync_chk = QPushButton("Also update my online SongSlipDB library")
        self.sync_chk.setCheckable(True)
        _box_toggle(self.sync_chk)
        self.sync_chk.setFixedHeight(30)
        self.sync_chk.setStyleSheet(
            f"QPushButton{{background:transparent;border:none;"
            f"color:{TEXT_PRIMARY};font-size:12px;text-align:left;padding:0;}}"
            f"QPushButton:checked{{color:#02df87;font-weight:bold;}}"
            f"QPushButton:hover{{color:{ACCENT2};}}"
        )
        self.sync_chk.toggled.connect(self._on_chk_toggled)
        root.addWidget(self.sync_chk)

        # ── Status card ───────────────────────────────────────────────────
        self.status_frame = QFrame()
        self.status_frame.setStyleSheet(
            "background:#111;border:1px solid #2a2a2a;border-radius:4px;"
        )
        sf_lo = QVBoxLayout(self.status_frame)
        sf_lo.setContentsMargins(10, 8, 10, 8)
        sf_lo.setSpacing(3)

        self.status_lbl = QLabel()
        self.status_lbl.setStyleSheet(
            "font-size:11px;background:transparent;border:none;"
        )
        self.status_lbl.setWordWrap(True)

        self.hint_lbl = QLabel(
            "Tracks are sent in batches of 1 000. "
            "Large libraries may take a minute to sync."
        )
        self.hint_lbl.setStyleSheet(
            f"font-size:10px;color:{TEXT_SECONDARY};background:transparent;border:none;"
        )
        self.hint_lbl.setWordWrap(True)

        self.signin_btn = QPushButton("Sign In to SongSlipDB")
        self.signin_btn.setFixedHeight(30)
        self.signin_btn.setStyleSheet(
            "QPushButton{"
            "background:#02df87;border:none;border-radius:4px;"
            "color:#000000;font-weight:bold;padding:0 12px;"
            "}"
            "QPushButton:hover{background:#00b86e;}"
            "QPushButton:pressed{background:#009a5c;}"
        )
        self.signin_btn.hide()
        self.signin_btn.clicked.connect(self._on_sign_in)

        sf_lo.addWidget(self.status_lbl)
        sf_lo.addWidget(self.signin_btn)
        sf_lo.addWidget(self.hint_lbl)
        root.addWidget(self.status_frame)

        root.addStretch()

        sep2 = QFrame()
        sep2.setFrameShape(QFrame.Shape.HLine)
        sep2.setStyleSheet(f"color:{BORDER};")
        root.addWidget(sep2)

        # ── Buttons ───────────────────────────────────────────────────────
        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        btn_row.addStretch()

        cancel_btn = QPushButton("Cancel")
        cancel_btn.setFixedHeight(34)
        cancel_btn.clicked.connect(self.reject)

        self.ok_btn = QPushButton("Start Scan")
        self.ok_btn.setObjectName("accent")
        self.ok_btn.setFixedHeight(34)
        self.ok_btn.setMinimumWidth(110)
        self.ok_btn.clicked.connect(self._on_ok)

        btn_row.addWidget(cancel_btn)
        btn_row.addWidget(self.ok_btn)
        root.addLayout(btn_row)

        # Initialise status display
        self._refresh_status()

    def showEvent(self, event):
        super().showEvent(event)
        p = self.parent()
        if p and hasattr(p, 'geometry'):
            g = p.geometry()
            self.move(
                g.x() + (g.width()  - self.width())  // 2,
                g.y() + (g.height() - self.height()) // 2,
            )

    def _refresh_status(self):
        signed_in = bool(self._user_id and self._username)
        checked   = self.sync_chk.isChecked()

        if not checked:
            self.status_lbl.setText(
                f"<span style='color:{TEXT_SECONDARY};'>"
                "Online sync is OFF — only your local library will be updated.</span>"
            )
            self.status_frame.setStyleSheet(
                "background:#111;border:1px solid #2a2a2a;border-radius:4px;"
            )
            self.signin_btn.hide()
        elif signed_in:
            self.status_lbl.setText(
                f"<span style='color:#02df87;'>Signed in as "
                f"<b>{self._username}</b> (ID {self._user_id}).</span><br>"
                f"<span style='color:{TEXT_SECONDARY};'>"
                "Tracks will be synced to your online library during the scan.</span>"
            )
            self.status_frame.setStyleSheet(
                "background:#0a1f14;border:1px solid #02df87;border-radius:4px;"
            )
            self.signin_btn.hide()
        else:
            self.status_lbl.setText(
                f"<span style='color:{ACCENT2};'>Not signed in — "
                "click below to sign in first.</span>"
            )
            self.status_frame.setStyleSheet(
                f"background:#1f0a0a;border:1px solid {ACCENT};border-radius:4px;"
            )
            self.signin_btn.show()

    def _on_sign_in(self):
        """Open the standard RequestLoginDialog inline — on success update
        local credentials and refresh the status card."""
        dlg = RequestLoginDialog(parent=self)
        dlg.login_success.connect(self._on_login_success)
        dlg.exec()

    def _on_login_success(self, user_id: str, username: str, email: str):
        self._user_id  = user_id
        self._username = username
        # Route through RequestsTab's own login-success handler rather than
        main = self.parent()
        if main and hasattr(main, 'req_tab'):
            main.req_tab._on_login_success(user_id, username, email)
        self._refresh_status()

    def _on_chk_toggled(self, checked: bool):
        self.sync_chk.setText(
            "Also update my online SongSlipDB library"
            if checked else
            "Also update my online SongSlipDB library"
        )
        self._refresh_status()

    def _on_ok(self):
        signed_in = bool(self._user_id and self._username)
        if self.sync_chk.isChecked() and not signed_in:
            QMessageBox.warning(
                self,
                "Not Signed In",
                "Online sync requires you to be signed in.\n\n"
                "Please sign in via the Requests tab first, then try the scan again."
            )
            return
        self._sync = self.sync_chk.isChecked() and signed_in
        self.accept()

    def do_sync(self) -> bool:
        return self._sync


class LibraryScanWorker(QThread):
    progress        = pyqtSignal(int, str)
    scan_done       = pyqtSignal(int, int)
    error           = pyqtSignal(str)
    remote_progress = pyqtSignal(int, int, str)
    ZIP_EXTS        = {'.zip', '.7z', '.ZIP', '.7Z'}
    BATCH_REMOTE    = 1000

    def __init__(self, folder: str,
                 remote_user_id: str = '',
                 remote_username: str = ''):
        super().__init__()
        self.folder           = folder
        self._remote_user_id  = remote_user_id
        self._remote_username = remote_username
        self._stop            = False

    def stop(self):
        self._stop = True

    def run(self):
        import concurrent.futures as _cf

        try:
            folder        = Path(self.folder)
            cdg_n         = 0
            zip_n         = 0
            mp4_n         = 0
            do_remote     = bool(self._remote_user_id and self._remote_username)
            remote_batch  = []
            total_remote  = [0]      # mutable counter shared with future callbacks
            futures       = []       # pending remote futures
            con           = get_db()

            executor = _cf.ThreadPoolExecutor(max_workers=1) if do_remote else None

            # V2.7: progress at most 4x a second. It used to fire on every
            # file whenever the added-count sat on a multiple of 50 (e.g. a
            # rescan, or all files before the first new one), flooding the
            # UI with hundreds of thousands of updates — the window could
            # not repaint until the scan ended.
            _last_tick = [0.0]

            def _tick(name: str, force: bool = False):
                now = time.monotonic()
                if force or now - _last_tick[0] >= 0.25:
                    _last_tick[0] = now
                    try:
                        con.commit()
                    except Exception:
                        pass
                    self.progress.emit(cdg_n + zip_n + mp4_n, name)

            # V2.7: walk the folder ONCE (was 6+ full walks: .cdg/.CDG,
            # .zip/.ZIP/.7z/.7Z and every video case — on Windows each of
            # those matched the same files again).
            _vexts = {e.lower() for e in VIDEO_EXTS}
            cdg_files, zip_files, vid_files = [], [], []
            _seen = 0
            for _root, _dirs, _files in os.walk(str(folder)):
                if self._stop:
                    break
                for _fn in _files:
                    _ext = os.path.splitext(_fn)[1].lower()
                    if _ext == '.cdg':
                        cdg_files.append(Path(_root, _fn))
                    elif _ext in ('.zip', '.7z'):
                        zip_files.append(Path(_root, _fn))
                    elif _ext in _vexts:
                        vid_files.append(Path(_root, _fn))
                _seen += len(_files)
                now = time.monotonic()
                if now - _last_tick[0] >= 0.25:
                    _last_tick[0] = now
                    self.progress.emit(0, f'Finding files… {_seen:,} checked')

            def _submit_batch(batch: list):
                if not batch or executor is None:
                    return
                snapshot = list(batch)
                fut = executor.submit(
                    _run_helper_batch,
                    self._remote_user_id,
                    self._remote_username,
                    snapshot,
                    120
                )

                def _done(f):
                    try:
                        result = f.result()
                        if result.get('success'):
                            total_remote[0] += result.get('inserted', 0)
                            print(
                                f'[LibraryScanWorker] Remote batch done: '
                                f'+{result.get("inserted", 0)} '
                                f'({result.get("errors", 0)} errors) — '
                                f'total {total_remote[0]}'
                            )
                        else:
                            print(
                                f'[LibraryScanWorker] Remote batch error: '
                                f'{result.get("error", "")}'
                            )
                        self.remote_progress.emit(
                            total_remote[0], 0,
                            f"Online sync: {total_remote[0]:,} uploaded"
                        )
                    except Exception as e:
                        print(f'[LibraryScanWorker] Remote future error: {e}')

                fut.add_done_callback(_done)
                futures.append(fut)

            # ── CDG files ─────────────────────────────────────────────────
            for cdg in cdg_files:
                if self._stop:
                    break
                audio = find_audio_for_cdg(str(cdg))
                if not audio:
                    continue
                disc, track, artist, title = parse_artist_title(cdg.stem)
                try:
                    c = con.execute(
                        "INSERT OR IGNORE INTO songs "
                        "(title,artist,disc,track,cdg_path,audio_path,folder) "
                        "VALUES (?,?,?,?,?,?,?)",
                        (title, artist, disc, track, str(cdg), audio,
                         str(cdg.parent))
                    )
                    if c.rowcount:
                        cdg_n += 1
                        if do_remote:
                            remote_batch.append({
                                'artist':   artist,
                                'title':    title,
                                'disc':     disc,
                                'track':    track,
                                'filepath': str(cdg),
                            })
                            if len(remote_batch) >= self.BATCH_REMOTE:
                                con.commit()
                                _submit_batch(remote_batch)
                                remote_batch = []
                except Exception:
                    pass

                _tick(cdg.name)

            con.commit()

            # ── ZIP files ─────────────────────────────────────────────────
            for _zl in (zip_files,):
                for zp in _zl:
                    if self._stop:
                        break
                    virtual = f'ZIP::{zp}'
                    if con.execute(
                        "SELECT id FROM songs WHERE cdg_path=?", (virtual,)
                    ).fetchone():
                        continue
                    disc, track, artist, title = parse_zip_filename(zp.stem)
                    if not title:
                        title = zp.stem
                    try:
                        c = con.execute(
                            "INSERT OR IGNORE INTO songs "
                            "(title,artist,disc,track,cdg_path,audio_path,"
                            "folder,zip_source) "
                            "VALUES (?,?,?,?,?,?,?,?)",
                            (title, artist, disc, track, virtual,
                             f'ZIP::{zp}', str(zp.parent), str(zp))
                        )
                        if c.rowcount:
                            zip_n += 1
                            if do_remote:
                                remote_batch.append({
                                    'artist':   artist,
                                    'title':    title,
                                    'disc':     disc,
                                    'track':    track,
                                    'filepath': str(zp),
                                })
                                if len(remote_batch) >= self.BATCH_REMOTE:
                                    con.commit()
                                    _submit_batch(remote_batch)
                                    remote_batch = []
                    except Exception:
                        pass

                    _tick(zp.name)

            con.commit()

            # ── MP4 / video karaoke files ─────────────────────────────────
            # Standalone video files are indexed as first-class library rows:
            # cdg_path and audio_path both point at the video, no ZIP:: prefix,
            # so _entry_to_qitem plays them through the VLC surface as MP4.
            for _vl in (vid_files,):
                for vp in _vl:
                    if self._stop:
                        break
                    vpath = str(vp)
                    if con.execute(
                        "SELECT id FROM songs WHERE cdg_path=?", (vpath,)
                    ).fetchone():
                        continue
                    disc, track, artist, title = parse_zip_filename(vp.stem)
                    if not title:
                        title = vp.stem
                    try:
                        c = con.execute(
                            "INSERT OR IGNORE INTO songs "
                            "(title,artist,disc,track,cdg_path,audio_path,"
                            "folder,zip_source) "
                            "VALUES (?,?,?,?,?,?,?,?)",
                            (title, artist, disc, track, vpath,
                             vpath, str(vp.parent), '')
                        )
                        if c.rowcount:
                            mp4_n += 1
                            if do_remote:
                                remote_batch.append({
                                    'artist':   artist,
                                    'title':    title,
                                    'disc':     disc,
                                    'track':    track,
                                    'filepath': vpath,
                                })
                                if len(remote_batch) >= self.BATCH_REMOTE:
                                    con.commit()
                                    _submit_batch(remote_batch)
                                    remote_batch = []
                    except Exception:
                        pass

                    _tick(vp.name)

            con.commit()

            # ── Flush leftover batch < 1000 ───────────────────────────────
            if remote_batch and not self._stop:
                _submit_batch(remote_batch)
                remote_batch = []

            # ── Wait for all remote futures before emitting scan_done ─────
            if executor is not None:
                executor.shutdown(wait=True)
                self.remote_progress.emit(
                    total_remote[0], 0,
                    f"Online sync complete: {total_remote[0]:,} uploaded"
                )

            con.close()
            # scan_done still emits (cdg, zip); MP4s are folded into the zip
            # slot for the summary so the existing _scan_done handler needs no
            # change. The status line reports the combined new total.
            self.scan_done.emit(cdg_n, zip_n + mp4_n)

        except Exception as e:
            self.error.emit(str(e))

# =============================================================================
#  LibrarySearchWorker
#  Runs all SQLite library queries on a dedicated thread so the main thread
#  and the audio callback are never stalled waiting on disk I/O or a lock.
#
#  Design rules:
#  - Each search request creates a new worker instance.
#  - The caller must call cancel() on the previous worker before starting a
#    new one; the worker checks _cancelled between every DB call and bails
#    out early, so stale results are never delivered.
#  - Uses its own sqlite3 connection (get_db()) — never shares connections
#    across threads.
#  - Emits results_ready(rows, match_count, total_lib_count, page) on success.
#    match_count is the number of rows matching the current filter/query.
#    total_lib_count is the unfiltered library size (for the label).
# =============================================================================
class LibrarySearchWorker(QThread):
    """
    Runs all SQLite library queries on a dedicated thread so the main thread
    is never stalled.

    Supports filter modes: 'all', 'title', 'artist', 'disc'

    Artist search uses smart name reversal:
      'brooks garth'  -> also searches 'garth brooks'
      'brooks, garth' -> also searches 'garth brooks'
    so the user never needs to know how an artist is stored.
    """
    results_ready = pyqtSignal(list, int, int, int)
    error         = pyqtSignal(str)

    def __init__(self, query: str, filter_mode: str, page: int, page_size: int):
        super().__init__()
        self._query       = query.strip()
        self._filter_mode = filter_mode
        self._page        = page
        self._page_size   = page_size
        self._cancelled   = False

    def cancel(self):
        self._cancelled = True

    @staticmethod
    def _reversed_name(q: str) -> str:
        """
        Generate a name reversal for smart artist searching.

        Examples:
          'brooks, garth'  ->  'garth brooks'
          'brooks garth'   ->  'garth brooks'
          'garth brooks'   ->  'brooks garth'
          'three word name' -> '' (only reverses two-word names or comma-separated)
        """
        q = q.strip()
        if ',' in q:
            parts = [p.strip() for p in q.split(',', 1)]
            if len(parts) == 2 and parts[0] and parts[1]:
                return f"{parts[1]} {parts[0]}"
        parts = q.split()
        if len(parts) == 2:
            return f"{parts[1]} {parts[0]}"
        return ''

    def run(self):
        try:
            q     = self._query
            f     = self._filter_mode
            page  = self._page
            psize = self._page_size
            off   = page * psize

            # ── Order-by clauses ─────────────────────────────────────────────
            OB = ("ORDER BY disc  COLLATE NOCASE,"
                  "CAST(track AS INTEGER),"
                  "artist COLLATE NOCASE,"
                  "title  COLLATE NOCASE")
            OT  = "ORDER BY title  COLLATE NOCASE"
            OA  = "ORDER BY artist COLLATE NOCASE, title COLLATE NOCASE"
            OD  = ("ORDER BY disc COLLATE NOCASE,"
                   "CAST(track AS INTEGER),"
                   "artist COLLATE NOCASE")

            cols = "title, artist, disc, track, cdg_path, audio_path, zip_source"

            con = get_db()
            if self._cancelled:
                con.close(); return

            like     = f"%{q}%" if q else None
            rev      = self._reversed_name(q) if q else ''
            rev_like = f"%{rev}%" if rev else None

            # ── No query — show full library ──────────────────────────────────
            if not q:
                match_count = con.execute(
                    "SELECT COUNT(*) FROM songs"
                ).fetchone()[0]
                if self._cancelled: con.close(); return

                order = (OA  if f == 'artist' else
                         OT  if f == 'title'  else
                         OD  if f == 'disc'   else OB)
                rows = con.execute(
                    f"SELECT {cols} FROM songs {order} LIMIT ? OFFSET ?",
                    (psize, off)
                ).fetchall()

            # ── Title search ──────────────────────────────────────────────────
            elif f == 'title':
                match_count = con.execute(
                    "SELECT COUNT(*) FROM songs WHERE title LIKE ?",
                    (like,)
                ).fetchone()[0]
                if self._cancelled: con.close(); return
                rows = con.execute(
                    f"SELECT {cols} FROM songs WHERE title LIKE ? {OT}",
                    (like,)
                ).fetchall()

            # ── Artist search — with name reversal ────────────────────────────
            elif f == 'artist':
                if rev_like:
                    match_count = con.execute(
                        "SELECT COUNT(*) FROM songs "
                        "WHERE artist LIKE ? OR artist LIKE ?",
                        (like, rev_like)
                    ).fetchone()[0]
                    if self._cancelled: con.close(); return
                    rows = con.execute(
                        f"SELECT {cols} FROM songs "
                        f"WHERE artist LIKE ? OR artist LIKE ? {OA}",
                        (like, rev_like)
                    ).fetchall()
                else:
                    match_count = con.execute(
                        "SELECT COUNT(*) FROM songs WHERE artist LIKE ?",
                        (like,)
                    ).fetchone()[0]
                    if self._cancelled: con.close(); return
                    rows = con.execute(
                        f"SELECT {cols} FROM songs WHERE artist LIKE ? {OA}",
                        (like,)
                    ).fetchall()

            # ── Disc search ───────────────────────────────────────────────────
            elif f == 'disc':
                match_count = con.execute(
                    "SELECT COUNT(*) FROM songs WHERE disc LIKE ?",
                    (like,)
                ).fetchone()[0]
                if self._cancelled: con.close(); return
                rows = con.execute(
                    f"SELECT {cols} FROM songs WHERE disc LIKE ? {OD}",
                    (like,)
                ).fetchall()

            # ── All — title + artist (with reversal) + disc ───────────────────
            else:
                if rev_like:
                    match_count = con.execute(
                        "SELECT COUNT(*) FROM songs "
                        "WHERE title  LIKE ? "
                        "   OR artist LIKE ? "
                        "   OR artist LIKE ? "
                        "   OR disc   LIKE ?",
                        (like, like, rev_like, like)
                    ).fetchone()[0]
                    if self._cancelled: con.close(); return
                    rows = con.execute(
                        f"SELECT {cols} FROM songs "
                        f"WHERE title  LIKE ? "
                        f"   OR artist LIKE ? "
                        f"   OR artist LIKE ? "
                        f"   OR disc   LIKE ? {OB}",
                        (like, like, rev_like, like)
                    ).fetchall()
                else:
                    match_count = con.execute(
                        "SELECT COUNT(*) FROM songs "
                        "WHERE title LIKE ? OR artist LIKE ? OR disc LIKE ?",
                        (like, like, like)
                    ).fetchone()[0]
                    if self._cancelled: con.close(); return
                    rows = con.execute(
                        f"SELECT {cols} FROM songs "
                        f"WHERE title LIKE ? OR artist LIKE ? OR disc LIKE ? {OB}",
                        (like, like, like)
                    ).fetchall()

            if self._cancelled: con.close(); return

            total_lib = con.execute(
                "SELECT COUNT(*) FROM songs"
            ).fetchone()[0]
            con.close()

            if not self._cancelled:
                self.results_ready.emit(
                    [dict(r) for r in rows], match_count, total_lib, page
                )

        except Exception as e:
            print(f'[LibrarySearch] Error: {e}')
            if not self._cancelled:
                self.error.emit(str(e))

# =============================================================================
#  SaveHistoryWorker
#  Writes singer / song play history to the DB in a background thread.
#  Fuzzy-deduplication is done here so the main thread is never touched.
# =============================================================================
class SaveHistoryWorker(QThread):
    done  = pyqtSignal()
    error = pyqtSignal(str)

    def __init__(self, qi):
        super().__init__()
        # Snapshot all needed fields so the worker owns its data completely
        self._singer    = getattr(qi, 'singer',    '') or ''
        self._title     = getattr(qi, 'title',     '') or ''
        self._kind      = getattr(qi, 'kind',      '')
        self._url       = getattr(qi, 'url',       '') or ''
        self._cdg       = getattr(qi, 'cdg',       '') or ''
        self._audio     = getattr(qi, 'audio',     '') or ''
        self._zip_src   = getattr(qi, 'zip_src',   '') or ''
        self._disc      = getattr(qi, 'disc',      '') or ''
        self._track     = getattr(qi, 'track',     '') or ''
        self._key       = getattr(qi, 'key',       0)  or 0

    def run(self):
        try:
            import difflib
            con = get_db()

            existing = [r[0] for r in con.execute(
                "SELECT DISTINCT singer_name FROM singer_history"
            )]

            def fuzzy(a, b):
                return (a.lower() == b.lower() or
                        difflib.SequenceMatcher(None, a.lower(), b.lower()).ratio() > 0.82)

            canonical = next(
                (e for e in existing if fuzzy(self._singer, e)),
                self._singer.strip()
            )

            already = con.execute(
                "SELECT id FROM singer_history "
                "WHERE singer_name_lower=? AND song_title_lower=?",
                (canonical.lower(), self._title.lower())
            ).fetchone()

            if not already:
                con.execute(
                    "INSERT INTO singer_history "
                    "(singer_name, singer_name_lower, song_title, song_title_lower, "
                    " song_source, song_url, cdg_path, audio_path, zip_source, disc, track, key_change) "
                    "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                    (canonical, canonical.lower(),
                     self._title, self._title.lower(),
                     self._kind, self._url,
                     self._cdg, self._audio, self._zip_src,
                     self._disc, self._track, self._key)
                )
                con.commit()

            con.close()
            self.done.emit()

        except Exception as e:
            print(f'[SaveHistory] {e}')
            self.error.emit(str(e))


# =============================================================================
#  AddZipsWorker
#  Indexes a list of ZIP paths into the DB without touching the main thread.
# =============================================================================
class AddZipsWorker(QThread):
    done            = pyqtSignal(int)
    error           = pyqtSignal(str)
    remote_progress = pyqtSignal(int, int, str)
    BATCH_REMOTE    = 1000

    def __init__(self, paths: list,
                 remote_user_id: str = '',
                 remote_username: str = ''):
        super().__init__()
        self._paths           = paths
        self._remote_user_id  = remote_user_id
        self._remote_username = remote_username

    def run(self):
        import concurrent.futures as _cf

        try:
            con          = get_db()
            added        = 0
            do_remote    = bool(self._remote_user_id and self._remote_username)
            remote_batch = []
            total_remote = [0]
            futures      = []
            executor     = _cf.ThreadPoolExecutor(max_workers=1) if do_remote else None

            def _submit_batch(batch: list):
                if not batch or executor is None:
                    return
                snapshot = list(batch)
                fut = executor.submit(
                    _run_helper_batch,
                    self._remote_user_id,
                    self._remote_username,
                    snapshot,
                    120
                )

                def _done(f):
                    try:
                        result = f.result()
                        if result.get('success'):
                            total_remote[0] += result.get('inserted', 0)
                            print(
                                f'[AddZipsWorker] Remote batch done: '
                                f'+{result.get("inserted", 0)} '
                                f'({result.get("errors", 0)} errors) — '
                                f'total {total_remote[0]}'
                            )
                        else:
                            print(
                                f'[AddZipsWorker] Remote batch error: '
                                f'{result.get("error", "")}'
                            )
                        self.remote_progress.emit(
                            total_remote[0], added,
                            f"Online sync: {total_remote[0]:,} uploaded"
                        )
                    except Exception as e:
                        print(f'[AddZipsWorker] Remote future error: {e}')

                fut.add_done_callback(_done)
                futures.append(fut)

            for zp_str in self._paths:
                zp = Path(zp_str)
                v  = f'ZIP::{zp_str}'
                if con.execute(
                    "SELECT id FROM songs WHERE cdg_path=?", (v,)
                ).fetchone():
                    continue
                disc, track, artist, title = parse_zip_filename(zp.stem)
                if not title:
                    title = zp.stem
                try:
                    c = con.execute(
                        "INSERT OR IGNORE INTO songs "
                        "(title,artist,disc,track,cdg_path,audio_path,"
                        "folder,zip_source) "
                        "VALUES (?,?,?,?,?,?,?,?)",
                        (title, artist, disc, track, v, f'ZIP::{zp_str}',
                         str(zp.parent), zp_str)
                    )
                    if c.rowcount:
                        added += 1
                        if do_remote:
                            remote_batch.append({
                                'artist':   artist,
                                'title':    title,
                                'disc':     disc,
                                'track':    track,
                                'filepath': zp_str,
                            })
                            if len(remote_batch) >= self.BATCH_REMOTE:
                                con.commit()
                                _submit_batch(remote_batch)
                                remote_batch = []
                except Exception:
                    pass

            con.commit()

            # Flush remainder
            if remote_batch:
                _submit_batch(remote_batch)
                remote_batch = []

            # Wait for all remote batches
            if executor is not None:
                executor.shutdown(wait=True)
                self.remote_progress.emit(
                    total_remote[0], added,
                    f"Online sync complete: {total_remote[0]:,} uploaded"
                )

            con.close()
            self.done.emit(added)

        except Exception as e:
            self.error.emit(str(e))

# =============================================================================
#  ClearLibraryWorker
#  Deletes all song rows from the DB in a background thread.
# =============================================================================
class DeleteTrackWorker(QThread):
    """
    Deletes a single track from the local (offline) library, the online
    SongSlipDB library, and/or the actual file(s) on disk — any
    combination, chosen by the caller. Runs entirely on a background
    thread so file/DB/network I/O never blocks the UI.

    NOTE on the online deletion: this calls a NEW ssdb_helper command,
    'delete_track_by_filepath', mirroring the existing
    'update_track_by_filepath' command's signature exactly (same
    user_id/username/filepath args). That command does not exist in
    ssdb_helper.py yet — ssdb_helper.py is a separate file this session
    did not have access to, so the online-delete option will report a
    failure until a matching handler is added there (find the row by
    FilePath + user, DELETE instead of UPDATE — the same lookup
    'update_track_by_filepath' already does).
    """
    done = pyqtSignal(dict)
    # done({'local_ok': bool, 'local_requested': bool,
    #       'remote_ok': bool, 'remote_requested': bool, 'remote_err': str,
    #       'file_requested': bool, 'file_ok': bool, 'file_errors': [str, ...]})

    def __init__(self, entry: dict, file_paths: list,
                 do_local: bool, do_remote: bool, do_file: bool,
                 remote_user_id: str = '', remote_username: str = ''):
        super().__init__()
        self._entry           = entry
        self._file_paths      = file_paths
        self._do_local        = do_local
        self._do_remote       = do_remote
        self._do_file         = do_file
        self._remote_user_id  = remote_user_id
        self._remote_username = remote_username

    def run(self):
        result = {
            'local_ok': True, 'local_requested': self._do_local,
            'remote_ok': True, 'remote_requested': self._do_remote, 'remote_err': '',
            'file_requested': self._do_file, 'file_ok': True, 'file_errors': [],
        }

        cdg_path = self._entry.get('cdg_path', '') or ''

        # ── Local SQLite ─────────────────────────────────────────────────
        if self._do_local:
            try:
                con = get_db()
                con.execute("DELETE FROM songs WHERE cdg_path=?", (cdg_path,))
                con.commit()
                con.close()
                result['local_ok'] = True
            except Exception as e:
                result['local_ok'] = False
                print(f'[DeleteTrack] Local delete error: {e}')

        # ── Remote SongSlipDB library ────────────────────────────────────
        if self._do_remote:
            zip_src = self._entry.get('zip_source', '') or ''
            if zip_src:
                remote_filepath = zip_src
            elif cdg_path and not cdg_path.startswith('ZIP::'):
                remote_filepath = cdg_path
            else:
                remote_filepath = cdg_path[5:] if cdg_path.startswith('ZIP::') else cdg_path

            r = _run_helper(
                'delete_track_by_filepath',
                self._remote_user_id,
                self._remote_username,
                remote_filepath,
                timeout=20
            )
            result['remote_ok']  = r.get('success', False)
            result['remote_err'] = r.get('error', '') if not result['remote_ok'] else ''

        # ── File(s) on disk ──────────────────────────────────────────────
        if self._do_file:
            for fp in self._file_paths:
                if not fp:
                    continue
                try:
                    if os.path.isfile(fp):
                        os.remove(fp)
                except OSError as e:
                    result['file_ok'] = False
                    result['file_errors'].append(f"{os.path.basename(fp)}: {e}")

        self.done.emit(result)


class ClearLibraryWorker(QThread):
    done  = pyqtSignal(bool, bool, str)
    # done(local_ok, remote_ok, remote_err)
    # remote_ok is True if no remote clear was requested (treated as n/a)
    error = pyqtSignal(str)

    def __init__(self, remote_user_id: str = '', remote_username: str = ''):
        super().__init__()
        self._remote_user_id  = remote_user_id
        self._remote_username = remote_username

    def run(self):
        # ── Local SQLite ──────────────────────────────────────────────────
        local_ok = False
        try:
            con = get_db()
            con.execute("DELETE FROM songs")
            con.execute(
                "DELETE FROM sqlite_sequence WHERE name='songs'"
            )
            con.commit()
            con.close()
            local_ok = True
        except Exception as e:
            self.error.emit(str(e))
            return

        # ── Remote karaoke tracks (optional) ─────────────────────────────
        if not self._remote_user_id:
            self.done.emit(local_ok, True, '')
            return

        result     = _run_helper(
            'clear_karaoke_tracks',
            self._remote_user_id,
            self._remote_username,
            timeout=30
        )
        remote_ok  = result.get('success', False)
        remote_err = result.get('error', '') if not remote_ok else ''
        self.done.emit(local_ok, remote_ok, remote_err)

# ============================================================================
class RemotePathFixWorker(QThread):
    """
    Updates a track's stored file path in the remote SongSlipDB library after
    the host relinks a moved/renamed file. Uses ssdb_helper's
    rename_and_update_track (the same command ZipRenameWorker uses), off the
    main thread.
    """
    done = pyqtSignal(bool, int, str)   # success, rows_affected, error

    def __init__(self, user_id: str, username: str,
                 old_path: str, new_path: str,
                 artist: str, title: str, disc: str, track: str):
        super().__init__()
        self._user_id  = user_id
        self._username = username
        self._old_path = old_path
        self._new_path = new_path
        self._artist   = artist
        self._title    = title
        self._disc     = disc
        self._track    = track

    def run(self):
        result = _run_helper(
            'rename_and_update_track',
            self._user_id, self._username,
            self._old_path, self._new_path,
            self._artist, self._title, self._disc, self._track,
            timeout=25
        )
        self.done.emit(
            result.get('success', False),
            result.get('rows_affected', 0),
            result.get('error', '')
        )


class ZipLoadWorker(QThread):
    ready       = pyqtSignal(str, str)   # cdg_path, audio_path (CDG karaoke)
    video_ready = pyqtSignal(str)        # extracted video path (MP4 karaoke)
    error       = pyqtSignal(str)

    def __init__(self, zip_path):
        super().__init__()
        self.zip_path = zip_path

    def run(self):
        try:
            tmp = extract_zip(self.zip_path)
            cdg = audio = video = None
            audio_ok = {a.lower() for a in AUDIO_EXTS}
            video_ok = {e.lower() for e in VIDEO_EXTS}
            for f in Path(tmp).rglob('*'):
                ext = f.suffix.lower()
                if ext == '.cdg' and not cdg:
                    cdg = str(f)
                elif ext in audio_ok and not audio:
                    audio = str(f)
                elif ext in video_ok and not video:
                    video = str(f)

            # CDG karaoke — needs a CDG graphics file plus its audio sidecar.
            if cdg and audio:
                self.ready.emit(cdg, audio)
                return

            # No CDG+audio pair — a video-only karaoke ZIP (downloaded MP4).
            if video:
                self.video_ready.emit(video)
                return

            self.error.emit('No CDG+audio or video in ZIP')
        except Exception as e:
            self.error.emit(str(e))


# =============================================================================
#  Queue model
# =============================================================================
class QItem:
    # YT is kept only so YouTube entries saved by older versions (queue,
    # history, crash recovery) can be recognised and skipped — YouTube
    # playback was removed in V2.5. See _is_youtube_item().
    YT = 'youtube'; CDG = 'cdg'; MP4 = 'mp4'
    def __init__(self, kind, title, singer='', url='', cdg='', audio='', duration=0, zip_src='', disc='', track='', instructions='', key=0, song_count=0):
        self.kind=kind; self.title=title; self.singer=singer
        self.url=url; self.cdg=cdg; self.audio=audio
        self.duration=duration; self.zip_src=zip_src
        self.disc=disc; self.track=track
        self.instructions=instructions
        self.key=key
        self.song_count=song_count   # songs sung by this singer tonight
        # V2.7
        self.played=False            # already sung (kept at the bottom, dimmed)
        self.comment=''              # host note for this exact track version
        self.favorite=False
        self._meta_key=''            # stable track_meta key (set on enqueue)

    def dur_str(self):
        if not self.duration: return ''
        m,s=divmod(int(self.duration),60); return f"{m}:{s:02d}"


def _is_youtube_item(qi) -> bool:
    """
    True for a YouTube entry saved by an older version of KaraokeMax Pro
    (YouTube was removed in V2.5). Such entries are skipped, never played.
    Matches the old 'youtube' kind, and — as a safety net — any web link
    to YouTube or its video servers, whatever kind it was saved under.
    """
    if qi is None:
        return False
    if getattr(qi, 'kind', '') == QItem.YT:
        return True
    url = str(getattr(qi, 'url', '') or '').lower()
    if url.startswith(('http://', 'https://')) and any(
        d in url for d in ('youtube.com', 'youtu.be', 'googlevideo.com')
    ):
        return True
    return False


class AddToQueueDlg(QDialog):
    def __init__(self, title, parent=None):
        super().__init__(parent); self.setWindowTitle('Add to Queue')
        self.setMinimumSize(SZ(360, 130)); self.setStyleSheet(SS)
        lo = QVBoxLayout(self); lo.setContentsMargins(18,14,18,14); lo.setSpacing(10)
        lo.addWidget(QLabel(f"<b>{title[:60]}</b>"))
        row = QHBoxLayout(); row.addWidget(QLabel("Singer:")); self.ed = QLineEdit()
        self.ed.setMinimumHeight(SZ(1, 30).height())
        self.ed.setPlaceholderText("Name (optional)"); row.addWidget(self.ed); lo.addLayout(row)
        _attach_singer_completer(self.ed)   # V2.7: dropdown of saved singer names
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel)
        bb.accepted.connect(self.accept); bb.rejected.connect(self.reject); lo.addWidget(bb)
        self.ed.setFocus()
    def singer(self): return self.ed.text().strip() or 'Unknown'


class QueueDelegate(QStyledItemDelegate):
    """
    Queue row (fixed 52 px): bold title line (icon, disc/track, title, key)
    with the duration on the right, then the singer / instructions line with
    the rotation badge. Each line is ONE line and never cut with "…": the
    row's width is the width of its longest line, so the horizontal scroll
    bar reaches the end of the longest title or instruction in the queue.
    Hovering a row also shows everything in a tooltip.
    """
    _PAD_L = 12
    _PAD_R = 10

    # V2.7: fonts follow Settings > Font (they were fixed Segoe UI 12/10/9,
    # so a bigger app font, or Windows "make text bigger", cut the rows).
    # At the default size (13) this gives the same 12 / 10 / 9 as before.
    @staticmethod
    def _base_pt() -> int:
        try:
            return max(9, min(22, int(CURRENT_FONT_PT)))
        except Exception:
            return 13

    @staticmethod
    def _family() -> str:
        try:
            return CURRENT_FONT_FAMILY or "Segoe UI"
        except Exception:
            return "Segoe UI"

    @classmethod
    def _title_font(cls):
        return QFont(cls._family(), max(9, cls._base_pt() - 1), QFont.Weight.Bold)

    @classmethod
    def _sub_font(cls):
        return QFont(cls._family(), max(8, cls._base_pt() - 3))

    @classmethod
    def _badge_font(cls):
        return QFont(cls._family(), max(7, cls._base_pt() - 4), QFont.Weight.Bold)

    _GEOM_CACHE: dict = {}

    @classmethod
    def _geom(cls) -> dict:
        """Row layout measured from the real fonts (cached per font)."""
        key = (cls._family(), cls._base_pt())
        g = cls._GEOM_CACHE.get(key)
        if g is None:
            tfm = QFontMetrics(cls._title_font())
            sfm = QFontMetrics(cls._sub_font())
            bfm = QFontMetrics(cls._badge_font())
            t_icon = max(12, int(round(tfm.height() * 0.72)))
            s_icon = max(10, int(round(sfm.height() * 0.72)))
            bh     = bfm.height() + 4
            t_h    = max(tfm.height() + 4, t_icon + 4)
            s_h    = max(sfm.height() + 4, bh + 2, s_icon + 4)
            top, gap, bot = 4, 1, 5
            g = dict(t_icon=t_icon, s_icon=s_icon, bh=bh, t_h=t_h, s_h=s_h,
                     top=top, sub_y=top + t_h + gap,
                     H=top + t_h + gap + s_h + bot,
                     dur_w=max(70, sfm.horizontalAdvance("88:88") + 22))
            cls._GEOM_CACHE[key] = g
        return g

    @classmethod
    def row_h(cls) -> int:
        return cls._geom()['H']

    @property
    def _DUR_W(self):
        return self._geom()['dur_w']

    @property
    def _T_ICON(self):
        return self._geom()['t_icon']

    @property
    def _S_ICON(self):
        return self._geom()['s_icon']

    # V2.7: the row is built from (icon, text) segments so real icons are
    # drawn instead of emoji characters. Icons come ONLY from a pre-filled
    # pixmap cache here — nothing is created inside paint() (creating icons
    # in paint() was one of the Win11 heap-corruption causes fixed before).
    _ICON_GAP = 6

    @staticmethod
    def _segs(qi):
        disc_t    = (f"[{getattr(qi,'disc','')} - {getattr(qi,'track','')}]  "
                     if getattr(qi, 'disc', '') and getattr(qi, 'track', '') else
                     (f"[{getattr(qi,'track','')}]  " if getattr(qi, 'track', '') else ""))
        key_badge = f"  [Key: {qi.key:+d}]" if getattr(qi, 'key', 0) else ""
        k      = getattr(qi, 'kind', '')
        kind_i = 'circle-play' if k == QItem.YT else ('film' if k == QItem.MP4 else 'music')
        played = getattr(qi, 'played', False)
        title  = [(kind_i, '')]
        if getattr(qi, 'favorite', False):
            title.append(('star', ''))
        title.append(('', f"{disc_t}{qi.title}{key_badge}"))

        singer = qi.singer or ''
        instr  = getattr(qi, 'instructions', '') or ''
        note   = getattr(qi, 'comment', '') or ''
        sep    = ('', "   •   ")
        sub    = []
        if played:
            sub.append(('check', 'Played'))
            if singer:
                sub += [sep, ('microphone', singer)]
            if note:
                sub += [sep, ('comment', note)]
            return title, sub, "#5a5a5a"
        if singer:
            sub.append(('microphone', singer))
            color = ACCENT2
        if instr:
            if sub:
                sub.append(sep)
            sub.append(('note-sticky', instr))
            if not singer:
                color = TEXT_SECONDARY
        if not sub:
            sub.append(('', "YouTube" if k == QItem.YT else
                            ("MP4 (local)" if k == QItem.MP4 else "CDG")))
            color = TEXT_SECONDARY
        if note:
            sub += [sep, ('comment', note)]
        return title, sub, color

    @staticmethod
    def _texts(qi):
        """Plain-text version of the row (tooltip / width fallback)."""
        t, s, c = QueueDelegate._segs(qi)
        return (''.join(x for _i, x in t).strip(),
                ''.join(x for _i, x in s).strip(), c)

    def _segs_width(self, segs, font, icon_px) -> int:
        fm = QFontMetrics(font)
        w  = 0
        for icon, text in segs:
            if icon:
                w += icon_px + self._ICON_GAP
            if text:
                w += fm.horizontalAdvance(text)
        return w

    @staticmethod
    def _icon_color(icon, sel, played):
        if played and icon != 'star':
            return "#5a5a5a"
        if icon == 'star':
            return "#f0c040"
        if icon in ('note-sticky', 'comment'):
            return TEXT_SECONDARY
        return ACCENT2

    def _draw_segs(self, p, x, y, h, max_w, segs, font, text_color, icon_px, sel, played):
        fm    = QFontMetrics(font)
        right = x + max_w
        p.setFont(font)
        for icon, text in segs:
            if x >= right:
                break
            if icon:
                _c = self._icon_color(icon, sel, played)
                pm = (_FA_PM_CACHE.get((icon, icon_px, _c))
                      or _FA_PM_CACHE.get((icon, 15 if icon_px > 13 else 12, _c)))
                if pm is not None and not pm.isNull():
                    p.drawPixmap(x, y + (h - icon_px) // 2, pm)
                x += icon_px + self._ICON_GAP
            if text:
                p.setPen(QColor(text_color))
                tw = fm.horizontalAdvance(text)
                p.drawText(QRect(x, y, max(0, min(tw + 2, right - x)), h),
                           Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, text)
                x += tw

    def _badge_w(self, qi) -> int:
        n = getattr(qi, 'song_count', 0) or 0
        if getattr(qi, 'played', False) or not (qi.singer and n > 0):
            return 0
        return QFontMetrics(self._badge_font()).horizontalAdvance(f"×{n}") + 14

    def _content_width(self, qi) -> int:
        t, s, _ = self._segs(qi)
        tw = self._segs_width(t, self._title_font(), self._T_ICON)
        sw = self._segs_width(s, self._sub_font(), self._S_ICON)
        bw = self._badge_w(qi)
        return self._PAD_L + max(tw + self._DUR_W, sw + (bw + 14 if bw else 0)) + self._PAD_R

    def _viewport_width(self) -> int:
        view = self.parent()
        if isinstance(view, QAbstractItemView):
            return view.viewport().width()
        return 320

    def sizeHint(self, o, i):
        qi = i.data(Qt.ItemDataRole.UserRole)
        vw = self._viewport_width()
        if not qi:
            return QSize(max(vw, 320), self.row_h())
        return QSize(max(vw, self._content_width(qi)), self.row_h())

    def paint(self, p, opt, idx):
        p.save()
        sel   = bool(opt.state & QStyle.StateFlag.State_Selected)
        hover = bool(opt.state & QStyle.StateFlag.State_MouseOver)
        r = opt.rect
        if sel:
            p.fillRect(r, QColor(HIGHLIGHT_BG))
            p.fillRect(QRect(r.x(), r.y(), 3, r.height()), QColor(ACCENT))
        elif hover:
            p.fillRect(r, QColor("#1e1e1e"))
        else:
            p.fillRect(r, QColor(PANEL_BG))

        p.setPen(QColor("#1e1e1e"))
        p.drawLine(r.left(), r.bottom(), r.right(), r.bottom())

        qi = idx.data(Qt.ItemDataRole.UserRole)
        if not qi:
            p.restore()
            return

        title_segs, sub_segs, color = self._segs(qi)
        played = getattr(qi, 'played', False)

        # This row's own width: the list's visible width for a short row
        # (so its duration and badge sit at the right edge as before), or
        # its full text width for a long one. The list may be wider than
        # that because another row is longer — the extra is just background.
        own_w = max(self._viewport_width(), self._content_width(qi))
        own_w = min(own_w, r.width()) if r.width() > 0 else own_w
        right = r.x() + own_w - 1

        # ── Title (one line, full length) ────────────────────────────────
        if sel:
            t_color = ACCENT2
        elif played:
            t_color = "#5a5a5a"      # V2.7: played songs dimmed
        else:
            t_color = TEXT_PRIMARY
        g = self._geom()
        self._draw_segs(p, r.x() + self._PAD_L, r.y() + g['top'], g['t_h'],
                        own_w - self._PAD_L - self._DUR_W, title_segs,
                        self._title_font(), t_color, self._T_ICON, sel, played)

        # ── Duration (right end of the title line) ───────────────────────
        if qi.dur_str():
            p.setFont(self._sub_font())
            p.setPen(QColor(TEXT_SECONDARY))
            p.drawText(
                QRect(right - g['dur_w'] + 8, r.y() + g['top'], g['dur_w'] - 12, g['t_h']),
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                qi.dur_str()
            )

        # ── Singer rotation badge (right end of the singer line) ─────────
        bw = self._badge_w(qi)
        if bw:
            song_count  = getattr(qi, 'song_count', 0) or 0
            badge_color = (
                QColor("#c8102e") if song_count >= 3 else
                QColor("#f0a500") if song_count == 2 else
                QColor("#02df87")
            )
            badge_rect = QRect(right - bw - 6,
                               r.y() + g['sub_y'] + (g['s_h'] - g['bh']) // 2, bw, g['bh'])
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(badge_color.darker(160)))
            p.drawRoundedRect(badge_rect, 8, 8)
            p.setFont(self._badge_font())
            p.setPen(badge_color)
            p.drawText(badge_rect, Qt.AlignmentFlag.AlignCenter, f"×{song_count}")

        # ── Singer / instructions (one line, full length) ────────────────
        sub_w = own_w - self._PAD_L - (bw + 14 if bw else 6)
        self._draw_segs(p, r.x() + self._PAD_L, r.y() + g['sub_y'], g['s_h'], sub_w, sub_segs,
                        self._sub_font(), color, self._S_ICON, sel, played)
        p.restore()

    def helpEvent(self, event, view, option, index):
        if event is not None and event.type() == QEvent.Type.ToolTip:
            qi = index.data(Qt.ItemDataRole.UserRole)
            if qi:
                title_str, sub, _ = self._texts(qi)
                lines = [title_str, sub]
                if qi.dur_str():
                    lines.append(f"Length: {qi.dur_str()}")
                QToolTip.showText(event.globalPos(), "\n".join(lines), view)
                return True
        return super().helpEvent(event, view, option, index)


class SlipEditDialog(QDialog):
    def __init__(self, qi, parent=None):
        super().__init__(parent)
        self._qi          = qi
        self._new_lib_row = None

        self.setWindowTitle("Edit Queue Slip")
        self.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint, False)
        #self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)
        self.setModal(True)
        self.setFixedSize(560, 460)
        self.setStyleSheet(SS)

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 18)
        root.setSpacing(12)

        # ── Heading ───────────────────────────────────────────────────────
        heading = QLabel("Edit Queue Slip")
        heading.setStyleSheet(
            f"font-size:15px;font-weight:bold;color:{TEXT_PRIMARY};"
            "background:transparent;"
        )
        root.addWidget(heading)

        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet(f"color:{BORDER};")
        root.addWidget(sep)

        # ── Singer ────────────────────────────────────────────────────────
        row1 = QHBoxLayout()
        lbl1 = QLabel("Singer:")
        lbl1.setFixedWidth(120)
        lbl1.setStyleSheet(f"color:{TEXT_SECONDARY};background:transparent;")
        self.singer_ed = QLineEdit(qi.singer or '')
        self.singer_ed.setFixedHeight(34)
        self.singer_ed.setPlaceholderText("Singer name")
        _attach_singer_completer(self.singer_ed)   # V2.7
        row1.addWidget(lbl1)
        row1.addWidget(self.singer_ed, 1)
        root.addLayout(row1)

        # ── Song title (read-only display + Change button) ────────────────
        row2 = QHBoxLayout()
        lbl2 = QLabel("Song:")
        lbl2.setFixedWidth(120)
        lbl2.setStyleSheet(f"color:{TEXT_SECONDARY};background:transparent;")

        disc_t = (f"[{qi.disc}-{qi.track}]  "
                  if getattr(qi, 'disc', '') and getattr(qi, 'track', '') else
                  (f"[{qi.track}]  " if getattr(qi, 'track', '') else ""))
        self._song_lbl = QLabel(f"{disc_t}{qi.title}")
        self._song_lbl.setStyleSheet(
            f"color:{TEXT_PRIMARY};background:{CARD_BG};"
            f"border:1px solid {BORDER};border-radius:4px;padding:4px 8px;"
        )
        self._song_lbl.setFixedHeight(34)
        self._song_lbl.setWordWrap(False)

        self.change_btn = QPushButton("Find Song")
        self.change_btn.setFixedHeight(34)
        self.change_btn.setFixedWidth(120)
        self.change_btn.setToolTip(
            "Search your local library for a different disc/version of this song"
        )
        self.change_btn.clicked.connect(self._on_change_song)

        row2.addWidget(lbl2)
        row2.addWidget(self._song_lbl, 1)
        row2.addWidget(self.change_btn)
        root.addLayout(row2)

        # ── Instructions ──────────────────────────────────────────────────
        row3 = QHBoxLayout()
        lbl3 = QLabel("Instructions:")
        lbl3.setFixedWidth(120)
        lbl3.setStyleSheet(f"color:{TEXT_SECONDARY};background:transparent;")
        self.instr_ed = QLineEdit(getattr(qi, 'instructions', '') or '')
        self.instr_ed.setFixedHeight(34)
        self.instr_ed.setPlaceholderText("e.g. Key up 2, slow version, special request…")
        row3.addWidget(lbl3)
        row3.addWidget(self.instr_ed, 1)
        root.addLayout(row3)

        # ── Key pre-set ───────────────────────────────────────────────────
        key_sep = QFrame()
        key_sep.setFrameShape(QFrame.Shape.HLine)
        key_sep.setStyleSheet(f"color:{BORDER};")
        root.addWidget(key_sep)

        key_header = QLabel("Pre-set Key Change")
        key_header.setStyleSheet(
            f"font-size:12px;font-weight:bold;color:{TEXT_SECONDARY};"
            "background:transparent;"
        )
        root.addWidget(key_header)

        key_hint = QLabel(
            "This key is automatically applied when the song begins playing. "
            "The host can still adjust it manually during playback."
        )
        key_hint.setStyleSheet(
            f"font-size:10px;color:{TEXT_SECONDARY};background:transparent;"
        )
        key_hint.setWordWrap(True)
        root.addWidget(key_hint)

        key_row = QHBoxLayout()
        key_row.setSpacing(6)

        self._key_val = getattr(qi, 'key', 0) or 0

        self.key_minus = QPushButton("−")
        self.key_minus.setObjectName("key")
        self.key_minus.setFixedSize(38, 38)
        self.key_minus.setToolTip("Lower key by one semitone")
        self.key_minus.clicked.connect(self._key_down)

        self.key_disp = QLabel("Key: 0")
        self.key_disp.setObjectName("keylabel")
        self.key_disp.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.key_disp.setFixedWidth(90)
        self.key_disp.setFixedHeight(38)
        self._update_key_disp()

        self.key_plus = QPushButton("+")
        self.key_plus.setObjectName("key")
        self.key_plus.setFixedSize(38, 38)
        self.key_plus.setToolTip("Raise key by one semitone")
        self.key_plus.clicked.connect(self._key_up)

        self.key_rst = QPushButton("Reset to 0")
        self.key_rst.setObjectName("keyreset")
        self.key_rst.setFixedHeight(38)
        self.key_rst.clicked.connect(self._key_reset)

        key_row.addWidget(self.key_minus)
        key_row.addWidget(self.key_disp)
        key_row.addWidget(self.key_plus)
        key_row.addSpacing(10)
        key_row.addWidget(self.key_rst)
        key_row.addStretch()
        root.addLayout(key_row)

        root.addStretch()

        # ── Divider and buttons ───────────────────────────────────────────
        btn_sep = QFrame()
        btn_sep.setFrameShape(QFrame.Shape.HLine)
        btn_sep.setStyleSheet(f"color:{BORDER};")
        root.addWidget(btn_sep)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        btn_row.addStretch()
        cancel_btn = QPushButton("Cancel")
        cancel_btn.setFixedHeight(34)
        cancel_btn.setMinimumWidth(90)
        cancel_btn.clicked.connect(self.reject)
        self.save_btn = QPushButton("Save Changes")
        self.save_btn.setObjectName("accent")
        self.save_btn.setFixedHeight(34)
        self.save_btn.setMinimumWidth(130)
        self.save_btn.clicked.connect(self.accept)
        btn_row.addWidget(cancel_btn)
        btn_row.addWidget(self.save_btn)
        root.addLayout(btn_row)

    def showEvent(self, event):
        super().showEvent(event)
        # Center on the parent window (QMainWindow) rather than on the screen
        p = self.parent()
        if p and hasattr(p, 'geometry'):
            g = p.geometry()
            self.move(
                g.x() + (g.width()  - self.width())  // 2,
                g.y() + (g.height() - self.height()) // 2,
            )
        self.singer_ed.setFocus()
        self.singer_ed.selectAll()

    # ── Key controls ──────────────────────────────────────────────────────

    def _key_up(self):
        if self._key_val < 12:
            self._key_val += 1
            self._update_key_disp()

    def _key_down(self):
        if self._key_val > -12:
            self._key_val -= 1
            self._update_key_disp()

    def _key_reset(self):
        self._key_val = 0
        self._update_key_disp()

    def _update_key_disp(self):
        if self._key_val == 0:
            self.key_disp.setText("Key: 0")
            self.key_disp.setStyleSheet(
                f"font-size:13px;font-weight:bold;color:{TEXT_SECONDARY};"
                "min-width:90px;text-align:center;padding:0 4px;"
                f"background:{CARD_BG};border:1px solid {BORDER};border-radius:4px;"
            )
        elif self._key_val > 0:
            self.key_disp.setText(f"Key: +{self._key_val}")
            self.key_disp.setStyleSheet(
                f"font-size:13px;font-weight:bold;color:{ACCENT2};"
                "min-width:90px;text-align:center;padding:0 4px;"
                f"background:{HIGHLIGHT_BG};border:1px solid {ACCENT};border-radius:4px;"
            )
        else:
            self.key_disp.setText(f"Key: {self._key_val}")
            self.key_disp.setStyleSheet(
                "font-size:13px;font-weight:bold;color:#5ba3ff;"
                "min-width:90px;text-align:center;padding:0 4px;"
                "background:#0a1a2a;border:1px solid #2a4a7f;border-radius:4px;"
            )

    # ── Song change ───────────────────────────────────────────────────────

    def _on_change_song(self):
        """
        Open RequestSongMatchDialog so the host can search the local library
        and pick a different disc/version.  Pre-populates the search from
        whatever the current QItem has for title, disc and artist.
        """
        # Build a synthetic "request entry" dict from the current QItem so
        # RequestSongMatchDialog knows what to pre-search for.
        title  = self._qi.title or ''
        disc   = getattr(self._qi, 'disc',  '') or ''
        track  = getattr(self._qi, 'track', '') or ''

        # Strip any existing "Artist — " prefix from the title so we don't
        # double-search it as part of TrackName.
        artist = ''
        if ' — ' in title:
            parts  = title.split(' — ', 1)
            artist = parts[0].strip()
            title  = parts[1].strip()

        entry = {
            'ArtistName':   artist,
            'TrackName':    title,
            'DiscName':     disc,
            'Instructions': '',
        }

        dlg = RequestSongMatchDialog(entry, parent=self)

        # Center the song-match dialog on top of THIS dialog, not the main window
        g = self.geometry()
        dlg.move(
            g.x() + (g.width()  - dlg.width())  // 2,
            g.y() + (g.height() - dlg.height()) // 2,
        )

        if dlg.exec() == QDialog.DialogCode.Accepted:
            lib_row = dlg.get_selected()
            if lib_row:
                self._new_lib_row = lib_row
                new_disc   = lib_row.get('disc',   '') or ''
                new_track  = lib_row.get('track',  '') or ''
                new_artist = lib_row.get('artist', '') or ''
                new_title  = lib_row.get('title',  '') or ''

                disc_t  = (f"[{new_disc}-{new_track}]  "
                           if new_disc and new_track else
                           (f"[{new_track}]  " if new_track else ""))
                display = (f"{disc_t}{new_artist} — {new_title}"
                           if new_artist else f"{disc_t}{new_title}")

                self._song_lbl.setText(display)
                self._song_lbl.setStyleSheet(
                    f"color:{ACCENT2};background:{HIGHLIGHT_BG};"
                    f"border:1px solid {ACCENT};border-radius:4px;padding:4px 8px;"
                )
                self.change_btn.setText("Change Again")

    # ── Apply to QItem ────────────────────────────────────────────────────

    def apply_to_qi(self):
        """
        Write all dialog values back onto the QItem and return it.
        If the host picked a new song via Find Song, the file paths,
        disc/track, and title are all updated from the library row.
        """
        qi              = self._qi
        qi.singer       = self.singer_ed.text().strip()
        qi.instructions = self.instr_ed.text().strip()
        qi.key          = self._key_val

        if self._new_lib_row:
            r          = self._new_lib_row
            qi.cdg     = r.get('cdg_path',   '') or ''
            qi.audio   = r.get('audio_path', '') or ''
            qi.zip_src = r.get('zip_source', '') or ''
            qi.disc    = r.get('disc',  '') or ''
            qi.track   = r.get('track', '') or ''
            new_artist = r.get('artist', '') or ''
            new_title  = r.get('title',  '') or ''
            qi.title   = (f"{new_artist} — {new_title}"
                          if new_artist else new_title)
            # V2.7: comment / favourite / length follow the new track
            qi._meta_key = qi.cdg
            qi.duration  = 0
            qi.comment   = ''
            qi.favorite  = False

        return qi

class QueueList(QListWidget):
    list_changed  = pyqtSignal()
    files_dropped = pyqtSignal(list)     # V2.7: files dragged in from Explorer

    def __init__(self, p=None):
        super().__init__(p)
        self.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.setDefaultDropAction(Qt.DropAction.MoveAction)
        self.setMouseTracking(True)
        self.setItemDelegate(QueueDelegate(self))

        # IMPORTANT: use CustomContextMenu + connect the signal.
        # Overriding contextMenuEvent() while CustomContextMenu is set is
        # unreliable in PyQt6 on Windows — QListWidget's internal mouse
        # handler consumes the right-button release before contextMenuEvent
        # fires, which also causes the item to activate (play). Connecting
        # customContextMenuRequested is the correct PyQt6 pattern.
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self._show_context_menu)

    # ── V2.7: accept songs dragged in from Explorer ──────────────────────
    # Internal drag-to-reorder still goes through QListWidget as before;
    # only drags that carry file URLs from outside the list are taken here.
    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls() and e.source() is not self:
            e.acceptProposedAction()
            return
        super().dragEnterEvent(e)

    def dragMoveEvent(self, e):
        if e.mimeData().hasUrls() and e.source() is not self:
            e.acceptProposedAction()
            return
        super().dragMoveEvent(e)

    def dropEvent(self, e):
        if e.mimeData().hasUrls() and e.source() is not self:
            paths = [u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()]
            if paths:
                self.files_dropped.emit(paths)
            e.acceptProposedAction()
            return
        super().dropEvent(e)

    def mousePressEvent(self, e):
        # Block right-button from reaching QListWidget's internal handler.
        # Without this, right-click selects the item AND can trigger
        # itemActivated/itemDoubleClicked on some Qt/Windows combinations,
        # causing the song to start playing instead of showing the menu.
        if e.button() == Qt.MouseButton.RightButton:
            e.accept()
            return
        super().mousePressEvent(e)

    def mouseReleaseEvent(self, e):
        # Symmetrically block right-button release so no stray activated
        # signal leaks through after the context menu has been dismissed.
        if e.button() == Qt.MouseButton.RightButton:
            e.accept()
            return
        super().mouseReleaseEvent(e)

    def _show_context_menu(self, pos):
        """
        Slot connected to customContextMenuRequested(QPoint).
        pos is in local widget coordinates — map to global for menu.exec().
        """
        item = self.itemAt(pos)
        if not item:
            return
        row = self.row(item)
        qi  = item.data(Qt.ItemDataRole.UserRole)

        menu = QMenu(self)

        pl = menu.addAction("Play Now")
        nx = menu.addAction("Play Next")
        menu.addSeparator()
        ed = menu.addAction("Edit Slip")
        ed.setEnabled(qi is not None)
        cm = menu.addAction("Edit Comment")
        fv = menu.addAction(
            "Remove Favourite" if (qi and getattr(qi, 'favorite', False))
            else "Mark Favourite"
        )
        pd = menu.addAction(
            "Mark Not Played" if (qi and getattr(qi, 'played', False))
            else "Mark Played"
        )
        for a in (cm, fv, pd):
            a.setEnabled(qi is not None)
        menu.addSeparator()
        up = menu.addAction("Move Up")
        dn = menu.addAction("Move Down")
        up.setEnabled(row > 0)
        dn.setEnabled(row < self.count() - 1)
        menu.addSeparator()
        rm = menu.addAction("Remove")

        # Map local pos to global so the menu appears under the cursor
        act = menu.exec(self.mapToGlobal(pos))

        if act is None:
            return

        main = self.window()
        if act in (nx, cm, fv, pd):
            name = {nx: 'play_next', cm: 'comment', fv: 'favorite', pd: 'played'}[act]
            if hasattr(main, '_queue_ctx_action'):
                main._queue_ctx_action(name, item)
            return

        if act == rm:
            self.takeItem(row)
            self.list_changed.emit()

        elif act == up and row > 0:
            t = self.takeItem(row)
            self.insertItem(row - 1, t)
            self.setCurrentRow(row - 1)
            self.list_changed.emit()

        elif act == dn and row < self.count() - 1:
            t = self.takeItem(row)
            self.insertItem(row + 1, t)
            self.setCurrentRow(row + 1)
            self.list_changed.emit()

        elif act == pl:
            self.setCurrentRow(row)
            self.itemDoubleClicked.emit(item)

        elif act == ed and qi:
            parent_win = self.window()
            dlg = SlipEditDialog(qi, parent=parent_win)
            if dlg.exec() == QDialog.DialogCode.Accepted:
                updated_qi = dlg.apply_to_qi()

                disc_t    = (f"[{updated_qi.disc}-{updated_qi.track}]  "
                             if getattr(updated_qi, 'disc', '') and getattr(updated_qi, 'track', '') else
                             (f"[{updated_qi.track}]  " if getattr(updated_qi, 'track', '') else ""))
                key_badge = f"  [Key: {updated_qi.key:+d}]" if getattr(updated_qi, 'key', 0) else ""
                icon      = "" if updated_qi.kind == QItem.MP4 else ""
                text      = f"{icon}  {disc_t}{updated_qi.title}{key_badge}"

                _fm = QFontMetrics(QFont("Segoe UI", 12, QFont.Weight.Bold))
                item.setText(text)
                item.setSizeHint(QSize(
                    max(_fm.horizontalAdvance(text) + 90, 320),
                    QueueDelegate.row_h()
                ))
                item.setData(Qt.ItemDataRole.UserRole, updated_qi)
                # Force this single row to repaint without rebuilding the list
                self.update(self.indexFromItem(item))
                self.list_changed.emit()

# =============================================================================
#  Transport button
# =============================================================================
class TBtn(QWidget):
    clicked = pyqtSignal()
    def __init__(self, icon, big=False, p=None):
        super().__init__(p); self._icon=icon; self._big=big; self._hov=self._dn=False
        sz=52 if big else 42; self.setFixedSize(sz,sz); self.setCursor(Qt.CursorShape.PointingHandCursor)
    def set_icon(self, i):
        if self._icon!=i: self._icon=i; self.update()
    def enterEvent(self,_): self._hov=True;  self.update()
    def leaveEvent(self,_): self._hov=self._dn=False; self.update()
    def mousePressEvent(self,e):
        if e.button()==Qt.MouseButton.LeftButton: self._dn=True; self.update()
    def mouseReleaseEvent(self,e):
        if e.button()==Qt.MouseButton.LeftButton and self._dn:
            self._dn=False; self.update()
            if self.rect().contains(e.pos()): self.clicked.emit()
    def paintEvent(self,_):
        p=QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w,h=self.width(),self.height(); cx,cy=w//2,h//2; m=2
        if self._big:
            bg=QColor("#9b0b22") if self._dn else QColor(ACCENT2) if self._hov else QColor(ACCENT)
            p.setPen(QPen(bg,1)); p.setBrush(QBrush(bg))
        else:
            bg=QColor(HIGHLIGHT_BG) if self._dn else QColor("#282828") if self._hov else QColor("#1c1c1c")
            bc=QColor(ACCENT) if (self._hov or self._dn) else QColor("#3c3c3c")
            p.setPen(QPen(bc,1)); p.setBrush(QBrush(bg))
        p.drawEllipse(m,m,w-m*2,h-m*2)
        ic=QColor("white") if self._big else (QColor(ACCENT2) if (self._hov or self._dn) else QColor(TEXT_PRIMARY))
        p.setPen(Qt.PenStyle.NoPen); p.setBrush(QBrush(ic))
        pad=13 if self._big else 11; sz=w-pad*2
        if self._icon=='play':
            h2=sz//2; w2=int(h2*.87)
            p.drawPolygon(QPolygon([QPoint(cx-w2//2+1,cy-h2),QPoint(cx-w2//2+1,cy+h2),QPoint(cx+w2+1,cy)]))
        elif self._icon=='pause':
            bw=max(3,sz//4); bh=int(sz*.8); gap=max(2,sz//6); r2=max(1,bw//3); y0=cy-bh//2
            p.drawRoundedRect(cx-gap//2-bw,y0,bw,bh,r2,r2); p.drawRoundedRect(cx+gap//2,y0,bw,bh,r2,r2)
        elif self._icon=='stop':
            s=int(sz*.72); p.drawRoundedRect(cx-s//2,cy-s//2,s,s,2,2)
        elif self._icon=='prev':
            th=int(sz*.78); tw=int(th*.87); bw=max(3,sz//5); gap=2; total=bw+gap+tw; x0=cx-total//2; r2=max(1,bw//3)
            p.drawRoundedRect(x0,cy-th//2,bw,th,r2,r2)
            p.drawPolygon(QPolygon([QPoint(x0+bw+gap+tw,cy-th//2),QPoint(x0+bw+gap+tw,cy+th//2),QPoint(x0+bw+gap,cy)]))
        elif self._icon=='next':
            th=int(sz*.78); tw=int(th*.87); bw=max(3,sz//5); gap=2; total=tw+gap+bw; x0=cx-total//2; r2=max(1,bw//3)
            p.drawPolygon(QPolygon([QPoint(x0,cy-th//2),QPoint(x0,cy+th//2),QPoint(x0+tw,cy)]))
            p.drawRoundedRect(x0+tw+gap,cy-th//2,bw,th,r2,r2)
        p.end()


# =============================================================================
#  Transport bar
# =============================================================================
class TransportBar(QWidget):
    play_pause = pyqtSignal()
    stop_click = pyqtSignal()
    next_click = pyqtSignal()
    prev_click = pyqtSignal()
    seek_ms    = pyqtSignal(int)
    vol_change = pyqtSignal(int)
    key_minus  = pyqtSignal()
    key_plus   = pyqtSignal()
    key_reset  = pyqtSignal()
    sync_nudge = pyqtSignal(int)     # V2.9.2: +/- milliseconds
    sync_reset = pyqtSignal()
    eq_changed = pyqtSignal(int, int, int)   # low, mid, high  (-12 to +12)

    def __init__(self, p=None):
        super().__init__(p)
        self._dur     = 0
        self._seeking = False
        self._build()

    def _build(self):
        root = QVBoxLayout(self)
        root.setSpacing(4)
        root.setContentsMargins(10, 8, 10, 6)

        # ── Seek row ──────────────────────────────────────────────────────
        sr = QHBoxLayout()
        self.time_l = QLabel("0:00")
        self.time_l.setObjectName("sub")
        self.time_l.setMinimumWidth(44)
        self.seek = QSlider(Qt.Orientation.Horizontal)
        self.seek.setRange(0, 1000)
        self.seek.sliderPressed.connect(lambda: setattr(self, '_seeking', True))
        self.seek.sliderReleased.connect(self._seek_released)
        self.dur_l = QLabel("0:00")
        self.dur_l.setObjectName("sub")
        self.dur_l.setMinimumWidth(44)
        self.dur_l.setAlignment(Qt.AlignmentFlag.AlignRight)
        sr.addWidget(self.time_l)
        sr.addWidget(self.seek, 1)
        sr.addWidget(self.dur_l)
        root.addLayout(sr)

        # V2.7: whole-song overview with position marker (click to jump)
        wr = QHBoxLayout()
        wr.setContentsMargins(48, 0, 48, 0)
        self.wave = WaveformWidget()
        self.wave.seek_ratio.connect(self._wave_seek)
        wr.addWidget(self.wave, 1)
        root.addLayout(wr)

        # ── Controls row ──────────────────────────────────────────────────
        cr = QHBoxLayout()
        cr.setSpacing(8)

        # ── EQ group (left side) ──────────────────────────────────────────
        eq_frame = QWidget()
        eq_frame.setFixedWidth(172)
        eq_frame.setObjectName('eqFrame')
        eq_frame.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        eq_frame.setStyleSheet(
            f"QWidget#eqFrame{{background:{CARD_BG};border:1px solid {BORDER};"
            "border-radius:4px;}"
            "QSlider{background:transparent;border:none;}"
        )
        # V2.7: sliders on the left, "EQ" + reset in a narrow column on the
        # right, so the sliders get the full height of the panel.
        eq_outer = QHBoxLayout(eq_frame)
        eq_outer.setContentsMargins(4, 3, 4, 3)
        eq_outer.setSpacing(2)

        eq_title_row = QVBoxLayout()
        eq_hdr = QLabel("EQ")
        eq_hdr.setStyleSheet(
            f"color:{TEXT_SECONDARY};font-size:9px;font-weight:bold;"
            "background:transparent;border:none;"
        )
        eq_hdr.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)

        self.eq_reset_btn = _fa_button('rotate-left', TEXT_SECONDARY)
        self.eq_reset_btn.setFixedSize(22, 22)
        self.eq_reset_btn.setProperty('_kmp_nofit', True)   # keep it small
        self.eq_reset_btn.setStyleSheet(
            f"QPushButton{{background:transparent;border:none;"
            f"color:{TEXT_SECONDARY};font-size:10px;padding:0;}}"
            f"QPushButton:hover{{color:{ACCENT2};}}"
        )
        self.eq_reset_btn.setToolTip("Reset EQ to flat")
        self.eq_reset_btn.clicked.connect(self._eq_reset)

        eq_title_row.setContentsMargins(0, 0, 0, 0)
        eq_title_row.addWidget(eq_hdr, 0, Qt.AlignmentFlag.AlignHCenter)
        eq_title_row.addStretch()
        eq_title_row.addWidget(self.eq_reset_btn, 0, Qt.AlignmentFlag.AlignHCenter)

        # Three vertical sliders in a row
        sliders_row = QHBoxLayout()
        sliders_row.setSpacing(4)
        sliders_row.setContentsMargins(0, 0, 0, 0)

        self._eq_sliders = {}
        self._eq_val_lbls = {}

        for band, name in [('low', 'Bass'), ('mid', 'Mid'), ('high', 'Treble')]:
            col = QVBoxLayout()
            col.setSpacing(1)

            val_lbl = QLabel("0")
            val_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            val_lbl.setFixedHeight(14)
            val_lbl.setStyleSheet(
                f"font-size:9px;color:{TEXT_SECONDARY};"
                "background:transparent;border:none;"
            )

            sl = EqSlider(Qt.Orientation.Vertical)
            sl.setRange(-12, 12)
            sl.setValue(0)
            sl.setFixedWidth(30)
            sl.setMinimumHeight(64)          # V2.7: grows to fill the panel
            sl.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Expanding)
            sl.setCursor(Qt.CursorShape.PointingHandCursor)
            sl.setToolTip(f"{name}: click or drag to set, mouse wheel for fine steps,\n"
                          "double-click to reset to 0")
            sl.setTickPosition(QSlider.TickPosition.TicksBothSides)
            sl.setTickInterval(6)
            sl.setSingleStep(1)
            sl.setPageStep(1)
            sl.setStyleSheet(
                "QSlider::groove:vertical{"
                "width:4px;background:#2a2a2a;border-radius:2px;"
                "}"
                f"QSlider::handle:vertical{{"
                f"background:{ACCENT};width:14px;height:14px;"
                "border-radius:7px;margin:0 -5px;"
                "}"
                f"QSlider::add-page:vertical{{background:{ACCENT};border-radius:2px;}}"
                "QSlider::sub-page:vertical{background:#2a2a2a;border-radius:2px;}"
            )

            name_lbl = QLabel(name)
            name_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            name_lbl.setFixedHeight(13)
            name_lbl.setStyleSheet(
                f"font-size:9px;color:{TEXT_SECONDARY};"
                "background:transparent;border:none;"
            )

            def _make_cb(b, lbl):
                def _cb(v):
                    lbl.setText(f"{v:+d}" if v != 0 else "0")
                    lbl.setStyleSheet(
                        f"font-size:9px;color:{ACCENT2};"
                        "background:transparent;border:none;"
                        if v != 0 else
                        f"font-size:9px;color:{TEXT_SECONDARY};"
                        "background:transparent;border:none;"
                    )
                    self._emit_eq()
                return _cb

            sl.valueChanged.connect(_make_cb(band, val_lbl))

            self._eq_sliders[band]   = sl
            self._eq_val_lbls[band]  = val_lbl

            val_lbl.setFixedWidth(40)
            name_lbl.setFixedWidth(44)
            col.addWidget(val_lbl,  0, Qt.AlignmentFlag.AlignHCenter)
            col.addWidget(sl,       1, Qt.AlignmentFlag.AlignHCenter)
            col.addWidget(name_lbl, 0, Qt.AlignmentFlag.AlignHCenter)
            sliders_row.addLayout(col)

        eq_outer.addLayout(sliders_row, 1)
        eq_outer.addLayout(eq_title_row)
        # ── Transport buttons ─────────────────────────────────────────────
        cr.addStretch()

        self.prev_btn = TBtn('prev')
        self.stop_btn = TBtn('stop')
        self.play_btn = TBtn('play', big=True)
        self.next_btn = TBtn('next')
        self.prev_btn.clicked.connect(self.prev_click)
        self.stop_btn.clicked.connect(self.stop_click)
        self.play_btn.clicked.connect(self.play_pause)
        self.next_btn.clicked.connect(self.next_click)

        # ── Volume ────────────────────────────────────────────────────────
        vol_lbl = _fa_label('volume-high', 16, TEXT_SECONDARY)
        vol_lbl.setFixedWidth(22)
        self.vol = QSlider(Qt.Orientation.Horizontal)
        self.vol.setRange(0, 100)
        self.vol.setValue(80)
        self.vol.setFixedWidth(100)
        self.vol.valueChanged.connect(self.vol_change)
        self.vol_pct = QLabel("80%")
        self.vol_pct.setObjectName("sub")
        self.vol_pct.setFixedWidth(34)
        self.vol.valueChanged.connect(lambda v: self.vol_pct.setText(f"{v}%"))
        self.vol.setToolTip("Master volume — karaoke, YouTube/MP4 and break music")
        self.vu = VUMeterWidget()                       # V2.7

        # ── Key controls ──────────────────────────────────────────────────
        self.k_minus = QPushButton("−")
        self.k_minus.setObjectName("key")
        self.k_minus.setFixedSize(40, 40)
        self.k_label = QLabel("Key: 0")
        self.k_label.setObjectName("keylabel")
        self.k_label.setFixedWidth(100)
        self.k_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.k_plus = QPushButton("+")
        self.k_plus.setObjectName("key")
        self.k_plus.setFixedSize(40, 40)
        self.k_reset = QPushButton("Reset")
        self.k_reset.setObjectName("keyreset")
        self.k_reset.setFixedHeight(40)
        self.k_busy = QLabel("")
        self.k_busy.setObjectName("sub")
        self.k_busy.setToolTip("Processing pitch…")
        self.k_busy.setFixedWidth(20)
        self.k_busy.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.k_minus.clicked.connect(self.key_minus)
        self.k_plus.clicked.connect(self.key_plus)
        self.k_reset.clicked.connect(self.key_reset)

        # ── Key-control container ──────────────────────────────────────────
        
        key_controls = QWidget()
        kc_layout = QHBoxLayout(key_controls)
        kc_layout.setContentsMargins(0, 0, 0, 0)
        kc_layout.setSpacing(8)
        kc_layout.addWidget(self.k_minus)
        kc_layout.addWidget(self.k_label)
        kc_layout.addWidget(self.k_plus)
        kc_layout.addWidget(self.k_reset)
        kc_layout.addWidget(self.k_busy)

      
 
        key_controls.setMinimumWidth(0)
        key_controls.setMaximumWidth(16777215)   # clear any prior fixed cap
        key_controls.setFixedWidth(345)

        cr.addWidget(self.prev_btn)
        cr.addWidget(self.stop_btn)
        cr.addWidget(self.play_btn)
        cr.addWidget(self.next_btn)
        cr.addSpacing(10)
        cr.addWidget(vol_lbl)
        cr.addWidget(self.vol)
        cr.addWidget(self.vol_pct)
        cr.addSpacing(4)
        cr.addWidget(self.vu)
        cr.addSpacing(14)
        # V2.9.2: Key on top, Sync underneath — no extra width needed
        key_col = QWidget()
        kcol = QVBoxLayout(key_col)
        kcol.setContentsMargins(0, 0, 0, 0)
        kcol.setSpacing(6)
        kcol.addWidget(key_controls)
        kcol.addWidget(self._build_sync_box())
        key_col.setFixedWidth(345)
        cr.addWidget(key_col)
        cr.addSpacing(14)
        cr.addWidget(eq_frame)
        cr.addStretch()
        root.addLayout(cr)

    # ── Sync (V2.9.2) ─────────────────────────────────────────────────────
    SYNC_STEP_MS = 50

    def _build_sync_box(self) -> QWidget:
        box = QWidget()
        box.setObjectName('syncRow')
        box.setToolTip(
            "Lyrics / video timing for this song.\n"
            "Lyrics AHEAD of the music: press +\n"
            "Lyrics BEHIND the music: press −\n"
            "Click the number to reset. Remembered for this song.")
        v = QHBoxLayout(box)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(8)
        hdr = QLabel("SYNC")
        hdr.setFixedWidth(40)
        hdr.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hdr.setStyleSheet(
            f"color:{TEXT_SECONDARY};font-size:9px;font-weight:bold;"
            "background:transparent;border:none;")
        row = QHBoxLayout()
        row.setSpacing(8)
        btn_ss = (f"QPushButton{{background:{CARD_BG};border:1px solid {BORDER};"
                  f"border-radius:4px;color:{TEXT_PRIMARY};font-size:16px;font-weight:bold;padding:0;}}"
                  f"QPushButton:hover{{border-color:{ACCENT};color:{ACCENT};}}")
        self.sync_minus = QPushButton("−")
        self.sync_plus  = QPushButton("+")
        for b, d, tip in ((self.sync_minus, -1, "Lyrics earlier (50 ms)"),
                          (self.sync_plus,   1, "Lyrics later (50 ms)")):
            b.setFixedSize(40, 28)
            b.setProperty('_kmp_nofit', True)
            b.setStyleSheet(btn_ss)
            b.setToolTip(tip)
            b.setAutoRepeat(True)                # hold to keep nudging
            b.setAutoRepeatDelay(400)
            b.setAutoRepeatInterval(150)
            b.clicked.connect(lambda _=False, d=d: self.sync_nudge.emit(d * self.SYNC_STEP_MS))
        self.sync_val = QPushButton("0 ms")
        self.sync_val.setFlat(True)
        self.sync_val.setFixedWidth(100)        # same width as "Key: 0"
        self.sync_val.setProperty('_kmp_nofit', True)
        self.sync_val.setToolTip("Click to reset the sync to 0")
        self.sync_val.setStyleSheet(
            f"QPushButton{{background:transparent;border:none;color:{TEXT_PRIMARY};"
            "font-size:13px;font-weight:bold;padding:0;}"
            f"QPushButton:hover{{color:{ACCENT};}}")
        self.sync_val.clicked.connect(self.sync_reset.emit)
        row.addWidget(self.sync_minus)
        row.addWidget(self.sync_val)
        row.addWidget(self.sync_plus)
        # line up under the Key row:  [ − ][ value ][ + ]  SYNC
        v.addLayout(row)
        v.addWidget(hdr)
        v.addStretch(1)
        return box

    def set_sync(self, ms: int):
        ms = int(ms)
        self.sync_val.setText(f"{ms:+d} ms" if ms else "0 ms")
        self.sync_val.setStyleSheet(
            f"QPushButton{{background:transparent;border:none;"
            f"color:{ACCENT if ms else TEXT_PRIMARY};"
            "font-size:13px;font-weight:bold;padding:0;}"
            f"QPushButton:hover{{color:{ACCENT};}}")

    # ── EQ helpers ────────────────────────────────────────────────────────

    def _emit_eq(self):
        self.eq_changed.emit(
            self._eq_sliders['low'].value(),
            self._eq_sliders['mid'].value(),
            self._eq_sliders['high'].value(),
        )

    def _eq_reset(self):
        for sl in self._eq_sliders.values():
            sl.blockSignals(True)
            sl.setValue(0)
            sl.blockSignals(False)
        for lbl in self._eq_val_lbls.values():
            lbl.setText("0")
            lbl.setStyleSheet(
                f"font-size:9px;color:{TEXT_SECONDARY};"
                "background:transparent;border:none;"
            )
        self.eq_changed.emit(0, 0, 0)

    def set_eq_enabled(self, enabled: bool):
        for sl in self._eq_sliders.values():
            sl.setEnabled(enabled)
        self.eq_reset_btn.setEnabled(enabled)

    # ── Existing helpers (unchanged) ──────────────────────────────────────

    def _seek_released(self):
        self._seeking = False
        if self._dur > 0:
            self.seek_ms.emit(int(self.seek.value() / 1000 * self._dur))

    def _wave_seek(self, ratio: float):
        if self._dur > 0:
            self.seek_ms.emit(int(ratio * self._dur))

    def set_waveform(self, env, end_ratio: float = 1.0):
        self.wave.set_envelope(env, end_ratio)

    def set_playing(self, pl):
        self.play_btn.set_icon('pause' if pl else 'play')

    def set_key(self, k):
        self.k_label.setText(f"Key: {k:+d}" if k else "Key: 0")

    def set_key_busy(self, b):
        
        if b:
            self.k_busy.setPixmap(fa_pixmap('hourglass-half', 15, '#f0a500'))
        else:
            self.k_busy.clear()

    def set_key_controls_enabled(self, enabled: bool):
        for w in (self.k_minus, self.k_plus, self.k_reset, self.k_label):
            w.setEnabled(enabled)
        if not enabled:
            self.k_label.setText("Key: N/A")
            self.k_busy.setText("")

    def update_pos(self, pos, dur):
        self._dur = dur
        if dur > 0:
            self.dur_l.setText(self._fmt(dur))
            if not self._seeking:
                self.seek.setValue(int(pos / dur * 1000))
            self.wave.set_ratio(pos / dur)
        self.time_l.setText(self._fmt(pos))

    def reset(self):
        self.seek.setValue(0)
        self.time_l.setText("0:00")
        self.dur_l.setText("0:00")
        self._dur = 0
        self.set_playing(False)
        self.k_busy.setText("")
        self.set_key_controls_enabled(True)
        self.set_key(0)
        self._eq_reset()
        self.wave.set_envelope(None)
        self.vu.set_levels(0.0, 0.0)

    @staticmethod
    def _fmt(ms):
        s = ms // 1000
        m, s = divmod(s, 60)
        return f"{m}:{s:02d}"


# =============================================================================
#  Now-playing bar
# =============================================================================
class NowPlayingBar(QWidget):
    def __init__(self, p=None):
        super().__init__(p); self.setFixedHeight(52)
        self.setStyleSheet(f"background:{PANEL_BG};border-bottom:1px solid {BORDER};")
        lo=QHBoxLayout(self); lo.setContentsMargins(14,6,14,6); lo.setSpacing(12)
        self.icon=QLabel(); self.icon.setStyleSheet("background:transparent;"); self.icon.setFixedWidth(28); self.icon.setPixmap(fa_pixmap('music', 20, ACCENT2))
        col=QVBoxLayout(); col.setSpacing(1)
        self.title_l=QLabel("No track playing"); self.title_l.setObjectName("title")
        self.singer_l=QLabel(""); self.singer_l.setObjectName("sub")
        col.addWidget(self.title_l); col.addWidget(self.singer_l)
        self.badge=QLabel(""); self.badge.setStyleSheet(f"background:{ACCENT};color:white;padding:2px 8px;border-radius:10px;font-size:10px;font-weight:bold;"); self.badge.hide()
        lo.addWidget(self.icon); lo.addLayout(col); lo.addStretch(); lo.addWidget(self.badge)

    def show_item(self, qi):
        if qi is None:
            self.icon.setPixmap(fa_pixmap('music', 20, ACCENT2))
            self.title_l.setText("No track playing"); self.singer_l.setText(""); self.badge.hide()
        else:
            self.icon.setPixmap(fa_pixmap('music', 20, ACCENT2))
            self.title_l.setText(qi.title); self.singer_l.setText(qi.singer or "")
            if qi.kind == QItem.MP4:
                badge_txt = "MP4"
            else:
                badge_txt = "CDG"
            self.badge.setText(badge_txt); self.badge.show()


# =============================================================================
#  Singer history tab
# =============================================================================
def save_history(qi):
    """
    DEPRECATED direct call — use SaveHistoryWorker instead.
    Kept only as a fallback; callers in KaraokeMaxPro now use the worker.
    """
    try:
        import difflib
        con = get_db()
        existing = [r[0] for r in con.execute("SELECT DISTINCT singer_name FROM singer_history")]
        def fuzzy(a,b): return a.lower()==b.lower() or difflib.SequenceMatcher(None,a.lower(),b.lower()).ratio()>0.82
        canonical = next((e for e in existing if fuzzy(qi.singer,e)), qi.singer.strip())
        if con.execute("SELECT id FROM singer_history WHERE singer_name_lower=? AND song_title_lower=?",
                       (canonical.lower(),qi.title.lower())).fetchone():
            con.close(); return
        con.execute("INSERT INTO singer_history (singer_name,singer_name_lower,song_title,song_title_lower,song_source,song_url,cdg_path,audio_path,zip_source,disc,track) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                    (canonical,canonical.lower(),qi.title,qi.title.lower(),qi.kind,qi.url,qi.cdg,qi.audio,qi.zip_src,getattr(qi,'disc',''),getattr(qi,'track','')))
        con.commit(); con.close()
    except Exception as e: print(f'[History] {e}')


class SingerHistoryTab(QWidget):
    queue_req      = pyqtSignal(dict)
    _reload_done   = pyqtSignal(list)
    singer_renamed = pyqtSignal(str, str)    # V2.7: old name, new name

    def __init__(self, p=None):
        super().__init__(p)
        lo = QVBoxLayout(self)
        lo.setContentsMargins(8, 8, 8, 8)
        lo.setSpacing(6)

        hr = QHBoxLayout()
        self.cnt_l = QLabel("Singer History")
        self.cnt_l.setObjectName("title")
        hr.addWidget(self.cnt_l)
        hr.addStretch()
        rb = QPushButton("Refresh")
        rb.setFixedHeight(26)
        rb.clicked.connect(self.load)
        cl = QPushButton("Clear")
        cl.setFixedHeight(26)
        cl.clicked.connect(self._clear)
        hr.addWidget(rb)
        hr.addWidget(cl)
        lo.addLayout(hr)

        self.filt = QLineEdit()
        self.filt.setPlaceholderText("Filter singers…")
        self.filt.textChanged.connect(self._filter)
        lo.addWidget(self.filt)

        self.lw = QTableWidget()
        self.lw.setColumnCount(2)
        self.lw.setHorizontalHeaderLabels(['Singer', 'Songs'])
        self.lw.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.lw.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.lw.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.lw.setSortingEnabled(True)
        self.lw.setAlternatingRowColors(True)
        self.lw.setShowGrid(False)
        self.lw.setWordWrap(False)
        self.lw.verticalHeader().setVisible(False)
        self.lw.verticalHeader().setDefaultSectionSize(30)
        self.lw.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.lw.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.lw.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.lw.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.lw.setStyleSheet(
            f"QTableWidget::item:alternate{{background:#161616;}}"
        )

        hh = self.lw.horizontalHeader()
        hh.setSortIndicatorShown(True)
        hh.setHighlightSections(False)
        hh.setStretchLastSection(False)
        hh.setMinimumSectionSize(50)
        hh.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        hh.setSectionResizeMode(1, QHeaderView.ResizeMode.Interactive)
        hh.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        hh.sortIndicatorChanged.connect(self._on_sort)
        self.lw.setColumnWidth(1, 60)
        self.lw.cellDoubleClicked.connect(lambda r, _c: self._open_row(r))
        self.lw.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.lw.customContextMenuRequested.connect(self._ctx_menu)
        lo.addWidget(self.lw, 1)

        br = QHBoxLayout()
        ob  = QPushButton("View Songs")
        ob.clicked.connect(self._open_sel)
        rn  = QPushButton("Rename")
        rn.setToolTip("Change this singer's name everywhere — history and queue")
        rn.clicked.connect(self._rename_sel)
        rb2 = QPushButton("Remove")
        rb2.clicked.connect(self._remove_sel)
        br.addWidget(ob)
        br.addWidget(rn)
        br.addWidget(rb2)
        br.addStretch()
        hx = QPushButton("Export")
        hx.setToolTip("Save the whole singer history to a file")
        hx.clicked.connect(lambda: _start_db_transfer(self, 'history', 'export'))
        hi = QPushButton("Import")
        hi.setToolTip("Load a singer history file (add to or replace this PC's history)")
        hi.clicked.connect(lambda: _start_db_transfer(
            self, 'history', 'import', lambda ok: self.load()))
        br.addWidget(hx)
        br.addWidget(hi)
        lo.addLayout(br)

        self._all          = []
        self._xfer_worker  = None   # V2.7 export/import
        self._load_worker  = None
        self._del_worker   = None   # keep reference — prevents GC while thread runs
        self._clear_worker = None   # keep reference — prevents GC while thread runs
        self._reload_done.connect(self._apply_reload)
        QTimer.singleShot(400, self.load)

    def _on_sort(self, _col, _order):
        selected_name = None
        row = self.lw.currentRow()
        if row >= 0:
            item = self.lw.item(row, 0)
            if item:
                selected_name = item.data(Qt.ItemDataRole.UserRole)
        if not selected_name:
            return
        def _restore():
            for r in range(self.lw.rowCount()):
                item = self.lw.item(r, 0)
                if item and item.data(Qt.ItemDataRole.UserRole) == selected_name:
                    self.lw.selectRow(r)
                    self.lw.scrollTo(
                        self.lw.model().index(r, 0),
                        QAbstractItemView.ScrollHint.EnsureVisible
                    )
                    break
        QTimer.singleShot(0, _restore)

    def _ctx_menu(self, pos):
        row = self.lw.rowAt(pos.y())
        if row < 0:
            return
        self.lw.selectRow(row)
        menu = QMenu(self.window())          # parent = top-level window
        vs   = menu.addAction("View Songs")
        rn   = menu.addAction("Rename Singer")
        rm   = menu.addAction("Remove")
        act  = menu.exec(self.lw.mapToGlobal(pos))
        if act == vs:
            self._open_row(row)
        elif act == rn:
            self._rename_row(row)
        elif act == rm:
            self._remove_row(row)

    # ── V2.7: rename ─────────────────────────────────────────────────────
    def _rename_sel(self):
        row = self.lw.currentRow()
        if row >= 0:
            self._rename_row(row)

    def _rename_row(self, row):
        item = self.lw.item(row, 0)
        if not item:
            return
        old = item.data(Qt.ItemDataRole.UserRole)
        if not old:
            return
        new, ok = QInputDialog.getText(
            self.window(), "Rename Singer",
            f"New name for {old}:", QLineEdit.EchoMode.Normal, old
        )
        new = (new or '').strip()
        if not ok or not new or new == old:
            return
        clash = next((s['name'] for s in self._all
                      if s['name'].lower() == new.lower()
                      and s['name'].lower() != old.lower()), None)
        if clash and QMessageBox.question(
            self.window(), "Merge Singers",
            f"<b>{clash}</b> is already in the history.<br><br>"
            f"Merge <b>{old}</b>'s songs into <b>{new}</b>?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        ) != QMessageBox.StandardButton.Yes:
            return
        try:
            con = get_db()
            con.execute(
                "UPDATE singer_history SET singer_name=?, singer_name_lower=? "
                "WHERE singer_name_lower=?",
                (new, new.lower(), old.lower())
            )
            if clash:
                # one consistent spelling for the merged singer
                con.execute(
                    "UPDATE singer_history SET singer_name=? WHERE singer_name_lower=?",
                    (new, new.lower())
                )
            con.commit()
            con.close()
        except Exception as e:
            QMessageBox.warning(self.window(), "Rename Failed",
                                f"The singer could not be renamed.\n\n{e}")
            return
        self.load()
        self.singer_renamed.emit(old, new)

    def load(self):
        # Simple GROUP BY COUNT — fast enough to run directly.
        # An inner QThread with pyqtSignal inside a method crashes PyQt6
        # on Windows (heap corruption, exit 0xC0000409). No thread needed.
        try:
            con  = get_db()
            rows = con.execute(
                "SELECT singer_name, COUNT(*) c FROM singer_history "
                "GROUP BY singer_name_lower "
                "ORDER BY singer_name COLLATE NOCASE"
            ).fetchall()
            con.close()
            data = [{'name': r['singer_name'], 'cnt': r['c']} for r in rows]
        except Exception:
            data = []
        self._reload_done.emit(data)

    def _apply_reload(self, data):
        self._all = data
        self._filter(self.filt.text())
        self.cnt_l.setText(f"Singer History ({len(self._all)} singers)")

    def _filter(self, q):
        q   = q.lower()
        vis = [s for s in self._all if not q or q in s['name'].lower()]

        self.lw.setSortingEnabled(False)
        self.lw.setUpdatesEnabled(False)
        self.lw.clearContents()
        self.lw.setRowCount(len(vis))

        for i, s in enumerate(vis):
            name_item = QTableWidgetItem(s['name'])
            name_item.setData(Qt.ItemDataRole.UserRole, s['name'])
            name_item.setForeground(QColor(TEXT_PRIMARY))
            cnt_item  = _NumericTableItem(str(s['cnt']))
            cnt_item.setForeground(QColor(TEXT_SECONDARY))
            cnt_item.setTextAlignment(
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
            )
            self.lw.setItem(i, 0, name_item)
            self.lw.setItem(i, 1, cnt_item)

        self.lw.setUpdatesEnabled(True)
        self.lw.setSortingEnabled(True)

    def _open_row(self, row):
        item = self.lw.item(row, 0)
        if not item:
            return
        singer = item.data(Qt.ItemDataRole.UserRole)
        if not singer:
            return
        self._open_singer(singer)

    def _open_sel(self):
        row = self.lw.currentRow()
        if row >= 0:
            self._open_row(row)

    def _open_singer(self, singer: str):
        try:
            con  = get_db()
            rows = con.execute(
                "SELECT * FROM singer_history "
                "WHERE singer_name_lower=? "
                "ORDER BY played_at DESC",
                (singer.lower(),)
            ).fetchall()
            con.close()
        except Exception:
            return

        dlg = QDialog(self.window())
        dlg.setWindowTitle(f"Songs — {singer}")
        # V2.7: open big enough to read (was 700×480), within the screen
        try:
            _ag = (self.window().screen() or QApplication.primaryScreen()).availableGeometry()
            dlg.resize(min(1100, int(_ag.width() * 0.8)), min(720, int(_ag.height() * 0.8)))
        except Exception:
            dlg.resize(1000, 640)
        dlg.setMinimumSize(640, 400)
        dlg.setSizeGripEnabled(True)
        dlg.setStyleSheet(SS)

        vl = QVBoxLayout(dlg)
        vl.setContentsMargins(12, 12, 12, 12)
        vl.setSpacing(8)
        vl.addWidget(QLabel(f"<b>{singer}</b>"))

        # ── Search bar ────────────────────────────────────────────────────
        search_row = QHBoxLayout()
        song_search = QLineEdit()
        song_search.setPlaceholderText("Search songs…")
        song_search.setClearButtonEnabled(True)
        search_row.addWidget(song_search)
        song_count_lbl = QLabel("")
        song_count_lbl.setObjectName("sub")
        song_count_lbl.setFixedWidth(90)
        song_count_lbl.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        search_row.addWidget(song_count_lbl)
        vl.addLayout(search_row)

        # ── Table ─────────────────────────────────────────────────────────
        tbl = QTableWidget()
        tbl.setColumnCount(6)
        tbl.setHorizontalHeaderLabels(['Type', 'Disc', 'Track', 'Song', 'Key', 'Date'])
        tbl.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        tbl.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        tbl.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        tbl.setSortingEnabled(True)
        tbl.setAlternatingRowColors(True)
        tbl.setShowGrid(False)
        tbl.setWordWrap(False)
        tbl.verticalHeader().setVisible(False)
        tbl.verticalHeader().setDefaultSectionSize(28)
        tbl.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        tbl.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        tbl.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        tbl.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        tbl.setStyleSheet(
            f"QTableWidget::item:alternate{{background:#161616;}}"
        )
        tbl.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)

        hh2 = tbl.horizontalHeader()
        hh2.setSortIndicatorShown(True)
        hh2.setHighlightSections(False)
        hh2.setStretchLastSection(False)
        hh2.setMinimumSectionSize(40)
        for col in range(6):
            hh2.setSectionResizeMode(col, QHeaderView.ResizeMode.Interactive)
        # V2.7: the Song column takes all the spare width, so stretching the
        # pop-up stretches the list (other columns still drag-resizable)
        hh2.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        for _c in (0, 1, 2, 4, 5):      # short columns always fit (Date was cut)
            hh2.setSectionResizeMode(_c, QHeaderView.ResizeMode.ResizeToContents)
        hh2.setDefaultAlignment(
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        )
        tbl.setColumnWidth(0, 48)
        tbl.setColumnWidth(1, 90)
        tbl.setColumnWidth(2, 50)
        tbl.setColumnWidth(3, 260)
        tbl.setColumnWidth(4, 60)
        tbl.setColumnWidth(5, 90)

        # ── FIX: convert sqlite3.Row objects to plain dicts immediately.
        # sqlite3.Row supports row['col'] indexing and .keys() but has NO
        # .get() method — calling .get() in _delete_row's list comprehension
        # raises AttributeError inside a Qt slot, which on Win11 PyQt6
        # terminates the process with a non-zero exit. Dicts support both
        # indexing AND .get(), so every other call site in this dialog
        # continues to work unchanged.
        _all_rows = [dict(r) for r in rows]

        # ── Populate helper ───────────────────────────────────────────────
        def _fill_table(visible):
            tbl.setSortingEnabled(False)
            tbl.setUpdatesEnabled(False)
            tbl.clearContents()
            tbl.setRowCount(len(visible))
            for i, row in enumerate(visible):
                disc_val  = row['disc']       or ''
                track_val = row['track']      or ''
                song_val  = row['song_title'] or ''
                date_val  = (row['played_at'] or '')[:10]
                key_raw   = row.get('key_change', 0)
                key_val   = int(key_raw or 0)
                key_str   = f"{key_val:+d}" if key_val else "0"

                type_item = QTableWidgetItem('')
                type_item.setIcon(fa_icon(
                    'circle-play' if row['song_source'] == 'youtube' else 'music', ACCENT2))
                # Store a copy so later mutations of _all_rows don't affect
                # what's attached to the widget item.
                type_item.setData(Qt.ItemDataRole.UserRole, dict(row))
                type_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                type_item.setForeground(QColor(ACCENT2))

                disc_item  = _NumericTableItem(disc_val)
                disc_item.setForeground(QColor(TEXT_SECONDARY))
                track_item = _NumericTableItem(track_val)
                track_item.setForeground(QColor(TEXT_SECONDARY))
                song_item  = QTableWidgetItem(song_val)
                song_item.setForeground(QColor(TEXT_PRIMARY))
                key_item   = QTableWidgetItem(key_str)
                key_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                key_item.setForeground(
                    QColor(ACCENT2) if key_val else QColor(TEXT_SECONDARY)
                )
                date_item  = QTableWidgetItem(date_val)
                date_item.setForeground(QColor(TEXT_SECONDARY))

                tbl.setItem(i, 0, type_item)
                tbl.setItem(i, 1, disc_item)
                tbl.setItem(i, 2, track_item)
                tbl.setItem(i, 3, song_item)
                tbl.setItem(i, 4, key_item)
                tbl.setItem(i, 5, date_item)

            tbl.setUpdatesEnabled(True)
            tbl.setSortingEnabled(True)
            total = len(_all_rows)
            shown = len(visible)
            song_count_lbl.setText(
                f"{shown} of {total}" if shown != total
                else f"{total} song{'s' if total != 1 else ''}"
            )

        # ── Search filter ─────────────────────────────────────────────────
        def _filter_songs(q: str):
            q = q.strip().lower()
            visible = [
                r for r in _all_rows
                if not q
                or q in (r['song_title']  or '').lower()
                or q in (r['disc']        or '').lower()
                or q in (r['track']       or '').lower()
                or q in (r['song_source'] or '').lower()
            ]
            _fill_table(visible)

        song_search.textChanged.connect(_filter_songs)

        # ── Sort preservation ─────────────────────────────────────────────
        def _on_song_sort(_col, _order):
            sel_title = None
            r = tbl.currentRow()
            if r >= 0:
                ti = tbl.item(r, 0)
                if ti:
                    e = ti.data(Qt.ItemDataRole.UserRole)
                    if e:
                        sel_title = e.get('song_title', '')
            if not sel_title:
                return
            def _restore():
                for rr in range(tbl.rowCount()):
                    ti2 = tbl.item(rr, 0)
                    if ti2:
                        e2 = ti2.data(Qt.ItemDataRole.UserRole)
                        if e2 and e2.get('song_title', '') == sel_title:
                            tbl.selectRow(rr)
                            tbl.scrollTo(
                                tbl.model().index(rr, 0),
                                QAbstractItemView.ScrollHint.EnsureVisible
                            )
                            break
            QTimer.singleShot(0, _restore)

        tbl.horizontalHeader().sortIndicatorChanged.connect(_on_song_sort)

        # ── Delete one song from history ──────────────────────────────────
        def _delete_row(tbl_row: int):
            ti = tbl.item(tbl_row, 0)
            if not ti:
                return
            entry = ti.data(Qt.ItemDataRole.UserRole)
            if not entry:
                return

            rec_id = entry.get('id')
            if not rec_id:
                return

            reply = QMessageBox.question(
                dlg,
                "Delete Song",
                f"Remove <b>{entry.get('song_title', 'this song')}</b> "
                f"from {singer}'s history?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )
            if reply != QMessageBox.StandardButton.Yes:
                return

            try:
                con = get_db()
                con.execute("DELETE FROM singer_history WHERE id=?", (rec_id,))
                con.commit()
                con.close()
            except Exception as e:
                print(f'[SingerHistory] Delete song error: {e}')
                return

            # _all_rows is now a list of plain dicts, so .get() is safe here.
            _all_rows[:] = [r for r in _all_rows if r.get('id') != rec_id]

            # Also clear any stale selection BEFORE we re-fill the table, so
            # Qt does not try to resolve a QModelIndex for a row that is
            # about to disappear — that's another common source of C-level
            # crashes on Win11 PyQt6.
            tbl.clearSelection()
            tbl.setCurrentCell(-1, -1)

            _filter_songs(song_search.text())
            self.load()

        # ── Context menu ──────────────────────────────────────────────────
        def _ctx_menu(pos):
            tbl_row = tbl.rowAt(pos.y())
            if tbl_row < 0:
                return
            tbl.selectRow(tbl_row)
            ti = tbl.item(tbl_row, 0)
            if not ti:
                return
            entry = ti.data(Qt.ItemDataRole.UserRole)
            if not entry:
                return

            menu   = QMenu(dlg)
            add_act = menu.addAction("Add to Queue")
            menu.addSeparator()
            del_act = menu.addAction("Delete from History")
            act = menu.exec(tbl.mapToGlobal(pos))

            if act == add_act:
                _queue_entry(entry)
            elif act == del_act:
                _delete_row(tbl_row)

        tbl.customContextMenuRequested.connect(_ctx_menu)

        # ── Queue entry — with file-error handling ────────────────────────
        def _queue_entry(entry: dict):
            """
            Emit queue_req so the main window enqueues the song.
            Before emitting, check that the file actually exists.
            If missing or the path is empty, show the same recovery
            dialog as _on_cdg_file_not_found so the host can pick
            an alternate version.
            """
            src     = entry.get('song_source', '')
            cdg     = entry.get('cdg_path',    '') or ''
            zs      = entry.get('zip_source',  '') or ''
            title   = entry.get('song_title',  'Unknown')
            singer_ = entry.get('singer_name', '')

            if src == 'youtube':
                # Old YouTube entry from before YouTube was removed (V2.5) —
                # the main window shows a short "no longer supported" note.
                self.queue_req.emit(entry)
                return

            # Determine whether the file is reachable
            is_zip      = cdg.startswith('ZIP::')
            zip_exists  = is_zip and os.path.isfile(cdg[5:])
            cdg_exists  = (not is_zip) and os.path.isfile(cdg)
            src_exists  = zs and os.path.isfile(zs)
            file_ok     = zip_exists or cdg_exists or src_exists

            if not file_ok:
                # File unreachable — warn and offer find-song dialog via
                # the main window's _on_cdg_file_not_found flow.
                # Build a minimal QItem so SlipEditDialog has something to work with.
                qi = QItem(
                    QItem.CDG, title,
                    singer  = singer_,
                    cdg     = cdg,
                    audio   = entry.get('audio_path', '') or '',
                    zip_src = zs,
                    disc    = entry.get('disc',  '') or '',
                    track   = entry.get('track', '') or '',
                    key     = int(entry.get('key_change', 0) or 0),
                )
                # Close this dialog first so SlipEditDialog isn't stacked on it
                dlg.accept()

                # Route through the main window so it can call _play_item
                # after the host picks an alternate — same as file-not-found.
                main_win = self.window()
                if hasattr(main_win, '_on_cdg_file_not_found'):
                    main_win._on_cdg_file_not_found(qi)
                return

            # File exists — emit normally
            self.queue_req.emit(entry)

        # ── Double-click to queue ─────────────────────────────────────────
        def _dbl(tbl_row: int, _col: int):
            ti = tbl.item(tbl_row, 0)
            if not ti:
                return
            entry = ti.data(Qt.ItemDataRole.UserRole)
            if entry:
                _queue_entry(entry)

        tbl.cellDoubleClicked.connect(_dbl)

        vl.addWidget(tbl, 1)

        # ── Bottom buttons ────────────────────────────────────────────────
        btn_row = QHBoxLayout()
        btn_row.setSpacing(6)

        add_btn = QPushButton("Add to Queue")
        add_btn.setObjectName("accent")
        add_btn.setFixedHeight(30)
        add_btn.clicked.connect(lambda: (
            _queue_entry(
                tbl.item(tbl.currentRow(), 0).data(Qt.ItemDataRole.UserRole)
            )
            if tbl.currentRow() >= 0 and tbl.item(tbl.currentRow(), 0)
            else None
        ))

        del_btn = QPushButton("Delete")
        del_btn.setFixedHeight(30)
        del_btn.clicked.connect(lambda: (
            _delete_row(tbl.currentRow())
            if tbl.currentRow() >= 0 else None
        ))

        close_btn = QPushButton("Close")
        close_btn.setFixedHeight(30)
        close_btn.clicked.connect(dlg.accept)

        btn_row.addWidget(add_btn)
        btn_row.addWidget(del_btn)
        btn_row.addStretch()
        btn_row.addWidget(close_btn)
        vl.addLayout(btn_row)

        # Initial populate
        _fill_table(_all_rows)
        dlg.exec()

    def _remove_row(self, row):
        item = self.lw.item(row, 0)
        if not item:
            return
        singer = item.data(Qt.ItemDataRole.UserRole)
        if not singer:
            return
        if QMessageBox.question(
            self.window(), "Remove",
            f"Remove all history for <b>{singer}</b>?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        ) != QMessageBox.StandardButton.Yes:
            return

        # V2.7: module-level worker (was a QThread class built inside this
        # method — the Win11 heap-corruption pattern fixed elsewhere).
        # Stored on self so Python doesn't GC the QThread while it's running.
        self._del_worker = HistoryRemoveSingerWorker(singer)
        self._del_worker.done.connect(self.load)
        self._del_worker.done.connect(lambda: setattr(self, '_del_worker', None))
        self._del_worker.start()

    def _remove_sel(self):
        row = self.lw.currentRow()
        if row >= 0:
            self._remove_row(row)

    def _clear(self):
        if QMessageBox.question(
            self.window(), "Clear", "Remove ALL singer history?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        ) != QMessageBox.StandardButton.Yes:
            return

        # V2.7: module-level worker (see _remove_row).
        # Stored on self so Python doesn't GC the QThread while it's running.
        self._clear_worker = HistoryClearWorker()
        self._clear_worker.done.connect(self.load)
        self._clear_worker.done.connect(lambda: setattr(self, '_clear_worker', None))
        self._clear_worker.start()


# =============================================================================
#  AUDIENCE LOGO WIDGET
# =============================================================================
class MarqueeLabel(QWidget):
    """V2.7: one line of text; if it is wider than the widget it scrolls
    smoothly right-to-left in a loop instead of being cut off. Used for the
    audience "Next up" strip."""

    def __init__(self, text: str = '', parent=None):
        super().__init__(parent)
        self._text  = text or ''
        self._off   = 0.0
        self._font  = QFont("Segoe UI", 21, QFont.Weight.Bold)
        self._t     = QTimer(self)
        self._t.setInterval(16)
        self._t.timeout.connect(self._step)
        self._last  = 0.0
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._refit()

    def setFont(self, f: QFont):
        self._font = QFont(f)
        self._refit()

    def text(self) -> str:
        return self._text

    def setText(self, text: str):
        text = text or ''
        if text != self._text:
            self._text = text
            self._off = 0.0
            self._sync_timer()
            self.update()

    def _refit(self):
        fm = QFontMetrics(self._font)
        self.setFixedHeight(fm.height() + 26)
        self._sync_timer()
        self.update()

    def _overflow(self) -> bool:
        return QFontMetrics(self._font).horizontalAdvance(self._text) > self.width() - 40

    def _sync_timer(self):
        run = self.isVisible() and bool(self._text) and self._overflow()
        if run and not self._t.isActive():
            self._last = time.monotonic()
            self._t.start()
        elif not run and self._t.isActive():
            self._t.stop()
            self._off = 0.0

    def _step(self):
        now = time.monotonic()
        dt, self._last = now - self._last, now
        fm = QFontMetrics(self._font)
        speed = fm.height() * 2.4              # px / s — easy to read
        loop  = fm.horizontalAdvance(self._text) + max(120, self.width() // 3)
        self._off = (self._off + speed * dt) % loop
        self.update()

    def showEvent(self, e):
        super().showEvent(e)
        self._sync_timer()

    def hideEvent(self, e):
        super().hideEvent(e)
        self._t.stop()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._sync_timer()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(0, 0, 0))
        p.fillRect(QRect(0, 0, self.width(), 3), QColor(ACCENT))
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        p.setFont(self._font)
        p.setPen(QColor("#ffffff"))
        r = QRect(0, 3, self.width(), self.height() - 3)
        fm = QFontMetrics(self._font)
        tw = fm.horizontalAdvance(self._text)
        if tw <= self.width() - 40:
            p.drawText(r, Qt.AlignmentFlag.AlignCenter, self._text)
        else:
            gap = max(120, self.width() // 3)
            x = 20 - self._off
            p.setClipRect(QRect(20, 3, self.width() - 40, self.height() - 3))
            while x < self.width():
                p.drawText(QRect(int(x), 3, tw + 4, self.height() - 3),
                           Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                           self._text)
                x += tw + gap
        p.end()


class AudienceLogoWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent)
        self.setStyleSheet("background:#000000;")
        self._pixmap: Optional[QPixmap] = None
        self._next_text = ''          # V2.7: "Next up: …" banner text
        self._qr_pm: Optional[QPixmap] = None
        self._qr_lines: list = []
        self._mq_off   = 0.0          # V2.7: scroll offset for long text
        self._mq_last  = 0.0
        self._mq_rect  = QRect()
        self._mq_timer = QTimer(self)
        self._mq_timer.setInterval(16)
        self._mq_timer.timeout.connect(self._mq_step)
        self._scaled_key = None       # cached scaled logo (no rescale per frame)
        self._scaled_pm  = None
        self._load_default()

    def set_next_up(self, text: str):
        text = text or ''
        if text != self._next_text:
            self._next_text = text
            self._mq_off = 0.0
            self._mq_timer.stop()      # paintEvent restarts it if the text is too long
            self.update()

    def _mq_step(self):
        now = time.monotonic()
        dt, self._mq_last = now - self._mq_last, now
        if not self._next_text or not self.isVisible():
            self._mq_timer.stop()
            return
        f  = QFont("Segoe UI", max(14, self.height() // 22), QFont.Weight.Bold)
        fm = QFontMetrics(f)
        loop = fm.horizontalAdvance(self._next_text) + max(120, self._mq_rect.width() // 3)
        self._mq_off = (self._mq_off + fm.height() * 2.4 * dt) % max(1, loop)
        self.update(self._mq_rect)

    def hideEvent(self, e):
        super().hideEvent(e)
        self._mq_timer.stop()

    def set_qr(self, pm, lines=None):
        self._qr_pm    = pm if (pm is not None and not pm.isNull()) else None
        self._qr_lines = list(lines or [])
        self.update()

    def _load_default(self):
        candidates = [
            IMG_DIR / "logo.png",
            IMG_DIR / "logo.jpg",
            IMG_DIR / "icon.png",
            IMG_DIR / "icon.ico",
        ]
        for p in candidates:
            if p.exists():
                pm = QPixmap(str(p))
                if not pm.isNull():
                    self._pixmap = pm
                    return

    def set_image(self, path: str) -> bool:
        pm = QPixmap(path)
        if pm.isNull():
            return False
        self._pixmap = pm
        self.update()
        return True

    def reset_to_default(self):
        self._pixmap = None
        self._load_default()
        self.update()

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.fillRect(self.rect(), QColor(0, 0, 0))

        # V2.7: leave the lower part free when the Next Singer banner or the
        # request QR code is shown, so the logo is never covered.
        _reserve = 0.24 if (self._next_text or self._qr_pm is not None) else 0.0
        if self._pixmap and not self._pixmap.isNull():
            margin_x = max(30, int(self.width()  * 0.10))
            margin_y = max(30, int(self.height() * 0.10))
            avail_w  = max(1, self.width()  - margin_x * 2)
            avail_h  = max(1, int(self.height() * (1.0 - _reserve)) - margin_y * 2)

            _k = (id(self._pixmap), avail_w, avail_h)
            if self._scaled_key != _k or self._scaled_pm is None:
                self._scaled_pm = self._pixmap.scaled(
                    avail_w, avail_h,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation
                )
                self._scaled_key = _k
            scaled = self._scaled_pm
            x = (self.width()  - scaled.width())  // 2
            y = (int(self.height() * (1.0 - _reserve)) - scaled.height()) // 2
            p.drawPixmap(x, y, scaled)
        else:
            font_size = max(12, self.height() // 18)
            p.setPen(QColor(80, 80, 80))
            p.setFont(QFont("Segoe UI", font_size, QFont.Weight.Light))
            p.drawText(
                QRect(0, 0, self.width(), int(self.height() * (1.0 - _reserve))),
                Qt.AlignmentFlag.AlignCenter,
                f"KaraokeMax Pro V{APP_VERSION}"
            )

        W, H = self.width(), self.height()
        pad  = max(16, int(H * 0.03))
        qr_space = 0
        if self._qr_pm is not None:
            side = max(110, int(min(W, H) * 0.24))
            x, y = W - side - pad - 10, H - side - pad - 10
            card = QRect(x - 10, y - 10, side + 20, side + 20)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#ffffff"))
            p.drawRoundedRect(card, 10, 10)
            p.drawPixmap(QRect(x, y, side, side), self._qr_pm)
            f  = QFont("Segoe UI", max(10, side // 12), QFont.Weight.Bold)
            fm = QFontMetrics(f)
            p.setFont(f)
            p.setPen(QColor("#02df87"))
            cy = card.top() - 6
            for line in reversed(self._qr_lines):
                p.drawText(QRect(card.left() - 80, cy - fm.height(),
                                 card.width() + 160, fm.height()),
                           Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignBottom,
                           line)
                cy -= fm.height() + 2
            qr_space = card.width() + pad * 2

        if self._next_text:
            f  = QFont("Segoe UI", max(14, H // 22), QFont.Weight.Bold)
            fm = QFontMetrics(f)
            bh = fm.height() + 26
            bw = max(160, W - qr_space - 2 * pad)
            rect = QRect(pad, H - bh - pad, bw, bh)
            p.setBrush(QColor(0, 0, 0, 200))
            p.setPen(QPen(QColor(ACCENT), 2))
            p.drawRoundedRect(rect, 10, 10)
            p.setFont(f)
            p.setPen(QColor("#ffffff"))
            tw = fm.horizontalAdvance(self._next_text)
            self._mq_rect = rect
            if tw <= rect.width() - 30:
                if self._mq_timer.isActive():
                    self._mq_timer.stop()
                p.drawText(rect, Qt.AlignmentFlag.AlignCenter, self._next_text)
            else:
                # V2.7: too long — scroll it instead of cutting it with "…"
                gap = max(120, rect.width() // 3)
                inner = rect.adjusted(15, 2, -15, -2)
                p.save()
                p.setClipRect(inner)
                x = inner.left() - self._mq_off
                while x < inner.right():
                    p.drawText(QRect(int(x), rect.top(), tw + 4, rect.height()),
                               Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                               self._next_text)
                    x += tw + gap
                p.restore()
                if not self._mq_timer.isActive():
                    self._mq_last = time.monotonic()
                    self._mq_timer.start()
        elif self._mq_timer.isActive():
            self._mq_timer.stop()
        p.end()


# =============================================================================
#  AUDIENCE WINDOW
# =============================================================================
class AudienceWindow(QMainWindow):
    closed = pyqtSignal()

    _SETTINGS_FILE = APP_DIR / "assets" / "audience_settings.json"

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowFlag(Qt.WindowType.Window)
        self.setWindowTitle(f"KaraokeMax Pro V{APP_VERSION} — Audience Screen")
        self.setMinimumSize(640, 480); self.resize(1280, 720)
        self.setStyleSheet("background:#000000;")

        _settings = self._load_settings()

        self._always_on_top      = False
        self._custom_logo_path   = _settings.get('logo_path', '')
        self._saved_fullscreen   = bool(_settings.get('fullscreen', False))
        self._saved_geometry_b64 = _settings.get('geometry', '')
        self._geo_save_timer     = None

        central = QWidget(); central.setStyleSheet("background:#000000;")
        self.setCentralWidget(central)
        self._layout = QVBoxLayout(central)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._layout.setSpacing(0)

        self.logo_widget = AudienceLogoWidget()
        if self._custom_logo_path and os.path.isfile(self._custom_logo_path):
            self.logo_widget.set_image(self._custom_logo_path)
        self._layout.addWidget(self.logo_widget, 1)

        # WA_NativeWindow: guarantee a stable HWND for this surface from the
        # moment the widget is constructed.  Without it the HWND can change
        # between attach_deck() calls (e.g. when the audience window is
        # hidden/shown), causing VLC to target an obsolete handle and fall
        # back to opening its own standalone D3D9 window.
        self.cdg_surface = QWidget()
        self.cdg_surface.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent)
        self.cdg_surface.setAttribute(Qt.WidgetAttribute.WA_NativeWindow)
        self.cdg_surface.hide()
        self._layout.addWidget(self.cdg_surface, 1)

        self.yt_surface = YouTubeWidget()
        self.yt_surface.hide()
        self._layout.addWidget(self.yt_surface, 1)

        # V2.7: "Next up" strip shown under the video near the end of a song.
        # It sits BELOW the video (not on top of it): the CDG/YouTube
        # surfaces are native windows that would hide anything drawn over
        # them.
        self.next_banner = MarqueeLabel("")     # V2.7: long text scrolls
        _bf = QFont("Segoe UI"); _bf.setPixelSize(28); _bf.setBold(True)
        self.next_banner.setFont(_bf)
        self.next_banner.hide()
        self._layout.addWidget(self.next_banner, 0)

        self._show_qr      = bool(_settings.get('show_qr', True))
        self._qr_pm        = None
        self._qr_lines     = []
        self._screen_name  = _settings.get('screen_name', '')
        self._placed_once  = False

        tb = self.addToolBar("Audience")
        tb.setMovable(False)
        self._tb = tb
        tb.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        tb.setStyleSheet(
            "QToolBar { background:#0f0f0f; border:none; border-bottom:1px solid #222;"
            " padding:4px 6px; spacing:6px; }"
            "QToolBar QWidget { background:transparent; }"
            "QToolBar QLabel { color:#8a8a8a; font-size:11px; padding:0 6px; }"
            "QToolBar::separator { background:#262626; width:1px; margin:6px 4px; }"
            "QToolButton { color:#c8c8c8; background:transparent; border:1px solid transparent;"
            " border-radius:6px; padding:5px 10px; font-size:12px; }"
            "QToolButton:hover { background:#1c1c1c; border-color:#333; color:#ffffff; }"
            "QToolButton:pressed { background:#2a0a0f; }"
            "QToolButton:checked { background:#2a0a0f; border-color:#c8102e; color:#ff4d6d; }"
            "QComboBox { background:#161616; color:#c8c8c8; border:1px solid #2e2e2e;"
            " border-radius:6px; padding:4px 8px; }"
            "QComboBox:hover { border-color:#c8102e; }"
        )
        tb.setIconSize(QSize(15, 15))

        fs_act = QAction("Fullscreen", self)
        fs_act.setShortcut(QKeySequence("F11"))
        fs_act.triggered.connect(self.toggle_fullscreen)
        tb.addAction(fs_act)
        tb.addSeparator()

        self._aot_act = QAction("Always on Top", self)
        self._aot_act.setCheckable(True)
        self._aot_act.setChecked(False)
        self._aot_act.setToolTip("Keep this window above all other windows")
        self._aot_act.triggered.connect(self._toggle_always_on_top)
        tb.addAction(self._aot_act)
        tb.addSeparator()

        logo_act = QAction("Set Logo Image", self)
        logo_act.setToolTip("Choose a custom image to display when idle")
        logo_act.triggered.connect(self._choose_logo)
        tb.addAction(logo_act)

        reset_logo_act = QAction("Reset Logo", self)
        reset_logo_act.setToolTip("Revert to the default application logo")
        reset_logo_act.triggered.connect(self._reset_logo)
        tb.addAction(reset_logo_act)
        tb.addSeparator()

        # V2.7: request QR code on the idle screen (needs SongSlipDB sign-in)
        self._qr_act = QAction("Request QR", self)
        self._qr_act.setCheckable(True)
        self._qr_act.setChecked(self._show_qr)
        self._qr_act.setToolTip(
            "Show your SongSlipDB request QR code on the idle screen\n"
            "(appears once you are signed in on the Requests tab)"
        )
        self._qr_act.toggled.connect(self._toggle_qr)
        tb.addAction(self._qr_act)
        tb.addSeparator()

        # V2.7: choose which display the audience screen is on
        tb.addWidget(QLabel("Screen:"))
        self._screen_cb = _ScreenCombo()
        self._screen_cb.setMinimumWidth(170)
        self._screen_cb.setToolTip("Move the audience screen to another display")
        self._screen_cb.about_to_show.connect(self._fill_screens)
        self._screen_cb.activated.connect(self._move_to_screen)
        tb.addWidget(self._screen_cb)
        tb.addSeparator()

        self._info_lbl = QLabel("Audience Screen — no track playing")
        tb.addWidget(self._info_lbl)
        sp = QWidget()
        sp.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        tb.addWidget(sp)

        cl_btn = QPushButton("Close")
        cl_btn.setStyleSheet(
            "QPushButton { padding:5px 12px; background:transparent; border:1px solid transparent;"
            " border-radius:6px; color:#9a9a9a; font-size:12px; }"
            "QPushButton:hover { color:#ff4d6d; border-color:#3a1a1f; background:#1c1c1c; }"
        )
        cl_btn.clicked.connect(self.close)
        tb.addWidget(cl_btn)

        if self._saved_geometry_b64:
            try:
                from PyQt6.QtCore import QByteArray
                ba = QByteArray.fromBase64(self._saved_geometry_b64.encode('ascii'))
                self.restoreGeometry(ba)
            except Exception as e:
                print(f'[AudienceWindow] Geometry restore error: {e}')

        # V2.7: the toolbar hides itself and comes back when the mouse is at
        # the top of this window. The video areas are native windows that
        # swallow mouse events, so the cursor position is polled instead.
        tb.setToolTip('')
        self._tb_hide_at = 0.0
        self._tb_poll = QTimer(self)
        self._tb_poll.setInterval(150)
        self._tb_poll.timeout.connect(self._tb_check)
        self._tb_poll.start()
        tb.hide()

    _TB_ZONE_PX  = 48      # how close to the top edge shows the toolbar
    _TB_LINGER_S = 1.2     # stays this long after the mouse leaves

    def _tb_check(self):
        tb = getattr(self, '_tb', None)
        if tb is None or not self.isVisible():
            return
        try:
            from PyQt6.QtGui import QCursor
            pos = self.mapFromGlobal(QCursor.pos())
        except Exception:
            return
        inside = self.rect().contains(pos)
        zone = self._TB_ZONE_PX + (tb.height() if tb.isVisible() else 0)
        want = inside and pos.y() <= zone
        # keep it while one of its menus / the screen list is open
        if tb.isVisible() and QApplication.activePopupWidget() is not None:
            want = True
        now = time.monotonic()
        if want:
            self._tb_hide_at = now + self._TB_LINGER_S
            if not tb.isVisible():
                tb.show()
        elif tb.isVisible() and now >= self._tb_hide_at:
            tb.hide()

    # ── V2.7: Next Singer / QR / screens ─────────────────────────────────
    def set_next_up(self, text: str):
        self.logo_widget.set_next_up(text)

    def show_next_banner(self, text: str):
        if text:
            if self.next_banner.text() != text:
                self.next_banner.setText(text)
            if not self.next_banner.isVisible():
                self.next_banner.show()
        else:
            self.hide_next_banner()

    def hide_next_banner(self):
        if self.next_banner.isVisible():
            self.next_banner.hide()

    def set_request_qr(self, pm, lines):
        self._qr_pm, self._qr_lines = pm, list(lines or [])
        self.logo_widget.set_qr(pm if self._show_qr else None, self._qr_lines)

    def _toggle_qr(self, on: bool):
        self._show_qr = bool(on)
        self._save_settings({'show_qr': self._show_qr})
        self.logo_widget.set_qr(self._qr_pm if self._show_qr else None, self._qr_lines)

    def _fill_screens(self):
        self._screen_cb.blockSignals(True)
        self._screen_cb.clear()
        cur = self.screen()
        sel = 0
        for i, scr in enumerate(QGuiApplication.screens()):
            g = scr.geometry()
            self._screen_cb.addItem(f"{i + 1}: {scr.name()}  ({g.width()}×{g.height()})")
            if cur is not None and scr == cur:
                sel = i
        self._screen_cb.setCurrentIndex(sel)
        self._screen_cb.blockSignals(False)

    def _move_to_screen(self, idx: int):
        screens = QGuiApplication.screens()
        if not (0 <= idx < len(screens)):
            return
        scr = screens[idx]
        g   = scr.availableGeometry()
        was_fs = self.isFullScreen()
        if was_fs:
            self.showNormal()
        w = min(max(640, self.width()),  g.width())
        h = min(max(480, self.height()), g.height())
        self.setGeometry(g.x() + (g.width() - w) // 2,
                         g.y() + (g.height() - h) // 2, w, h)
        handle = self.windowHandle()
        if handle is not None:
            handle.setScreen(scr)
        if was_fs:
            QTimer.singleShot(60, self.showFullScreen)
        self._screen_name = scr.name()
        self._save_settings({'screen_name': self._screen_name})
        QTimer.singleShot(200, self._save_geometry_now)

    def _place_on_valid_screen(self):
        """Runs once after the window first appears. If the display it was
        last on is no longer connected, fall back to display 2 when there is
        one, otherwise the main display."""
        if self._placed_once:
            return
        self._placed_once = True
        screens = QGuiApplication.screens()
        if not screens:
            return
        centre  = self.frameGeometry().center()
        on_any  = any(s.geometry().contains(centre) for s in screens)
        names   = [s.name() for s in screens]
        if self._screen_name and self._screen_name in names:
            if self.screen() is None or self.screen().name() != self._screen_name:
                self._move_to_screen(names.index(self._screen_name))
        elif not on_any:
            self._move_to_screen(1 if len(screens) > 1 else 0)
        self._fill_screens()

    def showEvent(self, event):
        super().showEvent(event)
        if not self._placed_once:
            QTimer.singleShot(0, self._place_on_valid_screen)

    def _toggle_always_on_top(self, checked: bool):
        self._always_on_top = checked
        was_visible = self.isVisible()
        if checked:
            self.setWindowFlags(self.windowFlags() | Qt.WindowType.WindowStaysOnTopHint)
        else:
            self.setWindowFlags(self.windowFlags() & ~Qt.WindowType.WindowStaysOnTopHint)
        if was_visible:
            self.show(); self.raise_()

    def _choose_logo(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Select Logo Image",
            str(Path(self._custom_logo_path).parent) if self._custom_logo_path else "",
            "Images (*.png *.jpg *.jpeg *.bmp *.gif *.webp *.ico);;All Files (*)"
        )
        if not path: return
        if self.logo_widget.set_image(path):
            self._custom_logo_path = path
            self._save_settings({'logo_path': path})
        else:
            QMessageBox.warning(self, "Image Error", f"Could not load image:\n{path}")

    def _reset_logo(self):
        self._custom_logo_path = ''
        self.logo_widget.reset_to_default()
        self._save_settings({'logo_path': ''})

    def _load_settings(self) -> dict:
        try:
            if self._SETTINGS_FILE.exists():
                with open(str(self._SETTINGS_FILE), 'r', encoding='utf-8') as fh:
                    return json.load(fh)
        except Exception:
            pass
        return {}

    def _save_settings(self, data: dict):
        try:
            existing = self._load_settings()
            existing.update(data)
            _atomic_write_json(self._SETTINGS_FILE, existing, indent=2)
        except Exception as e:
            print(f'[AudienceWindow] Settings save error: {e}')

    def attach_deck(self, deck):
        try:
            deck.set_video_window(int(self.cdg_surface.winId()))
        except Exception as e:
            print(f"[Audience] attach error: {e}")

    def detach_deck(self, deck):
        try:
            deck.remove_video_window(int(self.cdg_surface.winId()))
        except Exception as e:
            print(f"[Audience] detach error: {e}")

    def show_cdg(self, title: str, singer: str):
        self.yt_surface.hide()
        self.logo_widget.hide()
        self.cdg_surface.show()
        self._set_info(title, singer)
        self.show(); self.raise_()

    def show_youtube(self, url: str, vlc_opts: list, title: str, singer: str):
        """Uses load_and_play() (non-blocking) instead of the old
        load()+play() pair, which could freeze the UI for ~2s on switch."""
        self.cdg_surface.hide()
        self.logo_widget.hide()
        self.yt_surface.show()
        self.yt_surface.set_volume(0)
        self.yt_surface.load_and_play(url, vlc_opts)
        self._set_info(title, singer)
        self.show(); self.raise_()

    def stop_youtube(self):
        self.yt_surface.stop()

    def idle(self):
        self.yt_surface.stop()
        self.yt_surface.hide()
        self.cdg_surface.hide()
        self.hide_next_banner()
        self.logo_widget.show()
        self._info_lbl.setText("Audience Screen — no track playing")

    def toggle_fullscreen(self):
        if self.isFullScreen(): self.showNormal()
        else: self.showFullScreen()
        self._save_geometry_now()

    def mouseDoubleClickEvent(self, e):
        self.toggle_fullscreen()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_F11:
            self.toggle_fullscreen()
        elif e.key() == Qt.Key.Key_Escape and self.isFullScreen():
            self.showNormal()
            self._save_geometry_now()
        else:
            super().keyPressEvent(e)

    def _set_info(self, title: str, singer: str):
        parts = [title] + ([f"Singer: {singer}"] if singer else [])
        self._info_lbl.setText("   •   ".join(parts))

    def seek_youtube(self, ms: int):
        if self.yt_surface.isVisible():
            self.yt_surface.seek(ms)

    def pause_youtube(self):
        if self.yt_surface.isVisible():
            self.yt_surface.pause()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        try:
            fs = max(18, self.height() // 24)
            self.next_banner.setStyleSheet(
                f"background:#000000;color:#ffffff;font-weight:bold;"
                f"border-top:3px solid {ACCENT};padding:10px;font-size:{fs}px;"
            )
        except Exception:
            pass
        self._schedule_geometry_save()

    def moveEvent(self, event):
        super().moveEvent(event)
        self._schedule_geometry_save()

    def _schedule_geometry_save(self):
        if self._geo_save_timer is None:
            self._geo_save_timer = QTimer(self)
            self._geo_save_timer.setSingleShot(True)
            self._geo_save_timer.setInterval(600)
            self._geo_save_timer.timeout.connect(self._save_geometry_now)
        self._geo_save_timer.start()

    def _save_geometry_now(self):
        try:
            from PyQt6.QtCore import QByteArray
            geo = bytes(self.saveGeometry().toBase64()).decode('ascii')
            self._save_settings({
                'geometry':   geo,
                'fullscreen': self.isFullScreen(),
            })
        except Exception as e:
            print(f'[AudienceWindow] Geometry save error: {e}')

    def closeEvent(self, e):
        self._save_geometry_now()
        self.closed.emit(); e.accept()


# =============================================================================
#  PLAYING-WHILE-OPENING WARNING DIALOG
# =============================================================================
class PlayingWarningDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("CDG Window — Playback Active")
        self.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint, False)
        self.setModal(True)
        self.setFixedSize(420, 200)
        self.setStyleSheet(SS)

        root = QVBoxLayout(self)
        root.setContentsMargins(28, 24, 28, 20)
        root.setSpacing(16)

        icon_row = QHBoxLayout()
        icon_row.setSpacing(14)

        icon_lbl = _fa_label('triangle-exclamation', 38, ACCENT2)
        icon_lbl.setFixedWidth(48)
        icon_lbl.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignHCenter)

        text_col = QVBoxLayout()
        text_col.setSpacing(6)

        heading = QLabel("CDG Window cannot be opened while playing.")
        heading.setStyleSheet(f"font-size:13px; font-weight:bold; color:{TEXT_PRIMARY}; background:transparent;")
        heading.setWordWrap(True)

        detail = QLabel(
            "Please stop or finish the current track before opening "
            "the Audience / CDG display window."
        )
        detail.setStyleSheet(f"font-size:12px; color:{TEXT_SECONDARY}; background:transparent;")
        detail.setWordWrap(True)

        text_col.addWidget(heading)
        text_col.addWidget(detail)

        icon_row.addWidget(icon_lbl)
        icon_row.addLayout(text_col, 1)
        root.addLayout(icon_row)
        root.addStretch()

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        ok_btn = QPushButton("  OK  ")
        ok_btn.setObjectName("accent")
        ok_btn.setFixedHeight(34)
        ok_btn.setMinimumWidth(90)
        ok_btn.clicked.connect(self.accept)
        btn_row.addWidget(ok_btn)
        root.addLayout(btn_row)

    def showEvent(self, event):
        super().showEvent(event)
        if self.parent() and hasattr(self.parent(), 'geometry'):
            pg = self.parent().geometry()
            x  = pg.x() + (pg.width()  - self.width())  // 2
            y  = pg.y() + (pg.height() - self.height()) // 2
            self.move(x, y)


# =============================================================================
#  RequestLoginDialog
# =============================================================================
class RequestLoginDialog(QDialog):
    login_success = pyqtSignal(str, str, str)   # user_id, username, email

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("SongSlipDB — DJ Sign In")
        self.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint, False)
        self.setModal(True)
        self.setFixedSize(460, 420)
        self.setStyleSheet(SS)
        self._worker = None

        root = QVBoxLayout(self)
        root.setContentsMargins(28, 20, 28, 18)
        root.setSpacing(8)

        # ── Heading ───────────────────────────────────────────────────────
        heading = QLabel("SongSlipDB — Live Requests Sign In")
        heading.setStyleSheet(
            f"font-size:14px;font-weight:bold;color:{TEXT_PRIMARY};"
            "background:transparent;"
        )
        heading.setWordWrap(True)
        root.addWidget(heading)

        sub = QLabel(
            "Sign in with your SongSlipDB account to access live requests."
        )
        sub.setStyleSheet(
            f"font-size:11px;color:{TEXT_SECONDARY};background:transparent;"
        )
        sub.setWordWrap(True)
        root.addWidget(sub)

        # ── Promo card ────────────────────────────────────────────────────
        promo_frame = QFrame()
        promo_frame.setStyleSheet(
            "background:#0a1f14;"
            "border:1px solid #02df87;"
            "border-radius:4px;"
        )
        promo_lo = QVBoxLayout(promo_frame)
        promo_lo.setContentsMargins(10, 8, 10, 8)
        promo_lo.setSpacing(4)

        promo_lbl = QLabel(
            "This feature requires a monthly subscription to "
            "<a href='https://www.songslipdb.com' style='color:#02df87;'>"
            "www.songslipdb.com</a>"
        )
        promo_lbl.setStyleSheet(
            "font-size:11px;color:#c8c8c8;background:transparent;border:none;"
        )
        promo_lbl.setWordWrap(True)
        promo_lbl.setOpenExternalLinks(True)

        promo_sub = QLabel(
            "Sign up free — 30-day trial on new subscriptions."
        )
        promo_sub.setStyleSheet(
            "font-size:11px;font-weight:bold;"
            "color:#02df87;background:transparent;border:none;"
        )
        promo_sub.setWordWrap(True)

        promo_lo.addWidget(promo_lbl)
        promo_lo.addWidget(promo_sub)
        root.addWidget(promo_frame)

        # ── Fields ────────────────────────────────────────────────────────
        root.addSpacing(4)

        self.email_ed = QLineEdit()
        self.email_ed.setPlaceholderText("Email address")
        self.email_ed.setFixedHeight(34)
        root.addWidget(self.email_ed)

        self.pass_ed = QLineEdit()
        self.pass_ed.setPlaceholderText("Password")
        self.pass_ed.setEchoMode(QLineEdit.EchoMode.Password)
        self.pass_ed.setFixedHeight(34)
        self.pass_ed.returnPressed.connect(self._do_login)
        root.addWidget(self.pass_ed)

        self.save_chk = QPushButton("Remember me")
        self.save_chk.setCheckable(True)
        _box_toggle(self.save_chk)
        self.save_chk.setFixedHeight(26)
        self.save_chk.setStyleSheet(
            f"QPushButton{{background:transparent;border:none;"
            f"color:{TEXT_SECONDARY};font-size:11px;text-align:left;padding:0;}}"
            f"QPushButton:checked{{color:{ACCENT2};}}"
            f"QPushButton:hover{{color:{TEXT_PRIMARY};}}"
        )
        self.save_chk.toggled.connect(
            lambda chk: self.save_chk.setText(
                "Remember me" if chk else "Remember me"
            )
        )
        root.addWidget(self.save_chk)

        # ── Status ────────────────────────────────────────────────────────
        self.status_lbl = QLabel("")
        self.status_lbl.setStyleSheet(
            f"font-size:11px;color:{ACCENT2};background:transparent;"
        )
        self.status_lbl.setWordWrap(True)
        self.status_lbl.setMinimumHeight(32)
        root.addWidget(self.status_lbl)

        root.addStretch()

        # ── Buttons ───────────────────────────────────────────────────────
        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        btn_row.addStretch()

        cancel_btn = QPushButton("Cancel")
        cancel_btn.setFixedHeight(34)
        cancel_btn.clicked.connect(self.reject)

        self.login_btn = QPushButton("Sign In")
        self.login_btn.setObjectName("accent")
        self.login_btn.setFixedHeight(34)
        self.login_btn.setMinimumWidth(100)
        self.login_btn.clicked.connect(self._do_login)

        btn_row.addWidget(cancel_btn)
        btn_row.addWidget(self.login_btn)
        root.addLayout(btn_row)

        # ── Pre-fill saved credentials ────────────────────────────────────
        saved = _load_ssdb_creds()
        if saved.get('email'):
            self.email_ed.setText(saved['email'])
            self.pass_ed.setText(saved.get('password', ''))
            self.save_chk.setChecked(True)
            self.save_chk.setText("Remember me")

    def showEvent(self, event):
        super().showEvent(event)
        self._center()
        if self.email_ed.text():
            self.pass_ed.setFocus()
        else:
            self.email_ed.setFocus()

    def _center(self):
        main = self.parent()
        if main and hasattr(main, 'geometry'):
            g = main.geometry()
            self.move(
                g.x() + (g.width()  - self.width())  // 2,
                g.y() + (g.height() - self.height()) // 2,
            )

    def done(self, r):
        w = self._worker
        if w is not None:
            try:
                if w.isRunning():
                    w.quit()
                    if not w.wait(3000):
                        w.terminate()
                        w.wait(1000)
            except Exception as ex:
                print(f'[RequestLoginDialog] Worker stop error: {ex}')
        super().done(r)

    def _do_login(self):
        email = self.email_ed.text().strip()
        pwd   = self.pass_ed.text().strip()
        if not email:
            self.status_lbl.setText("Please enter your email address.")
            self.email_ed.setFocus(); return
        if not pwd:
            self.status_lbl.setText("Please enter your password.")
            self.pass_ed.setFocus(); return

        self.login_btn.setEnabled(False)
        self.email_ed.setEnabled(False)
        self.pass_ed.setEnabled(False)
        self.status_lbl.setText("Signing in to SongSlipDB…")
        self.status_lbl.setStyleSheet(
            "font-size:11px;color:#f0a500;background:transparent;"
        )

        self._worker = SsdbLoginWorker(email, pwd)
        self._worker.success.connect(
            lambda uid, un, em: self._on_success(uid, un, em, email, pwd)
        )
        self._worker.failed.connect(self._on_failed)
        self._worker.start()

    def _on_success(self, user_id, username, email, raw_email, raw_pwd):
        if self.save_chk.isChecked():
            _save_ssdb_creds(raw_email, raw_pwd)
        else:
            _clear_ssdb_creds()
        self.status_lbl.setText(f"Welcome, {username}!")
        self.status_lbl.setStyleSheet(
            "font-size:11px;color:#02df87;background:transparent;"
        )
        self.login_success.emit(user_id, username, email)
        QTimer.singleShot(700, self.accept)

    def _on_failed(self, reason: str):
        self.login_btn.setEnabled(True)
        self.email_ed.setEnabled(True)
        self.pass_ed.setEnabled(True)
        self.status_lbl.setText(f"{reason}")
        self.status_lbl.setStyleSheet(
            f"font-size:11px;color:{ACCENT2};background:transparent;"
        )
        if 'Email' in reason or 'email' in reason:
            self.email_ed.setFocus()
        else:
            self.pass_ed.clear()
            self.pass_ed.setFocus()


# =============================================================================
#  RequestsTab
# =============================================================================
# =============================================================================
#  Local song match dialog — shown when host double-clicks a live request
# =============================================================================
class RequestMatchSearchWorker(QThread):
    results = pyqtSignal(list)

    def __init__(self_w, artist, title, disc):
        super().__init__()
        self_w._artist = artist.strip()
        self_w._title  = title.strip()
        self_w._disc   = disc.strip()

    def run(self_w):
        try:
            import re

            con = get_db()

            def normalize(text: str) -> str:
                for ch in [',', '-', '.', '_', "'", '"', '\\']:
                    text = text.replace(ch, ' ')
                return ' '.join(text.lower().strip().split())

            def add_rows(rows, seen):
                for r in rows:
                    rd = dict(r)
                    k  = rd.get('cdg_path', '')
                    if k and k not in seen:
                        seen[k] = rd

            artist      = self_w._artist
            title       = self_w._title
            disc        = self_w._disc
            norm_artist = normalize(artist)
            norm_title  = normalize(title)

            cols = ("title, artist, disc, track, "
                    "cdg_path, audio_path, zip_source")
            seen = {}

            # ── APPROACH 1: Artist AND title exact LIKE (both required) ──
            if artist and title:
                rows = con.execute(
                    f"SELECT {cols} FROM songs "
                    "WHERE LOWER(artist) LIKE ? AND LOWER(title) LIKE ? "
                    "ORDER BY disc COLLATE NOCASE, CAST(track AS INTEGER)",
                    (f"%{artist.lower()}%", f"%{title.lower()}%")
                ).fetchall()
                add_rows([dict(r) for r in rows], seen)

            # ── APPROACH 2: Token-based — every artist token AND every
            #    title token must match (still both fields required) ──────
            if not seen and artist and title:
                a_tokens = [t for t in re.split(r'[\s,.\-\'\"\\]+', norm_artist) if len(t) > 2]
                t_tokens = [t for t in re.split(r'[\s,.\-\'\"\\]+', norm_title)  if len(t) > 2]
                if a_tokens and t_tokens:
                    a_clause = ' AND '.join('LOWER(artist) LIKE ?' for _ in a_tokens)
                    t_clause = ' AND '.join('LOWER(title)  LIKE ?' for _ in t_tokens)
                    params   = ([f'%{t}%' for t in a_tokens] +
                                [f'%{t}%' for t in t_tokens])
                    rows = con.execute(
                        f"SELECT {cols} FROM songs "
                        f"WHERE ({a_clause}) AND ({t_clause}) "
                        "ORDER BY disc COLLATE NOCASE, CAST(track AS INTEGER)",
                        params
                    ).fetchall()
                    add_rows([dict(r) for r in rows], seen)

            # ── APPROACH 3: Normalised (strip punctuation) artist AND title
            if not seen and artist and title:
                rows = con.execute(
                    f"SELECT {cols} FROM songs "
                    "WHERE REPLACE(REPLACE(REPLACE(LOWER(artist),',',' '),'-',' '),'.',' ') LIKE ? "
                    "AND   REPLACE(REPLACE(REPLACE(LOWER(title), ',',' '),'-',' '),'.',' ') LIKE ? "
                    "ORDER BY disc COLLATE NOCASE, CAST(track AS INTEGER)",
                    (f"%{norm_artist}%", f"%{norm_title}%")
                ).fetchall()
                add_rows([dict(r) for r in rows], seen)

            # ── APPROACH 4: First significant token of artist AND title ──
            if not seen and artist and title:
                a_first = next((t for t in norm_artist.split() if len(t) > 3), '')
                t_first = next((t for t in norm_title.split()  if len(t) > 3), '')
                if a_first and t_first:
                    rows = con.execute(
                        f"SELECT {cols} FROM songs "
                        "WHERE LOWER(artist) LIKE ? AND LOWER(title) LIKE ? "
                        "ORDER BY disc COLLATE NOCASE, CAST(track AS INTEGER)",
                        (f"%{a_first}%", f"%{t_first}%")
                    ).fetchall()
                    add_rows([dict(r) for r in rows], seen)

            # ── APPROACH 5: Disc match (only if disc provided and still
            #    no results from artist+title approaches) ─────────────────
            if not seen and disc:
                rows = con.execute(
                    f"SELECT {cols} FROM songs "
                    "WHERE UPPER(REPLACE(REPLACE(disc,' ',''),'-','')) "
                    "   LIKE UPPER(REPLACE(REPLACE(?,' ',''),'-','')) "
                    "ORDER BY CAST(track AS INTEGER)",
                    (f"%{disc}%",)
                ).fetchall()
                add_rows([dict(r) for r in rows], seen)

            # ── APPROACH 6: Artist only OR title only — absolute last
            #    resort, only when everything above found nothing ──────────
            if not seen:
                if artist:
                    rows = con.execute(
                        f"SELECT {cols} FROM songs "
                        "WHERE LOWER(artist) LIKE ? "
                        "ORDER BY disc COLLATE NOCASE, CAST(track AS INTEGER) "
                        "LIMIT 50",
                        (f"%{artist.lower()}%",)
                    ).fetchall()
                    add_rows([dict(r) for r in rows], seen)
                if title and len(seen) < 5:
                    rows = con.execute(
                        f"SELECT {cols} FROM songs "
                        "WHERE LOWER(title) LIKE ? "
                        "ORDER BY disc COLLATE NOCASE, CAST(track AS INTEGER) "
                        "LIMIT 50",
                        (f"%{title.lower()}%",)
                    ).fetchall()
                    add_rows([dict(r) for r in rows], seen)

            con.close()
            self_w.results.emit(list(seen.values()))

        except Exception as e:
            print(f'[RequestMatch] Search error: {e}')
            self_w.results.emit([])


class RequestSongMatchDialog(QDialog):
    """
    Searches the local library for songs matching the request's artist,
    title and disc. Shows every match in a sortable table so the host can
    pick the exact disc/version. On Accept the selected entry is returned.
    """
    def __init__(self, entry: dict, parent=None):
        super().__init__(parent)
        self._entry    = entry
        self._selected = None

        artist = entry.get('ArtistName', '') or ''
        title  = entry.get('TrackName',  '') or ''
        disc   = '' if _is_not_in_library(entry) else (entry.get('DiscName', '') or '')

        self.setWindowTitle(f"Find Song — {title}")
        self.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint, False)
        #self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)
        self.setModal(True)
        self.resize(660, 420)
        self.setStyleSheet(SS)

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(8)

        heading = QLabel(
            f"Matching songs for: <b>{artist} — {title}</b>"
        )
        heading.setStyleSheet(
            f"font-size:13px;color:{TEXT_PRIMARY};background:transparent;"
        )
        heading.setWordWrap(True)
        root.addWidget(heading)

        hint = QLabel(
            "Double-click or select and click Add to Queue. "
            "The request will be deleted from the live list."
        )
        hint.setStyleSheet(
            f"font-size:11px;color:{TEXT_SECONDARY};background:transparent;"
        )
        root.addWidget(hint)

        # ── Results table ─────────────────────────────────────────────────
        self.table = QTableWidget()
        self.table.setColumnCount(4)
        self.table.setHorizontalHeaderLabels(['Disc', 'Track', 'Artist', 'Song'])
        self.table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        self.table.setSelectionMode(
            QAbstractItemView.SelectionMode.SingleSelection
        )
        self.table.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )
        self.table.setSortingEnabled(True)
        self.table.setAlternatingRowColors(True)
        self.table.setShowGrid(False)
        self.table.setWordWrap(False)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(28)
        self.table.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
        )
        self.table.setHorizontalScrollMode(
            QAbstractItemView.ScrollMode.ScrollPerPixel
        )
        self.table.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
        )
        self.table.setVerticalScrollMode(
            QAbstractItemView.ScrollMode.ScrollPerPixel
        )
        self.table.setStyleSheet(
            f"QTableWidget::item:alternate{{background:#161616;}}"
        )

        hh = self.table.horizontalHeader()
        hh.setSortIndicatorShown(True)
        hh.setHighlightSections(False)
        hh.setStretchLastSection(False)
        hh.setMinimumSectionSize(50)
        for col in range(4):
            hh.setSectionResizeMode(col, QHeaderView.ResizeMode.Interactive)
        hh.setDefaultAlignment(
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        )
        self.table.setColumnWidth(0, 90)
        self.table.setColumnWidth(1, 55)
        self.table.setColumnWidth(2, 180)
        self.table.setColumnWidth(3, 260)

        self.table.cellDoubleClicked.connect(self._on_dbl)
        root.addWidget(self.table, 1)

        self.count_lbl = QLabel("Searching…")
        self.count_lbl.setStyleSheet(
            f"font-size:11px;color:{TEXT_SECONDARY};background:transparent;"
        )
        root.addWidget(self.count_lbl)

        # ── Buttons ───────────────────────────────────────────────────────
        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        btn_row.addStretch()

        cancel_btn = QPushButton("Cancel")
        cancel_btn.setFixedHeight(32)
        cancel_btn.clicked.connect(self.reject)

        self.add_btn = QPushButton("Add to Queue")
        self.add_btn.setObjectName("accent")
        self.add_btn.setFixedHeight(32)
        self.add_btn.setEnabled(False)
        self.add_btn.clicked.connect(self._on_accept)

        btn_row.addWidget(cancel_btn)
        btn_row.addWidget(self.add_btn)
        root.addLayout(btn_row)

        self.table.selectionModel().selectionChanged.connect(
            lambda: self.add_btn.setEnabled(self.table.currentRow() >= 0)
        )

        # Search in background
        self._search_worker = None
        QTimer.singleShot(50, lambda: self._search(artist, title, disc))

    def showEvent(self, event):
        super().showEvent(event)
        self._center()

    def _center(self):
        main = self.parent()
        if main and hasattr(main, 'geometry'):
            g = main.geometry()
            self.move(
                g.x() + (g.width()  - self.width())  // 2,
                g.y() + (g.height() - self.height()) // 2,
            )

    def _search(self, artist: str, title: str, disc: str):
        """
        Multi-approach search matching the SSDBKaraoke player logic:
        1. Exact disc match (most specific)
        2. Exact artist + title match
        3. Token-based artist + title (handles punctuation differences)
        4. Title only (broadest)
        All results are union-deduped by cdg_path.
        """


        self._search_worker = RequestMatchSearchWorker(artist, title, disc)
        self._search_worker.results.connect(self._on_results)
        self._search_worker.start()

    def _on_results(self, rows: list):
        self.table.setSortingEnabled(False)
        self.table.setUpdatesEnabled(False)
        self.table.clearContents()
        self.table.setRowCount(len(rows))

        for i, row in enumerate(rows):
            disc_val   = row.get('disc',   '') or ''
            track_val  = row.get('track',  '') or ''
            artist_val = row.get('artist', '') or ''
            title_val  = row.get('title',  '') or ''

            disc_item = _NumericTableItem(disc_val)
            disc_item.setData(Qt.ItemDataRole.UserRole, row)
            disc_item.setForeground(QColor(TEXT_SECONDARY))

            track_item = _NumericTableItem(track_val)
            track_item.setForeground(QColor(TEXT_SECONDARY))

            artist_item = QTableWidgetItem(artist_val)
            artist_item.setForeground(QColor(TEXT_PRIMARY))

            title_item = QTableWidgetItem(title_val)
            title_item.setForeground(QColor(TEXT_PRIMARY))

            self.table.setItem(i, 0, disc_item)
            self.table.setItem(i, 1, track_item)
            self.table.setItem(i, 2, artist_item)
            self.table.setItem(i, 3, title_item)

        self.table.setUpdatesEnabled(True)
        self.table.setSortingEnabled(True)

        n = len(rows)
        self.count_lbl.setText(
            f"{n} match{'es' if n != 1 else ''} found in local library."
            if n > 0 else
            "No matches found in local library."
        )

    def _sel_entry(self) -> dict:
        row  = self.table.currentRow()
        if row < 0:
            return {}
        item = self.table.item(row, 0)
        return item.data(Qt.ItemDataRole.UserRole) if item else {}

    def _on_dbl(self, row: int, _col: int):
        self.table.selectRow(row)
        self._on_accept()

    def _on_accept(self):
        entry = self._sel_entry()
        if not entry:
            return
        self._selected = entry
        self.accept()

    def get_selected(self) -> dict:
        return self._selected or {}

    def done(self, r):
        w = self._search_worker
        if w is not None:
            try:
                if w.isRunning():
                    w.quit()
                    if not w.wait(3000):
                        w.terminate()
                        w.wait(1000)
            except Exception as ex:
                print(f'[RequestSongMatchDialog] Worker stop error: {ex}')
        super().done(r)


# =============================================================================
#  VENUE LOCATION  (V2.5)
#  Lets the DJ publish where tonight's show is, so the SongSlipDB guest
#  request app can show nearby DJs. Published only while a show is running:
#  it is written on Start Show and removed by the server when the DJ goes
#  offline (Stop Show, Sign Out, or closing the app).
# =============================================================================

# Venue access radius in metres: how close a guest's phone must be to the
# show location to pick this DJ in the SongSlipDB request app. Written to
# passworddb.login.location_radius (column default 60). Limits match
# KMAPI_RADIUS_MIN / KMAPI_RADIUS_MAX in kmapi_config.php.
RADIUS_DEFAULT_M = 60
RADIUS_MIN_M     = 20
RADIUS_MAX_M     = 4000


def _clean_radius(value) -> int:
    try:
        r = int(round(float(value)))
    except (TypeError, ValueError):
        return RADIUS_DEFAULT_M
    return max(RADIUS_MIN_M, min(RADIUS_MAX_M, r))


def _load_venue_settings() -> dict:
    """{'share': bool, 'current': {'name','lat','lon','radius'} | None, 'venues': [...]}"""
    data = _atomic_read_json(VENUE_SETTINGS_FILE)
    if not isinstance(data, dict):
        data = {}
    share   = bool(data.get('share', True))
    current = data.get('current')
    if not (isinstance(current, dict)
            and isinstance(current.get('lat'), (int, float))
            and isinstance(current.get('lon'), (int, float))):
        current = None
    else:
        current = dict(current)
        current['radius'] = _clean_radius(current.get('radius', RADIUS_DEFAULT_M))
    venues = []
    for v in data.get('venues', []) or []:
        if (isinstance(v, dict) and str(v.get('name', '')).strip()
                and isinstance(v.get('lat'), (int, float))
                and isinstance(v.get('lon'), (int, float))):
            venues.append({
                'name':   str(v['name']).strip(),
                'lat':    float(v['lat']),
                'lon':    float(v['lon']),
                'radius': _clean_radius(v.get('radius', RADIUS_DEFAULT_M)),
            })
    return {'share': share, 'current': current, 'venues': venues}


def _save_venue_settings(data: dict):
    try:
        _atomic_write_json(VENUE_SETTINGS_FILE, data, indent=2)
    except Exception as e:
        print(f'[Venue] Save error: {e}')


def _parse_coords(text: str):
    """
    Accepts '43.012345, -79.248321' (what Google Maps copies when you
    right-click a spot and click the numbers), or the same separated by a
    space. Returns (lat, lon) or None.
    """
    m = re.match(
        r'^\s*\(?\s*(-?\d{1,3}(?:\.\d+)?)\s*[,;\s]\s*(-?\d{1,3}(?:\.\d+)?)\s*\)?\s*$',
        text or ''
    )
    if not m:
        return None
    try:
        lat = float(m.group(1))
        lon = float(m.group(2))
    except ValueError:
        return None
    if not (-90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0):
        return None
    if lat == 0.0 and lon == 0.0:
        return None
    return (round(lat, 6), round(lon, 6))


def _format_venue(cur) -> str:
    if not cur:
        return 'not set'
    name   = (cur.get('name') or '').strip()
    pos    = f"{cur['lat']:.5f}, {cur['lon']:.5f}"
    radius = _clean_radius(cur.get('radius', RADIUS_DEFAULT_M))
    base   = f"{name}  ({pos})" if name else pos
    return f"{base}  •  {radius} m radius"


class LocationDetectWorker(QObject):
    """
    Asks Windows for this PC's position through the built-in .NET
    location API (System.Device.Location), run in Windows PowerShell.

    QProcess-based and driven by the main thread's event loop — the same
    pattern as StreamResolveWorker — so no subprocess is ever spawned from
    a QThread while VLC's audio COM STA is live (the Win11 heap-corruption
    crash class). Nothing extra needs to be bundled.

    Antivirus note: the script is fed to PowerShell on standard input
    ("-Command -") rather than with -EncodedCommand / -WindowStyle Hidden /
    -ExecutionPolicy Bypass. That flag combination is what malware uses, and
    Avast/AVG flagged it as IDP.HELU.PSE95. Reading a script from stdin
    needs none of those flags (execution policy only applies to .ps1 files,
    and QProcess already starts PowerShell without a console window).

    Windows needs Location turned on, including "Let desktop apps access
    your location". Laptops with Wi-Fi usually get within ~50 m; desktops
    on cable may only get a rough city-level fix, so the dialog always
    shows the accuracy and offers a map check before saving.
    """
    found  = pyqtSignal(float, float, float)   # lat, lon, accuracy_m (-1 unknown)
    failed = pyqtSignal(str)

    _TIMEOUT_MS = 25_000

    _SCRIPT = r'''
$ErrorActionPreference = 'Stop'
try {
    Add-Type -AssemblyName System.Device
    $acc = [System.Device.Location.GeoPositionAccuracy]::High
    $w = New-Object System.Device.Location.GeoCoordinateWatcher($acc)
    $w.Start()
    $n = 0
    while (($w.Status -ne 'Ready') -and ($w.Permission -ne 'Denied') -and ($n -lt 150)) {
        Start-Sleep -Milliseconds 100
        $n++
    }
    $c = [System.Globalization.CultureInfo]::InvariantCulture
    if ($w.Permission -eq 'Denied') {
        'ERR:DENIED'
    } elseif ($w.Position.Location.IsUnknown) {
        'ERR:UNKNOWN'
    } else {
        $l = $w.Position.Location
        $a = $l.HorizontalAccuracy
        if ([double]::IsNaN($a)) { $a = -1 }
        'OK:' + $l.Latitude.ToString($c) + ',' + $l.Longitude.ToString($c) + ',' + ([double]$a).ToString($c)
    }
    $w.Stop()
} catch {
    'ERR:' + $_.Exception.Message
}
'''

    def __init__(self, parent=None):
        super().__init__(parent)
        self._proc  = None
        self._timer = None
        self._done  = False

    def start(self):
        if sys.platform != 'win32':
            self._finish_fail('Location detection is only available on Windows.')
            return
        self._proc = QProcess(self)
        self._proc.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self._proc.finished.connect(self._on_finished)
        self._proc.errorOccurred.connect(self._on_error)

        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(self._TIMEOUT_MS)
        self._timer.timeout.connect(self._on_timeout)

        self._proc.start('powershell.exe', [
            '-NoProfile', '-NonInteractive', '-Command', '-',
        ])
        # Script goes in on stdin, then stdin is closed so PowerShell runs
        # it and exits.
        # Blank lines are stripped: in stdin mode PowerShell treats a blank
        # line as the end of a multi-line block. A final blank line makes
        # sure the last statement runs.
        script = '\n'.join(ln for ln in self._SCRIPT.splitlines() if ln.strip()) + '\n\n'
        self._proc.write(script.encode('ascii', 'ignore'))
        self._proc.closeWriteChannel()
        self._timer.start()

    def cancel(self):
        self._done = True
        try:
            if self._timer is not None:
                self._timer.stop()
        except Exception:
            pass
        try:
            if self._proc is not None and self._proc.state() != QProcess.ProcessState.NotRunning:
                self._proc.kill()
        except Exception:
            pass

    def _finish_fail(self, msg: str):
        if self._done:
            return
        self._done = True
        try:
            if self._timer is not None:
                self._timer.stop()
        except Exception:
            pass
        self.failed.emit(msg)

    def _on_timeout(self):
        try:
            if self._proc is not None:
                self._proc.kill()
        except Exception:
            pass
        self._finish_fail(
            "Windows didn't report a location in time.\n\n"
            "Enter the venue's coordinates instead — in Google Maps, "
            "right-click the venue and click the numbers at the top of the "
            "menu to copy them, then paste them here."
        )

    def _on_error(self, _err):
        self._finish_fail(
            'Could not start Windows PowerShell to read the location.\n\n'
            'Enter the coordinates instead (copy them from Google Maps).'
        )

    def _on_finished(self, _code, _status):
        if self._done:
            return
        try:
            text = bytes(self._proc.readAllStandardOutput()).decode('utf-8', 'ignore')
        except Exception:
            text = ''
        line = ''
        for ln in text.splitlines():
            ln = ln.strip()
            if ln.startswith('OK:') or ln.startswith('ERR:'):
                line = ln
        print(f'[Venue] Detect result: {line or text.strip()[:120]}')

        if line.startswith('OK:'):
            try:
                lat_s, lon_s, acc_s = line[3:].split(',')
                lat, lon, acc = float(lat_s), float(lon_s), float(acc_s)
            except Exception:
                self._finish_fail('Windows returned a location this app could not read.')
                return
            self._done = True
            try:
                self._timer.stop()
            except Exception:
                pass
            self.found.emit(lat, lon, acc)
            return

        if line == 'ERR:DENIED':
            self._finish_fail(
                'Windows blocked location access for desktop apps.\n\n'
                'Open Settings → Privacy & security → Location, turn on '
                '"Location services" and "Let desktop apps access your '
                'location", then try again — or enter the coordinates.'
            )
        elif line == 'ERR:UNKNOWN':
            self._finish_fail(
                "This PC couldn't work out where it is (no GPS or Wi-Fi "
                "positioning available).\n\n"
                "Enter the venue's coordinates instead — in Google Maps, "
                "right-click the venue and click the numbers at the top of "
                "the menu to copy them."
            )
        else:
            detail = line[4:] if line.startswith('ERR:') else (text.strip()[:200] or 'no output')
            self._finish_fail(f'Location detection failed: {detail}')


class VenueLocationDialog(QDialog):
    """
    Pick, detect, or type tonight's show location, and choose whether to
    share it with guests while a show is running. Saved venues are kept in
    assets/venue_settings.json so a regular gig is one click next time.
    """

    def __init__(self, settings: dict, signed_in: bool = True, parent=None):
        super().__init__(parent)
        self._venues    = [dict(v) for v in settings.get('venues', [])]
        self._signed_in = signed_in
        self._detect    = None
        self._result    = None
        self._keep_status = False   # True while a detect result is showing

        self.setWindowTitle("Show Location")
        self.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint, False)
        self.setModal(True)
        self.setMinimumWidth(SZ(520, 0).width())
        self.setStyleSheet(SS)

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 18)
        root.setSpacing(10)

        heading = QLabel("Show Location")
        heading.setStyleSheet(
            f"font-size:15px;font-weight:bold;color:{TEXT_PRIMARY};"
            "background:transparent;"
        )
        root.addWidget(heading)

        sub = QLabel(
            "Lets guests using the SongSlipDB request app find your show. "
            "It is published only while your show is running, and removed "
            "automatically when you stop the show, sign out, or close "
            "KaraokeMax."
        )
        sub.setObjectName("sub")
        sub.setWordWrap(True)
        root.addWidget(sub)

        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet(f"color:{BORDER};")
        root.addWidget(sep)

        # ── Saved venues ──────────────────────────────────────────────────
        saved_row = QHBoxLayout()
        saved_lbl = QLabel("Saved:")
        saved_lbl.setFixedWidth(100)
        saved_lbl.setStyleSheet(f"color:{TEXT_SECONDARY};background:transparent;")
        self.saved_combo = QComboBox()
        self.saved_combo.setMinimumHeight(SZ(1, 32).height())
        self.saved_combo.currentIndexChanged.connect(self._on_saved_picked)
        self.del_btn = QPushButton("Delete")
        self.del_btn.setFixedHeight(32)
        self.del_btn.setToolTip("Delete the selected saved venue")
        self.del_btn.clicked.connect(self._on_delete_saved)
        saved_row.addWidget(saved_lbl)
        saved_row.addWidget(self.saved_combo, 1)
        saved_row.addWidget(self.del_btn)
        root.addLayout(saved_row)

        # ── Name ──────────────────────────────────────────────────────────
        name_row = QHBoxLayout()
        name_lbl = QLabel("Venue name:")
        name_lbl.setFixedWidth(100)
        name_lbl.setStyleSheet(f"color:{TEXT_SECONDARY};background:transparent;")
        self.name_ed = QLineEdit()
        self.name_ed.setMinimumHeight(SZ(1, 32).height())
        self.name_ed.setPlaceholderText("e.g. The Rose & Crown (optional)")
        name_row.addWidget(name_lbl)
        name_row.addWidget(self.name_ed, 1)
        root.addLayout(name_row)

        # ── Coordinates ───────────────────────────────────────────────────
        coord_row = QHBoxLayout()
        coord_lbl = QLabel("Coordinates:")
        coord_lbl.setFixedWidth(100)
        coord_lbl.setStyleSheet(f"color:{TEXT_SECONDARY};background:transparent;")
        self.coord_ed = QLineEdit()
        self.coord_ed.setMinimumHeight(SZ(1, 32).height())
        self.coord_ed.setPlaceholderText("latitude, longitude  —  e.g. 42.99234, -79.24851")
        coord_row.addWidget(coord_lbl)
        coord_row.addWidget(self.coord_ed, 1)
        root.addLayout(coord_row)

        # ── Access radius ─────────────────────────────────────────────────
        rad_row = QHBoxLayout()
        rad_lbl = QLabel("Access radius:")
        rad_lbl.setFixedWidth(100)
        rad_lbl.setStyleSheet(f"color:{TEXT_SECONDARY};background:transparent;")
        self.radius_spin = QSpinBox()
        self.radius_spin.setRange(RADIUS_MIN_M, RADIUS_MAX_M)
        self.radius_spin.setSingleStep(10)
        self.radius_spin.setSuffix(" m")
        self.radius_spin.setValue(RADIUS_DEFAULT_M)
        self.radius_spin.setMinimumHeight(SZ(1, 32).height())
        self.radius_spin.setFixedWidth(110)
        self.radius_spin.setToolTip(
            "How close a guest's phone must be to this location to pick you\n"
            "in the SongSlipDB request app. Phone GPS is often off by 10–50 m,\n"
            f"so keep it modest: {RADIUS_DEFAULT_M} m suits most bars; raise it "
            "for a large hall\nor patio. Saved with each venue."
        )
        rad_hint = QLabel(f"default {RADIUS_DEFAULT_M} m — raise it for large venues")
        rad_hint.setObjectName("sub")
        rad_row.addWidget(rad_lbl)
        rad_row.addWidget(self.radius_spin)
        rad_row.addWidget(rad_hint, 1)
        root.addLayout(rad_row)

        tip = QLabel(
            "Tip: in Google Maps, right-click the venue and click the numbers "
            "at the top of the menu to copy them, then paste them here."
        )
        tip.setObjectName("sub")
        tip.setWordWrap(True)
        root.addWidget(tip)

        # ── Detect / map ──────────────────────────────────────────────────
        act_row = QHBoxLayout()
        act_row.setSpacing(8)
        self.detect_btn = QPushButton("Detect From This PC")
        self.detect_btn.setMinimumHeight(SZ(1, 32).height())
        self.detect_btn.setToolTip(
            "Ask Windows where this computer is. Needs Location turned on in\n"
            "Windows Settings, including access for desktop apps."
        )
        self.detect_btn.clicked.connect(self._on_detect)
        self.map_btn = QPushButton("Check on Map")
        self.map_btn.setMinimumHeight(SZ(1, 32).height())
        self.map_btn.setToolTip(
            "Open Google Maps in your web browser — at the coordinates if\n"
            "they're filled in, otherwise searching for the venue name, so\n"
            "you can find the venue and copy its coordinates."
        )
        self.map_btn.clicked.connect(self._on_open_map)
        act_row.addWidget(self.detect_btn)
        act_row.addWidget(self.map_btn)
        act_row.addStretch()
        root.addLayout(act_row)

        self.status_lbl = QLabel("")
        self.status_lbl.setObjectName("sub")
        self.status_lbl.setWordWrap(True)
        root.addWidget(self.status_lbl)

        # ── Share toggle ──────────────────────────────────────────────────
        self.share_chk = QCheckBox("Share this location with guests while my show is running")
        self.share_chk.setChecked(bool(settings.get('share', True)))
        root.addWidget(self.share_chk)

        root.addStretch()

        btn_sep = QFrame()
        btn_sep.setFrameShape(QFrame.Shape.HLine)
        btn_sep.setStyleSheet(f"color:{BORDER};")
        root.addWidget(btn_sep)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        clear_btn = QPushButton("No Location")
        clear_btn.setMinimumHeight(SZ(1, 34).height())
        clear_btn.setToolTip("Don't publish any location for tonight")
        clear_btn.clicked.connect(self._on_clear)
        btn_row.addWidget(clear_btn)
        btn_row.addStretch()
        cancel_btn = QPushButton("Cancel")
        cancel_btn.setMinimumHeight(SZ(1, 34).height())
        cancel_btn.setMinimumWidth(90)
        cancel_btn.clicked.connect(self.reject)
        self.save_btn = QPushButton("Save")
        self.save_btn.setObjectName("accent")
        self.save_btn.setMinimumHeight(SZ(1, 34).height())
        self.save_btn.setMinimumWidth(100)
        self.save_btn.clicked.connect(self._on_save)
        btn_row.addWidget(cancel_btn)
        btn_row.addWidget(self.save_btn)
        root.addLayout(btn_row)

        # Populate saved list and pre-fill with the current venue.
        self._refill_saved()
        cur = settings.get('current')
        if cur:
            self.name_ed.setText(cur.get('name', '') or '')
            self.coord_ed.setText(f"{cur['lat']:.6f}, {cur['lon']:.6f}")
            self.radius_spin.setValue(_clean_radius(cur.get('radius', RADIUS_DEFAULT_M)))
            for i, v in enumerate(self._venues):
                if (v['name'] == (cur.get('name') or '')
                        and abs(v['lat'] - cur['lat']) < 1e-6
                        and abs(v['lon'] - cur['lon']) < 1e-6):
                    self.saved_combo.blockSignals(True)
                    self.saved_combo.setCurrentIndex(i + 1)
                    self.saved_combo.blockSignals(False)
                    self.del_btn.setEnabled(True)
                    break

        # Connected last so pre-filling above doesn't trigger it early.
        self.coord_ed.textChanged.connect(self._on_coords_edited)
        self._on_coords_edited(self.coord_ed.text())

    # ── Helpers ───────────────────────────────────────────────────────────────

    def showEvent(self, event):
        super().showEvent(event)
        p = self.parent()
        if p and hasattr(p, 'geometry'):
            g = p.geometry()
            self.move(
                g.x() + (g.width()  - self.width())  // 2,
                g.y() + (g.height() - self.height()) // 2,
            )

    def _refill_saved(self):
        self.saved_combo.blockSignals(True)
        self.saved_combo.clear()
        self.saved_combo.addItem("— choose a saved venue —", None)
        for v in self._venues:
            self.saved_combo.addItem(v['name'], v)
        self.saved_combo.setCurrentIndex(0)
        self.saved_combo.blockSignals(False)
        self.del_btn.setEnabled(False)

    def _set_status(self, text: str, color: str = None):
        self.status_lbl.setText(text)
        self.status_lbl.setStyleSheet(
            f"color:{color or TEXT_SECONDARY};background:transparent;"
        )

    # ── Slots ─────────────────────────────────────────────────────────────────

    def _on_saved_picked(self, idx: int):
        v = self.saved_combo.itemData(idx)
        self.del_btn.setEnabled(bool(v))
        if not v:
            return
        self.name_ed.setText(v['name'])
        self.coord_ed.setText(f"{v['lat']:.6f}, {v['lon']:.6f}")
        self.radius_spin.setValue(_clean_radius(v.get('radius', RADIUS_DEFAULT_M)))

    def _on_delete_saved(self):
        idx = self.saved_combo.currentIndex()
        v   = self.saved_combo.itemData(idx)
        if not v:
            return
        reply = QMessageBox.question(
            self, "Delete Saved Venue",
            f"Remove “{v['name']}” from your saved venues?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        self._venues = [x for x in self._venues if x['name'] != v['name']]
        self._refill_saved()
        self._set_status(f"Removed “{v['name']}”.")

    def _on_coords_edited(self, text: str):
        ok = _parse_coords(text) is not None
        if text.strip() and not ok:
            self._keep_status = False
            self._set_status("Coordinates should look like: 42.99234, -79.24851", ACCENT2)
        elif not self._keep_status:
            self._set_status("")

    def _on_open_map(self):
        """
        Always available. Coordinates filled in -> show that spot.
        Otherwise search Google Maps for the venue name, or just open
        Google Maps, so the DJ can find the venue and copy its coordinates.
        """
        import webbrowser
        from urllib.parse import quote_plus
        c    = _parse_coords(self.coord_ed.text())
        name = self.name_ed.text().strip()
        if c:
            url = f"https://www.google.com/maps/search/?api=1&query={c[0]},{c[1]}"
        elif name:
            url = f"https://www.google.com/maps/search/?api=1&query={quote_plus(name)}"
        else:
            url = "https://www.google.com/maps"
        webbrowser.open(url)

    def _on_detect(self):
        if self._detect is not None:
            return
        self.detect_btn.setEnabled(False)
        self.detect_btn.setText("Detecting")
        self._keep_status = True
        self._set_status("Asking Windows for this PC's location…", '#f0a500')
        self._detect = LocationDetectWorker(self)
        self._detect.found.connect(self._on_detect_found)
        self._detect.failed.connect(self._on_detect_failed)
        self._detect.start()

    def _reset_detect_btn(self):
        self._detect = None
        self.detect_btn.setEnabled(True)
        self.detect_btn.setText("Detect From This PC")

    def _on_detect_found(self, lat: float, lon: float, acc: float):
        self._reset_detect_btn()
        if acc and acc > 0:
            if acc <= 200:
                note  = f"accurate to about {int(round(acc))} m"
                color = '#02df87'
            elif acc <= 2000:
                note  = f"accurate to about {acc / 1000:.1f} km — check it on the map"
                color = '#f0a500'
            else:
                note  = (f"only accurate to about {acc / 1000:.0f} km — this PC "
                         "probably guessed from its internet connection; check "
                         "on the map or paste the venue's coordinates")
                color = ACCENT2
        else:
            note  = "accuracy unknown — check it on the map"
            color = '#f0a500'
        # Status first, with _keep_status set, so the coords-edited handler
        # leaves it showing.
        self._keep_status = True
        self._set_status(f"Location found, {note}.", color)
        self.coord_ed.setText(f"{lat:.6f}, {lon:.6f}")

    def _on_detect_failed(self, msg: str):
        self._reset_detect_btn()
        self._keep_status = False
        self._set_status("Could not detect this PC's location.", ACCENT2)
        QMessageBox.warning(self, "Location Not Available", msg)

    def _on_clear(self):
        self._result = {
            'share':   self.share_chk.isChecked(),
            'current': None,
            'venues':  self._venues,
        }
        self.accept()

    def _on_save(self):
        if not self._signed_in:
            QMessageBox.warning(
                self, "Sign In Required",
                "You must be signed in to SongSlipDB to save a show location.\n\n"
                "Close this window, click Sign In on the Requests tab, then "
                "set your show location again."
            )
            return
        text = self.coord_ed.text().strip()
        name = self.name_ed.text().strip()[:80]
        if not text:
            self._on_clear()
            return
        c = _parse_coords(text)
        if not c:
            self._set_status("Coordinates should look like: 42.99234, -79.24851", ACCENT2)
            self.coord_ed.setFocus()
            return
        current = {'name': name, 'lat': c[0], 'lon': c[1],
                   'radius': _clean_radius(self.radius_spin.value())}
        if name:
            self._venues = [v for v in self._venues if v['name'] != name]
            self._venues.append(dict(current))
            self._venues.sort(key=lambda v: v['name'].lower())
        self._result = {
            'share':   self.share_chk.isChecked(),
            'current': current,
            'venues':  self._venues,
        }
        self.accept()

    def done(self, r):
        if self._detect is not None:
            try:
                self._detect.cancel()
            except Exception:
                pass
            self._detect = None
        super().done(r)

    def get_result(self) -> dict:
        return self._result


# =============================================================================
#  RequestsTab  (full replacement with song match + ticker)
# =============================================================================
class RequestsTab(QWidget):
    add_to_queue = pyqtSignal(dict)
    add_to_queue          = pyqtSignal(dict)
    new_requests_arrived  = pyqtSignal(int)   # emits new total count

    COL_SEQ    = 0
    COL_SINGER = 1
    COL_ARTIST = 2
    COL_SONG   = 3
    COL_DISC   = 4
    COL_TRACK  = 5
    COL_INSTR  = 6

    REFRESH_INTERVALS = [15, 30, 60, 120]

    def __init__(self, parent=None):
        super().__init__(parent)
        self._logged_in   = False
        self._show_active = False
        self._user_id     = ''
        self._username    = ''
        self._requests    = []
        self._ticker_msgs = []
   
        self._last_request_ids:   set  = set()
        self._baseline_established: bool = False
        self._new_request_ids:      set  = set()

        self._fetch_worker        = None
        self._delete_worker       = None
        self._status_worker       = None
        self._ticker_fetch_worker = None
        self._ticker_add_worker   = None

        self._refresh_timer = QTimer()
        self._refresh_timer.timeout.connect(self._do_fetch)

        self._fetch_watchdog = QTimer()
        self._fetch_watchdog.setSingleShot(True)
        self._fetch_watchdog.setInterval(10_000)
        self._fetch_watchdog.timeout.connect(self._on_fetch_watchdog)

        self._ticker_timer = None

        # ── Venue location (V2.5) ─────────────────────────────────────────
        self._venue         = _load_venue_settings()
        self._loc_published = False
        # Short-lived fire-and-forget workers (location, sign-out). Kept
        # referenced until they finish so Python never garbage-collects a
        # QThread that is still running.
        self._bg_workers    = []

        self._build_ui()
        
    # ── Build ─────────────────────────────────────────────────────────────────

    def _build_ui(self):
        lo = QVBoxLayout(self)
        lo.setContentsMargins(8, 8, 8, 8)
        lo.setSpacing(6)

        # ── DJ info bar ───────────────────────────────────────────────────
        top = QHBoxLayout()
        self.dj_lbl = QLabel("Not signed in")
        self.dj_lbl.setStyleSheet(
            f"font-size:12px;font-weight:bold;color:{TEXT_SECONDARY};"
            "background:transparent;"
        )
        top.addWidget(self.dj_lbl)
        top.addStretch()
        self.conn_lbl = QLabel("● Offline")
        self.conn_lbl.setStyleSheet(
            f"font-size:11px;color:{TEXT_SECONDARY};background:transparent;"
        )
        top.addWidget(self.conn_lbl)
        lo.addLayout(top)

        # ── Show control bar ──────────────────────────────────────────────
        show_bar = QHBoxLayout()
        show_bar.setSpacing(6)

        self.login_btn = QPushButton("Sign In")
        self.login_btn.setFixedHeight(30)
        self.login_btn.setStyleSheet(
            "QPushButton{"
            "background:#02df87;border:none;border-radius:4px;"
            "color:#000000;font-weight:bold;padding:0 12px;"
            "}"
            "QPushButton:hover{background:#00b86e;}"
            "QPushButton:pressed{background:#009a5c;}"
        )
        self.login_btn.clicked.connect(self._on_login)

        self.logout_btn = QPushButton("Sign Out")
        self.logout_btn.setFixedHeight(30)
        self.logout_btn.hide()
        self.logout_btn.clicked.connect(self._on_logout)

        self.start_btn = QPushButton("Start Show")
        self.start_btn.setFixedHeight(30)
        self.start_btn.setEnabled(False)
        self.start_btn.setStyleSheet(
            "QPushButton{"
            "background:#02df87;border:none;border-radius:4px;"
            "color:#000000;font-weight:bold;padding:0 12px;"
            "}"
            "QPushButton:hover{background:#00b86e;}"
            "QPushButton:pressed{background:#009a5c;}"
            "QPushButton:disabled{"
            "background:#1a1a1a;border:1px solid #2a2a2a;"
            "color:#444444;"
            "}"
        )
        self.start_btn.clicked.connect(self._on_start_show)

        self.stop_btn = QPushButton("Stop Show")
        self.stop_btn.setFixedHeight(30)
        self.stop_btn.setEnabled(False)
        self.stop_btn.setStyleSheet(
            "QPushButton{"
            f"background:{ACCENT};border:none;border-radius:4px;"
            "color:#ffffff;font-weight:bold;padding:0 12px;"
            "}"
            f"QPushButton:hover{{background:{ACCENT2};}}"
            "QPushButton:pressed{background:#9b0b22;}"
            "QPushButton:disabled{"
            "background:#1a1a1a;border:1px solid #2a2a2a;"
            "color:#444444;"
            "}"
        )
        self.stop_btn.clicked.connect(self._on_stop_show)

        int_lbl = QLabel("Refresh:")
        int_lbl.setStyleSheet(
            f"font-size:11px;color:{TEXT_SECONDARY};background:transparent;"
        )
        self.interval_combo = QComboBox()
        self.interval_combo.setFixedHeight(30)
        self.interval_combo.setFixedWidth(72)
        for s in self.REFRESH_INTERVALS:
            self.interval_combo.addItem(f"{s}s", s)
        self.interval_combo.setCurrentIndex(1)
        self.interval_combo.setEnabled(False)
        self.interval_combo.currentIndexChanged.connect(self._on_interval_changed)

        self.refresh_btn = _fa_button('rotate-left')
        self.refresh_btn.setFixedSize(30, 30)
        self.refresh_btn.setToolTip("Refresh requests now")
        self.refresh_btn.setEnabled(False)
        self.refresh_btn.clicked.connect(self._do_fetch)

        show_bar.addWidget(self.login_btn)
        show_bar.addWidget(self.logout_btn)
        show_bar.addWidget(self.start_btn)
        show_bar.addWidget(self.stop_btn)
        show_bar.addStretch()
        show_bar.addWidget(int_lbl)
        show_bar.addWidget(self.interval_combo)
        show_bar.addWidget(self.refresh_btn)
        lo.addLayout(show_bar)

        # ── Venue location row (V2.5) ─────────────────────────────────────
        loc_row = QHBoxLayout()
        loc_row.setSpacing(6)
        self.loc_lbl = QLabel("")
        self.loc_lbl.setSizePolicy(
            QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred
        )
        self.venue_btn = QPushButton("Show Location")
        self.venue_btn.setFixedHeight(28)
        self.venue_btn.setToolTip(
            "Set tonight's show location so guests using the SongSlipDB\n"
            "request app can find your show. It is shared only while your\n"
            "show is running."
        )
        self.venue_btn.clicked.connect(self._on_venue)
        loc_row.addWidget(self.loc_lbl, 1)
        loc_row.addWidget(self.venue_btn)
        lo.addLayout(loc_row)
        self._refresh_loc_lbl()

        # ── Status label ──────────────────────────────────────────────────
        self.req_lbl = QLabel("Sign in to view live requests")
        self.req_lbl.setStyleSheet(
            f"font-size:11px;color:{TEXT_SECONDARY};background:transparent;"
        )
        lo.addWidget(self.req_lbl)

        # ── Requests table ────────────────────────────────────────────────
        self.table = QTableWidget()
        self.table.setItemDelegate(_RequestRowDelegate(self.table))
        self.table.setColumnCount(7)
        self.table.setHorizontalHeaderLabels(
            ['#', 'Singer', 'Artist', 'Song', 'Disc', 'Track', 'Instructions']
        )
        self.table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        self.table.setSelectionMode(
            QAbstractItemView.SelectionMode.SingleSelection
        )
        self.table.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )
        self.table.setSortingEnabled(True)
        self.table.setAlternatingRowColors(False)
        self.table.setShowGrid(False)
        self.table.setWordWrap(False)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(28)
        self.table.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
        )
        self.table.setHorizontalScrollMode(
            QAbstractItemView.ScrollMode.ScrollPerPixel
        )
        self.table.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
        )
        self.table.setVerticalScrollMode(
            QAbstractItemView.ScrollMode.ScrollPerPixel
        )
        self.table.setStyleSheet("")

        

        hh = self.table.horizontalHeader()
        hh.setSortIndicatorShown(True)
        hh.setHighlightSections(False)
        hh.setStretchLastSection(False)
        hh.setMinimumSectionSize(28)
        for col in range(7):
            hh.setSectionResizeMode(col, QHeaderView.ResizeMode.Interactive)
        hh.setDefaultAlignment(
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        )
        hh.sortIndicatorChanged.connect(self._on_sort)

        self.table.setColumnWidth(0, 32)    # #
        self.table.setColumnWidth(1, 110)   # Singer
        self.table.setColumnWidth(2, 110)   # Artist
        self.table.setColumnWidth(3, 140)   # Song
        self.table.setColumnWidth(4, 70)    # Disc
        self.table.setColumnWidth(5, 45)    # Track
        self.table.setColumnWidth(6, 110)   # Instructions

        # Columns are re-sized to their longest entry after every refresh
        # (_autosize_columns in _populate_table), so nothing is cut off and
        # the horizontal scroll bar reaches the end of the widest row.
        # Instructions also stretches to fill any spare width.
        hh.setStretchLastSection(False)
        self._fill_filter = _FillLastColumnFilter(self.table)

        self.table.cellDoubleClicked.connect(
            lambda r, _c: self._on_find_song(r)
        )
        self.table.setContextMenuPolicy(
            Qt.ContextMenuPolicy.CustomContextMenu
        )
        self.table.customContextMenuRequested.connect(self._ctx_menu)
        self.table.selectionModel().selectionChanged.connect(
            self._on_selection_changed
        )
        lo.addWidget(self.table, 1)

        # ── Request action buttons ────────────────────────────────────────
        req_bot = QHBoxLayout()
        req_bot.setSpacing(6)

        self.edit_btn = QPushButton("Edit Slip")
        self.edit_btn.setFixedHeight(28)
        self.edit_btn.setObjectName("accent")
        self.edit_btn.setEnabled(False)
        self.edit_btn.setToolTip(
            "Edit singer, change song, set key, then send to queue"
        )
        self.edit_btn.clicked.connect(
            lambda: self._on_edit_slip_queue(self.table.currentRow())
        )

        self.del_btn = QPushButton("Delete")
        self.del_btn.setFixedHeight(28)
        self.del_btn.setEnabled(False)
        self.del_btn.clicked.connect(
            lambda: self._on_delete(self.table.currentRow())
        )

        self.to_fix_btn = QPushButton("To Fix")
        self.to_fix_btn.setFixedHeight(28)
        self.to_fix_btn.setEnabled(False)
        self.to_fix_btn.setToolTip(
            "View and fix guest-reported mislabelled tracks"
        )
        self.to_fix_btn.clicked.connect(self._on_to_fix)

        self.qr_btn = QPushButton("QR Code")
        self.qr_btn.setFixedHeight(28)
        self.qr_btn.setEnabled(False)
        self.qr_btn.setToolTip(
            "Open your SongSlipDB guest request page (with QR code) in the browser"
        )
        self.qr_btn.clicked.connect(self._on_qr_code)

        req_bot.addWidget(self.edit_btn)
        req_bot.addWidget(self.del_btn)
        req_bot.addStretch()
        req_bot.addWidget(self.to_fix_btn)
        req_bot.addWidget(self.qr_btn)
        lo.addLayout(req_bot)

        # ── Ticker section ────────────────────────────────────────────────
        ticker_sep = QFrame()
        ticker_sep.setFrameShape(QFrame.Shape.HLine)
        ticker_sep.setStyleSheet(f"color:{BORDER};")
        lo.addWidget(ticker_sep)

        ticker_hdr = QHBoxLayout()
        ticker_title = QLabel("Ticker Tape Message")
        ticker_title.setStyleSheet(
            f"font-size:12px;font-weight:bold;color:{TEXT_PRIMARY};"
            "background:transparent;"
        )
        ticker_hdr.addWidget(ticker_title)
        ticker_hdr.addStretch()

        self.ticker_refresh_btn = _fa_button('rotate-left')
        self.ticker_refresh_btn.setFixedSize(26, 26)
        self.ticker_refresh_btn.setEnabled(False)
        self.ticker_refresh_btn.setToolTip("Reload ticker tape message.")
        self.ticker_refresh_btn.setStyleSheet(
            f"QPushButton{{background:{CARD_BG};border:1px solid {BORDER};"
            f"border-radius:4px;color:{TEXT_SECONDARY};font-size:14px;padding:0;}}"
            f"QPushButton:hover{{border-color:{ACCENT};color:{ACCENT2};}}"
            f"QPushButton:disabled{{color:#444;border-color:#222;}}"
        )
        self.ticker_refresh_btn.clicked.connect(self._do_fetch_ticker)
        ticker_hdr.addWidget(self.ticker_refresh_btn)
        lo.addLayout(ticker_hdr)

        self.ticker_edit = QLineEdit()
        self.ticker_edit.setPlaceholderText(
            "Enter the scrolling message shown to guests on songslipdb.com…"
        )
        self.ticker_edit.setFixedHeight(34)
        self.ticker_edit.setEnabled(False)
        lo.addWidget(self.ticker_edit)

        ticker_ctrl = QHBoxLayout()
        ticker_ctrl.setSpacing(6)
        ticker_ctrl.addStretch()

        self.ticker_save_btn = QPushButton("Save Message")
        self.ticker_save_btn.setFixedHeight(28)
        self.ticker_save_btn.setObjectName("accent")
        self.ticker_save_btn.setEnabled(False)
        self.ticker_save_btn.clicked.connect(self._on_save_ticker)

        self.ticker_clear_btn = QPushButton("Clear")
        self.ticker_clear_btn.setFixedHeight(28)
        self.ticker_clear_btn.setEnabled(False)
        self.ticker_clear_btn.clicked.connect(self._on_clear_ticker)

        ticker_ctrl.addWidget(self.ticker_clear_btn)
        ticker_ctrl.addWidget(self.ticker_save_btn)
        lo.addLayout(ticker_ctrl)

        self.ticker_status_lbl = QLabel("")
        self.ticker_status_lbl.setStyleSheet(
            f"font-size:11px;color:{TEXT_SECONDARY};background:transparent;"
        )
        lo.addWidget(self.ticker_status_lbl)


    # ── Helpers ───────────────────────────────────────────────────────────────

    def _center_dialog(self, dlg: QDialog):
        main = self.window()
        if main:
            g = main.geometry()
            dlg.move(
                g.x() + (g.width()  - dlg.width())  // 2,
                g.y() + (g.height() - dlg.height()) // 2,
            )

    def _entry_at(self, row: int) -> dict:
        if row < 0 or row >= self.table.rowCount():
            return {}
        item = self.table.item(row, self.COL_SINGER)
        return item.data(Qt.ItemDataRole.UserRole) if item else {}

    def _show_error(self, title: str, message: str):
        dlg = QMessageBox(self.window())
        dlg.setWindowTitle(title)
        dlg.setText(message)
        dlg.setIcon(QMessageBox.Icon.Warning)
        dlg.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)
        self._center_dialog(dlg)
        dlg.exec()

    def _set_conn_status(self, state: str):
        styles = {
            'offline':  ("● Offline",         TEXT_SECONDARY),
            'loggedin': ("● Logged in",        '#f0a500'),
            'active':   ("● Show Active",      '#02df87'),
            'error':    ("● Connection Error",  ACCENT2),
            'starting': ("● Starting…",        '#f0a500'),
        }
        text, color = styles.get(state, styles['offline'])
        self.conn_lbl.setText(text)
        self.conn_lbl.setStyleSheet(
            f"font-size:11px;color:{color};background:transparent;"
        )

    def _populate_table(self, rows: list):
        """
            class RequestsTab
        """
        self.table.setSortingEnabled(False)
        self.table.setUpdatesEnabled(False)
        self.table.clearContents()
        self.table.setRowCount(len(rows))

        try:
            sorted_rows = sorted(rows, key=lambda r: int(r.get('id', 0) or 0))
        except Exception:
            sorted_rows = list(rows)

        n_rows = len(sorted_rows)

        for seq_idx, r in enumerate(sorted_rows):
            row_id  = str(r.get('id', ''))
            is_new  = row_id in self._new_request_ids
            seq_num = seq_idx + 1

            if is_new:
                row_bg  = QColor('#2d1a00')
                fg_main = QColor('#f0a500')
                fg_sub  = QColor('#c8861a')
                fg_seq  = QColor('#f0a500')
                singer  = r.get('Singer', '')
            elif n_rows >= 3 and seq_idx < max(1, n_rows // 3):
                row_bg  = QColor('#2a0808')
                fg_main = QColor('#ff9090')
                fg_sub  = QColor('#c87070')
                fg_seq  = QColor('#ff6060')
                singer  = r.get('Singer', '')
            else:
                row_bg  = QColor('#1a1a1a') if seq_idx % 2 == 0 else QColor('#141414')
                fg_main = QColor(TEXT_PRIMARY)
                fg_sub  = QColor(TEXT_SECONDARY)
                fg_seq  = QColor(TEXT_SECONDARY)
                singer  = r.get('Singer', '')

            def _make(text, fg, bg=row_bg):
                it = QTableWidgetItem(str(text))
                it.setForeground(fg)
                it.setBackground(bg)
                if str(text).strip():
                    it.setToolTip(str(text))
                return it

            seq_item = _NumericTableItem(str(seq_num))
            seq_item.setForeground(fg_seq)
            seq_item.setBackground(row_bg)
            seq_item.setTextAlignment(
                Qt.AlignmentFlag.AlignCenter | Qt.AlignmentFlag.AlignVCenter
            )

            singer_item = _make(singer, fg_main)
            singer_item.setData(Qt.ItemDataRole.UserRole, r)
            if is_new:
                singer_item.setIcon(fa_icon('star', '#f0a500'))

            self.table.setItem(seq_idx, self.COL_SEQ,    seq_item)
            self.table.setItem(seq_idx, self.COL_SINGER, singer_item)
            self.table.setItem(seq_idx, self.COL_ARTIST, _make(r.get('ArtistName',   ''), fg_main))
            self.table.setItem(seq_idx, self.COL_SONG,   _make(r.get('TrackName',    ''), fg_main))
            if _is_not_in_library(r):
                disc_item = _make('Not in library', QColor(NOT_IN_LIB_COLOR))
                disc_item.setToolTip('The guest typed this song in. It is not in your SongSlipDB library - '
                                     'right-click > Find to look for it in your local library.')
                self.table.setItem(seq_idx, self.COL_DISC, disc_item)
            else:
                self.table.setItem(seq_idx, self.COL_DISC,   _make(r.get('DiscName',     ''), fg_sub))
            self.table.setItem(seq_idx, self.COL_TRACK,  _make(r.get('TrackNo',      ''), fg_sub))
            self.table.setItem(seq_idx, self.COL_INSTR,  _make(r.get('Instructions', ''), fg_sub))

        self.table.setUpdatesEnabled(True)
        self.table.setSortingEnabled(True)
        # Size every column to its longest entry (one line per row).
        _autosize_columns(self.table)

        n      = len(rows)
        suffix = " — show active" if self._show_active else ""
        self.req_lbl.setText(
            f"{n} live request{'s' if n != 1 else ''}{suffix}"
        )

    def _set_ticker_controls(self, enabled: bool):
        self.ticker_edit.setEnabled(enabled)
        self.ticker_add_btn.setEnabled(enabled)
        self.ticker_refresh_btn.setEnabled(enabled)

    # ── Login / Logout ────────────────────────────────────────────────────────

    def _on_login(self):
        dlg = RequestLoginDialog(parent=self.window())
        dlg.login_success.connect(self._on_login_success)
        self._center_dialog(dlg)
        dlg.exec()

    def _on_login_success(self, user_id: str, username: str, email: str):
        self._user_id   = user_id
        self._username  = username
        self._logged_in = True

        self.dj_lbl.setText(f"DJ: {username}  •  ID: {user_id}")
        self.dj_lbl.setStyleSheet(
            f"font-size:12px;font-weight:bold;color:{ACCENT2};"
            "background:transparent;"
        )
        self.login_btn.hide()
        self.logout_btn.show()
        self.start_btn.setEnabled(True)
        self.to_fix_btn.setEnabled(True)
        self.qr_btn.setEnabled(True)
        self.req_lbl.setText("Signed in — click Start Show to begin.")
        self._set_conn_status('loggedin')
        self._set_ticker_controls(True)
        self._do_fetch_ticker()
        print(f'[Requests] Signed in as {username} (ID {user_id})')

    def _on_logout(self):
        if self._show_active:
            reply = QMessageBox.question(
                self.window(),
                "Sign Out",
                "Your show is currently active.\n\n"
                "Signing out will stop the show and set you offline. Continue?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )
            if reply != QMessageBox.StandardButton.Yes:
                return
            self._stop_show_internal()

        # Revoke this sign-in on the server. The worker captured the token
        # (and _stop_show_internal's offline write captured it too), so the
        # in-memory copy can be cleared right away.
        token = _get_ssdb_token()
        _set_ssdb_token('')
        if token:
            w = SsdbLogoutWorker(token)
            w.done.connect(
                lambda ok, err: print(
                    '[Requests] Sign-in revoked on server' if ok
                    else f'[Requests] Warning: sign-out not confirmed: {err}'
                )
            )
            self._start_bg_worker(w)

        self._user_id   = ''
        self._username  = ''
        self._logged_in = False
        self._loc_published = False
        self._refresh_loc_lbl()

        self.dj_lbl.setText("Not signed in")
        self.dj_lbl.setStyleSheet(
            f"font-size:12px;font-weight:bold;color:{TEXT_SECONDARY};"
            "background:transparent;"
        )
        self.login_btn.show()
        self.logout_btn.hide()
        self.start_btn.setEnabled(False)
        self.to_fix_btn.setEnabled(False)
        self.qr_btn.setEnabled(False)
        self.stop_btn.setEnabled(False)
        self.interval_combo.setEnabled(False)
        self.refresh_btn.setEnabled(False)
        self.edit_btn.setEnabled(False)
        self.del_btn.setEnabled(False)
        self._set_ticker_controls(False)
        self.ticker_edit.clear()
        self.ticker_status_lbl.setText("")
        self.table.clearContents()
        self.table.setRowCount(0)
        self.req_lbl.setText("Sign in to view live requests")
        self._set_conn_status('offline')
        print('[Requests] Signed out')

    # ── Venue location (V2.5) ────────────────────────────────────────────────

    def _start_bg_worker(self, w):
        """Start a fire-and-forget QThread and keep it referenced until done."""
        self._bg_workers = [x for x in self._bg_workers if x.isRunning()]
        self._bg_workers.append(w)
        w.start()

    def _refresh_loc_lbl(self):
        cur   = self._venue.get('current')
        share = self._venue.get('share', True)
        if not cur:
            text  = "Show location: not set — guests can't find you by location"
            color = TEXT_SECONDARY
        elif not share:
            text  = f"Show location: {_format_venue(cur)} — not shared"
            color = TEXT_SECONDARY
        elif self._show_active and self._loc_published:
            text  = f"Show location shared with guests: {_format_venue(cur)}"
            color = '#02df87'
        elif self._show_active:
            text  = f"Show location: {_format_venue(cur)} — not published (see View Log)"
            color = '#f0a500'
        else:
            text  = f"Show location: {_format_venue(cur)} — shared when your show starts"
            color = TEXT_SECONDARY
        self.loc_lbl.setText(text)
        self.loc_lbl.setToolTip(text)
        self.loc_lbl.setStyleSheet(
            f"font-size:11px;color:{color};background:transparent;"
        )

    def _on_venue(self):
        dlg = VenueLocationDialog(
            self._venue, signed_in=self._logged_in, parent=self.window()
        )
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        result = dlg.get_result()
        if not result:
            return
        self._venue = result
        _save_venue_settings(self._venue)

        if self._logged_in and self._show_active:
            if self._venue.get('share', True) and self._venue.get('current'):
                self._publish_location()
            elif self._loc_published:
                self._withdraw_location()
        self._refresh_loc_lbl()

    def _publish_location(self):
        cur = self._venue.get('current')
        if not (self._logged_in and self._show_active
                and self._venue.get('share', True) and cur):
            self._refresh_loc_lbl()
            return
        w = SsdbLocationWorker(
            self._user_id, cur['lat'], cur['lon'],
            _clean_radius(cur.get('radius', RADIUS_DEFAULT_M)),
        )
        w.done.connect(self._on_location_published)
        self._start_bg_worker(w)

    def _on_location_published(self, ok: bool, err: str):
        # A late reply after the show already stopped must not flip the
        # label back to "sharing" — the server cleared it when going offline.
        self._loc_published = bool(ok and self._show_active)
        if ok:
            print(f"[Requests] Venue location published: "
                  f"{_format_venue(self._venue.get('current'))}")
        else:
            print(f'[Requests] Warning: venue location not published: {err}')
        self._refresh_loc_lbl()

    def _withdraw_location(self):
        w = SsdbLocationWorker(self._user_id, None, None)
        w.done.connect(
            lambda ok, err: print(
                '[Requests] Venue location withdrawn' if ok
                else f'[Requests] Warning: location not withdrawn: {err}'
            )
        )
        self._start_bg_worker(w)
        self._loc_published = False
        self._refresh_loc_lbl()

    # ── Start / Stop Show ─────────────────────────────────────────────────────

    def _on_start_show(self):
        self.start_btn.setEnabled(False)
        self._set_conn_status('starting')
        self.req_lbl.setText("Starting show…")

        self._status_worker = SsdbStatusWorker(self._user_id, 'online')
        self._status_worker.done.connect(self._on_start_status_done)
        self._status_worker.start()

    def _on_start_status_done(self, ok: bool, err: str):
        if not ok:
            print(f'[Requests] Warning: online status not written: {err}')

        self._show_active = True
        self.stop_btn.setEnabled(True)
        self.interval_combo.setEnabled(True)
        self.refresh_btn.setEnabled(True)
        self._set_conn_status('active')

        interval = self.interval_combo.currentData()
        self._refresh_timer.start(interval * 1000)
        self._do_fetch()
        print(f'[Requests] Show started — refreshing every {interval}s')

        # Publish tonight's venue location if the DJ chose to share it.
        self._publish_location()

    def _on_stop_show(self):
        reply = QMessageBox.question(
            self.window(),
            "Stop Show",
            "Stop the show and go offline?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        self._stop_show_internal()

    def _stop_show_internal(self):
        """
        CLASS: RequestsTab

        Internal stop-show teardown called by both _on_stop_show (manual)
        and _on_logout (sign-out while active).

        """
        # ── 1. Stop the refresh timer ─────────────────────────────────────────
        self._refresh_timer.stop()

        # ── 2. Stop the fetch watchdog ────────────────────────────────────────
        # Must happen before we clear or terminate the worker so the watchdog
        # cannot fire against a None or already-terminated reference.
        self._fetch_watchdog.stop()

        # ── 3. Cancel any in-flight fetch worker ─────────────────────────────
        # Without this, _on_fetch_results can still arrive after _show_active
        # is set to False and call _set_conn_status('active'), leaving the UI
        # showing "Show Active" even though the show has just been stopped.
        if self._fetch_worker is not None:
            try:
                if self._fetch_worker.isRunning():
                    self._fetch_worker.terminate()
                    # wait() with a short timeout so the main thread is not
                    # blocked indefinitely — 500 ms is ample for a thread that
                    # was just terminated.
                    self._fetch_worker.wait(500)
            except Exception as e:
                print(f'[Requests] Stop-show worker terminate error: {e}')
            self._fetch_worker = None

        # ── 4. Mark show as inactive and update UI ────────────────────────────
        self._show_active = False
        self.start_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        self.interval_combo.setEnabled(False)
        self.refresh_btn.setEnabled(False)
        self._set_conn_status('loggedin')
        self.req_lbl.setText("Show stopped — click Start Show to resume.")

        # Going offline also removes the published venue location on the
        # server (kmapi.php update_status), so nothing else is needed for that.
        self._loc_published = False
        self._refresh_loc_lbl()

        # Write offline status asynchronously — fire-and-forget.
        self._status_worker = SsdbStatusWorker(self._user_id, 'offline')
        self._status_worker.done.connect(
            lambda ok, err: print(
                '[Requests] Offline status written' if ok
                else f'[Requests] Warning: {err}'
            )
        )
        self._status_worker.start()
        print('[Requests] Show stopped')

    def _on_interval_changed(self, _idx: int):
        if self._show_active and self._refresh_timer.isActive():
            interval = self.interval_combo.currentData()
            self._refresh_timer.start(interval * 1000)

    # ── Fetch requests ────────────────────────────────────────────────────────

    def _do_fetch(self):
        """
        CLASS: RequestsTab

        Start a SsdbFetchWorker to pull live requests from the server.

        Always stops the watchdog before starting a new worker so a timer
        left running from a previous cycle cannot fire mid-fetch and
        terminate the new worker prematurely.  The guard against stacking
        uses isRunning() — if the previous worker is still alive (watchdog
        has not fired yet) the tick is skipped.
        """
        if not self._logged_in or not self._show_active:
            return
        if self._fetch_worker and self._fetch_worker.isRunning():
            print(
                '[Requests] Fetch still running — '
                'skipping tick (watchdog active)'
            )
            return

        # Stop any residual watchdog from a previous cycle before starting
        # the new worker so we get a clean 10 s window each time.
        self._fetch_watchdog.stop()

        self._fetch_worker = SsdbFetchWorker(self._user_id, self._username)
        self._fetch_worker.results.connect(self._on_fetch_results)
        self._fetch_worker.error.connect(self._on_fetch_error)
        self._fetch_worker.start()

        # Start the watchdog for this specific worker.
        self._fetch_watchdog.start()

    
    def _on_fetch_watchdog(self):
        
        """
        CLASS: RequestsTab

        Called 10 s after a fetch starts if the worker has not completed.
        Terminates the hanging QThread and resets fetch state.

        _last_request_ids and _baseline_established are NOT cleared here.
        Clearing them on a timeout caused the next successful fetch to
        re-enter the baseline branch and silently swallow new arrivals as
        if it were the very first fetch of the session.  Keeping the last
        known ID set means the comparison on the next successful fetch is
        still accurate — any genuinely new request will be detected.
        """
        print('[Requests] Fetch watchdog fired — terminating hanging worker')

        if self._fetch_worker is not None:
            try:
                # Disconnect signals BEFORE terminate so any already-queued
                # results/error signal from this worker cannot deliver to
                # _on_fetch_results or _on_fetch_error after we kill it.
                # Without this, a worker that queued results([]) just before
                # being terminated delivers those empty results after the
                # watchdog fires, triggering new_requests_arrived.emit(0)
                # which clears an active flash alert.
                try:
                    self._fetch_worker.results.disconnect()
                except Exception:
                    pass
                try:
                    self._fetch_worker.error.disconnect()
                except Exception:
                    pass

                if self._fetch_worker.isRunning():
                    self._fetch_worker.terminate()
                    self._fetch_worker.wait(1000)
            except Exception as e:
                print(f'[Requests] Watchdog terminate error: {e}')
            self._fetch_worker = None

        self._set_conn_status('error')
        self.req_lbl.setText(
            "Fetch timed out — server may be unreachable.  "
            "Will retry on next interval."
        )

          
        
    def _on_fetch_results(self, rows: list):
        """
        CLASS: RequestsTab

        Handles results from SsdbFetchWorker.
        Stops the watchdog — worker completed normally.

        """

        self._fetch_watchdog.stop()
        self._requests = rows

        incoming_ids = {
            str(r.get('id', ''))
            for r in rows
            if r.get('id') is not None
        }

        if self._baseline_established:
            new_ids = incoming_ids - self._last_request_ids
            if new_ids:
                self._new_request_ids = new_ids
                print(f'[Requests] {len(new_ids)} new request(s) — alerting host')
                self.new_requests_arrived.emit(len(rows))
            elif not incoming_ids:
                self._new_request_ids = set()
                print('[Requests] No requests remaining — signalling clear')
                self.new_requests_arrived.emit(0)
            else:
                print(f'[Requests] {len(rows)} request(s) unchanged — no new alert')
        else:
            self._new_request_ids = set()
            print(
                f'[Requests] Baseline established — '
                f'{len(incoming_ids)} existing request(s)'
            )
            self._baseline_established = True

        self._last_request_ids = incoming_ids

        # _populate_table MUST be called after _new_request_ids is assigned
        self._populate_table(rows)

        n      = len(rows)
        suffix = " — show active" if self._show_active else ""
        self.req_lbl.setText(
            f"{n} live request{'s' if n != 1 else ''}{suffix}"
        )
        if self._show_active:
            self._set_conn_status('active')

    def _on_fetch_error(self, err: str):
        """
        CLASS: RequestsTab

        Called by SsdbFetchWorker when the helper returns an error.
        Stops the watchdog immediately — worker completed (with error).
        """
        self._fetch_watchdog.stop()
        print(f'[Requests] Fetch error: {err}')
        self._set_conn_status('error')
        self.req_lbl.setText(
            f"Could not fetch requests — {err}\n"
            "Will retry on next interval."
        )

    
    # ── Sort preservation ─────────────────────────────────────────────────────

    def _on_sort(self, _col, _order):
        row = self.table.currentRow()
        if row < 0:
            return
        sel_id = self._entry_at(row).get('id')
        if sel_id is None:
            return

        def _restore():
            for r in range(self.table.rowCount()):
                if self._entry_at(r).get('id') == sel_id:
                    self.table.selectRow(r)
                    self.table.scrollTo(
                        self.table.model().index(r, 0),
                        QAbstractItemView.ScrollHint.EnsureVisible
                    )
                    break

        QTimer.singleShot(0, _restore)

    # ── Selection ─────────────────────────────────────────────────────────────

    def _on_selection_changed(self):
        has = self.table.currentRow() >= 0 and self._logged_in
        self.edit_btn.setEnabled(has)
        self.del_btn.setEnabled(has)

    
    def _remove_request_by_id(self, req_id: str, row: int):
        # Remove from table immediately
        self.table.removeRow(row)
        # Remove from self._requests so next _populate_table call
        # does not reinstate it before the remote delete completes
        rid = str(req_id)
        self._requests = [
            r for r in self._requests
            if str(r.get('id', '')) != rid
        ]
        # Remove from last known ID set so it does not affect new-arrival detection
        self._last_request_ids.discard(rid)
        self._new_request_ids.discard(rid)
        self._update_count()    


    # ── Find & queue song from local library ──────────────────────────────────

   
    def _on_find_song(self, row: int):
        entry = self._entry_at(row)
        if not entry:
            return

        dlg = RequestSongMatchDialog(entry, parent=self.window())
        self._center_dialog(dlg)
        result = dlg.exec()

        if result != QDialog.DialogCode.Accepted:
            return

        lib_row = dlg.get_selected()
        if not lib_row:
            return

        singer = entry.get('Singer', '') or ''
        req_id = entry.get('id')

        self.add_to_queue.emit({
            '_from_request':  True,
            '_lib_row':       lib_row,
            '_singer':        singer,
            '_request_entry': entry,
        })

        self._remove_request_by_id(str(req_id), row)

        if req_id:
            self._delete_worker = SsdbDeleteWorker(
                self._user_id, self._username, req_id
            )
            self._delete_worker.done.connect(
                lambda ok, err: (
                    print('[Requests] Remote delete ok')
                    if ok else
                    print(f'[Requests] Warning: remote delete failed: {err}')
                )
            )
            self._delete_worker.start()

    def _on_deleted_after_queue(self, ok: bool, err: str, row: int):
        if ok:
            self.table.removeRow(row)
            self._update_count()
        else:
            print(f'[Requests] Warning: could not delete request after queue: {err}')
            # Still remove from table visually — user has already queued it
            self.table.removeRow(row)
            self._update_count()

    def _update_count(self):
        n      = self.table.rowCount()
        suffix = " — show active" if self._show_active else ""
        self.req_lbl.setText(
            f"{n} live request{'s' if n != 1 else ''}{suffix}"
        )

    # ── Delete ────────────────────────────────────────────────────────────────

    def _on_delete(self, row: int):
        entry = self._entry_at(row)
        if not entry:
            return

        reply = QMessageBox.question(
            self.window(),
            "Delete Request",
            f"Delete request from <b>{entry.get('Singer', 'Unknown')}</b> "
            f"for <b>{entry.get('TrackName', 'Unknown')}</b>?\n\nThis cannot be undone.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        req_id = entry.get('id')
        self._remove_request_by_id(str(req_id), row)

        if req_id:
            self._delete_worker = SsdbDeleteWorker(
                self._user_id, self._username, req_id
            )
            self._delete_worker.done.connect(
                lambda ok, err: (
                    print('[Requests] Remote delete ok')
                    if ok else
                    print(f'[Requests] Warning: remote delete failed: {err}')
                )
            )
            self._delete_worker.start()

    def _on_deleted(self, ok: bool, err: str, row: int):
        if ok:
            self.table.removeRow(row)
            self._update_count()
        else:
            self._show_error("Delete Failed",
                             f"Could not delete the request.\n\nDetails: {err}")

    # ── Context menu ──────────────────────────────────────────────────────────

    def _ctx_menu(self, pos):
        row = self.table.rowAt(pos.y())
        if row < 0 or not self._entry_at(row):
            return
        self.table.selectRow(row)

        menu     = QMenu(self.window())
        find_act = menu.addAction("Find in Library && Queue")
        edit_act = menu.addAction("Edit Slip")
        menu.addSeparator()
        del_act  = menu.addAction("Delete Request")
        act = menu.exec(self.table.mapToGlobal(pos))

        if act == find_act:
            self._on_find_song(row)
        elif act == edit_act:
            self._on_edit_slip_queue(row)
        elif act == del_act:
            self._on_delete(row)

    # ── Ticker ────────────────────────────────────────────────────────────────

    def _set_ticker_controls(self, enabled: bool):
        self.ticker_edit.setEnabled(enabled)
        self.ticker_save_btn.setEnabled(enabled)
        self.ticker_clear_btn.setEnabled(enabled)
        self.ticker_refresh_btn.setEnabled(enabled)

    def _do_fetch_ticker(self):
        if not self._logged_in:
            return
        if self._ticker_fetch_worker and self._ticker_fetch_worker.isRunning():
            return
        self.ticker_status_lbl.setText("Loading ticker…")
        self._ticker_fetch_worker = SsdbFetchTickerWorker(
            self._user_id, self._username
        )
        self._ticker_fetch_worker.result.connect(self._on_ticker_fetched)
        self._ticker_fetch_worker.error.connect(
            lambda e: self.ticker_status_lbl.setText(f"{e}")
        )
        self._ticker_fetch_worker.start()

    def _on_ticker_fetched(self, message: str):
        self.ticker_edit.setText(message)
        self.ticker_status_lbl.setText(
            "Loaded from server" if message else "No message set yet."
        )
        self.ticker_status_lbl.setStyleSheet(
            f"font-size:11px;color:#02df87;background:transparent;"
        )

    def _on_save_ticker(self):
        msg = self.ticker_edit.text().strip()
        self.ticker_save_btn.setEnabled(False)
        self.ticker_status_lbl.setText("Saving…")
        self.ticker_status_lbl.setStyleSheet(
            "font-size:11px;color:#f0a500;background:transparent;"
        )
        self._ticker_add_worker = SsdbUpdateTickerWorker(self._user_id, msg)
        self._ticker_add_worker.done.connect(self._on_ticker_saved)
        self._ticker_add_worker.start()

    def _on_ticker_saved(self, ok: bool, err: str):
        self.ticker_save_btn.setEnabled(True)
        if ok:
            self.ticker_status_lbl.setText("Message saved to server.")
            self.ticker_status_lbl.setStyleSheet(
                "font-size:11px;color:#02df87;background:transparent;"
            )
        else:
            self.ticker_status_lbl.setText(f"Save failed: {err}")
            self.ticker_status_lbl.setStyleSheet(
                f"font-size:11px;color:{ACCENT2};background:transparent;"
            )

    def _on_clear_ticker(self):
        self.ticker_edit.clear()
        self._on_save_ticker()

    def _on_to_fix(self):
        """Open the Track Errors dialog — fetches on open, no timed refresh."""
        if not self._logged_in or not self._user_id:
            return
        dlg = TrackErrorsDialog(
            self._user_id, self._username,
            parent=self.window()
        )
        dlg.exec()

    def _on_qr_code(self):
        """Open the DJ's SongSlipDB guest request / QR page in the default browser."""
        import webbrowser
        from urllib.parse import urlencode

        if not self._logged_in or not self._user_id:
            return

        params = urlencode({
            'DjID':   self._user_id,
            'Djname': self._username,
            'Pass':   'Go'
        })
        url = f'https://www.songslipdb.com/autologin.php?{params}'

        try:
            webbrowser.open(url)
            print(f'[Requests] QR page opened — DjID: {self._user_id}')
        except Exception as e:
            QMessageBox.warning(
                self.window(),
                "QR Code Error",
                f"Could not open browser:\n\n{e}"
            )

    # ── Cleanup ───────────────────────────────────────────────────────────────

    
    def cleanup_sync(self):
        """
        CLASS: RequestsTab

        
        """
        # ── 1. Stop the refresh timer ─────────────────────────────────────────
        self._refresh_timer.stop()

        # ── 2. Stop the fetch watchdog ────────────────────────────────────────
        # Prevents a rogue watchdog fire against a None worker reference after
        # step 3 clears it, which would otherwise print a spurious traceback
        # during interpreter shutdown.
        self._fetch_watchdog.stop()

        # ── 3. Cancel any in-flight fetch worker ─────────────────────────────
        if self._fetch_worker is not None:
            try:
                if self._fetch_worker.isRunning():
                    self._fetch_worker.terminate()
                    self._fetch_worker.wait(500)
            except Exception as e:
                print(f'[Requests] Exit worker terminate error: {e}')
            self._fetch_worker = None

        # ── 4. Stop ticker timer ──────────────────────────────────────────────
        # Guard: _ticker_timer was historically referenced but never started;
        # checking for None prevents AttributeError on shutdown.
        if self._ticker_timer is not None:
            try:
                self._ticker_timer.stop()
            except Exception:
                pass

        # ── 5. Write offline status synchronously ─────────────────────────────
        # Going offline also removes the published venue location (server).
        if self._show_active and self._user_id:
            print('[Requests] Writing offline status on exit…')
            result = _run_helper(
                'update_status', self._user_id, 'offline', timeout=6
            )
            if result.get('success'):
                print('[Requests] Offline status written on exit')
            else:
                print(
                    f"[Requests] Exit offline failed: "
                    f"{result.get('error', '')}"
                )
            self._show_active   = False
            self._loc_published = False

        # ── 6. Revoke this sign-in on the server ──────────────────────────────
        # A fresh token is issued at every sign-in, so the one from this
        # session is no longer needed once the app closes.
        if self._logged_in and _get_ssdb_token():
            result = _run_helper('logout', timeout=5)
            print(
                '[Requests] Sign-in revoked on exit' if result.get('success')
                else f"[Requests] Exit sign-out not confirmed: {result.get('error', '')}"
            )
        _set_ssdb_token('')

        # ── 7. Let any fire-and-forget workers finish ─────────────────────────
        # Their helper processes were already force-killed by closeEvent, so
        # each of these threads returns almost immediately.
        for w in list(self._bg_workers):
            try:
                if w.isRunning():
                    w.wait(2000)
            except Exception:
                pass
        self._bg_workers = []

    def cleanup(self):
        """Async alias kept for compatibility — use cleanup_sync on exit."""
        self.cleanup_sync()

    def _on_edit_slip_queue(self, row: int):
        entry = self._entry_at(row)
        if not entry:
            return

        artist   = entry.get('ArtistName',   '') or ''
        title    = entry.get('TrackName',    '') or ''
        singer   = entry.get('Singer',       '') or ''
        disc     = '' if _is_not_in_library(entry) else (entry.get('DiscName', '') or '')
        track    = entry.get('TrackNo',      '') or ''
        instr    = entry.get('Instructions', '') or ''
        filepath = entry.get('Filepath',     '') or ''
        display  = f"{artist} — {title}" if artist else title
        req_id   = entry.get('id')

        qi = QItem(
            QItem.CDG, display,
            singer       = singer,
            cdg          = filepath,
            audio        = '',
            disc         = disc,
            track        = track,
            instructions = instr,
            key          = 0,
        )

        dlg = SlipEditDialog(qi, parent=self.window())
        self._center_dialog(dlg)

        if dlg.exec() != QDialog.DialogCode.Accepted:
            return

        updated_qi = dlg.apply_to_qi()

        lib_row = {
            'cdg_path':   updated_qi.cdg,
            'audio_path': updated_qi.audio,
            'zip_source': updated_qi.zip_src,
            'disc':       updated_qi.disc,
            'track':      updated_qi.track,
            'title':      updated_qi.title,
            'artist':     artist,
        }

        self.add_to_queue.emit({
            '_from_request':  True,
            '_lib_row':       lib_row,
            '_singer':        updated_qi.singer,
            '_key':           updated_qi.key,
            '_instructions':  updated_qi.instructions,
            '_request_entry': entry,
        })

        self._remove_request_by_id(str(req_id), row)

        if req_id:
            self._delete_worker = SsdbDeleteWorker(
                self._user_id, self._username, req_id
            )
            self._delete_worker.done.connect(
                lambda ok, err: (
                    print('[Requests] Remote delete ok')
                    if ok else
                    print(f'[Requests] Warning: remote delete failed: {err}')
                )
            )
            self._delete_worker.start()
                    
# =============================================================================
#  Log Viewer Dialog
# =============================================================================
SUPPORT_EMAIL = 'support@songslipdb.com'      # V2.9.2: Email Logs


def _mail_handler_set():
    """True if an email app is the default for mailto: links (read-only check)."""
    if sys.platform != 'win32':
        return True
    try:
        import winreg
        base = r"Software\Microsoft\Windows\Shell\Associations\UrlAssociations\mailto"
        for sub in ("UserChoice", "UserChoiceLatest"):
            try:
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, base + "\\" + sub) as k:
                    pid, _ = winreg.QueryValueEx(k, "ProgId")
                    if str(pid or '').strip():
                        return True
            except OSError:
                pass
    except Exception:
        return True
    return False



class LogViewerDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"KaraokeMax Pro V{APP_VERSION} — Application Log")
        self.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint, False)
        self.resize(740, 480)
        self.setStyleSheet(SS)

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(10)

        # ── Header ────────────────────────────────────────────────────────
        hdr = QHBoxLayout()
        title = QLabel("Application Log")
        title.setStyleSheet(
            f"font-size:15px;font-weight:bold;color:{TEXT_PRIMARY};background:transparent;"
        )
        hdr.addWidget(title)
        hdr.addStretch()

        refresh_btn = QPushButton("Refresh")
        refresh_btn.setFixedHeight(28)
        refresh_btn.clicked.connect(self._load)

        copy_btn = QPushButton("Copy All")
        copy_btn.setFixedHeight(28)
        copy_btn.clicked.connect(self._copy_all)

        email_btn = QPushButton("Email Logs")          # V2.9.2
        email_btn.setFixedHeight(28)
        email_btn.setObjectName("accent")
        email_btn.setToolTip(f"Open your email to {SUPPORT_EMAIL} with the logs ready to attach")
        email_btn.clicked.connect(self._email_logs)

        clear_btn = QPushButton("Clear")
        clear_btn.setFixedHeight(28)
        clear_btn.clicked.connect(self._clear)

        hdr.addWidget(refresh_btn)
        hdr.addWidget(email_btn)
        hdr.addWidget(copy_btn)
        hdr.addWidget(clear_btn)
        root.addLayout(hdr)

        # ── Info label ────────────────────────────────────────────────────
        info = QLabel(
            "Having a problem? Click  Email Logs  — your email opens to SongSlipDB support "
            "and the log file is shown so you can attach it."
        )
        info.setStyleSheet(
            f"font-size:11px;color:{TEXT_SECONDARY};background:transparent;"
        )
        info.setWordWrap(True)
        root.addWidget(info)

        # ── Log text area ─────────────────────────────────────────────────
        from PyQt6.QtWidgets import QPlainTextEdit
        self.log_edit = QPlainTextEdit()
        self.log_edit.setReadOnly(True)
        self.log_edit.setFont(QFont("Consolas", 10))
        self.log_edit.setStyleSheet(
            f"QPlainTextEdit{{"
            f"background:#0a0a0a;color:#c8c8c8;"
            f"border:1px solid {BORDER};border-radius:4px;"
            f"padding:6px;"
            f"}}"
        )
        root.addWidget(self.log_edit, 1)

        # ── Buttons ───────────────────────────────────────────────────────
        bb = QHBoxLayout()
        bb.addStretch()
        close_btn = QPushButton("Close")
        close_btn.setFixedHeight(32)
        close_btn.setMinimumWidth(90)
        close_btn.clicked.connect(self.accept)
        bb.addWidget(close_btn)
        root.addLayout(bb)

        self._load()

    def _email_logs(self):
        """V2.9.2: zip the logs, open the DJ's email to support with the
        subject and a short note filled in, and show the zip to attach."""
        import zipfile, glob, platform
        from urllib.parse import quote
        from PyQt6.QtCore import QUrl
        from PyQt6.QtGui import QDesktopServices
        log_dir = os.path.join(tempfile.gettempdir(), 'KaraokeMaxPro_Logs')
        try:
            os.makedirs(log_dir, exist_ok=True)
            for old in sorted(glob.glob(os.path.join(log_dir, 'KaraokeMaxPro_logs_*.zip')),
                              key=os.path.getmtime)[:-2]:   # keep a few, this makes one more
                try:
                    os.remove(old)
                except OSError:
                    pass
            dj = ''
            try:
                dj = self.parent().req_tab.dj_lbl.text()
            except Exception:
                pass
            if not dj or 'Not signed' in dj:
                dj = 'Not signed in'
            zpath = os.path.join(log_dir, time.strftime('KaraokeMaxPro_logs_%Y%m%d_%H%M%S.zip'))
            info = [f'KaraokeMax Pro V{APP_VERSION} {"(YouTube)" if KMP_VARIANT else ""}'.strip(),
                    f'{dj}',
                    f'Windows: {platform.platform()}',
                    f'CPU threads: {os.cpu_count()}',
                    f'Created: {time.strftime("%Y-%m-%d %H:%M:%S")}']
            if sys.platform == 'win32':
                try:
                    import ctypes
                    class _MS(ctypes.Structure):
                        _fields_ = [('l', ctypes.c_ulong), ('load', ctypes.c_ulong),
                                    ('total', ctypes.c_ulonglong), ('avail', ctypes.c_ulonglong),
                                    ('tp', ctypes.c_ulonglong), ('ap', ctypes.c_ulonglong),
                                    ('tv', ctypes.c_ulonglong), ('av', ctypes.c_ulonglong),
                                    ('ae', ctypes.c_ulonglong)]
                    ms = _MS(); ms.l = ctypes.sizeof(_MS)
                    if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(ms)):
                        info.append(f'RAM: {ms.total / 2**30:.1f} GB '
                                    f'({ms.avail / 2**30:.1f} GB free)')
                except Exception:
                    pass

            def _tail(path, limit):
                with open(path, 'rb') as fh:
                    fh.seek(0, os.SEEK_END)
                    size = fh.tell()
                    fh.seek(max(0, size - limit))
                    return fh.read()

            with zipfile.ZipFile(zpath, 'w', zipfile.ZIP_DEFLATED) as z:
                z.writestr('system_info.txt', '\r\n'.join(info) + '\r\n')
                z.writestr('this_session.txt', _log_capture.get_log())
                logs = sorted(glob.glob(os.path.join(log_dir, 'KaraokeMaxPro_*.log')),
                              key=os.path.getmtime)[-5:]
                for lp in logs:
                    try:
                        z.writestr(os.path.basename(lp), _tail(lp, 5 * 2**20))
                    except OSError:
                        pass
                vl = os.path.join(log_dir, 'vlc_debug.log')
                if os.path.isfile(vl):
                    try:
                        z.writestr('vlc_debug_recent.log', _tail(vl, 2 * 2**20))
                    except OSError:
                        pass
        except Exception as e:
            QMessageBox.warning(self, "Email Logs", f"Could not gather the logs:\n{e}")
            return

        subject = f"KaraokeMax Pro V{APP_VERSION} logs — {dj}"
        body = ("Hi SongSlipDB support,\n\n"
                "What happened (and roughly when):\n\n\n"
                "Please attach this file before sending:\n"
                f"{zpath}\n")
        url = QUrl(f"mailto:{SUPPORT_EMAIL}?subject={quote(subject)}&body={quote(body)}")
        QApplication.clipboard().setText(SUPPORT_EMAIL)
        has_mail = _mail_handler_set()

        # V2.9.2: explain first, then open the folder, then the email last so it
        # lands on top (and no Windows "pick an app" box when no mail app is set)
        if has_mail:
            QMessageBox.information(
                self, "Email Logs",
                f"Your email will open, addressed to {SUPPORT_EMAIL}.\n\n"
                "The logs folder opens too with the file highlighted. Drag it into "
                "the email (or use Attach), say what happened, then send.\n\n"
                f"File: {os.path.basename(zpath)}")
        else:
            QMessageBox.information(
                self, "Email Logs",
                "No email app is set up on this PC.\n\n"
                f"Email {SUPPORT_EMAIL} from your webmail (Gmail, Outlook.com…). "
                "The address is copied. Attach the highlighted file from the "
                "folder that opens:\n\n"
                f"{zpath}")

        try:
            if sys.platform == 'win32':
                pr = QProcess()
                pr.setProgram('explorer.exe')
                pr.setNativeArguments(f'/select,"{zpath}"')
                pr.startDetached()
            else:
                QDesktopServices.openUrl(QUrl.fromLocalFile(log_dir))
        except Exception:
            QDesktopServices.openUrl(QUrl.fromLocalFile(log_dir))

        if has_mail:
            QTimer.singleShot(1500, lambda u=url: QDesktopServices.openUrl(u))

    def _load(self):
        text = _log_capture.get_log()
        self.log_edit.setPlainText(text)
        # Scroll to bottom so most recent entries are visible
        sb = self.log_edit.verticalScrollBar()
        sb.setValue(sb.maximum())

    def _copy_all(self):
        import platform
        text = (
            f"KaraokeMax Pro V{APP_VERSION} — Support Log\n"
            f"OS: {platform.platform()}\n"
            f"{'─' * 60}\n"
            f"{_log_capture.get_log()}"
        )
        QApplication.clipboard().setText(text)
        self.setWindowTitle("KaraokeMax Pro — Log (Copied!)")
        QTimer.singleShot(2000, lambda: self.setWindowTitle(
            f"KaraokeMax Pro V{APP_VERSION} — Application Log"
        ))

    def _clear(self):
        _log_capture._lines.clear()
        self._load()


# +++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++

class FontSettingsDialog(QDialog):
    """
    Global font settings panel. Lets the host pick an application-wide font
    family and base size. Emits font_changed(family, size) live as the user
    adjusts, so the main window can apply changes immediately for preview.
    """
    font_changed = pyqtSignal(str, int)   # family, base_pt
    font_reset   = pyqtSignal()

    def __init__(self, current_family: str, current_pt: int, parent=None):
        super().__init__(parent)
        self._orig_family = current_family
        self._orig_pt     = current_pt

        self.setWindowTitle("Font Settings")
        self.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint, False)
        self.setModal(True)
        self.setFixedSize(SZ(460, 340))
        self.setStyleSheet(SS)

        # ── Debounce timer for live preview ───────────────────────────────
        # QFontComboBox fires currentFontChanged on EVERY entry as the user
        # scrolls. Applying the font to the whole app on each one repaints the
        # player-control frame border dozens of times per second, and the
        # repaints stack on top of each other. This timer fires the actual
        # whole-app preview only ~250ms after the user settles on a font.
        self._preview_timer = QTimer(self)
        self._preview_timer.setSingleShot(True)
        self._preview_timer.setInterval(250)
        self._preview_timer.timeout.connect(self._fire_preview)

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 18)
        root.setSpacing(12)

        heading = QLabel("Global Font Settings")
        heading.setStyleSheet(
            f"font-size:15px;font-weight:bold;color:{TEXT_PRIMARY};"
            "background:transparent;"
        )
        root.addWidget(heading)

        sub = QLabel(
            "Choose the application-wide font family and size. Changes apply "
            "instantly across the whole app and are remembered next launch."
        )
        sub.setStyleSheet(
            f"font-size:11px;color:{TEXT_SECONDARY};background:transparent;"
        )
        sub.setWordWrap(True)
        root.addWidget(sub)

        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet(f"color:{BORDER};")
        root.addWidget(sep)

        # ── Family row ────────────────────────────────────────────────────
        fam_row = QHBoxLayout()
        fam_lbl = QLabel("Font Family:")
        fam_lbl.setFixedWidth(100)
        fam_lbl.setStyleSheet(f"color:{TEXT_SECONDARY};background:transparent;")
        self.family_combo = QFontComboBox()
        self.family_combo.setFixedHeight(34)
        self.family_combo.setCurrentFont(QFont(current_family))
        self.family_combo.currentFontChanged.connect(self._schedule_preview)
        fam_row.addWidget(fam_lbl)
        fam_row.addWidget(self.family_combo, 1)
        root.addLayout(fam_row)

        # ── Size row ──────────────────────────────────────────────────────
        size_row = QHBoxLayout()
        size_lbl = QLabel("Base Size:")
        size_lbl.setFixedWidth(100)
        size_lbl.setStyleSheet(f"color:{TEXT_SECONDARY};background:transparent;")
        self.size_spin = QSpinBox()
        self.size_spin.setRange(9, 22)
        self.size_spin.setValue(current_pt)
        self.size_spin.setSuffix(" pt")
        self.size_spin.setFixedHeight(34)
        self.size_spin.setFixedWidth(110)
        self.size_spin.valueChanged.connect(self._schedule_preview)
        size_row.addWidget(size_lbl)
        size_row.addWidget(self.size_spin)
        size_row.addStretch()
        root.addLayout(size_row)

        # ── Preview ───────────────────────────────────────────────────────
        prev_frame = QFrame()
        prev_frame.setStyleSheet(
            f"background:#111;border:1px solid {BORDER};border-radius:4px;"
        )
        prev_lo = QVBoxLayout(prev_frame)
        prev_lo.setContentsMargins(10, 8, 10, 8)
        self.preview_lbl = QLabel("The quick brown fox — Bon Jovi 123")
        self.preview_lbl.setStyleSheet(
            f"color:{TEXT_PRIMARY};background:transparent;border:none;"
        )
        prev_lo.addWidget(self.preview_lbl)
        root.addWidget(prev_frame)

        root.addStretch()

        btn_sep = QFrame()
        btn_sep.setFrameShape(QFrame.Shape.HLine)
        btn_sep.setStyleSheet(f"color:{BORDER};")
        root.addWidget(btn_sep)

        # ── Buttons ───────────────────────────────────────────────────────
        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)

        reset_btn = QPushButton("Reset to Default")
        reset_btn.setFixedHeight(34)
        reset_btn.clicked.connect(self._on_reset)

        btn_row.addWidget(reset_btn)
        btn_row.addStretch()

        cancel_btn = QPushButton("Cancel")
        cancel_btn.setFixedHeight(34)
        cancel_btn.setMinimumWidth(90)
        cancel_btn.clicked.connect(self._on_cancel)

        self.ok_btn = QPushButton("Apply")
        self.ok_btn.setObjectName("accent")
        self.ok_btn.setFixedHeight(34)
        self.ok_btn.setMinimumWidth(110)
        self.ok_btn.clicked.connect(self.accept)

        btn_row.addWidget(cancel_btn)
        btn_row.addWidget(self.ok_btn)
        root.addLayout(btn_row)

        self._update_preview()

    def showEvent(self, event):
        super().showEvent(event)
        p = self.parent()
        if p and hasattr(p, 'geometry'):
            g = p.geometry()
            self.move(
                g.x() + (g.width()  - self.width())  // 2,
                g.y() + (g.height() - self.height()) // 2,
            )

    def _update_preview(self):
        fam = self.family_combo.currentFont().family()
        pt  = self.size_spin.value()
        f   = QFont(fam, pt)
        self.preview_lbl.setFont(f)

    def _schedule_preview(self, *_):
        """Called on every combo/spin change. Updates the small in-dialog
        preview label immediately (cheap), but debounces the expensive
        whole-app preview so rapid scrolling doesn't stack repaints."""
        self._update_preview()
        self._preview_timer.start()   # restart the 250ms countdown

    def _fire_preview(self):
        """Fires once, ~250ms after the user settles on a font. Applies it to
        the whole app for a live preview (persist=False via the connection in
        _open_font_settings)."""
        self.font_changed.emit(
            self.family_combo.currentFont().family(),
            self.size_spin.value()
        )

    def _on_reset(self):
        self.family_combo.blockSignals(True)
        self.size_spin.blockSignals(True)
        self.family_combo.setCurrentFont(QFont(DEFAULT_FONT_FAMILY))
        self.size_spin.setValue(DEFAULT_FONT_PT)
        self.family_combo.blockSignals(False)
        self.size_spin.blockSignals(False)
        self._update_preview()
        self.font_reset.emit()

    def _on_cancel(self):
        # Revert any live-applied preview back to the original values.
        self.font_changed.emit(self._orig_family, self._orig_pt)
        self.reject()

    def get_result(self):
        return (self.family_combo.currentFont().family(),
                self.size_spin.value())

# =============================================================================

class PanelWidthDialog(QDialog):
    """Sets the width of the right-hand tabs panel. Applies live via
    width_changed so the panel resizes as the slider moves."""
    width_changed = pyqtSignal(int)

    def __init__(self, current: int, parent=None):
        super().__init__(parent)
        self._orig = current
        self.setWindowTitle("Panel Width")
        self.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint, False)
        self.setModal(True)
        self.setFixedSize(SZ(420, 230))
        self.setStyleSheet(SS)

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 18)
        root.setSpacing(12)

        heading = QLabel("Tabs Panel Width")
        heading.setStyleSheet(
            f"font-size:15px;font-weight:bold;color:{TEXT_PRIMARY};"
            "background:transparent;"
        )
        root.addWidget(heading)

        sub = QLabel(
            "Adjust the width of the right-hand panel (Queue, Local CDG, "
            "History, Requests). The player area fills the rest."
        )
        sub.setStyleSheet(
            f"font-size:11px;color:{TEXT_SECONDARY};background:transparent;"
        )
        sub.setWordWrap(True)
        root.addWidget(sub)

        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet(f"color:{BORDER};")
        root.addWidget(sep)

        row = QHBoxLayout()
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(360, 900)
        self.slider.setValue(max(360, min(900, current)))
        self.slider.valueChanged.connect(self._on_slide)
        self.slider.sliderReleased.connect(self._on_slide_released)
        self.val_lbl = QLabel(f"{self.slider.value()} px")
        self.val_lbl.setFixedWidth(70)
        self.val_lbl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.val_lbl.setStyleSheet(f"color:{ACCENT2};background:transparent;")
        row.addWidget(self.slider, 1)
        row.addWidget(self.val_lbl)
        root.addLayout(row)

        root.addStretch()

        btn_sep = QFrame()
        btn_sep.setFrameShape(QFrame.Shape.HLine)
        btn_sep.setStyleSheet(f"color:{BORDER};")
        root.addWidget(btn_sep)

        btn_row = QHBoxLayout()
        reset_btn = QPushButton("Default (600)")
        reset_btn.setFixedHeight(34)
        reset_btn.clicked.connect(lambda: self.slider.setValue(600))
        btn_row.addWidget(reset_btn)
        btn_row.addStretch()

        cancel_btn = QPushButton("Cancel")
        cancel_btn.setFixedHeight(34)
        cancel_btn.setMinimumWidth(90)
        cancel_btn.clicked.connect(self._on_cancel)

        self.ok_btn = QPushButton("Save")
        self.ok_btn.setObjectName("accent")
        self.ok_btn.setFixedHeight(34)
        self.ok_btn.setMinimumWidth(90)
        self.ok_btn.clicked.connect(self.accept)

        btn_row.addWidget(cancel_btn)
        btn_row.addWidget(self.ok_btn)
        root.addLayout(btn_row)

    def showEvent(self, event):
        super().showEvent(event)
        p = self.parent()
        if p and hasattr(p, 'geometry'):
            g = p.geometry()
            self.move(
                g.x() + (g.width()  - self.width())  // 2,
                g.y() + (g.height() - self.height()) // 2,
            )

    def _on_slide(self, v):
        self.val_lbl.setText(f"{v} px")

    def _on_slide_released(self):
        self.width_changed.emit(self.slider.value())

    def _on_cancel(self):
        self.width_changed.emit(self._orig)   # revert live preview
        self.reject()

    def get_value(self) -> int:
        return self.slider.value()

# =============================================================================

class MissingFileDialog(QDialog):
    """
    Shown when a queued song's backing file cannot be found. The user can
    search their Local library (pre-filled with the song title) and pick a
    replacement track, skip (keep in queue), or remove it.

    After exec(), read:
      .choice       → 'locate' | 'skip' | 'remove'
      .chosen_entry → the selected library row dict (when choice == 'locate')
    """
    def __init__(self, title: str, missing_path: str, parent=None):
        super().__init__(parent)
        self.choice        = 'skip'
        self.chosen_entry  = None
        self._missing      = missing_path
        self._title        = title
        self._results      = []

        self.setWindowTitle("File Not Found")
        self.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint, False)
        self.setModal(True)
        self.setFixedSize(SZ(560, 460))
        self.setStyleSheet(SS)

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 18)
        root.setSpacing(10)

        heading = QLabel("Song File Not Found")
        heading.setStyleSheet(
            f"font-size:15px;font-weight:bold;color:{ACCENT2};"
            "background:transparent;"
        )
        root.addWidget(heading)

        name_lbl = QLabel(title)
        name_lbl.setStyleSheet(
            f"font-size:13px;font-weight:bold;color:{TEXT_PRIMARY};"
            "background:transparent;"
        )
        name_lbl.setWordWrap(True)
        root.addWidget(name_lbl)

        info = QLabel(
            "The file could not be found (a disconnected drive, or moved/"
            "renamed). Search your library below to pick a replacement, or "
            "skip / remove this song."
        )
        info.setStyleSheet(
            f"font-size:11px;color:{TEXT_SECONDARY};background:transparent;"
        )
        info.setWordWrap(True)
        root.addWidget(info)

        # ── Search row ────────────────────────────────────────────────────
        sr = QHBoxLayout()
        self.search_ed = QLineEdit()
        self.search_ed.setPlaceholderText("Search your library…")
        self.search_ed.setText(title)          # pre-fill with the song title
        self.search_ed.textChanged.connect(self._on_search)
        sr.addWidget(self.search_ed)
        root.addLayout(sr)

        # ── Results list ──────────────────────────────────────────────────
        self.results_list = QListWidget()
        self.results_list.setStyleSheet(
            "QListWidget::item{padding:6px 8px;border-bottom:1px solid #1e1e1e;}"
        )
        self.results_list.itemDoubleClicked.connect(
            lambda _it: self._on_locate()
        )
        root.addWidget(self.results_list, 1)

        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet(f"color:{BORDER};")
        root.addWidget(sep)

        # ── Buttons ───────────────────────────────────────────────────────
        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)

        remove_btn = QPushButton("Remove")
        remove_btn.setFixedHeight(34)
        remove_btn.clicked.connect(self._on_remove)

        skip_btn = QPushButton("Skip (Keep)")
        skip_btn.setFixedHeight(34)
        skip_btn.clicked.connect(self._on_skip)

        self.use_btn = QPushButton("Use Selected")
        self.use_btn.setObjectName("accent")
        self.use_btn.setFixedHeight(34)
        self.use_btn.clicked.connect(self._on_locate)

        btn_row.addWidget(remove_btn)
        btn_row.addStretch()
        btn_row.addWidget(skip_btn)
        btn_row.addWidget(self.use_btn)
        root.addLayout(btn_row)

        # Initial search using the pre-filled title.
        self._on_search(title)

    def showEvent(self, event):
        super().showEvent(event)
        p = self.parent()
        if p and hasattr(p, 'geometry'):
            g = p.geometry()
            self.move(
                g.x() + (g.width()  - self.width())  // 2,
                g.y() + (g.height() - self.height()) // 2,
            )

    def _on_search(self, text):
        self._results = _search_library_rows(text, limit=200)
        self.results_list.clear()
        for e in self._results:
            disc_t = (f"[{e['disc']}-{e['track']}] "
                      if e['disc'] and e['track'] else "")
            label = f"{disc_t}{e['artist']} — {e['title']}".strip(" —")
            item = QListWidgetItem(label)
            item.setData(Qt.ItemDataRole.UserRole, e)
            self.results_list.addItem(item)
        if self.results_list.count():
            self.results_list.setCurrentRow(0)

    def _on_locate(self):
        item = self.results_list.currentItem()
        if not item:
            return
        self.chosen_entry = item.data(Qt.ItemDataRole.UserRole)
        self.choice = 'locate'
        self.accept()

    def _on_skip(self):
        self.choice = 'skip'
        self.accept()

    def _on_remove(self):
        self.choice = 'remove'
        self.accept()

    def reject(self):
        # Window X / Esc behaves exactly like Skip — keep the song in the
        # queue, do not play, do not remove.
        self.choice = 'skip'
        super().reject()

    def closeEvent(self, e):
        # Window X — same as Skip: keep the song, do nothing.
        self.choice = 'skip'
        e.accept()

# =============================================================================
#  MAIN WINDOW
# =============================================================================
class OpenFileInsertWorker(QThread):
    done = pyqtSignal()
    def __init__(self_w, t, a, d, tr, pa, aud, folder):
        super().__init__()
        self_w._title=t; self_w._artist=a
        self_w._disc=d;  self_w._track=tr
        self_w._path=pa; self_w._audio=aud; self_w._folder=folder
    def run(self_w):
        try:
            con=get_db()
            con.execute(
                "INSERT OR IGNORE INTO songs "
                "(title,artist,disc,track,cdg_path,audio_path,folder) "
                "VALUES (?,?,?,?,?,?,?)",
                (self_w._title, self_w._artist,
                 self_w._disc, self_w._track,
                 self_w._path, self_w._audio, self_w._folder)
            )
            con.commit(); con.close()
        except Exception: pass
        self_w.done.emit()




# ── Icons: Font Awesome (V2.7) ───────────────────────────────────────────────
# Same icon family as the SongSlipDB website. Font Awesome Free 6 by
# Fonticons, Inc. (https://fontawesome.com) — icons CC BY 4.0, font SIL OFL 1.1.
# Only the glyphs this app uses are embedded below (about 12 KB), so no extra
# file needs to be bundled with the build.
_FA_FONT_B64 = (
    "AAEAAAAKAIAAAwAgT1MvMmF1WFEAAC1UAAAAYGNtYXCmKc1FAAAttAAAAZxnbHlmYeS0uwAAAKwAACq0aGVhZCupGN8AACwA"
    "AAAANmhoZWEETQJpAAAtMAAAACRobXR4coYA6gAALDgAAAD4bG9jYVL0SDoAACuAAAAAfm1heHAAVAeEAAArYAAAACBuYW1l"
    "HYc4cwAAL1AAAAGYcG9zdP/eABkAADDoAAAAIAABABD/8AGwAZAAMQAAATQnMTEmIyIHBhUVMSMxIgcGFRQXFjMzMRUxFBcW"
    "MzI3NjU1MTMxMjc2NTQnJiMjMTUBAAkJDg4JCZAOCQkJCQ6QCQkODgkJkA4JCQkJDpABcA4JCQkJDpAJCQ4OCQmQDgkJCQkO"
    "kAkJDg4JCZAAAQAA/8ACAAHDADIAAAEWFRUxETEGBwYHJicmJzY3NjcyFzUxBTEVMQYHBgcmJyYnNjc2NzIXNTE1MTY3JTE2"
    "FwHzDQEbGykpGxsBARsbKREP/wABGxspKRsbAQEbGykRDwEWAUAPDQG6ChBI/vgiFxYBARYXIiIXFgEFkk3QIhcWAQEWFyIi"
    "FxYBBZ1IFwhgBAkAAAIAAP/AAgABwAAcADcAACUGBxcxFhUUBwYjIicnMQYHJicmJzY3NjcWFxYXBzI3MTE2NzY1NCcmJyYj"
    "IgcGBwYVFBcWFxYzAaABJ38JCQoNDQp+NUZYOzsCAjs7WFg7OwLQJyEhFBMTFCEhJychIRQTExQhISfwRjV+Cg0NCgkJfycB"
    "Ajs7WFg7OwICOztYkBMTIiImJiIiExMTEyIiJiYiIhMTAAABAAD/4AIAAZkAJQAANxcnFxYzMjc3MTY3NTEmJyYnJgcGBwcx"
    "JzEmJyYHBgcGBxUxFhcwtLS0DBAQDLQvAQEhITQjISAZDAwZICEjNCEhAQEvlKmpqQsLqSxBBjYmJwoFCgoZDAwZCgoFCicm"
    "NgZBLAABABT/uwIsAcAAJwAAASYnBgcHMQcxBgcGFxcxBzEGFxY3NzEXMRY3NicnMTcxNicmJycxJwE9CRQTCkCQEwYGDmgZ"
    "Ag8QEoCBERAQAxhoDQUHE5BAAa4RAQERhBYDEhMOZ5ITDAsJREQJCwwTkmcOExIDFoQAAgAA/8ABwAHAABoAMAAANzI3MTE2"
    "NzY1NCcmJyYjIgcGBwYVFBcWFxYzBwYHMTEGBxQXFjMhMTI3NjUmJyYnI+AjHR0SERESHR0jIx0dEhEREh0dIy5LMzICCQgN"
    "AYQNCAkCMjNLXMARER4eIiIeHhEREREeHiIiHh4RETACMjNLDQgJCQgNSzMyAgAJAAD/4AIAAaAAGQArADsATQBdAG8AfwCZ"
    "ALMAABM2NzExNjchMRYXFhcRMQYHBgchMSYnJicRExU1FRYXMzE2NzUxJicjMQYHJQYHFTEWFzMxNjc1MSYnIyUVNRUWFzMx"
    "Njc1MSYnIzEGByUGBxUxFhczMTY3NTEmJyMlFTUVFhczMTY3NTEmJyMxBgclBgcVMRYXMzE2NzUxJicjBRU1FRQXFjMzMTI3"
    "NjU1MTQnJiMjMSIHBhUXIgcxMQYVFTEUFxYzMzEyNzY1NTE0JyYjIwABEhIbAYAbEhIBARISG/6AGxISATABDyAPAQEPIA8B"
    "AXAPAQEPIA8BAQ8g/pABDyAPAQEPIA8BAXAPAQEPIA8BAQ8g/pABDyAPAQEPIA8BAXAPAQEPIA8BAQ8g/wAJCQ6ADgkJCQkO"
    "gA4JCSAOCQkJCQ6ADgkJCQkOgAFgGxISAQESEhv+wBsSEgEBEhIbAUD+8CAgIA8BAQ8gDwEBDxABDyAPAQEPIA8BcCAgIA8B"
    "AQ8gDwEBDxABDyAPAQEPIA8BcCAgIA8BAQ8gDwEBDxABDyAPAQEPIA8BIEBAQA4JCQkJDkAOCQkJCQ6gCQkOQA4JCQkJDkAO"
    "CQkAAQAAACABwAFgAB4AAAEWFTExFAcBMQYjIicnMSY1NDc2MzIXFzE3MTYzMhcBtwkJ/wAKDQ0KgAkJCg0NCmnpCg0NCgFX"
    "Cg0NCv8ACQmACg0NCgkJauoJCQAAAQAgACABYAFgADEAAAE2NTExNCcmIyIHBzEnMSYjIgcGFRQXFzEHMQYVFBcWMzI3NzEX"
    "MRYzMjc2NTQnJzE3AVcJCQoNDQppaQoNDQoJCWpqCQkKDQ0KaWkKDQ0KCQlqagEpCg0NCgkJamoJCQoNDQppaQoNDQoJCWpq"
    "CQkKDQ0KaWkAAgAM/8AB9AHAAGAAbQAAARYHBzEWFRQHFzEWBwYHBzEGBwYnJzEGBwcxBgcGIyInJicnMSYnBzEGJyYnJzEm"
    "JyY3NzEmNTQ3JzEmNzY3NzE2NzYXFzE2NzcxNjc2MzIXFhcXMRYXNzE2FxYXFzEWFwc2NzYnJicGBwYXFhcB8AQKLAICLAoE"
    "BwkFCgwKDjgUGAwEDxQWFhUOBAwYFDgOCg0JBQkHBAosAgIsCgQHCQUJDQoOOBQYDAQPFBYWFQ4EDBgUOA4KDQoECQfwLRgW"
    "FhgtLRgWFhgtARkOCigMDQ0MKAoOEhEIEA8LBBIQCToOAwQEAw46CRASBAsPEAgREQ8KJw0NDQwoCg4SEQgQDwsEEhAKOQ4D"
    "BAQDDjkKEBIECw8QCBESqQEnKCgnAQEnKCgnAQADAAD/wAIAAcAAKQBNAFYAAAE0JzExJiMiBwYVFTEnMSYjIgcGFRQXFzEW"
    "MzI3NzE2NTQnJiMiBwcxNQMGBzExBgcVMRYXFhchMTY3Njc1MSYnJicjMQcxBiMiJycxIwUWFwYHJic2NwEgCQkODgkJSQoN"
    "DQoJCYAKDQ0KgAkJCg0NCkngGxISAQESEhsBgBsSEgEBEhIbZS4UGRoTLWYBcBYCAhYWAgIWAaAOCQkJCQ7zSgkJCg0NCoAJ"
    "CYAKDQ0KCQlK8/7AARISGyAbEhIBARISGyAbEhIBLRMTLTgCFhYCAhYWAgAAAgAQ/9kB8AGnADwAfwAANzY3NjMyFxcxIzEi"
    "BwYVFBcWMzMxMDEwMTExMjc2NTUxNCcmIyIHBhUVMScxJicmBwYHBgcGFxYXFjc2NwcGBwYHFAcUFRUxFBcWMzI3NjU1MRcx"
    "MDEWFxY3Njc2NzYnJicmBwYHBgcGIyInMTEnMTMxMjc2NTQnJiMjMSIjBiNpDBoxQEAxESIOCQkJCQ5wDgkJCQkODgkJEiw5"
    "OTk5LCUQBAUGDA0MCwVCCAYGAgEJCQ4OCQkSLDk5OTksJRAEBQYMDQwLBQwaMUBAMREiDgkJCQkOcAICAwL1IhovLxEJCQ4O"
    "CQkJCQ5wDgkJCQkOIxEsDw4ODywlLg0MCwUEBQYMVgMGBggBAgMCcA4JCQkJDiMRLA8ODg8sJS4NDAsFBAUGDCEbLy8RCQkO"
    "DgkJAQAEAAD/1AKAAawAGgAxAEIAXwAAARYXMTEWFwYHBgcGJyY3Njc2NTQnJicmNzYXBxYXMTEWFRQHBgcGJyY3NjcmJyY3"
    "NhcHFhcGBwYnJjc2NyYnJjc2FycWFxExBgcGJycxIzEmJyYnNTE2NzY3MzE3MTYXAhYxHBwBARwcMRMPDA8pGBgYGCkPDA8T"
    "PSETExMTIRIQDBAzAgIzEAwQEjwhAgIhEw8MDxEBAREPDA8TcBIBARITD4dEGxISAQESEhtEhw8TAZ8oOTpERDo5KQwQEhAh"
    "MDA5OTAwIRASEAxLGyYnLS0nJhsMDxMPKkZGKg8TDwxLGy8vHAwQEhAOFxcOEBIQDJIJFP6AFAkIDXgBEhIbQBsSEgF4DQgA"
    "AAkAAP/gAcABoAAZACIAPABFAF8AaACOAJcAoAAAEzY3MTE2NzMxFhcWFxUxBgcGByMxJicmJzUXFTUVMzE1MSMHNjcxMTY3"
    "MzEWFxYXFTEGBwYHIzEmJyYnNRcVNRUzMTUxIxMzIzMWFxYXFTEGBwYHIzEmJyYnNTE2NzY3FyMzIxUxMzE1BzY3MzEWFxYX"
    "MzE2NzY3FhcVMQYHIzEmJyYnBgcVMQYHIzEmJzUXJic2NxYXBgczJic2NxYXBgcAAQ0OFGAUDg0BAQ0OFGAUDg0BQEBAQAEN"
    "DhRgFA4NAQENDhRgFA4NAUBAQPBgYGAUDg0BAQ0OFGAUDg0BAQ0OFFBAQEBAgAEPQA8BAQ8gDwEBDw8BAQ9ADwEBDw8BAQ8g"
    "DwFwDwEBDw8BAQ9ADwEBDw8BAQ8BcBQODQEBDQ4UYBQODQEBDQ4UYBBAQEBA8BQODQEBDQ4UYBQODQEBDQ4UYBBAQEBAAUAB"
    "DQ4UYBQODQEBDQ4UYBQODQFAQEDQDwEBDw8BAQ8PAQEPYA8BAQ8PAQEPQA8BAQ+gsAEPDwEBDw8BAQ8PAQEPDwEAAAIAAP/g"
    "AcABoAA5AEAAABMmJwYHAzEjMSIHBhUUFxYzMzEyNzY1NCcmIyMxNzEzMRcxIzEiBwYVFBcWMzMxMjc2NTQnJiMjMQMXIzMj"
    "NzEX/gkVFQmIGg4JCQkJDmAOCQkJCQ4CEqASAg4JCQkJDmAOCQkJCQ4aiBpwcHA4OAGLFAEBFP6VCQkODgkJCQkODgkJMDAJ"
    "CQ4OCQkJCQ4OCQkBa/uVlQAGABD/8AIAAZAADwAlADsAUQBjAHMAABMGBxUxFhczMTY3NTEmJyMXIgcxMQYVFBcWMyExMjc2"
    "NTQnJiMhFSIHMTEGFRQXFjMhMTI3NjU0JyYjIRUiBzExBhUUFxYzITEyNzY1NCcmIyEnFTUVFhczMTY3NTEmJyMxBgcXBgcV"
    "MRYXMzE2NzUxJicjKBYCAhYwFgICFjCYDgkJCQkOASAOCQkJCQ7+4A4JCQkJDgEgDgkJCQkO/uAOCQkJCQ4BIA4JCQkJDv7g"
    "sAIWMBYCAhYwFgIYFgICFjAWAgIWMAGQAhYwFgICFjAWAhAJCQ4OCQkJCQ4OCQmgCQkODgkJCQkODgkJoAkJDg4JCQkJDg4J"
    "CZgwMDAWAgIWMBYCAhaIAhYwFgICFjAWAgAAAwAA/+ACAAGgABkAMwBAAAATNjcxMTY3ITEWFxYXETEGBwYHITEmJyYnEQUm"
    "IyIHBzEnMSYjIgcHMQYXFhczMzI3NicnJzY3NicmJwYHBhcWFwABEhIbAYAbEhIBARISG/6AGxISAQFECAwNB1caCAsLCEAI"
    "BQcPYPAOBwYHeNQbDwwMDxsbDwwMDxsBYBsSEgEBEhIb/sAbEhIBARISGwFAawsLfyEJCVAMDQ0BDQ0LsAsBFxgYFwEBFxgY"
    "FwEAAQAA//sBQAGFACcAACUWNzY3ETEmJyYHBzEHMTUxNCcmIyIHBhURMRQXFjMyNzY1NTEXMRcBDA8TEQEBERMPwAwJCQ4O"
    "CQkJCQ4OCQkMwAcMCAkUAUAUCQgMoAqRDgkJCQkO/sAOCQkJCQ6RCqAAAAEAAP/ZAYABpwARAAATJgcGBxExFhcWNyUxNjcm"
    "JyVJGBgYAQEYGBgBIBYBARb+4AGZDg0OHP6gHA4NDrAOGxoPsAAAAgAAAAABQAGAABkAMwAAEwYHMTEGBxExFhcWFzMxNjc2"
    "NxExJicmJyMzBgcxMQYHETEWFxYXMzE2NzY3ETEmJyYnIzAUDg0BAQ0OFCAUDg0BAQ0OFCDAFA4NAQENDhQgFA4NAQENDhQg"
    "AYABDQ4U/uAUDg0BAQ0OFAEgFA4NAQENDhT+4BQODQEBDQ4UASAUDg0BAAEAAAAAAYABgAAZAAATNjcxMTY3ITEWFxYXETEG"
    "BwYHITEmJyYnEQABEhIbAQAbEhIBARISG/8AGxISAQFAGxISAQESEhv/ABsSEgEBEhIbAQAAAAEAAP/7AUABhQAnAAA3Bicm"
    "JxExNjc2FxcxFzE1MTQ3NjMyFxYVETEUBwYjIicmNTUxBzEHNRATEQEBERMQwAsJCQ4OCQkJCQ4OCQkLwAcMCAkUAUAUCQgM"
    "oAqRDgkJCQkO/sAOCQkJCQ6RCqAAAQAA/+ABAAGgAB0AADcGFTExFBcXMRYzMjc2NTQnJzE3MTY1NCcmIyIHBwkJCcAKDQ0K"
    "CQmqqgkJCg0NCsDXCg0NCsAJCQoNDQqpqQoNDQoJCcAAAQBA/+ABQAGgAB0AACUWFTExFAcHMQYjIicmNTQ3NzEnMSY1NDc2"
    "MzIXFwE3CQnACg0NCgkJqqoJCQoNDQrA1woNDQrACQkKDQ0KqakKDQ0KCQnAAAACAAD/wAIAAcAAGgAuAAAFNjcxMTY3NjU0"
    "JyYnJicGBwYHBhUUFxYXFhcTBzcHBicnMSY3NhcXMTcxNhcWBwEARjo6JCIiJDo6RkY6OiQiIiQ6OkZxgICAERFADg4RES9v"
    "EREODkABISI8PUNDPTwiIQEBISI8PUNDPTwiIQEBL4CAgA4OQBERDg4vbw4OEREAAAEAAP/gAYABoAApAAATJiMxMSIHBzEG"
    "FRQXFjMyNzcxETEUFxYzMjc2NRExFzEWMzI3NjU0JyfXCg0NCqAJCQoNDQppCQkODgkJaQoNDQoJCaABlwkJoAoNDQoJCWr+"
    "zQ4JCQkJDgEzagkJCg0NCqAAAAEAAP/gAYABoAApAAAXFjMxMTI3NzE2NTQnJiMiBwcxETE0JyYjIgcGFRExJzEmIyIHBhUU"
    "FxepCg0NCqAJCQoNDQppCQkODgkJaQoNDQoJCaAXCQmgCg0NCgkJagEzDgkJCQkO/s1qCQkKDQ0KoAAEAAD/4AHAAaAAHQA7"
    "AFkAdwAAEyIHMTEGFRUxFBcWMzI3NjU1MTMxMjc2NTQnJiMjEzQnMTEmIyIHBhUVMRQXFjMzMTI3NjU0JyYjIzE1ASIHMTEG"
    "FRQXFjMzMRUxFBcWMzI3NjU1MTQnJiMjEzQnMTEmIyIHBhUVMSMxIgcGFRQXFjMzMTI3NjU1IA4JCQkJDg4JCUAOCQkJCQ5g"
    "IAkJDg4JCQkJDmAOCQkJCQ5AAQAOCQkJCQ5ACQkODgkJCQkOYIAJCQ4OCQlADgkJCQkOYA4JCQGgCQkOYA4JCQkJDkAJCQ4O"
    "CQn+wA4JCQkJDmAOCQkJCQ4OCQlAAUAJCQ4OCQlADgkJCQkOYA4JCf7ADgkJCQkOQAkJDg4JCQkJDmAAAAP/+//gAgUBoAAS"
    "AB8AMgAAARYXEzEWBwYHITEmJyY3EzE2NxUGBxUxFhc2NzUxJicXNCcxMSYjIgcGFRQXFjMyNzY1AQAXDNgKCgwX/lAXDAoK"
    "2QwWFgICFhYCAhYgCQkODgkJCQkODgkJAaABE/6QFBQTAQETFBQBcBMBgAIWcBYCAhZwFgLgDgkJCQkODgkJCQkOAAMAAP/b"
    "AgABpQAiADkAaQAAATYXFzEWFRQHBzEGJyYnNTEjMSIHBzEnMTcxNjczMTUxNjcHFycXBzEGByMxIicmNTQ3NjMzMTI3NwUG"
    "JyYnNTEjMSYnJzEmIyMxIicmNTQ3NjMzMRYXFzEWMzMxNTE2NzYXFzEWFRQHBwGUExBACQlAEBMTASAQCiooHx4vIAET8Cgo"
    "KB8eL0AOCQkJCQ5AEAoqARMQExMBIDAdmQoQQA4JCQkJDkAvHpkKECABExMQQAkJQAGeBw5ACg0NCkAOCAgVIA04NSolASAV"
    "Cfk1NTUqJQEJCQ4OCQkNOLwOBwkVIAElzQ0JCQ4OCQkBJc0NIBUJBw5ACg0NCkAAAAH//v/gAgABoAA+AAAlBgcxMQYHMTEG"
    "ByInBgcGByInJjcwMTAxMDEwMTAxMDEwMTAxNTEwMTA3Njc2NzY3Jic2NzY3NjcWFxYXFhcCAAEiIjo5SDgwEyMmLAoFAwcB"
    "AgMHCBEFLwEBIiI6OUhIOToiIgHQOi8vHBsBEg4REQIKCgcBAQIEBw4aJTRFOi8vHBsBARscLy86AAABAAD/4AIAAaAAIQAA"
    "FyEhITY3NjcRMSYnJicjMSInJzEmJyMxBgcGBxExFhcWF0ABgP6AAYAbEhIBARISG6AQChMTIIAbEhIBARISGyABEhIbAQAb"
    "EhIBDRkZAQESEhv+wBsSEgEAAAL//P/gAkQBoAAdADEAADcHNwcRMTY3NjczMTIXFzEWMzMxFhcWFxUxITEGBxc2NyExFhcW"
    "BwcxBgchMSYnJjc3WVlZWQESEht2GhMaExt1GxISAf6wJBMbChIBkBIKCAhwChL+cBIKCAhw4JiYmAEYGxISARMaEwESEhsg"
    "AR8QDwEBDxAQwA8BAQ8QEMAAAAIAAP/AAgABwAAsADkAACU2NzExNjcmJyYnBgcGBxQXBzEGFRUxFhczMTY3NTEzMTY3NTEz"
    "MTI3NzEWMxMWFxYHBgcmJyY3NjcBUEsxMgICMjFLSzEyAgihBwIWUBYCKBYCKAoHIRocKBcMCgoMFxcMCgoMF2ACMjFLSzEy"
    "AgIyMUscGqEHClAWAgIWKAIWKAchCAEAARMUFBMBARMUFBMBAAL//f/AAYMBwAAuAD0AABM0NzExNjMhMTIXFhUUBwYjIzEX"
    "MRYXFzEWBwYjITEiJyY3NzE2NzcxIzEiJyY1EzMjMxUxFAcGIyInJjU1IAkJDgEADgkJCQkOHQs5FgEFCQoQ/sAQCgkFARY5"
    "DB4OCQmAQEBACQkODgkJAaAOCQkJCQ4OCQmUH0ADDw4NDQ4PA0AflAkJDv6gYA4JCQkJDmAAAAIAAP/AAgABxQA7AE8AAAEm"
    "JyYHBzEGBwYjIyMGBwYHFTEWFxYXFTEUFxYzMzEyNzY1NTEzMTIXFhcXMRY3Njc1MTY3NjU0JyYnNQcVNRUVMSYnJiMjMTUx"
    "MzEyNzY3AeABExMQKyUuLzMJgBsSEgEBEhIbCQkOQA4JCQkzLy4lKxATEwEOCQkJCQ5ALTc3PAkJPDc3LQGgFQkHDiwkFBMB"
    "EhIbYBsSEgGADgkJCQkOgBQTJCwOBwkVlAcQEBUVEBEGlE2Dg4ODKBUWYBYVKAAJAAD/vwIAAcEADAAaACQANAA+AEwAWwBj"
    "AG0AACUUByMxJjU0NzMxFhU3MyMzFhUUByMxNjU0JzcjMyMmJxYXFhcjIzMjNjc2NzYXNhcWFxYXIyMzIzY3NjcGBwczIzMG"
    "FRQXIzEmNTQ3FyYnMzEGBwYHBicGJyYnJxYXJicmJzMhBgcxMQYHNjczAWADugMDugMde3t7CAh7AwNwdHR0ECg8LSwXlbCw"
    "sAkSEBERCwsRERASCdF0dHQXLC08KBB/e3t7AwN7CAi7EgmwCRIQERELCxEREDwQKDwtLBd0AWYXLC07JxB1wCEfHyEhHx8h"
    "QB8hIR8fISEfIGI2EScoODcoIxAPAQEPECMoNzgoJxE2YiAfISEfHyEhH/8oNzcoIxAPAQEPECNfYjYRJyg4OCgnETZiAAAC"
    "AAD/wAIAAcAANAA9AAAlNjcxMTY3NCcmJyYHBzEGIyMxJic1MTQ3NzE2JyYnJiMGBwYHFBcHMQYVFhcWFzI3NzEWMwUWFwYH"
    "Jic2NwFgRC0tAgYDCAcGTQUHOQ8BBU0FAQIIFRdELS0CCrYUARMTHRwUthkd/vAWAgIWFgICFoACLS1EFxUIAgEGTAUBDzkH"
    "BU0GBwgDBgItLUQdGrUUHB0TEwEUtQlYAhYWAgIWFgIAAQAA/+ACgAGgACgAADcWFzExFhchMTY3NjcmJyYnNjUmJyYnIgcm"
    "JyYnBgcGBxQVMDEGBwYHAAIoKT0BcDYlJAEBHB0sBgEbGykeFxYkJC1ELS0CKxoaAXA9KSgCASQlNi8iIwkREikbGwEQJBYV"
    "AQItLUQEBBAkJDAAAAMAAP/gAcABoAAbADUAQgAAEwYHMTEGBxExFhcWFyExNjc2NzUxNCcnMSYjIxU0NzExNjMzMTIXFhUV"
    "MRQHBiMjMSInJjU1FxYXFgcGByYnJjc2N0AbEhIBARISGwFAGxISARNNExrzCQkOwA4JCQkJDsAOCQmgJBMSEhMkJBMSEhMk"
    "AaABEhIb/sAbEhIBARISG/MaE00TYA4JCQkJDkAOCQkJCQ5AoAEfICAfAQEfICAfAQAAAQAA/+ABwAGgABkAABM2NzExNjch"
    "MRYXFhcRMQYHBgchMSYnJicRAAESEhsBQBsSEgEBEhIb/sAbEhIBAWAbEhIBARISG/7AGxISAQESEhsBQAAAAv/7/8ABxQHA"
    "ACwANwAAEyIHMTEGFRUxBgcGBxUxBgcHMQYXFhchMTY3NicnMSYnNTEmJyYnNTE0JyYjEzY1IyMUFxYzMjfgDgkJOCMkAQEv"
    "CA0ICRQBgBQJCA0HMAEBJCM4CQkOLRNAQBMTGhoTAcAJCQ4TDCsrOxNINwkPExIBARITDwk2SRM7KysMEw4JCf4TExoaExMT"
    "AAEAAP/AAgABwAAaAAAFNjcxMTY3NjU0JyYnJicGBwYHBhUUFxYXFhcBAEY6OiQiIiQ6OkZGOjokIiIkOjpGQAEhIjw9Q0M9"
    "PCIhAQEhIjw9Q0M9PCIhAQACABD/wAFwAcAAFgBIAAATBgcxMQYHFTEWFxYXNjc2NzUxJicmJwcmJwYHFTEWFxYXFTEjMQYH"
    "FhczMzY3JicjMTUxNjc2NzUxJicGBxUxBgcGByYnJic1wCkbGwEBGxspKRsbAQEbGymAAhYWAgErKkIwFgICFkhIFgICFjBC"
    "KisBAhYWAgEkJTY2JSQBAcABGxspoCkbGwEBGxspoCkbGwHYFgICFihEMDAKIgIWFgICFhYCIgowMEQoFgICFig2JSQBASQl"
    "NigAAgAA/8ACAAHAABoALQAANzY3MTE2NzYzMhcWFxYXBgcGBwYjIicmJyYnNwYVFTEUFxY3NzE2NTQnJzEmBwABISI8PUND"
    "PTwiIQEBISI8PUNDPTwiIQG8DAwNDJALC5AMDcBGOjokIiIkOjpGRjo6JCIiJDo6Rm0HDrAOBwYHWAcNDQhYBgYAAAIAAP/g"
    "AcABoAAZAC0AABMGBzExBgcRMRYXFhchMTY3NjcRMSYnJichBQc3BwYnJzEmNzYXFzE3MTYXFgdAGxISAQESEhsBQBsSEgEB"
    "EhIb/sABEYCAgBERQA4OEREvbxERDg4BoAESEhv+wBsSEgEBEhIbAUAbEhIBsYCAgA4OQBERDg4vbw4OEREABwAA/8ABgAHA"
    "AB0AJAAxAD4ASwBhAG0AABMGBzExBgcRMRYXFhchMTY3NjcRMSMxIicmNTUxIzMVNRUzMScHNjczMRYXBgcjMSYnFTY3MzEW"
    "FwYHIzEmJxU2NzMxFhcGByMxJicHNjczMRYXFzEWFQYHBgcmJyYnNDc3FwYHFhczMTY3JicjQBsSEgEBEhIbAQAbEhIBgA4J"
    "CaDAgICgAQ8gDwEBDyAPAQEPIA8BAQ8gDwEBDyAPAQEPIA8BBgcYDhgHGAIBEhIbGxISAQIXFw8BAQ8gDwEBDyABwAESEhv+"
    "gBsSEgEBEhIbASAJCQ6AgICAgDAPAQEPDwEBD0APAQEPDwEBD0APAQEPDwEBD0gXAQEXWAgIGxISAQESEhsICFhYAQ8PAQEP"
    "DwEAAgAA/+ABwAGgAB0ALAAAEwYHMTEGBxExFhcWFzMxNTE2NzY3MzE1MSYnJichASMzIwYHFTEVMTcxNzE3QBsSEgEBEhIb"
    "4AENDhRwARISG/7AAYAtLXAPASBAIAGgARISG/7AGxISAXAUDg0B4BsSEgH+wAEPQy0gQCAAAAMAAP/AAYABwAA9AEsAVQAA"
    "EyIHMTEGFRQXFjMVMRYXFzEHMQYHFTEiBwYVFBcWMzMhMjc2NTQnJiM1MSYnJzE3MTY3NTEyNzY1NCcmIyMHNRU1MzEVMRQH"
    "IzEmNRM2NzcxFzEWFyMgDgkJCQkOAS5ERC4BDgkJCQkOIAEgDgkJCQkOAS5ERC4BDgkJCQkOIODAEKAQEAUHREQHBaABwAkJ"
    "Dg4JCQtCL0REL0ILCQkODgkJCQkODgkJC0IvREQvQgsJCQ4OCQlLCwsLCx0YGB3+ywgHREQHCAAAAwAA/8ACgAHAAAgAIgA4"
    "AAATERERITERMSEjNjcxMTY3ITEWFxYXETEGBwYHITEmJyYnERMhISEyFxYVFAcGIyExIicmNTQ3NjNAAgD+AEABEhIbAgAb"
    "EhIBARISG/4AGxISAYABgP6AAYAOCQkJCQ7+gA4JCQkJDgGA/uABIP7gASAbEhIBARISG/7gGxISAQESEhsBIP6ACQkODgkJ"
    "CQkODgkJAAEAEP/ZAecBpwA6AAA3IzMjJic1MTY3NhcXMTY3NhcWFxYXFgcGBwYHBicmJyY1NDc2MzIXFjMyNzY1NCcmIyIH"
    "FzEWBwYHIzEJCQkWAgEODgwqLDk5ODksLA8ODg8sLDk5OTksCgoJDQ0KMUBAMS8vMT9AMSkLBgYQd+ACFoAQBgYLKiwODg4P"
    "LCw5OTk5LCwPDg4PLAkNDQoJCS8vMUBAMS8uKQwODgEABQAA/8ABwAHAAB8AMAA9AEoAVwAAEzY3MzEWFxcxMzEyFxYVFAcG"
    "IyExIicmNTQ3NjMzMTcHISEhETEGBwYHITEmJyYnERcGBxUxFhc2NzUxJiczBgcVMRYXNjc1MSYnMwYHFTEWFzY3NTEmJ4cJ"
    "FHgUCQdgDgkJCQkO/oAOCQkJCQ5gB2cBgP6AAYABEhIb/wAbEhIBYA8BAQ8PAQEPYA8BAQ8PAQEPYA8BAQ8PAQEPAa4RAQER"
    "DgkJDg4JCQkJDg4JCQ5u/sAbEhIBARISGwFAQAEP4A8BAQ/gDwEBD+APAQEP4A8BAQ/gDwEBD+APAQACABD/wAGwAcAANwBF"
    "AAATIgcxMQYVFBcWMzMxFTEGBwYHFhcWFzY3NjcmJzcxNjU0JyYjIgcHMSYnNTEzMTI3NjU0JyYjIxcVNRUGByYnNTE2NxYX"
    "sA4JCQkJDhBMMTECAjs7WFg7OwIBIBgJCQoNDQoVKzkQDgkJCQkOMBgCFhYCAhYWAgHACQkODgkJIg44OFBYOzsCAjs7WEAx"
    "GAoNDQoJCRYjCiIJCQ4OCQnAgICAFgICFoAWAgIWAAL//f+9Af8BvwARACQAAAEHNwcXMTcxNjU0JycxJiMiBwcHNwcGBwcx"
    "BhcWNzcxNjc3MScBazExMYIxEhIoExoZFEfp6ekQByMECgoOeBUQ6oIBrTExMYIxExoZFCgSEkfq6uoPFngOCgoEIwcP6oIA"
    "AAEAAAA8AgABRAArAAAlNjU0JycxJgcGBxUxIzE1MSYnJgcHMQYVFBcXMRY3Njc1MTMxFTEWFxY3NwH4CAhwCw8NAcABDQ8L"
    "cAgIcAsPDQHAAQ0PC3CuCAoKCGgKBgcPODgPBwYKaAgKCghoCgYHDzg4DwcGCmgAAAIAAP/BAYABwAAcACkAABc2NzExNjcx"
    "MTY3JicmJwYHBgcWFxYXFhcWMzI3AxYXFgcGByYnJjc2N9gbJycfHgICNjZSUjY2AgIeHycnGwoODgoYJBMSEhMkJBMSEhMk"
    "MyE4Nzs7LVI2NgICNjZSLTs7NzghDAwBcwEfICAfAQEfICAfAQAABQAA/8ACQAHDABgAMQBKAGMAfAAAEwYVFBcWBwYHBicm"
    "JyY1NDc2NzYXFhcWByUWFRQHBgcGJyYnJjc2NTQnJjc2NzYXFhcHBgcRMRQHBiMiJyY1ETEmJzY3NjcWFxYXJwYVFBcWBwYH"
    "BicmJyY1NDc2NzYXFhcWByUWFRQHBgcGJyYnJjc2NTQnJjc2NzYXFhdQEBAFBQUMDQwMBRUVBQwMDQwFBQUB2xUVBQwMDQwF"
    "BQUQEAUFBQwNDAwFywIeCQkODgkJHgIBEhIbGxISAbULCwUFBQwNCwwGEBAGDAwMDAUFBQElEBAGDAwMDAUFBQsLBQUFDA0L"
    "DAYBlCctLScNCwwGBQUGDDI6OjIMBQUEBgsMDRgyOjoyDAUFBAYLDA0nLS0nDQsMBgUFBgxsJRL+1w4JCQkJDgEpEiUbEhIB"
    "ARISGzMXHBwXDQwMBQUEBQwkKSkkDAUEBQUMDA0aJCkpJAwFBAUFDAwNFxwcFw0MDAUFBAUMAAIAAP/AAkABwAAfAD0AAAE2"
    "NTExNCcmIyIHBzEnMSYjBgcVMRcxMzE2NzQnJzE3AycXJyYHBzEGBxY3NzE2FxYHBzEGFRYXMzE2NzYnAjcJCQoNDQrAIgcJ"
    "FQJsHRUCByLA4nZ2dkMxCCIBAgszBAIDA38HAhStPSsvBQGJCg0NCgkJwCIHAhUdbAIVCQciwP7WdnZ2BS8IIzEMBBkCAwQD"
    "cQcKFAIBKjFDAAADAAD/wAJHAcAAJwBAAEcAABM2NzExNjczMRUxFBcWMzMxFTEjMQYHFhczMRUxBgcGByExJicmJxEBNRU1"
    "MzEnMSY3NhcXMRYHBzEGJyY3NzEjNSMzIzUxFwABEhIboAkJDoCoFgICFqgBEhIb/wAbEhIBAYBuJw4OERFQDg5QEREODidu"
    "gICAgAGAGxISAYAOCQmAAhYWAnAbEhIBARISGwGA/vAwMDAnEREODlAREVAODhERJ9CAgAADAAD/wAIAAcAANQBAAEcAABM2"
    "NzExNjczMRUxFBcWMzMxETEGBwYHITEmJyYnNTEzMQcxBhcWNzcxNicnMSYHBhcXMSMxNRUVNRUjMSYnNjczJSMzIzUxF4AB"
    "EhIboAkJDoABEhIb/wAbEhIBricODhERUA4OUBERDg4nrmgWAgIWaAGAgICAgAGAGxISAYAOCQn+4BsSEgEBEhIbcCcREQ4O"
    "UBERUA4OEREn4OAwMDACFhYCoICAAAADACD/uwIgAcUAEwAsAEYAAAE2FxcxFhcGBwcxBicnMSYnNjc3FxcnFxYXBgcHMQYn"
    "JzEmJzY3NzEXMRY3Nwc3BzcXMRYXBgcHMQYnJzEmJzY3NzEXMRY3AQkXGNoNAQEN2xcY2g0BAQ3b1DU1NQ0BAQ3bFxjaDQEB"
    "DTWYJSWYmJiYmDUNAQEN2xcY2g0BAQ01mCUlAbsKCmUHDw8HZQoKZQcPDwdlzRgYGAcPDwdlCgplBw8PBxhGEBBGxkZGRhgH"
    "Dw8HZQoKZQcPDwcYRhAQAAABAAAAPgeDABUAAAAAAAEAAAAAAAAAAAAAAAAAAAAAAAAAAAA+AIgA2wEUAU8BlQJ7AqgC6gOE"
    "A/gEmAUmBfsGTgbjB0MHewedB+cIEQhICHIInQjmCR8JVwnoCjMKugsHCzsLgwvUDCUMjQ0pDYINwA4bDkUOkg6+DyMPZw+t"
    "EEMQgRDuEUERlhIPEm0SphLiEyUT4RQ3FJQU8RVaAAAAAQAAAwcFAKw75wVfDzz1AAsCAAAAAADjgmmxAAAAAOOCabH/9P+1"
    "AosBywAAAAgAAgAAAAAAAAGAAAABwAAQAgAAAAIAAAACAAAAAkAAFAHAAAACAAAAAcAAAAGAACACAAAMAgAAAAIAABACgAAA"
    "AcAAAAHAAAACAAAQAgAAAAFAAAABgAAAAUAAAAGAAAABQAAAAUAAAAFAAEACAAAAAYAAAAGAAAABwAAAAgD/+wIAAAACAP/+"
    "AgAAAAJA//wCAAAAAYD//QIAAAACAAAAAgAAAAKAAAABwAAAAcAAAAHA//sCAAAAAYAAEAIAAAABwAAAAYAAAAHAAAABgAAA"
    "AoAAAAIAABABwAAAAcAAEAIA//0CAAAAAYAAAAJAAAACQAAAAkAAAAIAAAACQAAgAAEAAAHL/7UAAAKA//T/9QKLAAEAAAAA"
    "AAAAAAAAAAAAAAA+AAQCAwOEAAUAAAFMAWYAAABHAUwBZgAAAPUAGQCEAAACAAkDAAAAAAAAAAAAARAAAAAAAAAAAAAAAEFX"
    "U00AgAAr9f0By/+1AAABywBLAAAAAQAAAAABQQGvAAAAIAAAAAAAAgAAAAMAAAAUAAMAAQAAABQABAGIAAAAXgBAAAUAHgAr"
    "8ALwBfAI8A3wE/AZ8CHwKfAx8DrwPvBI8E3wUfBU8FjwY/Bl8HHwdfB88ITwjfCh8K3wwvDI8PPxEfEw8UTxSvHG8knyUvJs"
    "8ury7fLy8wTzN/PF9Rr1b/X9//8AAAAr8AHwBPAH8AzwE/AZ8CHwKPAx8DrwPvBI8EvwUfBT8FjwYvBl8HHwdPB78ITwjfCh"
    "8KzwwvDH8PPxEfEw8UTxSvHG8knyUvJs8ury7fLy8wTzN/PF9Rn1bvX9////1hABEAAP/w/8D/cP8g/rD+UP3g/WD9MPyg/I"
    "D8UPxA/BD7gPtw+sD6oPpQ+eD5YPgw95D2UPYQ83DxoO/A7pDuQOaQ3nDd8Nxg1JDUcNQw0yDQAMcwsgCs0KQAABAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAcAWgADAAEECQAAADQAAAADAAEECQABADIANAADAAEECQACAAoAZgADAAEECQADAD4AcAAD"
    "AAEECQAEADIANAADAAEECQAFAGQArgADAAEECQAGACwBEgBDAG8AcAB5AHIAaQBnAGgAdAAgACgAYwApACAARgBvAG4AdAAg"
    "AEEAdwBlAHMAbwBtAGUARgBvAG4AdAAgAEEAdwBlAHMAbwBtAGUAIAA2ACAARgByAGUAZQAgAFMAbwBsAGkAZABTAG8AbABp"
    "AGQARgBvAG4AdAAgAEEAdwBlAHMAbwBtAGUAIAA2ACAARgByAGUAZQAgAFMAbwBsAGkAZAAtADYALgA3AC4AMgBWAGUAcgBz"
    "AGkAbwBuACAANwA3ADUALgAwADEAOQA1ADMAMQAyADUAIAAoAEYAbwBuAHQAIABBAHcAZQBzAG8AbQBlACAAdgBlAHIAcwBp"
    "AG8AbgA6ACAANgAuADcALgAyACkARgBvAG4AdABBAHcAZQBzAG8AbQBlADYARgByAGUAZQAtAFMAbwBsAGkAZAADAAAAAAAA"
    "/9sAGQAAAAAAAAAAAAAAAAAAAAAAAAAA"
)
_FA_CODES = {
    "arrow-down": 61539,
    "arrow-up": 61538,
    "arrows-rotate": 61473,
    "backward-step": 61512,
    "bell": 61683,
    "broom": 62746,
    "bullhorn": 61601,
    "check": 61452,
    "chevron-left": 61523,
    "chevron-right": 61524,
    "circle": 61713,
    "circle-check": 61528,
    "circle-play": 61764,
    "cloud": 61634,
    "comment": 61557,
    "download": 61465,
    "expand": 61541,
    "file-export": 62830,
    "file-import": 62831,
    "file-zipper": 61894,
    "film": 61448,
    "floppy-disk": 61639,
    "folder": 61563,
    "folder-open": 61564,
    "font": 61489,
    "forward-step": 61521,
    "gear": 61459,
    "globe": 61612,
    "heart": 61444,
    "hourglass-half": 62034,
    "image": 61502,
    "key": 61572,
    "layer-group": 62973,
    "left-right": 62263,
    "list": 61498,
    "location-dot": 62405,
    "magnifying-glass": 61442,
    "microphone": 61744,
    "music": 61441,
    "note-sticky": 62025,
    "pause": 61516,
    "pen": 62212,
    "play": 61515,
    "plus": 43,
    "qrcode": 61481,
    "rotate-left": 62186,
    "shuffle": 61556,
    "square": 61640,
    "square-check": 61770,
    "star": 61445,
    "stop": 61517,
    "stopwatch": 62194,
    "thumbtack": 61581,
    "tower-broadcast": 62745,
    "trash-can": 62189,
    "triangle-exclamation": 61553,
    "tv": 62060,
    "user": 61447,
    "volume-high": 61480,
    "wrench": 61613,
    "xmark": 61453
}

_FA_FAMILY     = None
_FA_PM_CACHE   = {}
_FA_ICON_CACHE = {}


def _fa_family() -> str:
    global _FA_FAMILY
    if _FA_FAMILY is None:
        _FA_FAMILY = ''
        try:
            import base64 as _b64
            from PyQt6.QtGui import QFontDatabase
            from PyQt6.QtCore import QByteArray
            fid = QFontDatabase.addApplicationFontFromData(
                QByteArray(_b64.b64decode(''.join(_FA_FONT_B64))))
            fams = QFontDatabase.applicationFontFamilies(fid) if fid >= 0 else []
            _FA_FAMILY = fams[0] if fams else ''
        except Exception as e:
            print(f'[Icons] Could not load the icon font: {e}')
    return _FA_FAMILY


def fa_pixmap(name: str, px: int, color=None) -> QPixmap:
    color = str(color or TEXT_PRIMARY)
    key = (name, int(px), color)
    pm = _FA_PM_CACHE.get(key)
    if pm is not None:
        return pm
    code = _FA_CODES.get(name)
    fam  = _fa_family()
    if not code or not fam:
        return QPixmap()
    app = QApplication.instance()
    dpr = app.devicePixelRatio() if app is not None else 1.0
    size = max(1, int(round(px * dpr)))
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
    f = QFont(fam)
    f.setWeight(QFont.Weight.Black)
    f.setPixelSize(max(1, int(size * 0.86)))
    p.setFont(f)
    p.setPen(QColor(color))
    p.drawText(QRect(0, 0, size, size), Qt.AlignmentFlag.AlignCenter, chr(code))
    p.end()
    pm.setDevicePixelRatio(dpr)
    _FA_PM_CACHE[key] = pm
    return pm


def fa_icon(name: str, color=None) -> QIcon:
    color = str(color or TEXT_PRIMARY)
    key = (name, color)
    ic = _FA_ICON_CACHE.get(key)
    if ic is None:
        ic = QIcon()
        pm = fa_pixmap(name, 48, color)
        if not pm.isNull():
            ic.addPixmap(pm, QIcon.Mode.Normal)
            ic.addPixmap(pm, QIcon.Mode.Active)
            ic.addPixmap(fa_pixmap(name, 48, '#555555'), QIcon.Mode.Disabled)
        _FA_ICON_CACHE[key] = ic
    return ic


def _fa_button(name: str, color=None) -> QPushButton:
    """Icon-only button."""
    b = QPushButton()
    b.setIcon(fa_icon(name, color))
    b.setProperty('_kmp_icon', name)
    return b


def _fa_label(name: str, px: int, color=None) -> QLabel:
    lbl = QLabel()
    lbl.setPixmap(fa_pixmap(name, px, color))
    lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
    lbl.setStyleSheet("background:transparent;")
    return lbl



def _box_toggle(btn):
    """V2.7: on/off text buttons (Remember me, Rename on disk, online sync)
    show a real checkbox icon — they used to rely on ☐ / ☑ characters."""
    def _upd(on=None):
        try:
            on = btn.isChecked() if on is None else on
            btn.setIcon(fa_icon('square-check' if on else 'square',
                                ACCENT2 if on else TEXT_SECONDARY))
        except RuntimeError:
            pass
    btn.setProperty('_kmp_icon', 'box')
    btn.setIconSize(QSize(15, 15))
    btn.toggled.connect(_upd)
    _upd()

def _warm_queue_icons():
    """Pre-render every icon the queue rows draw, so paint() only reads.
    V2.7: also the sizes for the current font (called again on font change,
    always outside paint())."""
    try:
        g = QueueDelegate._geom()
        sizes = {15, 12, g['t_icon'], g['s_icon']}
    except Exception:
        sizes = {15, 12}
    for name in ('circle-play', 'film', 'music', 'star', 'check',
                 'microphone', 'comment', 'note-sticky'):
        for px in sizes:
            for col in ('#5a5a5a', '#f0c040', TEXT_SECONDARY, ACCENT2):
                fa_pixmap(name, px, col)


# Button / menu / tab text → icon (generated from the old emoji labels)
_ICON_TEXT_MAP = {
    "Email Logs": "file-export",
    "Add Files": "plus",
    "Add ZIPs": "file-zipper",
    "Add to Queue": "plus",
    "All error reports resolved.": "circle-check",
    "All systems OK": "check",
    "Always on Top": "layer-group",
    "Apply": "check",
    "Audio device problem — see popup for details.": "triangle-exclamation",
    "Break Music": "music",
    "Change Again": "magnifying-glass",
    "Check for Updates": "bell",
    "Clear": "trash-can",
    "Clear Library": "trash-can",
    "Close": "xmark",
    "Close CDG Window": "tv",
    "Components unavailable": "triangle-exclamation",
    "Copy All": "list",
    "Could not fetch requests —": "triangle-exclamation",
    "Default (600)": "rotate-left",
    "Delete": "trash-can",
    "Delete Request": "trash-can",
    "Delete Track": "trash-can",
    "Delete from History": "trash-can",
    "Dismiss": "xmark",
    "Dismiss  (No Fix)": "xmark",
    "Dismiss failed": "triangle-exclamation",
    "Dismissing error report": "arrows-rotate",
    "Donate": "heart",
    "Edit & Fix": "pen",
    "Edit & Fix Track Info": "pen",
    "Edit Comment": "comment",
    "Edit Slip": "pen",
    "Edit Track Info": "pen",
    "Export": "file-export",
    "Fetch timed out — server may be unreachable.": "triangle-exclamation",
    "Fetching error reports": "arrows-rotate",
    "File not found for “": "triangle-exclamation",
    "File path unchanged (metadata only).": "folder-open",
    "File renamed": "folder-open",
    "File(s) deleted from disk.": "circle-check",
    "Find Song": "magnifying-glass",
    "Find in Library && Queue": "magnifying-glass",
    "Fix failed": "triangle-exclamation",
    "Font Settings": "font",
    "Fullscreen": "expand",
    "History": "microphone",
    "Import": "file-import",
    "Index ZIPs": "play",
    "Library path updated.": "check",
    "Loaded from server": "circle-check",
    "Loading ticker": "arrows-rotate",
    "Local CDG": "folder",
    "Local library (songs) — updated successfully via": "circle-check",
    "Local library clear failed.": "triangle-exclamation",
    "Local library cleared.": "circle-check",
    "Local library fixed — updating online library": "check",
    "Local library update failed.": "triangle-exclamation",
    "Local library updated successfully.": "circle-check",
    "Local library updated.": "circle-check",
    "Local library — no matching record found for this file path.": "triangle-exclamation",
    "Local library — update failed.": "triangle-exclamation",
    "Mark Favourite": "star",
    "Mark Not Played": "rotate-left",
    "Mark Played": "check",
    "Message saved to server.": "circle-check",
    "Metadata updated (file path unchanged).": "folder-open",
    "Move Down": "arrow-down",
    "Move Up": "arrow-up",
    "Next": "forward-step",
    "Next Singer Notice": "forward-step",
    "No error reports — all tracks correct.": "circle-check",
    "Offline removal failed.": "triangle-exclamation",
    "Online library update failed": "triangle-exclamation",
    "Online library updated": "circle-check",
    "Online library updated (": "circle-check",
    "Online library: no matching FilePath found for": "triangle-exclamation",
    "Online removal failed": "triangle-exclamation",
    "Online sync complete": "cloud",
    "Online sync queued": "arrows-rotate",
    "Open CDG Window": "tv",
    "Open File": "folder-open",
    "Panel Width": "left-right",
    "Pause": "pause",
    "Play": "play",
    "Play Next": "forward-step",
    "Play Now": "play",
    "Please enter your email address.": "triangle-exclamation",
    "Please enter your password.": "triangle-exclamation",
    "Prev": "backward-step",
    "QR Code": "qrcode",
    "Queue": "list",
    "Queue (": "list",
    "Refresh": "rotate-left",
    "Remote fixed, local may need rescan.": "triangle-exclamation",
    "Remote library (karaoke tracks) — updated successfully.": "circle-check",
    "Remove": "xmark",
    "Remove Favourite": "star",
    "Removed from offline library.": "circle-check",
    "Removed from online SongSlipDB library.": "circle-check",
    "Rename": "pen",
    "Rename Singer": "pen",
    "Rename failed — local update error.": "triangle-exclamation",
    "Request QR": "qrcode",
    "Requests": "tower-broadcast",
    "Reset Logo": "rotate-left",
    "Reset to Default": "rotate-left",
    "Resume": "play",
    "Save": "check",
    "Save & Fix": "check",
    "Save Changes": "check",
    "Save Message": "floppy-disk",
    "Save failed": "triangle-exclamation",
    "Saving": "arrows-rotate",
    "Saving fix": "arrows-rotate",
    "Scan Folder": "folder",
    "Searching": "arrows-rotate",
    "Set Logo Image": "image",
    "Settings": "gear",
    "Show Location": "location-dot",
    "Sign Out": "xmark",
    "Signing in to SongSlipDB": "arrows-rotate",
    "Skip (Keep)": "forward-step",
    "Some file(s) could not be deleted": "triangle-exclamation",
    "Song File Not Found": "triangle-exclamation",
    "Start Scan": "play",
    "Start Show": "play",
    "Starting show": "arrows-rotate",
    "Stop": "stop",
    "Stop & Play": "stop",
    "Stop Show": "stop",
    "Swap Title/Artist": "shuffle",
    "Ticker Tape Message": "bullhorn",
    "To Fix": "wrench",
    "Track Error Reports": "wrench",
    "Track fixed.": "circle-check",
    "Update yt-dlp": "arrows-rotate",
    "Use Selected": "check",
    "Using “": "check",
    "View Log": "list",
    "View Songs": "list",
    "Welcome,": "circle-check"
}
_ICON_KEYS = sorted(_ICON_TEXT_MAP, key=len, reverse=True)


def _icon_for_text(text: str) -> str:
    t = (text or '').strip()
    if not t:
        return ''
    for k in _ICON_KEYS:
        if t == k or (t.startswith(k) and t[len(k):len(k) + 1] in (' ', '(', ':')):
            return _ICON_TEXT_MAP[k]
    return ''


def _strip_ellipsis(t: str) -> str:
    s = (t or '').rstrip()
    for e in ('…', '...'):
        if s.endswith(e):
            return s[:-len(e)].rstrip()
    return t


_CSS_COLOR = re.compile(r'(?<![-\w])color:\s*(#[0-9a-fA-F]{3,8})')


def _iconize(root):
    """Give buttons, menu items, toolbar items and tabs their icon, and take
    the '…' off button and menu texts. Safe to run again (font changes)."""
    if root is None:
        return
    try:
        h   = max(14, int(QFontMetrics(QApplication.font()).height() * 0.95))
        isz = QSize(h, h)
        btns = root.findChildren(QPushButton)
        if isinstance(root, QPushButton):
            btns.append(root)
        for b in btns:
            try:
                t  = b.text()
                t2 = _strip_ellipsis(t)
                if t2 != t:
                    b.setText(t2)
                if b.property('_kmp_icon'):
                    b.setIconSize(isz)
                    continue
                if not b.icon().isNull():
                    continue
                name = _icon_for_text(t2)
                if not name:
                    continue
                m = _CSS_COLOR.search(b.styleSheet() or '')
                col = m.group(1) if m else ('#ffffff' if b.objectName() == 'accent' else TEXT_PRIMARY)
                b.setIcon(fa_icon(name, col))
                b.setIconSize(isz)
                b.setProperty('_kmp_icon', name)
            except RuntimeError:
                continue
        menus = root.findChildren(QMenu)
        if isinstance(root, QMenu):
            menus.append(root)
        for mnu in menus:
            for a in mnu.actions():
                _iconize_action(a, in_menu=True)
        for tb in root.findChildren(QToolBar):
            for a in tb.actions():
                _iconize_action(a, in_menu=False)
        for tw in root.findChildren(QTabWidget):
            for i in range(tw.count()):
                if tw.tabIcon(i).isNull():
                    name = _icon_for_text(tw.tabText(i))
                    if name:
                        tw.setTabIcon(i, fa_icon(name, TEXT_SECONDARY))
    except RuntimeError:
        pass
    except Exception as e:
        print(f'[Icons] {e}')


def _iconize_action(a, in_menu: bool):
    try:
        if a.isSeparator():
            return
        t  = a.text()
        t2 = _strip_ellipsis(t)
        if t2 != t:
            a.setText(t2)
        if not a.icon().isNull():
            return
        if in_menu and a.isCheckable():
            return            # keep the normal tick for on/off menu items
        name = _icon_for_text(t2)
        if name:
            a.setIcon(fa_icon(name, TEXT_PRIMARY))
    except RuntimeError:
        pass


# =============================================================================
#  V2.7 ADDITIONS — shared helpers, workers and widgets
# =============================================================================

# ── Button text fit ──────────────────────────────────────────────────────────
# Many buttons were given a fixed pixel width/height at the default font
# size. When the DJ picks a bigger font in Settings → Font Settings, their
# text no longer fits and gets cut off. _fit_buttons() remembers each
# button's designed size once, then grows any FIXED (or capped) size so the
# button is at least as big as its text needs. It never shrinks a button
# below its designed size.
_QWIDGET_MAX = 16777215


def _fit_buttons(root):
    if root is None:
        return
    try:
        buttons = root.findChildren(QPushButton)
    except RuntimeError:
        return
    for b in buttons:
        try:
            if b.property('_kmp_nofit'):
                continue
            d = b.property('_kmp_design')
            if not d:
                d = [b.minimumWidth(), b.maximumWidth(),
                     b.minimumHeight(), b.maximumHeight()]
                b.setProperty('_kmp_design', d)
            minw, maxw, minh, maxh = d
            b.ensurePolished()
            hint = b.sizeHint()
            if minw == maxw and minw > 0:                 # fixed width
                b.setFixedWidth(max(minw, hint.width()))
            elif maxw < _QWIDGET_MAX:                       # capped width
                b.setMaximumWidth(max(maxw, hint.width()))
            if minh == maxh and minh > 0:                 # fixed height
                b.setFixedHeight(max(minh, hint.height()))
            elif maxh < _QWIDGET_MAX:
                b.setMaximumHeight(max(maxh, hint.height()))
        except RuntimeError:
            continue           # widget already deleted
        except Exception:
            continue


def _fit_spins(root):
    """V2.9.2: number boxes wide enough for their largest value plus the
    up/down arrows (Font Settings' Base Size arrows covered "19 pt")."""
    from PyQt6.QtWidgets import QAbstractSpinBox
    try:
        spins = root.findChildren(QAbstractSpinBox)
    except RuntimeError:
        return
    for sp in spins:
        try:
            if sp.minimumWidth() != sp.maximumWidth():
                continue                      # not a fixed width: layout handles it
            sp.ensurePolished()
            need = sp.sizeHint().width() + 6
            if need > sp.width() or need > sp.minimumWidth():
                sp.setFixedWidth(max(sp.minimumWidth(), need))
        except RuntimeError:
            continue


def _fit_rows(root):
    """V2.7: table rows tall enough for the current font. Each table keeps
    its designed height as the minimum."""
    if root is None:
        return
    _fit_spins(root)
    try:
        views = root.findChildren(QTableView)
    except RuntimeError:
        return
    for tv in views:
        try:
            vh = tv.verticalHeader()
            d = tv.property('_kmp_row_design')
            if not d:
                d = vh.defaultSectionSize()
                tv.setProperty('_kmp_row_design', d)
            tv.ensurePolished()
            need = tv.fontMetrics().height() + 12
            vh.setDefaultSectionSize(max(int(d), need))
        except RuntimeError:
            continue
        except Exception:
            continue


class _ButtonFitFilter(QObject):
    """App-wide: fit the buttons of every dialog the moment it is shown, so
    popups opened after a font change are fixed too."""

    def eventFilter(self, obj, event):
        try:
            et = event.type()
            if et == QEvent.Type.Show and isinstance(obj, QDialog):
                _iconize(obj)
                _fit_buttons(obj)
                _fit_rows(obj)
            elif et == QEvent.Type.Polish and isinstance(obj, QMenu):
                _iconize(obj)          # icons + no '…' on menu items
        except Exception:
            pass
        return False


# ── Track notes: comment / favourite / known length ─────────────────────────
# Kept in the local library database (table track_meta), keyed by the same
# path the library and queue already use (cdg_path or 'ZIP::…', the MP4
# path, or the YouTube watch URL). A note therefore survives rescans and
# reappears whenever that exact version is queued again.

def _meta_key_for_entry(e: dict) -> str:
    return (e.get('cdg_path') or '') if isinstance(e, dict) else ''


def _meta_key_for_qi(qi) -> str:
    k = getattr(qi, '_meta_key', '') or ''
    if k:
        return k
    kind = getattr(qi, 'kind', '')
    if kind == QItem.YT:
        return getattr(qi, '_watch_url', '') or getattr(qi, 'url', '') or ''
    if kind == QItem.MP4:
        return getattr(qi, 'url', '') or getattr(qi, 'audio', '') or ''
    cdg = getattr(qi, 'cdg', '') or ''
    if cdg:
        return cdg
    zs = getattr(qi, 'zip_src', '') or ''
    return f'ZIP::{zs}' if zs else ''


def _meta_get_many(keys) -> dict:
    out  = {}
    keys = [k for k in dict.fromkeys(keys or []) if k]
    if not keys:
        return out
    try:
        con = get_db()
        for i in range(0, len(keys), 400):
            chunk = keys[i:i + 400]
            marks = ','.join('?' * len(chunk))
            for r in con.execute(
                f"SELECT key, duration_ms, comment, favorite, sync_ms FROM track_meta "
                f"WHERE key IN ({marks})", chunk
            ):
                out[r[0]] = {
                    'duration_ms': int(r[1] or 0),
                    'comment':     r[2] or '',
                    'favorite':    bool(r[3]),
                    'sync_ms':     int(r[4] or 0),
                }
        con.close()
    except Exception as e:
        print(f'[Meta] Read error: {e}')
    return out


def _meta_set(key: str, **fields):
    allowed = ('duration_ms', 'comment', 'favorite', 'sync_ms')
    cols = [c for c in allowed if c in fields]
    if not key or not cols:
        return
    try:
        con = get_db()
        con.execute("INSERT OR IGNORE INTO track_meta (key) VALUES (?)", (key,))
        con.execute(
            "UPDATE track_meta SET " + ', '.join(f'{c}=?' for c in cols) +
            ", updated_at=datetime('now') WHERE key=?",
            [int(fields[c]) if c != 'comment' else str(fields[c] or '')
             for c in cols] + [key]
        )
        con.commit()
        con.close()
    except Exception as e:
        print(f'[Meta] Write error: {e}')


def _fmt_ms(ms: int) -> str:
    s = max(0, int(ms or 0)) // 1000
    h, rem = divmod(s, 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def _probe_audio_ms(cdg: str, audio: str, zip_src: str) -> int:
    """Length of a karaoke track in ms, read from its audio (inside the ZIP
    when it is zipped). Library-only — no external program is started."""
    import io as _io
    try:
        zp = ''
        if cdg.startswith('ZIP::'):
            zp = cdg[5:]
        elif zip_src and not (cdg and os.path.isfile(cdg)):
            zp = zip_src
        if zp:
            if not os.path.isfile(zp):
                return 0
            with zipfile.ZipFile(zp) as z:
                names = [n for n in z.namelist()
                         if os.path.splitext(n)[1].lower()
                         in ('.mp3', '.wav', '.ogg', '.flac')]
                if not names:
                    return 0
                data = z.read(names[0])
            with sf.SoundFile(_io.BytesIO(data)) as f:
                return int(f.frames * 1000 / f.samplerate) if f.samplerate else 0
        path = audio if (audio and not audio.startswith('ZIP::')
                         and os.path.isfile(audio)) else ''
        if not path and cdg and os.path.isfile(cdg) and cdg.lower().endswith('.cdg'):
            path = find_audio_for_cdg(cdg)
        if path:
            return int(sf.info(path).duration * 1000)
    except Exception as e:
        print(f'[Duration] Could not measure {os.path.basename(cdg or audio)}: {e}')
    return 0


class DurationProbeWorker(QThread):
    """Measures queued karaoke tracks whose length is not known yet and
    stores the result, so the Queue can show each length and the time left."""
    measured = pyqtSignal(dict)          # meta_key -> duration_ms

    def __init__(self, jobs):
        super().__init__()
        self._jobs   = list(jobs)
        self._cancel = False

    def cancel(self):
        self._cancel = True

    def run(self):
        out = {}
        for key, cdg, audio, zs in self._jobs:
            if self._cancel:
                break
            ms = _probe_audio_ms(cdg or '', audio or '', zs or '')
            if ms > 0:
                out[key] = ms
                _meta_set(key, duration_ms=ms)
        self.measured.emit(out)


# ── Saved singer names (dropdown while typing a singer) ─────────────────────
def _known_singer_names(limit: int = 800) -> list:
    try:
        con  = get_db()
        rows = con.execute(
            "SELECT singer_name FROM singer_history "
            "GROUP BY singer_name_lower ORDER BY MAX(played_at) DESC LIMIT ?",
            (limit,)
        ).fetchall()
        con.close()
        return [r[0] for r in rows if r[0]]
    except Exception:
        return []


def _attach_singer_completer(line_edit):
    """Give a singer box a dropdown of names already sung tonight/before."""
    try:
        names = _known_singer_names()
        if not names:
            return
        comp = QCompleter(names, line_edit)
        comp.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        comp.setFilterMode(Qt.MatchFlag.MatchContains)
        comp.setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
        comp.setMaxVisibleItems(12)
        comp.popup().setStyleSheet(
            f"QListView{{background:{CARD_BG};color:{TEXT_PRIMARY};"
            f"border:1px solid {ACCENT};outline:none;}}"
            f"QListView::item{{padding:5px 8px;}}"
            f"QListView::item:selected{{background:{HIGHLIGHT_BG};color:{ACCENT2};}}"
        )
        line_edit.setCompleter(comp)
    except Exception as e:
        print(f'[Singers] Completer error: {e}')


# ── Module-level DB workers for the History tab (were built inside methods) ─
class HistoryRemoveSingerWorker(QThread):
    done = pyqtSignal()

    def __init__(self, name):
        super().__init__()
        self._name = name

    def run(self):
        try:
            con = get_db()
            con.execute(
                "DELETE FROM singer_history WHERE singer_name_lower=?",
                (self._name.lower(),)
            )
            con.commit()
            con.close()
        except Exception as e:
            print(f'[SingerHistory] Delete error: {e}')
        self.done.emit()


class HistoryClearWorker(QThread):
    done = pyqtSignal()

    def run(self):
        try:
            con = get_db()
            con.execute("DELETE FROM singer_history")
            con.commit()
            con.close()
        except Exception as e:
            print(f'[SingerHistory] Clear error: {e}')
        self.done.emit()


# ── Request QR code for the audience screen ─────────────────────────────────
REQUEST_QR_TARGET = 'https://www.songslipdb.com/qr-redirect.php?djid={djid}'
REQUEST_QR_IMAGE  = ('https://api.qrserver.com/v1/create-qr-code/'
                     '?size=600x600&margin=12&data={data}')


class RequestQrWorker(QThread):
    """Fetches (once, then cached) the guest-request QR image for a DJ ID."""
    done = pyqtSignal(str, str)          # dj_id, png path ('' on failure)

    def __init__(self, dj_id: str):
        super().__init__()
        self._dj_id = str(dj_id or '').strip()

    def run(self):
        import urllib.request
        from urllib.parse import quote
        safe = re.sub(r'[^A-Za-z0-9_-]', '_', self._dj_id) or 'dj'
        path = APP_DIR / 'assets' / f'request_qr_{safe}.png'
        try:
            if path.is_file() and path.stat().st_size > 200:
                self.done.emit(self._dj_id, str(path))
                return
            target = REQUEST_QR_TARGET.format(djid=quote(self._dj_id))
            url    = REQUEST_QR_IMAGE.format(data=quote(target, safe=''))
            req = urllib.request.Request(url, headers={'User-Agent': 'KaraokeMaxPro'})
            with urllib.request.urlopen(req, timeout=10) as resp:
                data = resp.read()
            if len(data) < 200 or not data.startswith(b'\x89PNG'):
                raise RuntimeError('unexpected QR image reply')
            tmp = str(path) + '.tmp'
            with open(tmp, 'wb') as fh:
                fh.write(data)
            os.replace(tmp, str(path))
            self.done.emit(self._dj_id, str(path))
        except Exception as e:
            print(f'[RequestQR] Could not get QR code: {e}')
            self.done.emit(self._dj_id, '')


# ── Update check ─────────────────────────────────────────────────────────────
# Reads a small JSON file you publish on the site, for example:
#   {"version": "2.8", "url": "https://…/KaraokeMaxPro.zip",
#    "url_yt": "https://…/KaraokeMaxPro_YT.zip", "notes": "What's new…"}
# If the file is not there, the check just stays quiet.
UPDATE_CHECK_URL = 'https://www.songslipdb.com/kmp_version.json'


def _version_tuple(v) -> tuple:
    try:
        return tuple(int(x) for x in re.findall(r'\d+', str(v))[:4])
    except Exception:
        return ()


class UpdateCheckWorker(QThread):
    result = pyqtSignal(dict, str)       # info dict, error ('' if ok)

    def run(self):
        import urllib.request
        try:
            req = urllib.request.Request(
                UPDATE_CHECK_URL,
                headers={'User-Agent': f'KaraokeMaxPro/{APP_VERSION}',
                         'Cache-Control': 'no-cache'}
            )
            with urllib.request.urlopen(req, timeout=8) as resp:
                info = json.loads(resp.read().decode('utf-8', 'replace'))
            if not isinstance(info, dict) or not info.get('version'):
                raise ValueError('version file has no "version"')
            self.result.emit(info, '')
        except Exception as e:
            self.result.emit({}, str(e))


UPDATE_WORK_DIR_NAME = 'KaraokeMaxPro_Update'
UPDATE_INSTALLER_NAMES = ('Install.exe', 'KaraokeMaxProSetup.exe', 'Setup.exe')


def _update_work_dir() -> Path:
    return Path(tempfile.gettempdir()) / UPDATE_WORK_DIR_NAME


def _find_update_installer(root: Path):
    """The installer inside the unzipped update: Install.exe (or the older
    KaraokeMaxProSetup.exe) sitting next to package\\KaraokeMaxPro.exe,
    at the top of the zip or one or two folders down."""
    root = Path(root)
    for dirpath, dirnames, _files in os.walk(root):
        d = Path(dirpath)
        if len(d.relative_to(root).parts) > 2:
            dirnames[:] = []
            continue
        if (d / 'package' / 'KaraokeMaxPro.exe').is_file():
            for name in UPDATE_INSTALLER_NAMES:
                if (d / name).is_file():
                    return d / name
    return None


class UpdateDownloadWorker(QThread):
    """Downloads the new release zip, checks it, and unzips it to %TEMP%.
    Network and file work only — no external program is started here."""
    progress = pyqtSignal('qint64', 'qint64')   # bytes so far, total (0 = unknown)
    done     = pyqtSignal(str, str)             # installer path, error ('' if ok)

    def __init__(self, url: str, sha256: str = ''):
        super().__init__()
        self._url    = url
        self._sha    = (sha256 or '').strip().lower()
        self._cancel = False

    def cancel(self):
        self._cancel = True

    def run(self):
        import urllib.request
        import hashlib
        try:
            base = _update_work_dir()
            shutil.rmtree(base, ignore_errors=True)
            (base / 'files').mkdir(parents=True, exist_ok=True)
            zpath = base / 'update.zip'
            req = urllib.request.Request(
                self._url, headers={'User-Agent': f'KaraokeMaxPro/{APP_VERSION}'})
            h, got = hashlib.sha256(), 0
            with urllib.request.urlopen(req, timeout=30) as resp, open(zpath, 'wb') as fh:
                total = int(resp.headers.get('Content-Length') or 0)
                while True:
                    if self._cancel:
                        raise RuntimeError('cancelled')
                    chunk = resp.read(256 * 1024)
                    if not chunk:
                        break
                    fh.write(chunk)
                    h.update(chunk)
                    got += len(chunk)
                    self.progress.emit(got, total)
            if total and got != total:
                raise RuntimeError('the download was incomplete')
            if self._sha and h.hexdigest().lower() != self._sha:
                raise RuntimeError('the download is damaged (checksum does not match)')
            dest = (base / 'files').resolve()
            with zipfile.ZipFile(zpath) as z:
                if z.testzip() is not None:
                    raise RuntimeError('the downloaded zip is damaged')
                for name in z.namelist():                 # no paths outside the folder
                    if not str((dest / name).resolve()).startswith(str(dest)):
                        raise RuntimeError('the zip contains an unsafe path')
                z.extractall(dest)
            try:
                zpath.unlink()
            except OSError:
                pass
            inst = _find_update_installer(dest)
            if inst is None:
                raise RuntimeError("the download doesn't contain the installer")
            self.done.emit(str(inst), '')
        except Exception as e:
            self.done.emit('', str(e))


# ── Between-singer (break) music ─────────────────────────────────────────────
class BreakMusicPlayer(QObject):
    """
    Background music between singers, on its own small VLC engine (audio
    only), so it never touches the karaoke deck. Fades out over 4 s when a
    singer starts and, with Autoplay on, fades back in when the song ends.
    No stop() calls on the VLC player during a show — pause/resume and
    set_media only — the same rule the rest of the app follows to avoid
    the Win11 libVLC stop() stalls.
    """
    track_changed = pyqtSignal(str)
    state_changed = pyqtSignal(bool)
    position_tick = pyqtSignal(int, int)        # pos_ms, length_ms

    FADE_MS = 4000
    EXTS    = ('.mp3', '.m4a', '.flac', '.wav', '.ogg', '.aac', '.wma')

    def __init__(self, parent=None):
        super().__init__(parent)
        self.files     = []
        self.index     = -1
        self.volume    = 60
        self.autoplay  = True
        self.shuffle   = True         # V2.9: random order, no repeats until all played
        self._bag      = []           # shuffled indices still to play
        self.start_delay_ms = 300     # wait after a song ends before music starts
        self.fade_in_ms     = 2000    # fade-in between singers
        self._master   = 80
        self._gain     = 1.0
        self._playing  = False
        self._instance = None
        self._player   = None
        self._fade_from = self._fade_to = 1.0
        self._fade_ms   = 0
        self._fade_t0   = 0.0
        self._fade_then = None
        self._fade_timer = QTimer(self)
        self._fade_timer.setInterval(50)
        self._fade_timer.timeout.connect(self._fade_step)
        self._poll = QTimer(self)
        self._poll.setInterval(500)
        self._poll.timeout.connect(self._on_poll)
        self._poll.start()

    # ── engine ────────────────────────────────────────────────────────────
    def _ensure(self) -> bool:
        if self._player is not None:
            return True
        try:
            args = ['--no-video', '--quiet', '--no-video-title-show']
            if sys.platform == 'win32':
                args.append('--aout=directsound')
            self._instance = vlc.Instance(*args)
            self._player   = self._instance.media_player_new()
            return True
        except Exception as e:
            print(f'[BreakMusic] Engine error: {e}')
            self._instance = self._player = None
            return False

    def _apply_volume(self):
        if self._player is None:
            return
        v = int(round(self.volume * (self._master / 100.0) * self._gain))
        try:
            self._player.audio_set_volume(max(0, min(100, v)))
        except Exception:
            pass

    def is_playing(self) -> bool:
        return self._playing

    def current_name(self) -> str:
        if 0 <= self.index < len(self.files):
            return os.path.basename(self.files[self.index])
        return ''

    def set_volume(self, v: int):
        self.volume = max(0, min(100, int(v)))
        self._apply_volume()

    def set_master(self, v: int):
        self._master = max(0, min(100, int(v)))
        self._apply_volume()

    def set_files(self, files):
        cur = self.files[self.index] if 0 <= self.index < len(self.files) else None
        self.files = [f for f in files if f]
        self.index = self.files.index(cur) if cur in self.files else -1
        self._bag  = []                         # indices changed — reshuffle
        if self.index < 0 and self._playing:
            self.pause()

    def _next_index(self) -> int:
        """V2.9: the next song — in order, or with Shuffle on, a random one
        that has not played yet this round (never the same song twice in a
        row, even across rounds)."""
        n = len(self.files)
        if not self.shuffle or n < 2:
            return self.index + 1
        self._bag = [i for i in self._bag if 0 <= i < n]
        if not self._bag:                       # new round: every song once
            self._bag = list(range(n))
            random.shuffle(self._bag)
            if self._bag[0] == self.index:      # no back-to-back repeat
                k = random.randrange(1, n)
                self._bag[0], self._bag[k] = self._bag[k], self._bag[0]
        return self._bag.pop(0)

    def set_shuffle(self, on: bool):
        self.shuffle = bool(on)
        self._bag = []

    def _load(self, i: int) -> bool:
        if not self.files or not self._ensure():
            return False
        n = len(self.files)
        i %= n
        for _ in range(n):                      # skip missing files
            if os.path.isfile(self.files[i]):
                break
            i = (i + 1) % n
        else:
            print('[BreakMusic] None of the playlist files can be found')
            return False
        try:
            self._player.set_media(self._instance.media_new(self.files[i]))
        except Exception as e:
            print(f'[BreakMusic] Load error: {e}')
            return False
        self.index = i
        self.track_changed.emit(os.path.basename(self.files[i]))
        return True

    # ── transport ─────────────────────────────────────────────────────────
    def play(self, fade_ms: int = 0, index: int = None):
        if not self.files or not self._ensure():
            return
        try:
            if index is not None:
                if not self._load(index):
                    return
            elif self.index < 0 or self._player.get_media() is None:
                first = (self._next_index() if (self.index < 0 and self.shuffle)
                         else max(0, self.index))
                if not self._load(first):
                    return
            elif self._player.get_state() in (vlc.State.Ended, vlc.State.Error):
                if not self._load(self._next_index()):
                    return
            self._fade_timer.stop()
            self._fade_then = None
            self._gain = 0.0 if fade_ms > 0 else 1.0
            self._apply_volume()
            self._player.play()
            self._playing = True
            self.state_changed.emit(True)
            # VLC resets the volume when an output first opens — set it again.
            QTimer.singleShot(250, self._apply_volume)
            QTimer.singleShot(800, self._apply_volume)
            if fade_ms > 0:
                self._start_fade(0.0, 1.0, fade_ms)
        except Exception as e:
            print(f'[BreakMusic] Play error: {e}')

    def pause(self, fade_ms: int = 0):
        if not self._playing:
            return
        if fade_ms > 0:
            self._start_fade(self._gain, 0.0, fade_ms, then=self._do_pause)
        else:
            self._fade_timer.stop()
            self._do_pause()

    def _do_pause(self):
        try:
            if self._player is not None:
                self._player.set_pause(1)
        except Exception:
            pass
        self._playing = False
        self._gain = 1.0
        self.state_changed.emit(False)

    def toggle(self):
        if self._playing:
            self.pause()
        else:
            self.play()

    def next(self):
        if self._load(self._next_index()):
            self.play()

    def rewind(self):
        """Pause and go back to the start of the current track."""
        self.pause()
        try:
            if self._player is not None:
                self._player.set_time(0)
        except Exception:
            pass

    # ── fades ─────────────────────────────────────────────────────────────
    def _start_fade(self, g_from, g_to, ms, then=None):
        self._fade_timer.stop()
        self._fade_from = float(g_from)
        self._fade_to   = float(g_to)
        self._fade_ms   = max(1, int(ms))
        self._fade_t0   = time.monotonic()
        self._fade_then = then
        self._fade_timer.start()

    def _fade_step(self):
        frac = (time.monotonic() - self._fade_t0) * 1000.0 / self._fade_ms
        frac = max(0.0, min(1.0, frac))
        # Fading IN uses an ease-out curve: VLC's volume is not linear to the
        # ear, so a straight ramp from 0 stays near-silent for the first
        # second or two and the music seemed to start late.
        curve = frac ** 0.5 if self._fade_to > self._fade_from else frac
        self._gain = self._fade_from + (self._fade_to - self._fade_from) * curve
        self._apply_volume()
        if frac >= 1.0:
            self._fade_timer.stop()
            then, self._fade_then = self._fade_then, None
            if then:
                then()

    def _on_poll(self):
        if self._player is None or not self._playing:
            return
        try:
            st = self._player.get_state()
            if st in (vlc.State.Ended, vlc.State.Error):
                if self._load(self._next_index()):
                    self._player.play()
                    QTimer.singleShot(250, self._apply_volume)
                return
            self.position_tick.emit(max(0, self._player.get_time()),
                                    max(0, self._player.get_length()))
        except Exception:
            pass

    def release(self):
        for t in (self._fade_timer, self._poll):
            try:
                t.stop()
            except Exception:
                pass
        try:
            if self._player is not None:
                self._player.stop()
                self._player.release()
        except Exception:
            pass
        try:
            if self._instance is not None:
                self._instance.release()
        except Exception:
            pass
        self._player = self._instance = None


class _FileDropList(QListWidget):
    files_dropped = pyqtSignal(list)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAcceptDrops(True)
        self.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.setDefaultDropAction(Qt.DropAction.MoveAction)

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls() and e.source() is not self:
            e.acceptProposedAction()
            return
        super().dragEnterEvent(e)

    def dragMoveEvent(self, e):
        if e.mimeData().hasUrls() and e.source() is not self:
            e.acceptProposedAction()
            return
        super().dragMoveEvent(e)

    def dropEvent(self, e):
        if e.mimeData().hasUrls() and e.source() is not self:
            paths = [u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()]
            if paths:
                self.files_dropped.emit(paths)
            e.acceptProposedAction()
            return
        super().dropEvent(e)


class BreakMusicDialog(QDialog):
    """Playlist and controls for the between-singer music (non-modal)."""
    changed = pyqtSignal()                 # playlist / settings to be saved

    def __init__(self, player: BreakMusicPlayer, parent=None):
        super().__init__(parent)
        self._p = player
        self.setWindowTitle("Break Music — between singers")
        self.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint, False)
        self.setModal(False)
        self.setStyleSheet(SS)
        self.resize(SZ(520, 460))

        lo = QVBoxLayout(self)
        lo.setContentsMargins(14, 12, 14, 12)
        lo.setSpacing(8)

        hint = QLabel("Plays between singers and fades out over 4 seconds when a "
                      "singer starts. Drag music files here or use Add Files.")
        hint.setObjectName("sub")
        hint.setWordWrap(True)
        lo.addWidget(hint)

        self.now_lbl = QLabel("Nothing playing")
        self.now_lbl.setStyleSheet(f"color:{ACCENT2};font-weight:bold;background:transparent;")
        lo.addWidget(self.now_lbl)
        self.time_lbl = QLabel("")
        self.time_lbl.setObjectName("sub")
        lo.addWidget(self.time_lbl)

        self.lw = _FileDropList()
        self.lw.files_dropped.connect(self._add_paths)
        self.lw.itemDoubleClicked.connect(lambda it: self._p.play(index=self.lw.row(it)))
        self.lw.model().rowsMoved.connect(lambda *_: self._sync_from_list())
        lo.addWidget(self.lw, 1)

        r1 = QHBoxLayout()
        add_b = QPushButton("Add Files");  add_b.clicked.connect(self._add_files)
        rem_b = QPushButton("Remove");       rem_b.clicked.connect(self._remove)
        clr_b = QPushButton("Clear");        clr_b.clicked.connect(self._clear)
        for b in (add_b, rem_b):
            r1.addWidget(b)
        r1.addStretch()
        r1.addWidget(clr_b)
        lo.addLayout(r1)

        r2 = QHBoxLayout()
        self.play_b = QPushButton("Play");  self.play_b.setObjectName("accent")
        self.play_b.clicked.connect(self._p.toggle)
        stop_b = QPushButton("Stop");        stop_b.clicked.connect(self._p.rewind)
        next_b = QPushButton("Next");        next_b.clicked.connect(self._p.next)
        r2.addWidget(self.play_b); r2.addWidget(stop_b); r2.addWidget(next_b)
        r2.addSpacing(10)
        r2.addWidget(QLabel("Volume"))
        self.vol = QSlider(Qt.Orientation.Horizontal)
        self.vol.setRange(0, 100)
        self.vol.setValue(self._p.volume)
        self.vol.valueChanged.connect(self._on_vol)
        r2.addWidget(self.vol, 1)
        lo.addLayout(r2)

        self.auto_chk = QCheckBox("Autoplay — resume between singers")
        self.auto_chk.setChecked(self._p.autoplay)
        self.auto_chk.toggled.connect(self._on_auto)
        lo.addWidget(self.auto_chk)

        self.shuffle_chk = QCheckBox("Shuffle — play the songs in random order")
        self.shuffle_chk.setChecked(self._p.shuffle)
        self.shuffle_chk.setToolTip("Every song plays once, in a random order, before any repeats")
        self.shuffle_chk.toggled.connect(self._on_shuffle)
        lo.addWidget(self.shuffle_chk)

        tr = QHBoxLayout()
        tr.addWidget(QLabel("Start after a song ends"))
        self.delay_sb = QDoubleSpinBox()
        self.delay_sb.setRange(0.0, 10.0)
        self.delay_sb.setSingleStep(0.5)
        self.delay_sb.setDecimals(1)
        self.delay_sb.setSuffix(" s")
        self.delay_sb.setValue(self._p.start_delay_ms / 1000.0)
        self.delay_sb.setToolTip("How long after the singer's song ends the music comes back")
        self.delay_sb.valueChanged.connect(self._on_delay)
        tr.addWidget(self.delay_sb)
        tr.addSpacing(16)
        tr.addWidget(QLabel("Fade in"))
        self.fade_sb = QDoubleSpinBox()
        self.fade_sb.setRange(0.0, 8.0)
        self.fade_sb.setSingleStep(0.5)
        self.fade_sb.setDecimals(1)
        self.fade_sb.setSuffix(" s")
        self.fade_sb.setValue(self._p.fade_in_ms / 1000.0)
        self.fade_sb.setToolTip("How long the music takes to come up to full volume (0 = straight in)")
        self.fade_sb.valueChanged.connect(self._on_fade)
        tr.addWidget(self.fade_sb)
        tr.addStretch()
        lo.addLayout(tr)

        close_b = QPushButton("Close")
        close_b.clicked.connect(self.close)
        rc = QHBoxLayout(); rc.addStretch(); rc.addWidget(close_b)
        lo.addLayout(rc)

        self._p.track_changed.connect(self._on_track)
        self._p.state_changed.connect(self._on_state)
        self._p.position_tick.connect(self._on_tick)
        self._reload_list()
        self._on_state(self._p.is_playing())
        self._on_track(self._p.current_name())

    def _reload_list(self):
        self.lw.clear()
        for f in self._p.files:
            it = QListWidgetItem(os.path.basename(f))
            it.setData(Qt.ItemDataRole.UserRole, f)
            it.setToolTip(f)
            if not os.path.isfile(f):
                it.setForeground(QColor(TEXT_SECONDARY))
                it.setText(it.text() + "   (missing)")
            self.lw.addItem(it)
        self._mark_current()

    def _mark_current(self):
        for i in range(self.lw.count()):
            it = self.lw.item(i)
            f  = it.font()
            f.setBold(i == self._p.index)
            it.setFont(f)

    def _sync_from_list(self):
        files = [self.lw.item(i).data(Qt.ItemDataRole.UserRole)
                 for i in range(self.lw.count())]
        self._p.set_files(files)
        self._mark_current()
        self.changed.emit()

    def _add_paths(self, paths):
        new = []
        for p in paths:
            if os.path.isdir(p):
                for root, _d, files in os.walk(p):
                    for f in sorted(files):
                        if f.lower().endswith(BreakMusicPlayer.EXTS):
                            new.append(os.path.join(root, f))
            elif p.lower().endswith(BreakMusicPlayer.EXTS):
                new.append(p)
        if not new:
            return
        self._p.set_files(self._p.files + [n for n in new if n not in self._p.files])
        self._reload_list()
        self.changed.emit()

    def _add_files(self):
        paths, _ = QFileDialog.getOpenFileNames(
            self, "Add Break Music", "",
            "Audio (*.mp3 *.m4a *.flac *.wav *.ogg *.aac *.wma);;All (*)"
        )
        self._add_paths(paths)

    def _remove(self):
        rows = sorted({i.row() for i in self.lw.selectedIndexes()}, reverse=True)
        for r in rows:
            self.lw.takeItem(r)
        self._sync_from_list()

    def _clear(self):
        self._p.pause()
        self.lw.clear()
        self._sync_from_list()

    def _on_vol(self, v):
        self._p.set_volume(v)
        self.changed.emit()

    def _on_auto(self, on):
        self._p.autoplay = bool(on)
        self.changed.emit()

    def _on_shuffle(self, on):
        self._p.set_shuffle(on)
        self.changed.emit()

    def _on_delay(self, v):
        self._p.start_delay_ms = int(round(v * 1000))
        self.changed.emit()

    def _on_fade(self, v):
        self._p.fade_in_ms = int(round(v * 1000))
        self.changed.emit()

    def _on_track(self, name):
        self.now_lbl.setText(f"Now playing:  {name}" if name else "Nothing playing")
        self._mark_current()

    def _on_state(self, playing):
        self.play_b.setText("Pause" if playing else "Play")

    def _on_tick(self, pos, length):
        if length > 0:
            self.time_lbl.setText(f"{_fmt_ms(pos)}   /   -{_fmt_ms(length - pos)}")


# ── Song overview waveform + output level meter ─────────────────────────────
class WaveformWidget(QWidget):
    """Whole-song overview with a play-position marker. Click to jump."""
    seek_ratio = pyqtSignal(float)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(26)
        self.setMinimumWidth(120)
        self._env   = None
        self._ratio = 0.0
        self._end   = 1.0
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip("Song overview — click to jump to that point")

    def set_envelope(self, env, end_ratio: float = 1.0):
        try:
            if env is None or len(env) == 0:
                self._env = None
            else:
                a = np.asarray(env, dtype=np.float32)
                m = float(a.max()) or 1.0
                self._env = (a / m).tolist()
        except Exception:
            self._env = None
        self._end   = max(0.0, min(1.0, float(end_ratio or 1.0)))
        self._ratio = 0.0
        self.update()

    def set_ratio(self, r: float):
        r = max(0.0, min(1.0, float(r)))
        if abs(r - self._ratio) >= 0.001:
            self._ratio = r
            self.update()

    def mousePressEvent(self, e):
        if self._env and e.button() == Qt.MouseButton.LeftButton and self.width() > 0:
            self.seek_ratio.emit(max(0.0, min(1.0, e.position().x() / self.width())))

    def paintEvent(self, _e):
        p = QPainter(self)
        w, h = self.width(), self.height()
        p.fillRect(self.rect(), QColor("#111111"))
        mid = h // 2
        if not self._env:
            p.setPen(QColor("#2a2a2a"))
            p.drawLine(0, mid, w, mid)
            p.end()
            return
        n   = len(self._env)
        cut = int(self._ratio * w)
        played, ahead = QColor(ACCENT), QColor("#4a4a4a")
        for x in range(w):
            amp = self._env[min(n - 1, int(x * n / max(1, w)))]
            hh  = max(1, int(amp * (h - 4) / 2))
            p.setPen(played if x <= cut else ahead)
            p.drawLine(x, mid - hh, x, mid + hh)
        if self._end < 0.999:
            ex = int(self._end * w)
            p.setPen(QPen(QColor("#f0a500"), 1, Qt.PenStyle.DashLine))
            p.drawLine(ex, 0, ex, h)
        p.setPen(QPen(QColor("#ffffff"), 2))
        p.drawLine(cut, 0, cut, h)
        p.end()


class EqSlider(QSlider):
    """V2.7: vertical EQ slider that is easy to use — a click anywhere on
    the track jumps straight to that value (and keeps dragging from there),
    the mouse wheel steps 1 dB, and a double-click resets to 0."""
    HANDLE = 14

    def _value_at(self, y: float) -> int:
        span = max(1, self.height() - self.HANDLE)
        r = 1.0 - (y - self.HANDLE / 2.0) / span          # top = max
        r = max(0.0, min(1.0, r))
        return int(round(self.minimum() + r * (self.maximum() - self.minimum())))

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.setValue(self._value_at(e.position().y()))
        super().mousePressEvent(e)

    def mouseDoubleClickEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.setValue(0)
            e.accept()
            return
        super().mouseDoubleClickEvent(e)


# V2.9: workers that own QProcesses are never just dropped. They are
# cancelled and kept alive until their (killed) processes have reported in,
# otherwise Python can free a worker while Qt still has signals queued for
# it — that crashed the app on slower PCs.
_RETIRED_WORKERS: list = []


def _retire_worker(w, cancel: bool = True):
    if w is None:
        return
    if cancel:
        try:
            c = getattr(w, 'cancel', None)
            if c is not None:
                c()
        except Exception:
            pass
    if w in _RETIRED_WORKERS:
        return
    _RETIRED_WORKERS.append(w)

    def _drop(w=w):
        try:
            _RETIRED_WORKERS.remove(w)
        except ValueError:
            pass
    QTimer.singleShot(60_000, _drop)


def _wslot(obj, name):
    """A slot for a worker's child QProcess/QTimer that holds the worker
    weakly — a signal arriving after the worker is gone does nothing
    instead of crashing."""
    wr = weakref.ref(obj)

    def _call(*args, _wr=wr, _name=name):
        o = _wr()
        if o is not None:
            getattr(o, _name)(*args)
    return _call


class VideoLevelAnalyzer(QObject):
    """
    V2.7: decodes a video's audio once with ffmpeg (QProcess — no threads,
    no subprocess) and emits the song overview plus a 20 ms peak table per
    channel. MainWindow reads the table at VLC's play position to drive the
    VU meter, since VLC itself never hands us the audio.
    """
    done = pyqtSignal(str, object, object, object)   # src, envelope, peaks L, peaks R

    RATE   = 8000
    HOP    = 160            # 20 ms at 8 kHz
    BINS   = 1200           # waveform resolution

    def __init__(self, ffmpeg: str, src: str, parent=None):
        super().__init__(parent)
        self._src  = src
        self._buf  = bytearray()
        self._dead = False
        self._proc = QProcess(self)
        self._proc.setProcessChannelMode(QProcess.ProcessChannelMode.SeparateChannels)
        self._proc.setStandardErrorFile(QProcess.nullDevice())
        self._proc.readyReadStandardOutput.connect(self._read)
        self._proc.finished.connect(self._finished)
        _f = _wslot(self, '_fail')
        self._proc.errorOccurred.connect(lambda _e, f=_f: f())
        self._proc.start(ffmpeg, ['-v', 'error', '-nostdin', '-i', src, '-vn',
                                  '-ac', '2', '-ar', str(self.RATE),
                                  '-f', 's16le', '-'])

    def _read(self):
        self._buf += bytes(self._proc.readAllStandardOutput())

    def _fail(self):
        if not self._dead:
            self._dead = True
            self.done.emit(self._src, None, None, None)

    def _finished(self, *_a):
        if self._dead:
            return
        self._read()
        self._dead = True
        try:
            a = np.frombuffer(bytes(self._buf), dtype=np.int16)
            self._buf = bytearray()
            a = a[: (a.size // 2) * 2].reshape(-1, 2)
            if a.shape[0] < self.HOP:
                raise ValueError('no audio')
            n   = (a.shape[0] // self.HOP) * self.HOP
            blk = np.abs(a[:n].astype(np.int32)).reshape(-1, self.HOP, 2).max(axis=1)
            pk  = blk.astype(np.float32) / 32768.0          # 20 ms peaks, 0..1
            mono = pk.max(axis=1)
            edges = np.linspace(0, mono.size, self.BINS + 1).astype(int)
            env = np.array([mono[edges[i]:max(edges[i] + 1, edges[i + 1])].max()
                            for i in range(self.BINS)], dtype=np.float32)
            self.done.emit(self._src, env, pk[:, 0].copy(), pk[:, 1].copy())
        except Exception as ex:
            print(f'[Levels] Could not read audio: {ex}')
            self.done.emit(self._src, None, None, None)

    # close-list helpers (MainWindow.closeEvent)
    def cancel(self):
        self._dead = True
        try:
            if self._proc.state() != QProcess.ProcessState.NotRunning:
                self._proc.kill()
        except Exception:
            pass

    def isRunning(self) -> bool:
        try:
            return self._proc.state() != QProcess.ProcessState.NotRunning
        except Exception:
            return False

    def quit(self):
        pass

    def wait(self, msecs: int = 3000) -> bool:
        try:
            return self._proc.waitForFinished(msecs)
        except Exception:
            return True

    def terminate(self):
        self.cancel()


class VUMeterWidget(QWidget):
    """
    Stereo LED-style output meter for the karaoke audio. Accurate: each bar
    is the real peak of the samples just sent to the sound card, shown on a
    dB scale from -48 dB (bottom) to 0 dB (top). Green up to -12 dB, amber
    to -4 dB, red above. Instant rise, smooth 24 dB/s fall, and a peak
    marker that holds for 1.5 s.
    """
    SEGS     = 20
    DB_FLOOR = -48.0
    FALL_DB  = 24.0      # dB per second release
    HOLD_S   = 1.5

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(30, 54)
        self.setToolTip("Output level — karaoke audio\n"
                        "Green: normal   Amber: loud   Red: near clipping (0 dB)")
        self._lv   = [0.0, 0.0]          # shown level, 0..1 of the dB range
        self._pk   = [0.0, 0.0]          # peak-hold marker
        self._pk_t = [0.0, 0.0]
        self._t    = time.monotonic()
        self._drawn = None

    def _norm(self, x: float) -> float:
        db = 20.0 * float(np.log10(max(float(x), 1e-6)))
        return max(0.0, min(1.0, (db - self.DB_FLOOR) / -self.DB_FLOOR))

    def set_levels(self, left: float, right: float):
        now = time.monotonic()
        dt  = min(0.25, max(0.0, now - self._t))
        self._t = now
        fall = dt * self.FALL_DB / -self.DB_FLOOR
        for i, x in enumerate((left, right)):
            n = self._norm(x)
            self._lv[i] = n if n >= self._lv[i] else max(n, self._lv[i] - fall)
            if n >= self._pk[i]:
                self._pk[i], self._pk_t[i] = n, now
            elif now - self._pk_t[i] > self.HOLD_S:
                self._pk[i] = max(self._lv[i], self._pk[i] - fall * 1.5)
        state = (round(self._lv[0], 3), round(self._lv[1], 3),
                 round(self._pk[0], 3), round(self._pk[1], 3))
        if state != self._drawn:          # repaint only when something moved
            self._drawn = state
            self.update()

    def _seg_color(self, frac: float) -> QColor:
        db = self.DB_FLOOR * (1.0 - frac)
        if db < -12.0:
            return QColor("#02df87")
        if db < -4.0:
            return QColor("#f0a500")
        return QColor("#ff4d6d")

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        p.setPen(QPen(QColor("#262626"), 1))
        p.setBrush(QColor("#0c0c0c"))
        p.drawRoundedRect(QRectF(0.5, 0.5, w - 1, h - 1), 5, 5)

        pad_x, pad_y, gap_x, gap_y = 5.0, 4.0, 4.0, 1.5
        col_w = (w - 2 * pad_x - gap_x) / 2.0
        seg_h = (h - 2 * pad_y - gap_y * (self.SEGS - 1)) / self.SEGS
        p.setPen(Qt.PenStyle.NoPen)
        for ch in range(2):
            x   = pad_x + ch * (col_w + gap_x)
            lit = int(round(self._lv[ch] * self.SEGS))
            pk  = min(self.SEGS - 1, int(self._pk[ch] * self.SEGS)) if self._pk[ch] > 0.02 else -1
            for sgm in range(self.SEGS):
                frac = (sgm + 0.5) / self.SEGS
                y = h - pad_y - (sgm + 1) * seg_h - sgm * gap_y
                c = self._seg_color(frac)
                if sgm < lit or sgm == pk:
                    p.setBrush(c)
                else:
                    off = QColor(c)
                    off.setAlpha(28)                 # unlit LED, faint tint
                    p.setBrush(off)
                p.drawRoundedRect(QRectF(x, y, col_w, seg_h), 1.2, 1.2)
        p.end()


# ── Screen picker for the audience window ───────────────────────────────────
class _ScreenCombo(QComboBox):
    """Lists the connected displays; refreshed every time it is opened."""
    about_to_show = pyqtSignal()

    def showPopup(self):
        self.about_to_show.emit()
        super().showPopup()


# ── V2.7: export / import of the library and the singer history ───────────
# Files are "JSON lines": a header line, then one line per row, so even a
# 300,000-song library is written and read in a stream (low memory) on a
# background thread. Library files also carry the track notes (comments,
# favourites, lengths). Imports never touch the online SongSlipDB library.
_XFER = {
    'library': {'table': 'songs',          'ext': 'kmlib',  'label': 'Library',
                'needed': ('title', 'cdg_path')},
    'history': {'table': 'singer_history', 'ext': 'kmhist', 'label': 'Singer History',
                'needed': ('singer_name', 'song_title')},
}


class DbTransferWorker(QThread):
    progress = pyqtSignal(int, int)          # done, total
    done     = pyqtSignal(bool, str, int)    # ok, message, rows

    def __init__(self, kind: str, mode: str, path: str, replace: bool = False):
        super().__init__()
        self._kind, self._mode, self._path, self._replace = kind, mode, path, replace

    def run(self):
        try:
            if self._mode == 'export':
                self._export()
            else:
                self._import()
        except Exception as e:
            print(f'[Transfer] {self._kind} {self._mode} error: {e}')
            self.done.emit(False, str(e), 0)

    def _export(self):
        spec  = _XFER[self._kind]
        table = spec['table']
        con   = get_db()
        cols  = [r[1] for r in con.execute(f"PRAGMA table_info({table})") if r[1] != 'id']
        total = con.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        tmp   = self._path + '.tmp'
        n = 0
        with open(tmp, 'w', encoding='utf-8', newline='\n') as fh:
            fh.write(json.dumps({
                'app': 'KaraokeMaxPro', 'kind': self._kind, 'version': APP_VERSION,
                'exported': datetime.now().isoformat(timespec='seconds'), 'count': total,
            }) + '\n')
            q = "SELECT " + ', '.join(f'"{c}"' for c in cols) + f" FROM {table}"
            for row in con.execute(q):
                rec = dict(zip(cols, tuple(row)))
                rec['_t'] = 'row'
                fh.write(json.dumps(rec, ensure_ascii=False) + '\n')
                n += 1
                if n % 2000 == 0:
                    self.progress.emit(n, total)
            if self._kind == 'library':
                for r in con.execute("SELECT key, duration_ms, comment, favorite FROM track_meta"):
                    fh.write(json.dumps({'_t': 'meta', 'key': r[0], 'duration_ms': r[1],
                                         'comment': r[2], 'favorite': r[3]},
                                        ensure_ascii=False) + '\n')
        con.close()
        os.replace(tmp, self._path)
        self.progress.emit(total, total)
        self.done.emit(True, f"Exported {n:,} {_XFER[self._kind]['label'].lower()} rows.", n)

    def _import(self):
        spec  = _XFER[self._kind]
        table = spec['table']
        with open(self._path, 'r', encoding='utf-8') as fh:
            try:
                head = json.loads(fh.readline() or '{}')
            except Exception:
                head = {}
            if head.get('app') != 'KaraokeMaxPro' or head.get('kind') not in _XFER:
                self.done.emit(False, "This is not a KaraokeMax Pro export file.", 0)
                return
            if head.get('kind') != self._kind:
                other = _XFER[head['kind']]['label']
                self.done.emit(False, f"This file is a {other} export, not a "
                                      f"{spec['label']} export.", 0)
                return
            total = int(head.get('count') or 0)

            con   = get_db()
            local = [r[1] for r in con.execute(f"PRAGMA table_info({table})") if r[1] != 'id']
            if self._replace:
                con.execute(f"DELETE FROM {table}")
                con.execute("DELETE FROM sqlite_sequence WHERE name=?", (table,))
            seen = set()
            if self._kind == 'history' and not self._replace:
                seen = {tuple(r) for r in con.execute(
                    "SELECT singer_name_lower, song_title_lower, played_at FROM singer_history")}

            added = done = 0
            sample_paths = []
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    rec = json.loads(line)
                except Exception:
                    continue
                if rec.get('_t') == 'meta':
                    if self._kind == 'library' and rec.get('key'):
                        # keeps this PC's own note when both have one
                        con.execute(
                            "INSERT OR IGNORE INTO track_meta (key, duration_ms, comment, favorite) "
                            "VALUES (?,?,?,?)",
                            (rec['key'], int(rec.get('duration_ms') or 0),
                             str(rec.get('comment') or ''), int(rec.get('favorite') or 0)))
                    continue
                done += 1
                if any(not rec.get(c) for c in spec['needed']):
                    continue
                if self._kind == 'history':
                    rec.setdefault('singer_name_lower', str(rec['singer_name']).lower())
                    rec.setdefault('song_title_lower',  str(rec['song_title']).lower())
                    k = (rec['singer_name_lower'], rec['song_title_lower'], rec.get('played_at'))
                    if k in seen:
                        continue
                    seen.add(k)
                cols = [c for c in local if c in rec and rec[c] is not None]
                cur = con.execute(
                    f"INSERT OR IGNORE INTO {table} (" + ', '.join(f'"{c}"' for c in cols) +
                    ") VALUES (" + ','.join('?' * len(cols)) + ")",
                    [rec[c] for c in cols])
                if cur.rowcount > 0:
                    added += 1
                    if self._kind == 'library' and len(sample_paths) < 300:
                        sample_paths.append(rec['cdg_path'])
                if done % 5000 == 0:
                    con.commit()
                    self.progress.emit(done, max(total, done))
            con.commit()
            con.close()
        self.progress.emit(max(total, done), max(total, done))

        msg = f"Imported {added:,} new {spec['label'].lower()} rows"
        if done - added:
            msg += f" ({done - added:,} already here or skipped)"
        msg += "."
        if sample_paths:
            missing = sum(1 for p in sample_paths
                          if not os.path.isfile(p[5:] if p.startswith('ZIP::') else p))
            if missing > len(sample_paths) // 2:
                msg += ("\n\nMany of these songs' files are not on this PC (the paths are from "
                        "the computer that exported them). Copy the song folders to the same "
                        "place, or scan your own folders instead.")
        if self._kind == 'library':
            msg += "\n\nYour online SongSlipDB library was not changed."
        self.done.emit(True, msg, added)


def _start_db_transfer(owner, kind: str, mode: str, on_done=None):
    """File picker + background transfer + progress box. Returns nothing;
    on_done(ok) runs on the UI thread when it finishes."""
    spec = _XFER[kind]
    w = getattr(owner, '_xfer_worker', None)
    if w is not None and w.isRunning():
        QMessageBox.information(owner, "Please wait", "An export or import is already running.")
        return
    parent = owner.window()
    filt = f"KaraokeMax {spec['label']} (*.{spec['ext']});;All (*)"
    replace = False
    if mode == 'export':
        path, _ = QFileDialog.getSaveFileName(
            parent, f"Export {spec['label']}",
            str(APP_DIR / f"{kind}_{datetime.now().strftime('%Y-%m-%d')}.{spec['ext']}"), filt)
        if not path:
            return
        if not path.lower().endswith('.' + spec['ext']):
            path += '.' + spec['ext']
    else:
        path, _ = QFileDialog.getOpenFileName(parent, f"Import {spec['label']}", str(APP_DIR), filt)
        if not path:
            return
        box = QMessageBox(parent)
        box.setWindowTitle(f"Import {spec['label']}")
        box.setIcon(QMessageBox.Icon.Question)
        box.setText(f"How should {os.path.basename(path)} be imported?")
        box.setInformativeText(
            "Add — keep everything you have and add what is new.\n"
            f"Replace — delete this PC's {spec['label'].lower()} first, then load the file.")
        add_b = box.addButton("Add", QMessageBox.ButtonRole.AcceptRole)
        rep_b = box.addButton("Replace", QMessageBox.ButtonRole.DestructiveRole)
        box.addButton("Cancel", QMessageBox.ButtonRole.RejectRole)
        box.exec()
        if box.clickedButton() is rep_b:
            if QMessageBox.question(
                parent, f"Replace {spec['label']}?",
                f"This deletes this PC's whole {spec['label'].lower()} before importing.\n\nContinue?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            ) != QMessageBox.StandardButton.Yes:
                return
            replace = True
        elif box.clickedButton() is not add_b:
            return

    prog = QProgressDialog(f"{'Exporting' if mode == 'export' else 'Importing'} "
                           f"{spec['label'].lower()}…", None, 0, 0, parent)
    prog.setWindowTitle(spec['label'])
    prog.setWindowModality(Qt.WindowModality.WindowModal)
    prog.setMinimumDuration(300)
    prog.setAutoClose(False)
    prog.setAutoReset(False)
    owner._xfer_prog = prog

    def _progress(n, total):
        if total > 0:
            prog.setMaximum(total)
            prog.setValue(min(n, total))

    def _finished(ok, msg, _rows):
        try:
            prog.close()
        except RuntimeError:
            pass
        if ok:
            QMessageBox.information(parent, spec['label'], msg)
        else:
            QMessageBox.warning(parent, spec['label'], f"That did not work.\n\n{msg}")
        if on_done:
            on_done(ok)

    worker = DbTransferWorker(kind, mode, path, replace)
    worker.progress.connect(_progress)
    worker.done.connect(_finished)
    owner._xfer_worker = worker
    worker.start()


class KaraokeMaxPro(QMainWindow):
    PAGE = 500

    def __init__(self):
        super().__init__()
        _warm_queue_icons()        # V2.7: queue-row icons ready before any paint
        self.setWindowTitle(f'KaraokeMax Pro V{APP_VERSION}')
        self.resize(1280, 820)
        self.setMinimumSize(900, 600)
        self._load_icon()

        self.deck = KaraokeDeck()
        self.deck.position_changed.connect(self._on_deck_pos)
        self.deck.playback_finished.connect(self._on_song_ended)
        self.deck.state_changed.connect(self._on_deck_state)
        self.deck.key_changed.connect(self._on_key_changed)
        self.deck.pitch_processing.connect(self._on_pitch_busy)
        self.deck.audio_device_error.connect(self._on_audio_device_error)

        self._current    = None
        self._mode       = "idle"
        self._cur_key    = 0
        self._lib_page   = 0
        self._lib_total  = 0
        self._lib_filter = "all"
        self._scan_worker       = None
        self._zip_worker        = None
        self._lib_search_worker = None
        self._save_hist_worker  = None
        self._add_zips_worker   = None
        self._clear_lib_worker  = None
        self._delete_track_worker = None
        self._swap_worker = None
        self._lib_edit_worker   = None
        self._local_rows        = []
        self._audience          = None

        self._lib_search_seq = 0

        self._panel_width       = 600        # host-configurable tabs panel width
        # ── V2.7 state ───────────────────────────────────────────────────────
        self._playing_item      = None       # queue row that is playing now
        self._starting_item     = None
        self._fair_rotation     = False
        self._next_singer_secs  = 10
        self._auto_cue          = False
        self._silence_end       = True
        self._dur_worker        = None
        self._dur_tried         = set()
        self._qr_dj_id          = ''
        self._qr_pm             = None
        self._qr_lines          = []
        self._qr_worker         = None
        self._update_worker     = None
        self._open_file_worker  = None
        self._bg_dialog         = None
        self._retired_workers   = []
        self._xfer_worker       = None       # library export/import         # searches cancelled but still finishing
        self._bg = BreakMusicPlayer(self)
        self._dur_probe_timer = QTimer(self)
        self._dur_probe_timer.setSingleShot(True)
        self._dur_probe_timer.setInterval(600)
        self._dur_probe_timer.timeout.connect(self._start_duration_probe)
        self._load_app_settings()
        _migrate_ssdb_creds()      # encrypt any plain-text saved password

        # V2.9: songs renamed / fixed in the library update in the queue too
        self._rn_con  = None
        self._rn_seen = None
        self._rn_timer = QTimer(self)
        self._rn_timer.setInterval(1000)
        self._rn_timer.timeout.connect(self._follow_library_renames)
        self._rn_timer.start()

        self._hist_timer = QTimer()
        self._hist_timer.setSingleShot(True)
        self._hist_timer.setInterval(20_000)
        self._hist_timer.timeout.connect(self._save_history)

        # ── Queue dequeue-delay mechanism ─────────────────────────────────────
        self._queue_pending_item:      Optional[QListWidgetItem] = None
        self._queue_remove_delay_secs: int  = 10
        self._auto_advance:            bool = False
        self._countdown_remaining:     int  = 0

        self._queue_remove_timer = QTimer()
        self._queue_remove_timer.setSingleShot(True)
        self._queue_remove_timer.timeout.connect(self._dequeue_pending)

        self._countdown_display_timer = QTimer()
        self._countdown_display_timer.setInterval(1000)
        self._countdown_display_timer.timeout.connect(self._update_countdown_display)

        # ── Requests tab flash state ──────────────────────────────────────────
        # Flashes the Requests tab yellow when new requests arrive.
        # Stops when the KJ clicks the Requests tab.
        self._req_flash_on:    bool  = False   # current flash phase
        self._req_flash_count: int   = 0       # new requests pending attention
        self._req_tab_is_amber: bool  = False
        self._req_flash_started: float = 0.0
        self._req_tab_clicked:   bool  = False 
        self._req_flash_timer          = QTimer()
        self._req_flash_timer.setInterval(500)
        self._req_flash_timer.timeout.connect(self._flash_requests_tab)

        self._load_queue_settings()

        self._build_ui()

        # ── V2.7 wiring ──────────────────────────────────────────────────────
        self.deck.auto_cue_enabled = self._auto_cue
        self.deck.silence_end      = self._silence_end
        self._load_break_music()
        self._bg.set_master(self.transport.vol.value())
        self._bg.state_changed.connect(self._bg_on_state)
        self._bg.track_changed.connect(self._bg_on_track)
        self.queue_w.files_dropped.connect(self._on_files_dropped)
        self.hist_tab.singer_renamed.connect(self._on_singer_renamed)
        self._vu_timer = QTimer(self)
        self._vu_timer.setInterval(50)
        self._vu_timer.timeout.connect(self._vu_tick)
        self._vu_timer.start()

        # ── Apply persisted global font (after _build_ui so tabs exist) ───────
        self._load_font_settings()

        # ── Restore saved window geometry (size / position / maximized) ───────
        if getattr(self, '_saved_geometry', None):
            try:
                from PyQt6.QtCore import QByteArray
                ba = QByteArray.fromBase64(
                    self._saved_geometry.encode('ascii')
                )
                self.restoreGeometry(ba)
                print('[App] Window geometry restored')
            except Exception as e:
                print(f'[App] Geometry restore error: {e}')

        # ── Wire Requests tab new-arrival signal ──────────────────────────────
        # Connected after _build_ui so req_tab and tabs both exist.
        self.req_tab.new_requests_arrived.connect(self._on_new_requests)
        self.tabs.currentChanged.connect(self._on_tab_changed)

        self._pos_timer = QTimer()
        self._pos_timer.setInterval(500)
        self._pos_timer.timeout.connect(self._tick)
        self._pos_timer.start()
        self._check_deps()

        # ── Crash-recovery snapshot ────────────────────────────────────────
        # Periodically persists "what's playing + position" to disk. The
        # file is cleared on every clean stop, song end, and app close, so
        # if it's still present on the NEXT launch, the previous run ended
        # abnormally (crash / hard kill) rather than cleanly.
        self._nowplaying_save_timer = QTimer()
        self._nowplaying_save_timer.setInterval(4000)
        self._nowplaying_save_timer.timeout.connect(self._save_nowplaying_state)
        self._nowplaying_save_timer.start()

        QTimer.singleShot(800, self._load_queue)

        # Runs after the queue has been restored, and after the main window
        # has had a chance to become visible, so the resume-prompt dialog
        # (if shown) appears cleanly over an already-drawn window.
        QTimer.singleShot(1500, self._check_crash_recovery)

        # Automatically opens the CDG/Audience window on launch, restoring
        # its last saved position (e.g. a connected TV or second monitor).
        QTimer.singleShot(1000, self._auto_open_audience_window)

        # (rowsMoved → _save_queue is already connected in _build_queue_tab;
        #  the second connection here saved the queue twice per drag.)

        QTimer.singleShot(8000, self._auto_update_check)
        QTimer.singleShot(20000, self._cleanup_update_files)
        QTimer.singleShot(0, lambda: (_iconize(self), _fit_buttons(self)))

    
    def _load_queue_settings(self):
        """
        CLASS: KaraokeMaxPro

        Load persisted queue settings from QUEUE_SETTINGS_FILE.
        Called in __init__ BEFORE _build_ui().

        auto_advance is intentionally NOT loaded from disk — it always
        starts as False regardless of any previously saved value.
        Only the remove-delay is restored from disk.
        If the file still contains an old 'auto_advance' key it is silently
        ignored — it has no effect on the runtime value.
        """

        try:
            if QUEUE_SETTINGS_FILE.exists():
                with open(str(QUEUE_SETTINGS_FILE), 'r', encoding='utf-8') as fh:
                    data = json.load(fh)

                delay = data.get('remove_delay_secs', 10)
                if isinstance(delay, int) and 0 <= delay <= 120:
                    self._queue_remove_delay_secs = delay

                auto = data.get('auto_advance', False)
                if isinstance(auto, bool):
                    self._auto_advance = auto

                fair = data.get('fair_rotation', False)
                if isinstance(fair, bool):
                    self._fair_rotation = fair

                print(
                    f'[QueueSettings] Loaded — '
                    f'delay={self._queue_remove_delay_secs}s  '
                    f'auto_advance={self._auto_advance}'
                )
            else:
                print('[QueueSettings] No settings file — using defaults')
        except Exception as e:
            print(f'[QueueSettings] Load error (using defaults): {e}')


    def _save_queue_settings(self):
        """
        CLASS: KaraokeMaxPro

        Persist queue settings to QUEUE_SETTINGS_FILE.
        auto_advance is intentionally NOT written — it always starts False
        on every launch so a previously saved True can never restore itself
        and silently re-enable auto-advance across restarts.
        Only the remove-delay value is persisted.
        """
        try:
            _atomic_write_json(
                QUEUE_SETTINGS_FILE,
                {
                    'remove_delay_secs': self._queue_remove_delay_secs,
                    'auto_advance':      self._auto_advance,
                    'fair_rotation':     self._fair_rotation,
                },
                indent=2,
            )
            print(
                f'[QueueSettings] Saved — '
                f'delay={self._queue_remove_delay_secs}s  '
                f'auto_advance={self._auto_advance}'
            )
        except Exception as e:
            print(f'[QueueSettings] Save error: {e}')

    def _load_app_settings(self):
        """Load persisted app-layout settings (panel width, window geometry)
        before _build_ui."""
        self._saved_geometry = None
        try:
            if APP_SETTINGS_FILE.exists():
                with open(str(APP_SETTINGS_FILE), 'r', encoding='utf-8') as fh:
                    data = json.load(fh)
                w = data.get('panel_width', 600)
                if isinstance(w, int) and 360 <= w <= 900:
                    self._panel_width = w
                geo = data.get('window_geometry', '')
                if isinstance(geo, str) and geo:
                    self._saved_geometry = geo   # base64, restored after show
                # V2.7
                ns = data.get('next_singer_secs', 10)
                if isinstance(ns, int) and 0 <= ns <= 20:
                    self._next_singer_secs = ns
                self._auto_cue    = bool(data.get('auto_cue', False))
                self._silence_end = bool(data.get('silence_end', True))
        except Exception as e:
            print(f'[App] Settings load error: {e}')

    def _save_app_settings(self):
        try:
            data = _atomic_read_json(APP_SETTINGS_FILE)
            data['panel_width'] = self._panel_width
            # Save window geometry as base64 (position, size, maximized state).
            try:
                from PyQt6.QtCore import QByteArray
                geo = bytes(self.saveGeometry().toBase64()).decode('ascii')
                data['window_geometry'] = geo
            except Exception as ge:
                print(f'[App] Geometry encode error: {ge}')
            _atomic_write_json(APP_SETTINGS_FILE, data, indent=2)
        except Exception as e:
            print(f'[App] Settings save error: {e}')

    def _apply_panel_width(self, width: int, persist: bool = True):
        """Apply the tabs-panel width live and optionally persist it."""
        width = max(360, min(900, int(width)))
        self._panel_width = width
        try:
            if getattr(self, '_right_panel', None) is not None:
                self._right_panel.setFixedWidth(width)
            if getattr(self, '_main_splitter', None) is not None:
                total = self._main_splitter.width()
                left_w = max(300, total - width - self._main_splitter.handleWidth())
                self._main_splitter.setSizes([left_w, width])
        except Exception as e:
            print(f'[App] Panel width apply error: {e}')

        try:
            sz = self.size()
            self.resize(sz.width() + 1, sz.height())
            QTimer.singleShot(0, lambda: self.resize(sz.width(), sz.height()))
        except Exception as e:
            print(f'[App] Panel width resize-nudge error: {e}')

        if persist:
            self._save_app_settings()

    def _load_icon(self):
        for p in [IMG_DIR/"icon.ico", IMG_DIR/"icon.png", IMG_DIR/"logo.png"]:
            if p.exists():
                ico=QIcon(str(p))
                if not ico.isNull(): self.setWindowIcon(ico); QApplication.instance().setWindowIcon(ico); return

    # ── UI build ──────────────────────────────────────────────────────────────
    def _build_ui(self):
        print('[DIAG] _build_ui called')
        self.setStyleSheet(SS)
        self.status_bar = QStatusBar(); self.setStatusBar(self.status_bar)

        # ── Log toolbar — sits at top of window, right-aligned ─────────────
        log_tb = self.addToolBar("Log")
        log_tb.setMovable(False)
        log_tb.setFloatable(False)
        log_tb.setStyleSheet(
            "QToolBar{"
            f"background:{DARK_BG};border-bottom:1px solid {BORDER};"
            "padding:1px 6px;spacing:4px;"
            "}"
            "QToolBar QLabel{"
            f"color:{TEXT_SECONDARY};font-size:10px;padding:0 4px;"
            "}"
        )

        # Spacer pushes everything to the far right
        _tb_spacer = QWidget()
        _tb_spacer.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred
        )
        log_tb.addWidget(_tb_spacer)

        _ver_lbl = QLabel(f"KaraokeMax Pro V{APP_VERSION}")
        _ver_lbl.setStyleSheet(
            f"color:{TEXT_SECONDARY};font-size:10px;background:transparent;"
        )
        log_tb.addWidget(_ver_lbl)

        log_tb.addSeparator()

        _log_btn = QPushButton("View Log")
        _log_btn.setFixedHeight(22)
        _log_btn.setStyleSheet(
            f"QPushButton{{background:transparent;border:1px solid {BORDER};"
            f"border-radius:3px;color:{TEXT_SECONDARY};font-size:10px;padding:0 8px;}}"
            f"QPushButton:hover{{border-color:{ACCENT};color:{ACCENT2};}}"
        )
        _log_btn.setToolTip(
            "View application log — copy and paste into a support email\n"
            "if you are experiencing playback issues."
        )
        _log_btn.clicked.connect(self._open_log_viewer)
        log_tb.addWidget(_log_btn)

        log_tb.addSeparator()
        self._settings_btn = QPushButton("Settings")
        self._settings_btn.setFixedHeight(22)
        self._settings_btn.setStyleSheet(
            f"QPushButton{{background:transparent;border:1px solid {BORDER};"
            f"border-radius:3px;color:{TEXT_SECONDARY};font-size:10px;padding:0 8px;}}"
            f"QPushButton::menu-indicator{{width:0px;}}"
            f"QPushButton:hover{{border-color:{ACCENT};color:{ACCENT2};}}"
        )
        self._settings_btn.setToolTip("Application settings")
        # Menu MUST be stored on self and parented to self — a locally-scoped
        # QMenu set via setMenu() gets garbage-collected while Qt still holds a
        # reference, causing a use-after-free heap crash (3221226505) on Win11.
        self._settings_menu = QMenu(self)
        self._settings_menu.setStyleSheet(SS)
        _act_font  = self._settings_menu.addAction("Font Settings")
        _act_panel = self._settings_menu.addAction("Panel Width")
        _act_font.triggered.connect(self._open_font_settings)
        _act_panel.triggered.connect(self._open_panel_width)
        self._settings_menu.addSeparator()
        # V2.7
        _act_bg   = self._settings_menu.addAction("Break Music")
        _act_next = self._settings_menu.addAction("Next Singer Notice")
        self._act_auto_cue = self._settings_menu.addAction("Auto-cue: skip silent intros")
        self._act_auto_cue.setCheckable(True)
        self._act_auto_cue.setChecked(self._auto_cue)
        self._act_auto_cue.setToolTip("Start karaoke tracks just before the music begins")
        self._act_silence = self._settings_menu.addAction("End songs at trailing silence")
        self._act_silence.setCheckable(True)
        self._act_silence.setChecked(self._silence_end)
        self._act_silence.setToolTip(
            "When a track ends with more than 3 seconds of silence, fade out\n"
            "and finish about 1 second after the music stops")
        _act_bg.triggered.connect(self._open_break_music)
        _act_next.triggered.connect(self._set_next_singer_secs)
        self._act_auto_cue.toggled.connect(self._toggle_auto_cue)
        self._act_silence.toggled.connect(self._toggle_silence_end)
        self._settings_menu.addSeparator()
        _act_upd = self._settings_menu.addAction("Check for Updates")
        _act_upd.triggered.connect(lambda: self._check_updates(manual=True))
        self._settings_btn.setMenu(self._settings_menu)
        log_tb.addWidget(self._settings_btn)

        central = QWidget(); self.setCentralWidget(central)
        root = QVBoxLayout(central); root.setSpacing(0); root.setContentsMargins(0,0,0,0)

        logo = self._make_logo()
        if logo: root.addWidget(logo)

        self.now_playing = NowPlayingBar(); root.addWidget(self.now_playing)

        splitter = QSplitter(Qt.Orientation.Horizontal); splitter.setHandleWidth(2)
        splitter.setStyleSheet(f"QSplitter::handle{{background:{BORDER};}}")
        self._main_splitter = splitter
        root.addWidget(splitter, 1)

        left = QWidget(); ll = QVBoxLayout(left); ll.setSpacing(0); ll.setContentsMargins(0,0,0,0)

        self.cdg_w = CDGWidget()
        self.yt_w  = YouTubeWidget()
        self.yt_w.ended.connect(self._on_song_ended)
        self.yt_w.hide()

        # Overlay sits in a stacked container so it tracks cdg_w geometry
        self.cdg_container = QWidget()
        self.cdg_container.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )
        cdg_stack = QVBoxLayout(self.cdg_container)
        cdg_stack.setContentsMargins(0, 0, 0, 0)
        cdg_stack.addWidget(self.cdg_w)

        self._cdg_overlay = CDGOverlay(self.cdg_container)
        self._cdg_overlay.setGeometry(self.cdg_w.geometry())

        ll.addWidget(self.cdg_container, 1)
        ll.addWidget(self.yt_w, 1)

        tf = QFrame(); tf.setStyleSheet(f"background:{PANEL_BG};border-top:1px solid {BORDER};"); tf.setFixedHeight(SZ(1, 180).height())
        tfl = QVBoxLayout(tf); tfl.setContentsMargins(0,0,0,0)
        self.transport = TransportBar()
        self.transport.play_pause.connect(self._on_play_pause)
        self.transport.stop_click.connect(self._on_stop)
        self.transport.next_click.connect(self._play_next)
        self.transport.prev_click.connect(lambda: self._on_seek(0))
        self.transport.seek_ms.connect(self._on_seek)
        self.transport.vol_change.connect(self._on_vol)
        self.transport.key_minus.connect(self._key_down)
        self.transport.key_plus.connect(self._key_up)
        self.transport.key_reset.connect(self._key_reset)
        self.transport.sync_nudge.connect(self._sync_nudge)        # V2.9.2
        self.transport.sync_reset.connect(lambda: self._sync_set(0))
        self._sync_ms  = 0
        self._sync_for = None
        self._sync_save_timer = QTimer(self)
        self._sync_save_timer.setSingleShot(True)
        self._sync_save_timer.setInterval(1000)
        self._sync_save_timer.timeout.connect(self._sync_save)
        self.transport.eq_changed.connect(self._on_eq_change)
        tfl.addWidget(self.transport); ll.addWidget(tf)

        aud_bar = QWidget()
        aud_bar.setStyleSheet(f"background:{DARK_BG};border-top:1px solid {BORDER};")
        aud_bar.setMinimumHeight(38)
        abl = QHBoxLayout(aud_bar); abl.setContentsMargins(10,4,10,4); abl.setSpacing(8)
        _aud_btn_h = SZ(1, 28).height()
        self.aud_open_btn = QPushButton("Open CDG Window")
        self.aud_open_btn.setObjectName("accent"); self.aud_open_btn.setMinimumHeight(_aud_btn_h)
        self.aud_open_btn.clicked.connect(self._toggle_audience_window)
        self.aud_fs_btn = QPushButton("Fullscreen")
        self.aud_fs_btn.setMinimumHeight(_aud_btn_h); self.aud_fs_btn.setEnabled(False)
        self.aud_fs_btn.clicked.connect(self._audience_fullscreen)
        donate_btn = QPushButton("Donate")
        donate_btn.setMinimumHeight(_aud_btn_h)
        donate_btn.setToolTip(f"Support KaraokeMax Pro V{APP_VERSION} — opens PayPal in your browser")
        donate_btn.setStyleSheet(
            "QPushButton { background:#1a1a1a; border:1px solid #f0a500;"
            " border-radius:4px; color:#f0a500; font-size:11px; font-weight:bold;"
            " padding:0 10px; }"
            "QPushButton:hover { background:#f0a500; color:#000; }"
        )
        donate_btn.clicked.connect(
            lambda: __import__('webbrowser').open(
                'https://www.paypal.com/ncp/payment/3VX3GJDDM6U8Q'
            )
        )
        self.aud_status_lbl = QLabel("CDG window: closed")
        self.aud_status_lbl.setObjectName("subtitle")
        # V2.7: break music between singers
        self.bg_btn = QPushButton("Break Music")
        self.bg_btn.setMinimumHeight(_aud_btn_h)
        self.bg_btn.setToolTip("Music between singers — playlist, volume and Autoplay")
        self.bg_btn.clicked.connect(self._open_break_music)
        self.bg_play_btn = _fa_button('play')
        self.bg_play_btn.setMinimumHeight(_aud_btn_h)
        self.bg_play_btn.setMinimumWidth(40)
        self.bg_play_btn.setToolTip("Play / pause break music")
        self.bg_play_btn.clicked.connect(self._bg_toggle)
        abl.addWidget(self.aud_open_btn); abl.addWidget(self.aud_fs_btn)
        abl.addWidget(self.bg_btn); abl.addWidget(self.bg_play_btn)
        abl.addWidget(donate_btn)
        abl.addStretch(); abl.addWidget(self.aud_status_lbl)
        ll.addWidget(aud_bar)

        right = QWidget(); right.setFixedWidth(self._panel_width)
        self._right_panel = right
        rl = QVBoxLayout(right); rl.setContentsMargins(6,6,6,6); rl.setSpacing(6)
        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_queue_tab(), "Queue")
        self.tabs.addTab(self._build_local_tab(), "Local CDG")
        self.hist_tab = SingerHistoryTab(); self.hist_tab.queue_req.connect(self._queue_from_history)
        self.tabs.addTab(self.hist_tab, "History")
        self.req_tab = RequestsTab()
        self.req_tab.add_to_queue.connect(self._queue_from_request)
        self.tabs.addTab(self.req_tab, "Requests")
        self.tabs.setIconSize(QSize(13, 13))     # V2.7: icons fit all five tabs
        rl.addWidget(self.tabs, 1)
        #Install event filter on tabBar to detect real user clicks vs
        # programmatic currentChanged signals fired by Qt's style engine.
        self.tabs.tabBar().installEventFilter(self)

        # Permanent tabBar stylesheet — no color: on non-selected tabs so
        # setTabTextColor() is not overridden by the style engine.
        # This is set ONCE and never changed — flash uses setTabTextColor only.
        self.tabs.tabBar().setStyleSheet(
            f"QTabBar::tab{{"
            f"background:{CARD_BG};"
            f"border:1px solid {BORDER};"
            f"padding:6px 10px;"
            f"border-bottom:none;"
            f"border-radius:4px 4px 0 0;"
            f"margin-right:2px;"
            f"font-size:12px;"
            f"}}"
            f"QTabBar::tab:selected{{"
            f"background:{PANEL_BG};"
            f"color:{ACCENT2};"
            f"}}"
        )
        # Set all tab text colours explicitly so they are not inherited
        # from the global SS which has color:{TEXT_PRIMARY} for all widgets.
        for _i in range(self.tabs.count()):
            self.tabs.tabBar().setTabTextColor(_i, QColor(TEXT_SECONDARY))


        splitter.addWidget(left); splitter.addWidget(right); splitter.setSizes([700, self._panel_width])

    def _make_logo(self):
        for p in [IMG_DIR/"logo.png", IMG_DIR/"icon.png"]:
            if p.exists():
                pm=QPixmap(str(p)); pm=pm.scaledToHeight(46, Qt.TransformationMode.SmoothTransformation)
                if not pm.isNull():
                    lbl=QLabel(); lbl.setPixmap(pm); lbl.setFixedHeight(50)
                    lbl.setContentsMargins(10,2,10,2)
                    lbl.setStyleSheet(f"background:{DARK_BG};border-bottom:1px solid {BORDER};")
                    return lbl
        return None

    # ── Local tab ─────────────────────────────────────────────────────────────
    def _build_local_tab(self):
        w  = QWidget()
        lo = QVBoxLayout(w)
        lo.setContentsMargins(8, 8, 8, 8)
        lo.setSpacing(6)

        # ── Header row ────────────────────────────────────────────────────────
        hr = QHBoxLayout()
        self.lib_cnt = QLabel("Library")
        self.lib_cnt.setObjectName("sub")
        hr.addWidget(self.lib_cnt)
        hr.addStretch()
        ob = QPushButton("Open File")
        ob.setFixedHeight(26)
        ob.clicked.connect(self._open_file)
        hr.addWidget(ob)
        lo.addLayout(hr)

        # ── Search bar ────────────────────────────────────────────────────────
        sr = QHBoxLayout()
        self.lib_edit = QLineEdit()
        self.lib_edit.setPlaceholderText(
            "Search title, artist, disc# — or try 'Brooks, Garth'…"
        )
        self.lib_edit.textChanged.connect(self._lib_search_delayed)
        sr.addWidget(self.lib_edit)
        go = _fa_button('magnifying-glass')
        go.setFixedSize(36, 34)
        go.clicked.connect(self._lib_search)
        sr.addWidget(go)
        lo.addLayout(sr)

        # ── Filter chips: All / Title / Artist / Disc ─────────────────────────
        chips = QHBoxLayout()
        chips.setSpacing(4)
        self._chips = {}
        for lbl, key in [("All", "all"), ("Title", "title"),
                          ("Artist", "artist"), ("Disc#", "disc")]:
            btn = QPushButton(lbl)
            btn.setCheckable(True)
            btn.setChecked(key == "all")
            btn.setFixedHeight(24)
            btn.setMinimumWidth(46)
            btn.clicked.connect(lambda _, k=key: self._set_filter(k))
            self._chips[key] = btn
            chips.addWidget(btn)
        chips.addStretch()
        lo.addLayout(chips)
        self._style_chips()

        # ── Busy / range labels ───────────────────────────────────────────────
        
        self.lib_busy_lbl = QLabel("")
        self.lib_busy_lbl.setObjectName("sub")
        self.lib_busy_lbl.setFixedHeight(18)
        lo.addWidget(self.lib_busy_lbl)

        self.lib_range = QLabel("")
        self.lib_range.setObjectName("sub")
        lo.addWidget(self.lib_range)

        # ── Table ─────────────────────────────────────────────────────────────
        self.lib_list = QTableWidget()
        self.lib_list.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.lib_list.setColumnCount(4)
        self.lib_list.setHorizontalHeaderLabels(['Disc', 'Track', 'Artist', 'Song'])
        self.lib_list.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
        )
        self.lib_list.setHorizontalScrollMode(
            QAbstractItemView.ScrollMode.ScrollPerPixel
        )
        self.lib_list.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
        )
        self.lib_list.setVerticalScrollMode(
            QAbstractItemView.ScrollMode.ScrollPerPixel
        )
        self.lib_list.setSortingEnabled(True)
        self.lib_list.setAlternatingRowColors(True)
        self.lib_list.setShowGrid(False)
        # One line per row, never cut with "…": columns are sized to their
        # longest entry after every search (_autosize_columns).
        self.lib_list.setWordWrap(False)
        self.lib_list.setTextElideMode(Qt.TextElideMode.ElideNone)
        self.lib_list.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.lib_list.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.lib_list.verticalHeader().setVisible(False)
        self.lib_list.verticalHeader().setDefaultSectionSize(SZ(1, 28).height())

        hh = self.lib_list.horizontalHeader()
        hh.setSortIndicatorShown(True)
        hh.setHighlightSections(False)
        hh.setStretchLastSection(False)   # MUST be False for horizontal scroll
        hh.setMinimumSectionSize(50)

        # All columns Interactive so user can drag to resize any of them
        for col in range(4):
            hh.setSectionResizeMode(col, QHeaderView.ResizeMode.Interactive)

        # Sensible default widths — user can drag these wider/narrower
        self.lib_list.setColumnWidth(0, 100)   # Disc
        self.lib_list.setColumnWidth(1, 55)    # Track
        self.lib_list.setColumnWidth(2, 180)   # Artist
        self.lib_list.setColumnWidth(3, 280)   # Title

        hh.setDefaultAlignment(
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        )
        hh.sortIndicatorChanged.connect(self._on_lib_sort)

        # Song (last column) stretches to fill spare width on resize.
        self._lib_fill_filter = _FillLastColumnFilter(self.lib_list)
        self.lib_list.setStyleSheet(
            f"QTableWidget::item:alternate{{background:#161616;}}"
        )
        self.lib_list.cellDoubleClicked.connect(self._lib_dbl)
        self.lib_list.setContextMenuPolicy(
            Qt.ContextMenuPolicy.CustomContextMenu
        )
        self.lib_list.customContextMenuRequested.connect(self._lib_ctx)
        lo.addWidget(self.lib_list, 1)

        # ── Pagination row ────────────────────────────────────────────────────
        nav = QHBoxLayout()
        nav.setSpacing(4)
        self.lib_prev = QPushButton("Prev")
        self.lib_prev.setFixedHeight(26)
        self.lib_prev.setEnabled(False)
        self.lib_prev.clicked.connect(self._lib_prev)
        self.lib_page_l = QLabel("")
        self.lib_page_l.setObjectName("sub")
        self.lib_next = QPushButton("Next")
        self.lib_next.setFixedHeight(26)
        self.lib_next.setEnabled(False)
        self.lib_next.clicked.connect(self._lib_next)
        nav.addWidget(self.lib_prev)
        nav.addStretch()
        nav.addWidget(self.lib_page_l)
        nav.addStretch()
        nav.addWidget(self.lib_next)
        lo.addLayout(nav)

        # ── Scan progress ─────────────────────────────────────────────────────
        self.scan_prog = QProgressBar()
        self.scan_prog.setFixedHeight(6)
        lo.addWidget(self.scan_prog)
        _set_progress_ghost(self.scan_prog, False)
        self.remote_sync_lbl = QLabel("")
        self.remote_sync_lbl.setStyleSheet(
            "font-size:10px;color:#02df87;background:transparent;"
        )
        self.remote_sync_lbl.setFixedHeight(14)
        lo.addWidget(self.remote_sync_lbl)

        # ── Scan / zip / clear buttons ────────────────────────────────────────
        br = QHBoxLayout()
        sc = QPushButton("Scan Folder")
        sc.setObjectName("accent")
        sc.clicked.connect(self._scan_folder)
        zb = QPushButton("Add ZIPs")
        zb.clicked.connect(self._add_zips)
        self.scan_stop = QPushButton("Stop")
        self.scan_stop.setFixedWidth(56)
        self.scan_stop.hide()
        self.scan_stop.clicked.connect(self._stop_scan)
        cl = QPushButton("Clear Library")
        cl.clicked.connect(self._clear_lib)
        br.addWidget(sc)
        br.addWidget(zb)
        br.addWidget(self.scan_stop)
        br.addStretch()
        br.addWidget(cl)
        lo.addLayout(br)

        # ── Play / queue buttons ──────────────────────────────────────────────
        br2 = QHBoxLayout()
        pn  = QPushButton("Play Now")
        pn.clicked.connect(self._lib_play_now)
        aq  = QPushButton("Add to Queue")
        aq.setObjectName("accent")
        aq.clicked.connect(self._lib_add_queue)
        br2.addWidget(pn)
        br2.addWidget(aq)
        br2.addStretch()
        lx = QPushButton("Export")
        lx.setToolTip("Save the whole local library (with comments and favourites) to a file")
        lx.clicked.connect(self._lib_export)
        li = QPushButton("Import")
        li.setToolTip("Load a library file (add to or replace this PC's local library)")
        li.clicked.connect(self._lib_import)
        br2.addWidget(lx)
        br2.addWidget(li)
        lo.addLayout(br2)

        # ── Debounce timer ────────────────────────────────────────────────────
        self._lib_search_t = QTimer()
        self._lib_search_t.setSingleShot(True)
        self._lib_search_t.setInterval(300)
        self._lib_search_t.timeout.connect(self._lib_search)

        QTimer.singleShot(300, self._lib_search)
        return w

    # ── Queue tab ─────────────────────────────────────────────────────────────
    def _build_queue_tab(self):
        w  = QWidget()
        lo = QVBoxLayout(w)
        lo.setContentsMargins(8, 8, 8, 8)
        lo.setSpacing(8)

        # ── Header row ────────────────────────────────────────────────────────
        hr = QHBoxLayout()
        self.q_cnt = QLabel("Queue (0)")
        self.q_cnt.setObjectName("title")
        hr.addWidget(self.q_cnt)
        hr.addStretch()

        # ── Auto-advance toggle ───────────────────────────────────────────────
        # Initialised with the value loaded from disk in __init__ via
        # _load_queue_settings(), so the button reflects the last saved state.
        self._auto_advance_btn = QPushButton(
            "AutoRemove: ON" if self._auto_advance else "AutoRemove: OFF"
        )
        self._auto_advance_btn.setCheckable(True)
        self._auto_advance_btn.setChecked(self._auto_advance)
        self._auto_advance_btn.setFixedHeight(26)
        self._auto_advance_btn.setMinimumWidth(100)
        # V2.7: the tooltip used to describe auto-play, which this button
        # has never done — it controls whether played songs leave the queue.
        self._auto_advance_btn.setToolTip(
            "AutoRemove ON  — a song leaves the queue a few seconds after it\n"
            "starts (set the delay on the right; press Stop in time to keep it).\n\n"
            "AutoRemove OFF — finished songs stay in the queue, dimmed and moved\n"
            "to the bottom (remove them with Remove or Clear)."
        )
        self._auto_advance_btn.setStyleSheet(
            f"QPushButton:checked{{"
            f"background:#0a2a1a;border:1px solid #02df87;"
            f"border-radius:4px;color:#02df87;"
            f"font-size:11px;font-weight:bold;padding:0 8px;}}"
            f"QPushButton:checked:hover{{"
            f"background:#0d3a22;border-color:#00c070;}}"
            f"QPushButton:!checked{{"
            f"background:#2a1a00;border:1px solid #f0a500;"
            f"border-radius:4px;color:#f0a500;"
            f"font-size:11px;font-weight:bold;padding:0 8px;}}"
            f"QPushButton:!checked:hover{{"
            f"background:#3a2400;border-color:#ffbb33;}}"
        )
        # _on_auto_advance_toggled is a class method of KaraokeMaxPro defined
        # directly below _build_queue_tab — NOT inside this method.
        self._auto_advance_btn.toggled.connect(self._on_auto_advance_toggled)
        hr.addWidget(self._auto_advance_btn)
        hr.addSpacing(6)

        # ── Delay icon + spinbox ──────────────────────────────────────────────
        delay_icon = _fa_label('stopwatch', 14, TEXT_SECONDARY)
        delay_icon.setToolTip(
            "Auto-remove delay: played song stays in queue for this many\n"
            "seconds before being removed. Press Stop within the window\n"
            "to keep it for replay. Set 0 to remove immediately."
        )
        hr.addWidget(delay_icon)

        self._delay_spinbox = QSpinBox()
        self._delay_spinbox.setRange(0, 120)
        self._delay_spinbox.setValue(self._queue_remove_delay_secs)
        self._delay_spinbox.setSuffix(" s")
        self._delay_spinbox.setFixedWidth(70)
        self._delay_spinbox.setFixedHeight(26)
        self._delay_spinbox.setToolTip(
            "Seconds before a playing song is removed from the queue.\n"
            "Stop within this window to keep it for replay.\n"
            "0 = remove immediately (classic behaviour)."
        )
        self._delay_spinbox.setStyleSheet(
            f"QSpinBox{{"
            f"background:{CARD_BG};"
            f"border:1px solid {BORDER};"
            f"border-radius:3px;"
            f"color:#c8c8c8;"
            f"padding:1px 4px;"
            f"font-size:11px;"
            f"}}"
            f"QSpinBox:focus{{"
            f"border:1px solid {ACCENT};"
            f"}}"
            f"QSpinBox::up-button{{"
            f"background:{CARD_BG};"
            f"border:none;"
            f"width:14px;"
            f"}}"
            f"QSpinBox::down-button{{"
            f"background:{CARD_BG};"
            f"border:none;"
            f"width:14px;"
            f"}}"
        )
        # Save to disk whenever the user changes the delay value.
        self._delay_spinbox.valueChanged.connect(self._on_delay_spinbox_changed)
        hr.addWidget(self._delay_spinbox)
        hr.addSpacing(8)

        cl = QPushButton("Clear")
        cl.setFixedWidth(70)
        hr.addWidget(cl)
        lo.addLayout(hr)

        # V2.7: rotation / played / import-export row
        r2 = QHBoxLayout()
        r2.setSpacing(6)
        self._fair_btn = QPushButton(
            "Rotation: Fair" if self._fair_rotation else "Rotation: Normal")
        self._fair_btn.setCheckable(True)
        self._fair_btn.setChecked(self._fair_rotation)
        self._fair_btn.setFixedHeight(26)
        self._fair_btn.setToolTip(
            "Normal — songs are added at the end.\n"
            "Fair — a singer's 2nd, 3rd… songs go into later rounds so nobody\n"
            "can fill the queue. Dragging or Play Next still overrides it.")
        self._fair_btn.setStyleSheet(
            f"QPushButton:checked{{background:#0a2a1a;border:1px solid #02df87;"
            f"color:#02df87;font-weight:bold;}}")
        self._fair_btn.toggled.connect(self._toggle_fair_rotation)
        self._fair_btn.setProperty('_kmp_nofit', True)
        self._size_fair_btn()
        ex = QPushButton("Export")
        ex.setFixedHeight(26)
        ex.setToolTip("Save the whole queue to a file you can load later")
        ex.clicked.connect(self._q_export)
        im = QPushButton("Import")
        im.setFixedHeight(26)
        im.setToolTip("Load a saved queue file (replaces the current queue)")
        im.clicked.connect(self._q_import)
        r2.addWidget(self._fair_btn)
        r2.addStretch()
        r2.addWidget(ex)
        r2.addWidget(im)
        lo.addLayout(r2)

        tip_row = QHBoxLayout()
        tip = QLabel(
            "Double-click to play  •  Drag to reorder or drop files  •  Right-click for options"
        )
        tip.setObjectName("sub")
        self.q_time_lbl = QLabel("")
        self.q_time_lbl.setObjectName("sub")
        self.q_time_lbl.setToolTip("Total length of the songs still to come")
        tip_row.addWidget(tip, 1)
        tip_row.addWidget(self.q_time_lbl)
        lo.addLayout(tip_row)

        # ── Queue list ────────────────────────────────────────────────────────
        self.queue_w = QueueList()
        self.queue_w.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOn
        )
        # One-line rows (QueueDelegate) as wide as their longest line, so the
        # horizontal scroll bar reaches the end of the longest title or
        # instruction. Adjust re-lays the rows out when the list is resized.
        self.queue_w.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
        )
        self.queue_w.setHorizontalScrollMode(
            QAbstractItemView.ScrollMode.ScrollPerPixel
        )
        self.queue_w.setResizeMode(QListView.ResizeMode.Adjust)
        self.queue_w.setUniformItemSizes(False)
        self.queue_w.setVerticalScrollMode(
            QAbstractItemView.ScrollMode.ScrollPerPixel
        )
        self.queue_w.setWordWrap(False)
        self.queue_w.setStyleSheet(
            f"QListWidget{{"
            f"background:{PANEL_BG};"
            f"border:1px solid {BORDER};"
            f"}}"
            "QScrollBar:vertical{"
            "background:#141414;width:12px;margin:0;"
            "border-left:1px solid #222;}"
            "QScrollBar::handle:vertical{"
            "background:#444;border-radius:5px;min-height:30px;margin:2px 2px;}"
            "QScrollBar::handle:vertical:hover{background:#666;}"
            "QScrollBar::add-line:vertical,"
            "QScrollBar::sub-line:vertical{height:0;}"
            "QScrollBar::add-page:vertical,"
            "QScrollBar::sub-page:vertical{background:none;}"
            "QScrollBar:horizontal{"
            "background:#141414;height:10px;margin:0;"
            "border-top:1px solid #222;}"
            "QScrollBar::handle:horizontal{"
            "background:#444;border-radius:4px;min-width:30px;margin:2px 2px;}"
            "QScrollBar::handle:horizontal:hover{background:#666;}"
            "QScrollBar::add-line:horizontal,"
            "QScrollBar::sub-line:horizontal{width:0;}"
            "QScrollBar::add-page:horizontal,"
            "QScrollBar::sub-page:horizontal{background:none;}"
            f"QListWidget::item{{padding:6px 8px;"
            f"border-bottom:1px solid #1e1e1e;}}"
            f"QListWidget::item:selected{{"
            f"background:{HIGHLIGHT_BG};color:{ACCENT2};"
            f"border-left:2px solid {ACCENT};}}"
            "QListWidget::item:hover:!selected{background:#1e1e1e;}"
        )
        self.queue_w.itemDoubleClicked.connect(self._q_dbl)
        self.queue_w.list_changed.connect(self._on_queue_list_changed)
        lo.addWidget(self.queue_w, 1)

        cl.clicked.connect(self._q_clear)

        # ── Bottom buttons ────────────────────────────────────────────────────
        br = QHBoxLayout()
        up = _fa_button('arrow-up')
        up.setFixedWidth(38)
        up.clicked.connect(self._q_up)
        dn = _fa_button('arrow-down')
        dn.setFixedWidth(38)
        dn.clicked.connect(self._q_down)
        rm = QPushButton("Remove")
        rm.clicked.connect(self._q_remove)
        nx = QPushButton("Next")
        nx.setObjectName("accent")
        nx.clicked.connect(self._play_next)
        br.addWidget(up)
        br.addWidget(dn)
        br.addWidget(rm)
        br.addStretch()
        br.addWidget(nx)
        lo.addLayout(br)

        self.queue_w.model().rowsMoved.connect(lambda *_: self._save_queue())

        return w


    # ── Helper toggled by the Auto-advance button ─────────────────────────────────
   
    def _on_auto_advance_toggled(self, checked: bool):
       
        self._auto_advance = checked
        self._auto_advance_btn.setText(
            "AutoRemove: ON" if checked else "AutoRemove: OFF"
        )
        self.status_bar.showMessage(
            "AutoRemove ON — songs leave the queue after they start."
            if checked else
            "AutoRemove OFF — finished songs move to the bottom, dimmed.",
            4000,
        )
        self._save_queue_settings()


    def _on_delay_spinbox_changed(self, value: int):
        
        self._queue_remove_delay_secs = value
        self._save_queue_settings()    


    def _q_cnt_update(self):
        # V2.7: count only songs still to sing; show the time they add up to.
        n = played = total_s = unknown = 0
        for i in range(self.queue_w.count()):
            it = self.queue_w.item(i)
            qi = it.data(Qt.ItemDataRole.UserRole) if it else None
            if qi is None:
                continue
            if getattr(qi, 'played', False):
                played += 1
                continue
            n += 1
            if it is self._playing_item:
                continue
            if qi.duration:
                total_s += int(qi.duration)
            else:
                unknown += 1
        self.q_cnt.setText(f"Queue ({n})" + (f"  ·  {played} played" if played else ""))
        if hasattr(self, 'q_time_lbl'):
            if total_s:
                self.q_time_lbl.setText(
                    f"{'≥ ' if unknown else ''}{_fmt_ms(total_s * 1000)} to go")
            else:
                self.q_time_lbl.setText("")
        # Update the tab badge — index 0 is always the Queue tab
        self.tabs.setTabText(
            0,
            f"Queue ({n})" if n > 0 else "Queue"
        )

    # ── Key change actions ────────────────────────────────────────────────────
    def _key_up(self):
        if self._mode=="cdg": self.deck.set_key_change(self._cur_key+1)
    def _key_down(self):
        if self._mode=="cdg": self.deck.set_key_change(self._cur_key-1)
    def _key_reset(self):
        if self._mode=="cdg": self.deck.set_key_change(0)

    def _on_key_changed(self, semitones):
        self._cur_key = semitones
        self.transport.set_key(semitones)

    def _on_eq_change(self, low: int, mid: int, high: int):
        """Apply 3-band EQ to the CDG deck. MP4/video audio goes through VLC
        which has its own processing — EQ only applies in CDG mode."""
        self.deck.set_eq(low, mid, high)
        self.yt_w.set_eq(low, mid, high)        # V2.7: MP4 / YouTube too

    def _on_pitch_busy(self, busy):
        self.transport.set_key_busy(busy)

    def _on_audio_device_error(self, msg: str):
        """
        CLASS: KaraokeMaxPro

       
        """
        print(f'[AudioDevice] {msg}')

        if self._mode == 'cdg':
            if self._queue_remove_timer.isActive():
                self._queue_remove_timer.stop()
            self._stop_now(keep_pending=True)

        self.status_bar.showMessage(
            "Audio device problem — see popup for details.", 8000
        )

        QMessageBox.warning(self, "Audio Device Problem", msg)

    # ── Deck callbacks ────────────────────────────────────────────────────────
    def _on_deck_pos(self, ms):
        if self._mode=="cdg":
            self.transport.update_pos(ms, self.deck.duration)

    def _on_deck_state(self, state):
        self.transport.set_playing(state=="playing")

    def _on_song_ended(self):
        
        # V2.7: remember the real length, then move the song to "played"
        if self._current is not None:
            if self._mode == 'cdg' and self.deck.duration:
                self._remember_duration(self._current, self.deck.duration)
            elif self._mode == 'youtube' and self.yt_w.duration():
                self._remember_duration(self._current, self.yt_w.duration())
        self._finish_playing_item(moved_on=True)
        self._hist_timer.stop()
        # Song finished cleanly — no crash-recovery resume needed next launch.
        self._clear_nowplaying_state()
        if self._current and self._current.singer:
            self._save_history()

        # ── Force-remove pending queue item ───────────────────────────────────
        if self._queue_remove_timer.isActive():
            self._queue_remove_timer.stop()
        self._dequeue_pending()

        # ── Stop CDG deck and cancel all pitch workers (rubberband) ───────────
        # deck.stop() sets _stop_event, closes the audio stream, cancels every
        # active PitchWorker (rubberband / FFmpeg) and clears the pending queue.
        # Safe to call here because _stop_event is already True when the audio
        # callback fires playback_finished — this just completes the teardown.
        if self._mode == "cdg":
            try:
                self.deck.stop()
            except Exception as e:
                print(f'[SongEnded] deck.stop error: {e}')

        # ── Clear the CDG overlay in the main window ──────────────────────────
        if hasattr(self, '_cdg_overlay'):
            try:
                self._cdg_overlay.hide()
            except Exception as e:
                print(f'[SongEnded] overlay hide error: {e}')

        # ── Clear the audience window ─────────────────────────────────────────
        # idle() stops the audience video surface and shows the logo so the
        # audience screen does not freeze on the last frame of the finished song.
        if self._audience and self._audience.isVisible():
            try:
                self._audience.idle()
            except Exception as e:
                print(f'[SongEnded] audience.idle error: {e}')

        # ── Reset UI state ────────────────────────────────────────────────────
        self._mode    = "idle"
        self._current = None
        self.transport.reset()
        self.now_playing.show_item(None)

        # ── Status bar ────────────────────────────────────────────────────────
        remaining = self.queue_w.count()
        if remaining > 0:
            self.status_bar.showMessage(
                f"Track finished — {remaining} "
                f"song{'s' if remaining != 1 else ''} in queue.  "
                f"Press  Next  or double-click a song to continue.",
                0,   # 0 = persist until the next action overwrites it
            )
        else:
            self.status_bar.showMessage(
                "Queue empty — all songs played.", 6000
            )
        self._bg_schedule_resume()            # V2.7: break music back on
        self._update_next_singer_display()

    # ── Playback ──────────────────────────────────────────────────────────────
    def _play_item(self, qi):
        """
        CLASS: KaraokeMaxPro

        Central play dispatch.

        A file-existence guard runs first so a missing/moved file never crashes
        a live set — the user is prompted to locate, skip, or remove.

        MP4 items (and video-only ZIPs) play through the VLC video surface
        (yt_w, _mode = "youtube" — names kept from the old YouTube player so
        seek / volume / stop / pause / end keep using the same code paths).

        YouTube was removed in V2.5. A YouTube entry left over from an older
        version (saved queue, history, crash recovery) is never played — it
        is skipped with a short status message.
        """
        if _is_youtube_item(qi):
            self.status_bar.showMessage(
                "Skipped a YouTube song — YouTube is no longer supported "
                "in KaraokeMax Pro.", 6000
            )
            print(f'[Play] Skipped old YouTube item: {getattr(qi, "title", "")}')
            return

        # ── File-existence guard (direct-play paths) ──────────────────────
        # Play Now / double-click / context-menu call _play_item directly. If
        # the file is missing, prompt (locate / skip / remove). There is no
        # queue item here (it=None); 'remove' simply won't play.
        _missing = self._qitem_missing_file(qi)
        if _missing:
            result = self._prompt_missing_file(qi, None, _missing)
            if result != 'locate':
                return
            # 'locate' — qi updated; fall through and play the found file.

        # ── Hot-switch detection ───────────────────────────────────────────
        # If we're currently playing an MP4 item (mode == "youtube") and the
        # NEXT item is also an MP4 played through yt_w, this is an instant
        # switch between two yt_w-driven items. In that case we
        # must NOT let _stop_now() tear down yt_w's player — that's what
        # caused the freeze (detach HWND -> background stop -> re-attach
        # racing the GPU driver). Instead we skip the teardown here and swap
        # media directly on the still-live player via switch_media() below.
        _hot_switch = (
            self._mode == "youtube"
            and self._current is not None
            and qi.kind == QItem.MP4
        )

        self._bg_fade_out_for_singer()        # V2.7: break music fades out
        if not getattr(qi, '_meta_key', ''):
            qi._meta_key = _meta_key_for_qi(qi)

        self._stop_now(skip_yt_stop=_hot_switch)

        self._current   = qi
        self._cur_key   = 0
        self.transport.set_key(0)

        if qi.kind == QItem.MP4:
            local_path = qi.url or qi.audio
            if not local_path or not os.path.isfile(local_path):
                self._on_cdg_file_not_found(qi)
                return
            self.cdg_container.hide()
            self.yt_w.show()
            self._mode = "youtube"
            self.transport.set_key_controls_enabled(False)
            self.yt_w.set_volume(self.transport.vol.value())
            if _hot_switch:
                self.yt_w.switch_media(local_path, [])
            else:
                self.yt_w.load_and_play(local_path, [])
            self.transport.set_playing(True)
            if self._audience and self._audience.isVisible():
                self._audience.show_youtube(
                    local_path, [], qi.title, qi.singer or ""
                )

        elif qi.kind == QItem.CDG:
            self.yt_w.hide()
            self.cdg_container.show()
            self._mode = "cdg"
            self.transport.set_key_controls_enabled(True)

            if qi.cdg.startswith('ZIP::'):
                zip_path = qi.cdg[5:]
                self.status_bar.showMessage(
                    f"Extracting {Path(zip_path).name}…"
                )
                self._zip_worker = ZipLoadWorker(zip_path)
                self._zip_worker.ready.connect(
                    lambda c, a, q=qi: self._zip_ready(c, a, q)
                )
                self._zip_worker.video_ready.connect(
                    lambda v, q=qi: self._zip_video_ready(v, q)
                )
                self._zip_worker.error.connect(
                    lambda e: self.status_bar.showMessage(
                        f"ZIP error: {e}", 6000
                    )
                )
                self._zip_worker.start()
                return

            self._start_cdg(qi)

        self.now_playing.show_item(qi)
        self.status_bar.showMessage(f"Now playing: {qi.title}", 5000)
        if qi.singer:
            self._hist_timer.start()
        self._save_nowplaying_state()

    def _qitem_missing_file(self, qi) -> str:
        """
        Return the path of the backing file if it is MISSING, else ''.

        - Old YouTube items (YouTube removed in V2.5) → always '' — they are
          skipped by the play paths before this check matters.
        - MP4 items → check the local video path.
        - CDG items → check the real .cdg path, or the ZIP path behind a
          'ZIP::' entry.

        A return value of '' means "safe to play". A non-empty string is the
        path that could not be found, suitable for showing to the host.
        """
        try:
            kind = getattr(qi, 'kind', '')

            if kind == QItem.YT:
                return ''   # old YouTube entry — skipped elsewhere, nothing to verify

            if kind == QItem.MP4:
                path = getattr(qi, 'url', '') or getattr(qi, 'audio', '')
                if path and not os.path.isfile(path):
                    return path
                return ''

            # CDG (including ZIP-backed)
            cdg = getattr(qi, 'cdg', '') or ''
            if cdg.startswith('ZIP::'):
                zip_path = cdg[5:]
                if zip_path and not os.path.isfile(zip_path):
                    return zip_path
                return ''
            if cdg and not os.path.isfile(cdg):
                return cdg
            return ''
        except Exception as e:
            print(f'[PlayGuard] Check error: {e}')
            return ''   # on any error, don't block playback

    def _prompt_missing_file(self, qi, it, missing_path: str) -> str:
        """
        Show the missing-file dialog and act on the choice.

        Returns 'locate' | 'skip' | 'remove' | 'cancel'.
          locate → qi re-pointed at chosen entry; plays; offers DB fix.
          skip   → keep item in queue, do not play.
          remove → item removed from queue.
          cancel → user dismissed (X/Esc): do NOTHING (keep item, don't play).
        `it` is the QListWidgetItem for the queue row (None for a direct play).
        """
        title = getattr(qi, 'title', None) or 'Unknown'
        dlg = MissingFileDialog(title, missing_path, parent=self)
        dlg.exec()

        if dlg.choice == 'locate' and dlg.chosen_entry:
            self._relink_qitem_from_entry(qi, dlg.chosen_entry)
            self.status_bar.showMessage(
                f"Using “{dlg.chosen_entry.get('title', title)}” "
                f"from your library.", 5000
            )
            self._offer_db_path_fix(qi, missing_path, dlg.chosen_entry)
            return 'locate'

        if dlg.choice == 'remove':
            if it is not None:
                row = self.queue_w.row(it)
                if row >= 0:
                    self.queue_w.takeItem(row)
                    self._q_cnt_update()
                    self._save_queue()
                    self._refresh_queue_counts()
            self.status_bar.showMessage(
                f"Removed “{title}” from the queue.", 5000
            )
            return 'remove'

        # skip OR window-X — keep the song in the queue, do not play.
        self.status_bar.showMessage(
            f"Kept “{title}” in the queue — file still missing.", 5000
        )
        return 'skip'

    def _relink_qitem_from_entry(self, qi, entry: dict):
        """
        Re-point a queue item at a chosen library row so it plays immediately.
        Rebuilds the play paths from the entry according to its kind.
        """
        try:
            cdg_path = entry.get('cdg_path', '') or ''
            if _is_video_file(cdg_path):
                qi.kind  = QItem.MP4
                qi.url   = cdg_path
                qi.audio = entry.get('audio_path', '') or cdg_path
                qi.cdg   = ''
            else:
                qi.kind    = QItem.CDG
                qi.cdg     = cdg_path
                qi.audio   = entry.get('audio_path', '') or ''
                qi.zip_src = entry.get('zip_source', '') or ''
            qi.disc  = entry.get('disc',  '') or qi.disc
            qi.track = entry.get('track', '') or qi.track
            self._save_queue()
        except Exception as e:
            print(f'[PlayGuard] Relink-from-entry error: {e}')

    def _offer_db_path_fix(self, qi, old_missing: str, entry: dict):
        """
        Ask whether to permanently update the library so the original, now-
        missing entry points at the chosen file. Updates the LOCAL DB and, if
        signed into SongSlipDB, the REMOTE library too.
        """
        new_path = entry.get('cdg_path', '') or ''
        if not new_path:
            return

        msg = QMessageBox(self)
        msg.setWindowTitle("Fix Library Path?")
        msg.setIcon(QMessageBox.Icon.Question)

        user_id   = getattr(self.req_tab, '_user_id',  '') or ''
        username  = getattr(self.req_tab, '_username', '') or ''
        signed_in = bool(user_id and username)

        remote_note = ("<br><br><i>You are signed in — your online SongSlipDB "
                       "library will be updated too.</i>") if signed_in else ""

        msg.setText(
            f"Update your library so this song permanently points to the "
            f"new location?<br><br>"
            f"<b>Old (missing):</b><br>{old_missing}<br><br>"
            f"<b>New:</b><br>{new_path}{remote_note}"
        )
        yes = msg.addButton("Fix Library", QMessageBox.ButtonRole.AcceptRole)
        no  = msg.addButton("No, Just This Once",
                            QMessageBox.ButtonRole.RejectRole)
        g = self.geometry()
        msg.show()
        msg.move(
            g.x() + (g.width()  - msg.width())  // 2,
            g.y() + (g.height() - msg.height()) // 2,
        )
        msg.exec()

        # Only proceed if the user EXPLICITLY clicked "Fix Library".
        # X / Esc make clickedButton() None → treated as "no", do nothing.
        if msg.clickedButton() is not yes:
            return

        # ── Local DB fix ──────────────────────────────────────────────────
        try:
            con = get_db()
            con.execute(
                "UPDATE songs SET cdg_path=?, audio_path=?, folder=?, "
                "zip_source=? WHERE cdg_path=? OR audio_path=? OR zip_source=?",
                (new_path,
                 entry.get('audio_path', '') or new_path,
                 os.path.dirname(new_path),
                 entry.get('zip_source', '') or '',
                 old_missing, old_missing, old_missing)
            )
            con.commit()
            con.close()
            self._lib_search()
            print(f'[PlayGuard] Local DB path fixed: {old_missing} → {new_path}')
        except Exception as e:
            print(f'[PlayGuard] Local DB fix error: {e}')
            self.status_bar.showMessage(f"Could not update library: {e}", 6000)
            return

        # ── Remote DB fix (only if signed in) ─────────────────────────────
        if signed_in:
            # The chosen entry's real on-disk file (strip ZIP:: if present).
            real_old = old_missing[5:] if old_missing.startswith('ZIP::') \
                else old_missing
            real_new = new_path[5:] if new_path.startswith('ZIP::') \
                else new_path
            self._pathfix_remote_worker = RemotePathFixWorker(
                user_id, username, real_old, real_new,
                entry.get('artist', '') or getattr(qi, 'title', ''),
                entry.get('title',  '') or getattr(qi, 'title', ''),
                entry.get('disc',   '') or '',
                entry.get('track',  '') or '',
            )
            self._pathfix_remote_worker.done.connect(
                self._on_pathfix_remote_done
            )
            self._pathfix_remote_worker.start()
            self.status_bar.showMessage(
                "Local library fixed — updating online library…", 5000
            )
        else:
            self.status_bar.showMessage("Library path updated.", 5000)

    def _on_pathfix_remote_done(self, ok: bool, rows: int, err: str):
        if ok:
            print(f'[PlayGuard] Remote DB path fixed — {rows} row(s)')
            self.status_bar.showMessage(
                f"Online library updated ({rows} row(s)).", 5000
            )
        else:
            print(f'[PlayGuard] Remote DB fix FAILED: {err}')
            self.status_bar.showMessage(
                f"Local fixed; online update failed: {err}", 6000
            )

    def _relink_qitem(self, qi, old_path: str, new_path: str):
        """
        Point a queue item at a newly-located file and update the database so
        the fix persists. Handles ZIP-backed CDG, plain CDG, and MP4 kinds.
        """
        kind = getattr(qi, 'kind', '')
        try:
            if kind == QItem.MP4:
                qi.url   = new_path
                qi.audio = new_path
                db_old = old_path
                db_new = new_path

            elif kind == QItem.CDG and (qi.cdg or '').startswith('ZIP::'):
                qi.cdg     = f'ZIP::{new_path}'
                qi.zip_src = new_path
                db_old = f'ZIP::{old_path}'
                db_new = f'ZIP::{new_path}'

            else:  # plain CDG
                qi.cdg = new_path
                db_old = old_path
                db_new = new_path

            # Persist the new path in the library DB.
            con = get_db()
            con.execute(
                "UPDATE songs SET cdg_path=?, audio_path=?, folder=?, "
                "zip_source=CASE WHEN zip_source=? THEN ? ELSE zip_source END "
                "WHERE cdg_path=?",
                (db_new,
                 new_path if kind == QItem.MP4 else db_new,
                 os.path.dirname(new_path),
                 old_path, new_path,
                 db_old)
            )
            con.commit()
            con.close()
            print(f'[PlayGuard] Relinked in DB: {db_old} → {db_new}')
        except Exception as e:
            print(f'[PlayGuard] Relink error: {e}')

        self._save_queue()


    def _handle_missing_file(self, qi, missing_path: str, advance: bool):
        """
        Handle a queue item whose backing file is missing. Shows a clear,
        NON-BLOCKING status message (no modal dialog — a popup must never
        freeze a live set) and, if advance=True, moves to the next song.
        """
        name = getattr(qi, 'title', None) or os.path.basename(missing_path) or 'Unknown'
        print(f'[PlayGuard] MISSING FILE for "{name}": {missing_path}')

        self.status_bar.showMessage(
            f"File not found for “{name}” — it may have been moved or "
            f"deleted. Skipping.", 7000
        )

        # Clear the now-playing bar so it doesn't show a track that never loaded.
        try:
            self._current = None
            self.now_playing.show_item(None)
        except Exception:
            pass

        if advance:
            # Defer so the status message paints and any teardown settles
            # before the next song loads.
            QTimer.singleShot(400, self._play_next)


    def _zip_ready(self, cdg, audio, qi):
        # V2.7: play the extracted files, then point the item back at its
        # ZIP. Before, the queue and Singer History kept the temporary
        # extract path, which is wiped on close — a replayed or restored
        # song then showed "file not found".
        zip_cdg, zip_audio = qi.cdg, qi.audio
        qi.cdg   = cdg
        qi.audio = audio
        self._start_cdg(qi)
        # Only if the item still points at THIS extract — a "find another
        # version" dialog inside _start_cdg may have switched songs.
        if zip_cdg.startswith('ZIP::') and qi.cdg == cdg:
            qi.cdg   = zip_cdg
            qi.audio = zip_audio
        self.now_playing.show_item(qi)
        self.status_bar.showMessage(f"Now playing: {qi.title}", 5000)
        if qi.singer:
            self._hist_timer.start()
        self._save_nowplaying_state()

    def _zip_video_ready(self, video_path: str, qi):
        """
        A ZIP that contained a karaoke video (a downloaded MP4) has been
        extracted — play the extracted video through the VLC video surface.

        _play_item's CDG branch set _mode='cdg' before spawning the extractor;
        here we flip to 'youtube' since the actual playback uses the VLC video
        surface, not the CDG deck.
        """
        if not video_path or not os.path.isfile(video_path):
            self.status_bar.showMessage(
                "ZIP video could not be extracted.", 6000
            )
            return
        self.cdg_container.hide()
        self.yt_w.show()
        self._mode = "youtube"
        self.transport.set_key_controls_enabled(False)
        self.yt_w.set_volume(self.transport.vol.value())
        self.yt_w.load_and_play(video_path, [])
        self.transport.set_playing(True)
        if self._audience and self._audience.isVisible():
            self._audience.show_youtube(
                video_path, [], qi.title, qi.singer or ""
            )
        self.now_playing.show_item(qi)
        self.status_bar.showMessage(f"Now playing: {qi.title}", 5000)
        if qi.singer:
            self._hist_timer.start()
        self._save_nowplaying_state()


    def _start_cdg(self, qi):
        """
        CLASS: KaraokeMaxPro

        Load and begin playing a CDG track.

        VLC native-window fix summary
        ──────────────────────────────
        • CDGWidget now carries WA_NativeWindow so its HWND is created once
          at construction time and never changes, even across show/hide cycles.
        • remove_video_window() now calls set_hwnd(0) before stop()/release()
          so VLC surrenders the handle cleanly before the player is torn down.
        • _attach_cdg_and_play() validates the HWND and widget visibility
          before passing the handle to VLC, and retries after 100 ms if the
          widget is not yet realised by the compositor.
        • QApplication.processEvents() has been removed from _q_dbl() so VLC
          shutdown events cannot fire between stop() and re-attach.

        150 ms VLC-attach delay
        ────────────────────────
        Kept so the Win11 DWM compositor has time to finish compositing the
        widget stack after show() before we hand the HWND to VLC.  Without
        this delay VLC occasionally receives the HWND before the window is
        fully realised and falls back to its native D3D9 window on systems
        with slower integrated GPUs.
        """
        self.cdg_container.show()
        self.cdg_w.show()

        # Force native window creation NOW so winId() is stable and
        # identical across all subsequent calls in this method chain.
        self.cdg_w.winId()

        # Position and show the black overlay to blank the surface during load
        # so the user sees no partial frame or leftover content from the last song.
        self._cdg_overlay.setGeometry(
            0, 0,
            self.cdg_container.width(),
            self.cdg_container.height()
        )
        self._cdg_overlay.fade_in()

        # Fully detach and release any VLC player that was previously attached
        # to this HWND.  remove_video_window() now calls set_hwnd(0) first so
        # the D3D9 renderer surrenders the handle before teardown — this is the
        # key step that prevents the native-window fallback during shutdown.
        try:
            old_wid = int(self.cdg_w.winId())
            if old_wid > 0 and old_wid in self.deck._video_players:
                self.deck.remove_video_window(old_wid)
                self.cdg_w._attached = False
        except Exception as ex:
            print(f'[StartCDG] Detach error: {ex}')

        if not os.path.isfile(qi.cdg) and not qi.cdg.startswith('ZIP::'):
            self._on_cdg_file_not_found(qi)
            return

        _preset_key = getattr(qi, 'key', 0) or 0
        ok = self.deck.load_file(
            qi.cdg,
            initial_key=_preset_key if _preset_key else None
        )
        if not ok:
            self._on_cdg_load_failed(qi)
            return

        if _preset_key:
            self.status_bar.showMessage(
                f"Now playing: {qi.title}  —  "
                f"preparing key {_preset_key:+d}…",
                8000
            )

        # V2.7: song overview + real length
        self.transport.set_waveform(self.deck.waveform, self.deck._end_ratio)
        self._remember_duration(qi, self.deck.duration)

        self.deck.set_volume(self.transport.vol.value())

        # Defer VLC HWND attach by 150 ms.  _attach_cdg_and_play() will
        # validate the HWND and widget visibility before proceeding and will
        # retry automatically if the widget is not yet realised.
        QTimer.singleShot(150, self._attach_cdg_and_play)

        if self._audience and self._audience.isVisible():
            # Audience attach is 10 ms after the main attach so that the
            # main CDG surface always gets its HWND registered first.  Both
            # will be playing before _start_videos() fires at t=250 ms.
            QTimer.singleShot(
                160,
                lambda: self._audience.attach_deck(self.deck)
            )
            self._audience.show_cdg(qi.title, qi.singer or "")


    def _attach_cdg_and_play(self):
        """
        CLASS: KaraokeMaxPro

        Called 150 ms after _start_cdg via QTimer.singleShot.
        Attaches the CDG widget HWND to the VLC player and starts playback.

        Guard against mode changes during the delay
        ────────────────────────────────────────────
        If the user pressed Stop or a new item was played during the 150 ms
        window, _mode will no longer be "cdg" or _current will be None.
        Bail silently in that case — the overlay has already been hidden by
        _stop_now() / _on_song_ended() so nothing leaks visually.

        HWND and visibility validation
        ────────────────────────────────
        winId() can still return 0 on a very slow system if the native
        window has not been created yet even after 150 ms (e.g. heavy
        CPU load from rubberband during pitch processing).  Similarly,
        the container might not yet be visible.  In either case retry
        after 100 ms rather than passing an invalid handle to VLC.
        """
        if self._mode != "cdg" or self._current is None:
            # Mode changed while waiting — do not attach.
            print('[AttachCDG] Mode changed during delay — attach aborted')
            return

        try:
            wid = int(self.cdg_w.winId())

            # Validate HWND.
            if wid <= 0:
                print(f'[AttachCDG] winId={wid} not yet valid — retrying in 100 ms')
                QTimer.singleShot(100, self._attach_cdg_and_play)
                return

            # Validate visibility — compositor must have processed show().
            if not self.cdg_w.isVisible() or not self.cdg_container.isVisible():
                print('[AttachCDG] Widget not yet visible — retrying in 100 ms')
                QTimer.singleShot(100, self._attach_cdg_and_play)
                return

            self.cdg_w.attach(self.deck)
            self.deck.play()
            # Fade the black overlay out after VLC has rendered its first frame.
            QTimer.singleShot(400, self._cdg_overlay.fade_out)

        except Exception as e:
            print(f'[AttachCDG] attach/play error: {e}')
            import traceback
            traceback.print_exc()

    def _on_play_pause(self):
        
        if not self._current:
            self._play_next()
            return

        if self._mode == "youtube":
            try:
                self.yt_w.pause()
                self.transport.set_playing(self.yt_w._playing)
                # Mirror pause/resume on the audience window's independent
                # VLC instance so both surfaces stay in sync.
                if self._audience and self._audience.isVisible():
                    if hasattr(self._audience, 'pause_youtube'):
                        self._audience.pause_youtube()
                    else:
                        print(
                            '[PlayPause] AudienceWindow.pause_youtube not found — '
                            'add the method to AudienceWindow as documented.'
                        )
            except Exception as e:
                print(f'[PlayPause] Video pause error: {e}')
                import traceback
                traceback.print_exc()

        elif self._mode == "cdg":
            try:
                if self.deck.is_playing:
                    self.deck.pause()
                else:
                    self.deck.play()
            except Exception as e:
                print(f'[PlayPause] CDG pause error: {e}')
                import traceback
                traceback.print_exc()

    def _on_stop(self):
        
        self._stop_now(keep_pending=True)
        self._bg_schedule_resume()            # V2.7: break music back on

    def _stop_now(self, keep_pending: bool = False, skip_yt_stop: bool = False):
        """
        CLASS: KaraokeMaxPro

        skip_yt_stop: when True, the caller (a hot MP4-to-MP4 instant
        switch in _play_item) is about to reuse the
        still-live yt_w player via switch_media() instead of tearing it
        down — so we must NOT call yt_w.stop() here, or we'd be right
        back to detaching the HWND and racing the background stop
        thread that caused the freeze in the first place.
        """
        self._hist_timer.stop()
        # V2.7: a queue song we are moving away from is marked played
        # (AutoRemove OFF); a manual Stop keeps it in place for a replay.
        self._finish_playing_item(moved_on=not keep_pending)
        # Any stop (Stop button, or the internal stop-before-play-next at
        # the top of _play_item) clears the crash-recovery snapshot. If a
        # new track is about to start, _play_item re-saves a fresh snapshot
        # moments later — this file only survives to the next launch if the
        # app never got the chance to reach a clean stop at all (a crash).
        self._clear_nowplaying_state()

        # ── Queue removal timers ──────────────────────────────────────────────
        remove_timer    = getattr(self, '_queue_remove_timer',      None)
        countdown_timer = getattr(self, '_countdown_display_timer', None)

        if remove_timer is not None and remove_timer.isActive():
            remove_timer.stop()
        if countdown_timer is not None:
            countdown_timer.stop()
        if hasattr(self, '_countdown_remaining'):
            self._countdown_remaining = 0

        # ── Queue pending item ────────────────────────────────────────────────
        if keep_pending:
            had_pending = getattr(self, '_queue_pending_item', None) is not None
            if hasattr(self, '_queue_pending_item'):
                self._queue_pending_item = None
            if had_pending:
                self.status_bar.showMessage(
                    "Stopped — song kept in queue for replay.", 4000
                )
        else:
            if hasattr(self, '_dequeue_pending'):
                self._dequeue_pending()

        # ── Stop playback surfaces ────────────────────────────────────────────
        if hasattr(self, '_cdg_overlay'):
            try:
                self._cdg_overlay.hide()
            except Exception:
                pass

        if self._mode == "youtube" and not skip_yt_stop:
            try:
                self.yt_w.stop()
            except Exception as e:
                print(f'[StopNow] yt_w.stop error: {e}')
        elif self._mode == "cdg":
            try:
                self.deck.stop()
            except Exception as e:
                print(f'[StopNow] deck.stop error: {e}')

        self._mode    = "idle"
        self._current = None
        self.transport.reset()
        self.now_playing.show_item(None)

        if self._audience and self._audience.isVisible() and not skip_yt_stop:
            try:
                self._audience.idle()
            except Exception as e:
                print(f'[StopNow] audience.idle error: {e}')

    def _on_seek(self, ms):
        
        if self._mode == "youtube":
            self.yt_w.seek(ms)
            if self._audience and self._audience.isVisible():
                self._audience.seek_youtube(ms)
        elif self._mode == "cdg":
            self.deck.seek(ms)

    def _on_vol(self, v):
        if self._mode=="youtube": self.yt_w.set_volume(v)
        elif self._mode=="cdg":   self.deck.set_volume(v)
        self._bg.set_master(v)                # V2.7: one master volume

    def _tick(self):
        # V2.7
        self._check_request_qr()
        self._update_next_singer_display()
        if self._mode=="youtube":
            pos=self.yt_w.position(); dur=self.yt_w.duration()
            self.transport.update_pos(pos,dur)
            if dur > 0 and self._current is not None and not self._current.duration:
                self._remember_duration(self._current, dur)
            if self._video_start_failed():      # V2.7: never started → release
                return
            self.yt_w.check_ended()

    def _play_next(self):

        # V2.7: the first song that is not played and not the one playing
        # right now. (item(0) was used before — pressing Next during the
        # AutoRemove delay replayed the song that was already playing.)
        row = self._next_queue_row()
        if row < 0:
            self.status_bar.showMessage(
                "Queue empty." if self.queue_w.count() == 0
                else "No songs left to sing — every song is marked played.", 4000)
            return
        it = self.queue_w.item(row)
        qi = it.data(Qt.ItemDataRole.UserRole)

        # ── Old YouTube entry (YouTube removed in V2.5) ───────────────────
        # Normally filtered out when the queue is loaded; if one is still
        # here, drop it quietly and move on to the next song.
        if _is_youtube_item(qi):
            self.queue_w.takeItem(0)
            print(f'[PlayNext] Removed old YouTube item: {getattr(qi, "title", "")}')
            self.status_bar.showMessage(
                "Removed a YouTube song from the queue — YouTube is no "
                "longer supported in KaraokeMax Pro.", 6000
            )
            self._q_cnt_update()
            self._save_queue()
            self._play_next()
            return

        # ── File-existence guard ──────────────────────────────────────────
        # If the backing file is missing, ask the user what to do: locate it,
        # skip (keep in queue), or remove it.
        _missing = self._qitem_missing_file(qi)
        if _missing:
            result = self._prompt_missing_file(qi, it, _missing)
            if result != 'locate':
                # skip or remove — do not play; stop here.
                self._q_cnt_update()
                self._save_queue()
                return
            # 'locate' — qi now points at the found file; fall through and
            # play it normally below.

        # _play_item → _stop_now(keep_pending=False) clears old pending;
        # register the new pending item only after that has happened.
        self._starting_item = it
        self._play_item(qi)
        self._starting_item = None
        if self._current is qi:
            self._set_playing_item(it)
        if self._auto_advance:
            self._queue_pending_item = it
            self._start_countdown_display(qi.title)
            self._queue_remove_timer.start(self._queue_remove_delay_secs * 1000)
        else:
            self._queue_pending_item = None
            self.status_bar.showMessage(f"Now playing: {qi.title[:52]}", 5000)
        self._q_cnt_update()
        self._save_queue()

    # ── History saving — fully off the main thread ────────────────────────────

    def _save_history(self):
        """Launch SaveHistoryWorker so no DB work happens on the main thread."""
        if not self._current or not self._current.singer:
            return
        # Cancel a previous in-flight save if somehow it's still running
        if self._save_hist_worker and self._save_hist_worker.isRunning():
            return
        self._save_hist_worker = SaveHistoryWorker(self._current)
        self._save_hist_worker.done.connect(self._on_history_saved)
        self._save_hist_worker.start()

    def _on_history_saved(self):
        """Called back on the main thread once the DB write completes."""
        self.hist_tab.load()

    # ── Local library — all DB access via LibrarySearchWorker ────────────────

    def _style_chips(self):
        for key,btn in self._chips.items():
            if key==self._lib_filter:
                btn.setStyleSheet(f"QPushButton{{background:{ACCENT};border:1px solid {ACCENT};color:white;border-radius:4px;font-size:11px;font-weight:bold;}}QPushButton:hover{{background:{ACCENT2};}}")
            else:
                btn.setStyleSheet(f"QPushButton{{background:{CARD_BG};border:1px solid {BORDER};color:{TEXT_SECONDARY};border-radius:4px;font-size:11px;}}QPushButton:hover{{border-color:{ACCENT};color:{TEXT_PRIMARY};}}")

    def _set_filter(self, k: str):
        """Called when a chip filter button is clicked."""
        if self._lib_filter == k:
            return   # already on this filter — do nothing
        self._lib_filter = k
        self._lib_page   = 0
        self._style_chips()

        # Cancel any in-flight worker immediately
        if self._lib_search_worker and self._lib_search_worker.isRunning():
            self._lib_search_worker.cancel()

        # Stop the debounce timer so it doesn't fire a stale search
        self._lib_search_t.stop()

        # Clear the table immediately so the UI doesn't show stale data
        self.lib_list.setSortingEnabled(False)
        self.lib_list.setUpdatesEnabled(False)
        self.lib_list.clearContents()
        self.lib_list.setRowCount(0)
        self.lib_list.setUpdatesEnabled(True)
        self.lib_list.setSortingEnabled(True)

        self.lib_busy_lbl.setText("Searching…")

        # Fire immediately — chip click is deliberate, no debounce needed
        self._lib_search(reset=True)
    
    def _lib_search_delayed(self, _):
        """
        CLASS: KaraokeMaxPro
        """
        self._lib_page = 0

        if self._lib_search_worker and self._lib_search_worker.isRunning():
            self._lib_search_worker.cancel()

        self._lib_search_t.stop()
        self._lib_search_t.setInterval(800)   # 800 ms debounce
        self._lib_search_t.start()
    
    def _lib_prev(self):
        if self._lib_page > 0:
            if self._lib_search_worker and self._lib_search_worker.isRunning():
                self._lib_search_worker.cancel()
            self._lib_search_t.stop()
            self._lib_page -= 1
            self._lib_search(reset=False)

    def _lib_next(self):
        if self._lib_page < max(0, (self._lib_total - 1) // self.PAGE):
            if self._lib_search_worker and self._lib_search_worker.isRunning():
                self._lib_search_worker.cancel()
            self._lib_search_t.stop()
            self._lib_page += 1
            self._lib_search(reset=False)

    def _lib_search(self, reset: bool = True):
        """
        CLASS: KaraokeMaxPro
        
        """
        if reset:
            self._lib_page = 0

        if self._lib_search_worker and self._lib_search_worker.isRunning():
            self._lib_search_worker.cancel()
            # V2.7: keep a reference until it really stops — replacing the
            # only reference let Python destroy a still-running QThread
            # while typing in the search box (a known Win11 crash cause).
            _old = self._lib_search_worker
            self._retired_workers.append(_old)
            _old.finished.connect(
                lambda o=_old: self._retired_workers.remove(o)
                if o in self._retired_workers else None)

        self._lib_search_seq += 1
        seq = self._lib_search_seq
        q   = self.lib_edit.text().strip()

        worker = LibrarySearchWorker(
            query       = q,
            filter_mode = self._lib_filter,
            page        = self._lib_page,
            page_size   = self.PAGE,
        )

        worker.results_ready.connect(
            lambda rows, match_cnt, total_lib, page, _seq=seq:
                self._on_lib_results(rows, match_cnt, total_lib, page, _seq)
        )
        worker.error.connect(
            lambda e, _seq=seq: (
                self.lib_busy_lbl.setText(""),
                self.status_bar.showMessage(
                    f"Library search error: {e}", 5000
                )
            ) if _seq == self._lib_search_seq else None
        )

        self._lib_search_worker = worker

        
        worker.start(QThread.Priority.LowestPriority)

        self.lib_busy_lbl.setText("Searching…")

    def _get_singer_count(self, singer: str) -> int:
        """
        Return how many songs this singer has played TODAY from singer_history.
        Queue appearances are handled separately in _refresh_queue_counts.
        """
        if not singer or singer.lower() == 'unknown':
            return 0
        try:
            today = __import__('datetime').date.today().isoformat()
            con   = get_db()
            row   = con.execute(
                "SELECT COUNT(*) FROM singer_history "
                "WHERE singer_name_lower=? AND DATE(played_at)=?",
                (singer.lower(), today)
            ).fetchone()
            con.close()
            return row[0] if row else 0
        except Exception:
            return 0

    def _refresh_queue_counts(self):
        """
        Recalculate and repaint every queue item's singer rotation badge.
        """
        # Build history counts per singer (one DB hit covers all singers)
        try:
            today = __import__('datetime').date.today().isoformat()
            con   = get_db()
            rows  = con.execute(
                "SELECT singer_name_lower, COUNT(*) c "
                "FROM singer_history "
                "WHERE DATE(played_at)=? "
                "GROUP BY singer_name_lower",
                (today,)
            ).fetchall()
            con.close()
            history = {r[0]: r[1] for r in rows}
        except Exception:
            history = {}

        # Count queue appearances per singer as we iterate top→bottom
        queue_pos = {}   # singer_lower → how many times seen so far in queue

        for i in range(self.queue_w.count()):
            it = self.queue_w.item(i)
            if not it:
                continue
            qi = it.data(Qt.ItemDataRole.UserRole)
            if not qi:
                continue

            singer = (qi.singer or '').strip()
            if getattr(qi, 'played', False) or not singer or singer.lower() == 'unknown':
                qi.song_count = 0
            else:
                key           = singer.lower()
                queue_pos[key] = queue_pos.get(key, 0) + 1
                hist_count    = history.get(key, 0)
                qi.song_count = hist_count + queue_pos[key]

            it.setData(Qt.ItemDataRole.UserRole, qi)
            # Force repaint of this row without rebuilding the list
            self.queue_w.update(self.queue_w.indexFromItem(it))

    def _on_lib_results(self, rows: list, match_cnt: int, total_lib: int,
                        page: int, seq: int):
        if seq != self._lib_search_seq:
            return

        self.lib_busy_lbl.setText("")
        self._lib_total  = match_cnt
        self._local_rows = []

        self.lib_list.setSortingEnabled(False)
        self.lib_list.setUpdatesEnabled(False)
        self.lib_list.clearContents()
        self.lib_list.setRowCount(len(rows))

        for i, row in enumerate(rows):
            is_zip = (bool(row.get('zip_source')) and
                      row['cdg_path'].startswith('ZIP::'))
            entry           = dict(row)
            entry['is_zip'] = is_zip
            self._local_rows.append(entry)

            disc_val   = row.get('disc',   '') or ''
            track_val  = row.get('track',  '') or ''
            artist_val = row.get('artist', '') or ''
            title_val  = row.get('title',  '') or ''

            disc_item = _NumericTableItem(disc_val)
            disc_item.setData(Qt.ItemDataRole.UserRole, entry)
            disc_item.setForeground(QColor(TEXT_SECONDARY))

            track_item = _NumericTableItem(track_val)
            track_item.setForeground(QColor(TEXT_SECONDARY))

            artist_item = QTableWidgetItem(artist_val)
            artist_item.setForeground(QColor(TEXT_PRIMARY))
            if artist_val:
                artist_item.setToolTip(artist_val)

            title_item = QTableWidgetItem(title_val)
            title_item.setForeground(QColor(TEXT_PRIMARY))
            if title_val:
                title_item.setToolTip(title_val)

            self.lib_list.setItem(i, 0, disc_item)
            self.lib_list.setItem(i, 1, track_item)
            self.lib_list.setItem(i, 2, artist_item)
            self.lib_list.setItem(i, 3, title_item)

        # V2.7: ★ favourite and 💬 comment on library rows
        try:
            _meta = _meta_get_many([e.get('cdg_path', '') for e in self._local_rows])
            if _meta:
                for i, e in enumerate(self._local_rows):
                    m = _meta.get(e.get('cdg_path', ''))
                    if not m or not (m['favorite'] or m['comment']):
                        continue
                    ti = self.lib_list.item(i, 3)
                    if ti is None:
                        continue
                    txt = ti.text()
                    if m['favorite']:
                        txt = f"{txt}"
                    if m['comment']:
                        txt = f"{txt}    {m['comment']}"
                        ti.setToolTip(f"{e.get('title', '')}\n{m['comment']}")
                    ti.setText(txt)
                    if m['favorite']:
                        ti.setForeground(QColor('#f0c040'))
        except Exception as _me:
            print(f'[Library] Notes display error: {_me}')

        self.lib_list.setUpdatesEnabled(True)
        self.lib_list.setSortingEnabled(True)

        # Size every column to its longest entry on this page, so no artist
        # or song is cut off and the scroll bar reaches the end. Columns
        # stay Interactive, so the DJ can still drag them until the next
        # search re-sizes them.
        _autosize_columns(self.lib_list)

        # ── Navigation labels ─────────────────────────────────────────────────
        psize = self.PAGE
        total = match_cnt
        maxp  = max(0, (total - 1) // psize) if total else 0
        q     = self.lib_edit.text().strip()
        first = page * psize + 1
        last  = min(first + psize - 1, total)

        if total == 0:
            self.lib_range.setText("No songs found.")
        elif q:
            self.lib_range.setText(f"{total:,} matches")
        else:
            self.lib_range.setText(f"{first:,}–{last:,} of {total:,}")

        self.lib_page_l.setText(f"p{page+1}/{maxp+1}" if not q else "")
        self.lib_prev.setEnabled(not bool(q) and page > 0)
        self.lib_next.setEnabled(not bool(q) and page < maxp)
        self.lib_cnt.setText(f"Library: {total_lib:,}")

    def _sel_local(self):
        """Return the entry dict for the currently selected table row, or None."""
        row = self.lib_list.currentRow()
        if row < 0:
            return None
        item = self.lib_list.item(row, 0)
        return item.data(Qt.ItemDataRole.UserRole) if item else None

    def _sel_local_multi(self) -> list:
        """Return entry dicts for every currently selected row (1 or many),
        in visual row order, deduplicated."""
        rows = sorted({idx.row() for idx in self.lib_list.selectionModel().selectedRows()})
        out = []
        for row in rows:
            item = self.lib_list.item(row, 0)
            e = item.data(Qt.ItemDataRole.UserRole) if item else None
            if e:
                out.append(e)
        return out

    def _lib_dbl(self, row: int, _col: int):
        """Double-click on any cell — prompt for singer then enqueue."""
        item = self.lib_list.item(row, 0)
        if not item:
            return
        e = item.data(Qt.ItemDataRole.UserRole)
        if not e:
            return
        dlg = AddToQueueDlg(e['title'], self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self._enqueue(_entry_to_qitem(e, singer=dlg.singer()))
            self.tabs.setCurrentIndex(0)

    def _lib_ctx(self, pos):
        row = self.lib_list.rowAt(pos.y())
        if row < 0:
            return
        item = self.lib_list.item(row, 0)
        if not item:
            return
        e = item.data(Qt.ItemDataRole.UserRole)
        if not e:
            return

        # Only collapse to the single clicked row if it ISN'T already part
        # of an existing multi-selection — right-clicking inside a
        # selection you've already made (ctrl/shift-click, drag) should
        # preserve it, the same convention Explorer/Finder use. This is
        # what let Swap Title/Artist below act on everything you selected
        # instead of always collapsing back down to just one row.
        selected_rows = {idx.row() for idx in self.lib_list.selectionModel().selectedRows()}
        if row not in selected_rows:
            self.lib_list.selectRow(row)

        entries = self._sel_local_multi()
        if not entries:
            entries = [e]
        n = len(entries)

        menu = QMenu(self)
        pl   = menu.addAction("Play Now")
        qa   = menu.addAction("Add to Queue")
        menu.addSeparator()
        ed   = menu.addAction("Edit Track Info")
        sw   = menu.addAction(
            f"Swap Title/Artist{f' ({n} selected)' if n > 1 else ''}"
        )
        dl   = menu.addAction("Delete Track")
        menu.addSeparator()
        cm   = menu.addAction("Edit Comment")
        _fav = _meta_get_many([_meta_key_for_entry(e)]).get(
            _meta_key_for_entry(e), {}).get('favorite', False)
        fv   = menu.addAction("Remove Favourite" if _fav else "Mark Favourite")
        act  = menu.exec(self.lib_list.mapToGlobal(pos))

        if act == cm:
            self._lib_edit_comment(e)
            return
        if act == fv:
            self._lib_toggle_fav(e)
            return

        if act == pl:
            self._play_item(_entry_to_qitem(e))
        elif act == qa:
            dlg = AddToQueueDlg(e['title'], self)
            if dlg.exec() == QDialog.DialogCode.Accepted:
                self._enqueue(_entry_to_qitem(e, singer=dlg.singer()))
        elif act == ed:
            self._lib_edit_track(e)
        elif act == sw:
            self._lib_swap_title_artist(entries)
        elif act == dl:
            self._lib_delete_track(e)

    


    def _lib_play_now(self):
        """Play Now button — plays the selected row immediately."""
        e = self._sel_local()
        if not e:
            self.status_bar.showMessage("Select a song first.", 3000)
            return
        self._play_item(_entry_to_qitem(e))

    def _lib_add_queue(self):
        """Add to Queue button — prompts for singer then enqueues."""
        e = self._sel_local()
        if not e:
            self.status_bar.showMessage("Select a song first.", 3000)
            return
        dlg = AddToQueueDlg(e['title'], self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self._enqueue(_entry_to_qitem(e, singer=dlg.singer()))
            self.tabs.setCurrentIndex(0)

    def _open_file(self):
        p,_=QFileDialog.getOpenFileName(self,"Open CDG","","CDG (*.cdg *.CDG);;All (*)")
        if not p: return
        audio=find_audio_for_cdg(p)
        if not audio: QMessageBox.warning(self,"No Audio",f"No audio found for:\n{p}"); return
        _disc, _track, artist, title = parse_artist_title(Path(p).stem)


        # V2.7: kept on self — as a local variable the running QThread could
        # be garbage-collected mid-run (hard crash on Win11).
        w = OpenFileInsertWorker(title, artist, _disc, _track, p, audio, str(Path(p).parent))
        self._open_file_worker = w
        w.done.connect(self._lib_search)
        w.start()

    def _scan_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Select Karaoke Folder")
        if not folder:
            return

        # ── Sync options dialog ───────────────────────────────────────────
        user_id  = getattr(self.req_tab, '_user_id',  '') or ''
        username = getattr(self.req_tab, '_username', '') or ''
        opts_dlg = LibrarySyncOptionsDialog(user_id, username, parent=self)
        if opts_dlg.exec() != QDialog.DialogCode.Accepted:
            return

        do_remote = opts_dlg.do_sync()
        # Always read credentials from the dialog after it closes —
        # the user may have signed in from inside the dialog, which
        # updates opts_dlg._user_id but not the pre-captured locals.
        dlg_user_id  = opts_dlg._user_id  or ''
        dlg_username = opts_dlg._username or ''

        # ── Wire worker ───────────────────────────────────────────────────
        self.scan_prog.setRange(0, 0)
        _set_progress_ghost(self.scan_prog, True)
        self.scan_stop.show()

        if do_remote:
            self.remote_sync_lbl.setText("Online sync queued…")
        else:
            self.remote_sync_lbl.setText("")

        self._scan_worker = LibraryScanWorker(
            folder,
            remote_user_id  = dlg_user_id  if do_remote else '',
            remote_username = dlg_username if do_remote else '',
        )

        self._scan_worker.progress.connect(
            lambda n, f: self.status_bar.showMessage(
                f if (n == 0 and str(f).startswith('Finding')) else f"Scanning… {n:,} added")
        )
        self._scan_worker.scan_done.connect(self._scan_done)
        self._scan_worker.error.connect(
            lambda e: self.status_bar.showMessage(f"Scan error: {e}", 6000)
        )
        self._scan_worker.remote_progress.connect(self._on_remote_progress)
        self._scan_worker.start()

    def _stop_scan(self):
        if self._scan_worker:
            self._scan_worker.stop()
        _set_progress_ghost(self.scan_prog, False)
        self.scan_stop.hide()
        self.remote_sync_lbl.setText("")
        self.status_bar.showMessage("Scan stopped.", 4000)

    def _scan_done(self, c: int, z: int):
        _set_progress_ghost(self.scan_prog, False)
        self.scan_stop.hide()
        self._lib_search()
        total = c + z
        self.status_bar.showMessage(
            f"Scan done: {total:,} new songs  "
            f"({c:,} CDG + {z:,} ZIP).",
            8000
        )

    def _add_zips(self):
        paths, _ = QFileDialog.getOpenFileNames(
            self, "Select ZIPs", "",
            "Archives (*.zip *.7z);;All (*)"
        )
        if not paths:
            return
        if self._add_zips_worker and self._add_zips_worker.isRunning():
            self.status_bar.showMessage(
                "Please wait — previous ZIP indexing still running.", 3000
            )
            return

        # ── Sync options dialog ───────────────────────────────────────────
        user_id  = getattr(self.req_tab, '_user_id',  '') or ''
        username = getattr(self.req_tab, '_username', '') or ''
        opts_dlg = LibrarySyncOptionsDialog(user_id, username, parent=self)
        opts_dlg.ok_btn.setText("Index ZIPs")
        if opts_dlg.exec() != QDialog.DialogCode.Accepted:
            return

        do_remote = opts_dlg.do_sync()
        # Same fix — read from dialog after close in case user signed in
        # from inside the dialog after the local variables were captured.
        dlg_user_id  = opts_dlg._user_id  or ''
        dlg_username = opts_dlg._username or ''

        if do_remote:
            self.remote_sync_lbl.setText("Online sync queued…")
        else:
            self.remote_sync_lbl.setText("")

        self._add_zips_worker = AddZipsWorker(
            paths,
            remote_user_id  = dlg_user_id  if do_remote else '',
            remote_username = dlg_username if do_remote else '',
        )

        self._add_zips_worker.done.connect(self._on_add_zips_done)
        self._add_zips_worker.error.connect(
            lambda e: self.status_bar.showMessage(f"ZIP index error: {e}", 6000)
        )
        self._add_zips_worker.remote_progress.connect(self._on_remote_progress)
        self.status_bar.showMessage(f"Indexing {len(paths)} ZIP(s)…")
        self._add_zips_worker.start()

    def _on_add_zips_done(self, added: int):
        self._lib_search()
        self.remote_sync_lbl.setText("")
        self.status_bar.showMessage(f"Indexed {added:,} new ZIP(s).", 5000)

    def _clear_lib(self):
        user_id  = getattr(self.req_tab, '_user_id',  '') or ''
        username = getattr(self.req_tab, '_username', '') or ''
        signed_in = bool(user_id and username)

        # ── Confirmation dialog ───────────────────────────────────────────
        remote_line = (
            f"\n\nAlso erase your online SongSlipDB library "
            f"(<b>{username}</b>)?"
            if signed_in else
            "\n\n<i>Sign in via the Requests tab to also clear your online library.</i>"
        )

        msg = QMessageBox(self)
        msg.setWindowTitle("Clear Library")
        msg.setIcon(QMessageBox.Icon.Warning)
        msg.setText(
            "Remove <b>all</b> local library entries? "
            "Files on disk are NOT deleted."
            + remote_line
        )
        msg.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, False)

        local_only_btn  = msg.addButton(
            "Clear Local Only",
            QMessageBox.ButtonRole.AcceptRole
        )
        both_btn        = msg.addButton(
            "Clear Local + Online",
            QMessageBox.ButtonRole.DestructiveRole
        ) if signed_in else None
        cancel_btn      = msg.addButton(
            QMessageBox.StandardButton.Cancel
        )

        # Center on main window
        g = self.geometry()
        msg.show()
        msg.move(
            g.x() + (g.width()  - msg.width())  // 2,
            g.y() + (g.height() - msg.height()) // 2,
        )
        msg.exec()

        clicked = msg.clickedButton()
        if clicked is cancel_btn or clicked is None:
            return

        do_remote = signed_in and (clicked is both_btn)

        if self._clear_lib_worker and self._clear_lib_worker.isRunning():
            return

        self.status_bar.showMessage("Clearing library…")

        self._clear_lib_worker = ClearLibraryWorker(
            remote_user_id  = user_id  if do_remote else '',
            remote_username = username if do_remote else '',
        )
        self._clear_lib_worker.done.connect(self._on_clear_lib_done)
        self._clear_lib_worker.error.connect(
            lambda e: self.status_bar.showMessage(f"Clear error: {e}", 6000)
        )
        self._clear_lib_worker.start()

    def _on_clear_lib_done(self, local_ok: bool, remote_ok: bool, remote_err: str):
        self._lib_search()

        did_remote = self._clear_lib_worker._remote_user_id != ''

        local_line  = "Local library cleared." if local_ok \
                      else "Local library clear failed."
        if not did_remote:
            remote_line = ""
        elif remote_ok:
            remote_line = "\nOnline SongSlipDB library cleared."
        else:
            remote_line = f"\nOnline clear failed: {remote_err}"

        all_ok = local_ok and (remote_ok if did_remote else True)

        result_box = QMessageBox(self)
        result_box.setWindowTitle("Library Cleared")
        result_box.setIcon(
            QMessageBox.Icon.Information if all_ok else QMessageBox.Icon.Warning
        )
        result_box.setText(local_line + remote_line)
        result_box.setStandardButtons(QMessageBox.StandardButton.Ok)
        g = self.geometry()
        result_box.show()
        result_box.move(
            g.x() + (g.width()  - result_box.width())  // 2,
            g.y() + (g.height() - result_box.height()) // 2,
        )
        result_box.exec()

        self.status_bar.showMessage(
            "Library cleared." if all_ok else
            "Library cleared with warnings — check log.",
            5000
        )

    # ── Queue ─────────────────────────────────────────────────────────────────
    def _enqueue(self, qi):
        # V2.7: notes/length from the library DB; new songs go in above the
        # played ones, or into the right round when Fair Rotation is on.
        self._apply_meta([qi])
        it  = self._make_queue_list_item(qi)
        row = (self._fair_insert_row(qi) if self._fair_rotation
               else self._first_played_row())
        self.queue_w.insertItem(row, it)
        self._q_cnt_update()
        self._refresh_queue_counts()
        self.status_bar.showMessage(f"Queued: {qi.title}", 3000)
        self._save_queue()
        self._schedule_duration_probe()

    def _q_clear(self):
        # V2.7: release the pending-removal / playing pointers first —
        # clear() deletes the rows, and the removal timer firing later on a
        # deleted row raised inside a Qt slot (a hard crash on Win11).
        self._drop_queue_pointers()
        self.queue_w.clear()
        self._q_cnt_update()
        self._save_queue()

    def _q_up(self):
        r = self.queue_w.currentRow()
        if r > 0:
            t = self.queue_w.takeItem(r)
            self.queue_w.insertItem(r - 1, t)
            self.queue_w.setCurrentRow(r - 1)
            self._refresh_queue_counts()
            self._save_queue()

    def _q_down(self):
        r = self.queue_w.currentRow()
        if r < self.queue_w.count() - 1:
            t = self.queue_w.takeItem(r)
            self.queue_w.insertItem(r + 1, t)
            self.queue_w.setCurrentRow(r + 1)
            self._refresh_queue_counts()
            self._save_queue()

    def _q_remove(self):
        r = self.queue_w.currentRow()
        if r >= 0:
            self.queue_w.takeItem(r)
            self._q_cnt_update()
            self._refresh_queue_counts()
            self._save_queue()

    def _q_dbl(self, item):
        """
        CLASS: KaraokeMaxPro

        Double-click on a queue item — play it immediately.

        """
        qi = item.data(Qt.ItemDataRole.UserRole)
        if not qi:
            return

        # ── Old YouTube entry (YouTube removed in V2.5) — drop it quietly ────
        if _is_youtube_item(qi):
            row = self.queue_w.row(item)
            if row >= 0:
                self.queue_w.takeItem(row)
            self.status_bar.showMessage(
                "Removed a YouTube song from the queue — YouTube is no "
                "longer supported in KaraokeMax Pro.", 6000
            )
            self._q_cnt_update()
            self._refresh_queue_counts()
            self._save_queue()
            return

        # ── Warn if player is currently active ───────────────────────────────
        if self._mode != "idle" and self._current is not None:
            dlg = QDialog(self)
            dlg.setWindowTitle("Player Active")
            dlg.setWindowFlag(Qt.WindowType.Window)
            dlg.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint, False)
            dlg.setWindowModality(Qt.WindowModality.ApplicationModal)
            dlg.setFixedSize(450, 196)
            dlg.setStyleSheet(SS)

            root = QVBoxLayout(dlg)
            root.setContentsMargins(24, 20, 24, 18)
            root.setSpacing(12)

            icon_row = QHBoxLayout()
            icon_row.setSpacing(14)

            icon_lbl = _fa_label('triangle-exclamation', 36, ACCENT2)
            icon_lbl.setFixedWidth(46)
            icon_lbl.setAlignment(
                Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignHCenter
            )

            text_col = QVBoxLayout()
            text_col.setSpacing(6)

            heading = QLabel("The player is currently active")
            heading.setStyleSheet(
                f"font-size:13px;font-weight:bold;"
                f"color:{TEXT_PRIMARY};background:transparent;"
            )

            cur_title  = (self._current.title or '')[:55]
            state_word = (
                "playing"
                if (
                    (self._mode == "youtube" and self.yt_w._playing) or
                    (self._mode == "cdg"     and self.deck.is_playing)
                )
                else "paused"
            )
            detail = QLabel(
                f"<b>{cur_title}</b> is currently {state_word}.<br>"
                "Stop it and play the selected track instead?"
            )
            detail.setStyleSheet(
                f"font-size:12px;color:{TEXT_SECONDARY};"
                "background:transparent;"
            )
            detail.setWordWrap(True)

            text_col.addWidget(heading)
            text_col.addWidget(detail)

            icon_row.addWidget(icon_lbl)
            icon_row.addLayout(text_col, 1)
            root.addLayout(icon_row)
            root.addStretch()

            btn_row = QHBoxLayout()
            btn_row.setSpacing(8)
            btn_row.addStretch()

            cancel_btn = QPushButton("Cancel")
            cancel_btn.setFixedHeight(34)
            cancel_btn.setMinimumWidth(90)
            cancel_btn.clicked.connect(dlg.reject)

            play_btn = QPushButton("Stop & Play")
            play_btn.setObjectName("accent")
            play_btn.setFixedHeight(34)
            play_btn.setMinimumWidth(132)
            play_btn.clicked.connect(dlg.accept)

            btn_row.addWidget(cancel_btn)
            btn_row.addWidget(play_btn)
            root.addLayout(btn_row)

            g = self.geometry()
            dlg.move(
                g.x() + (g.width()  - dlg.width())  // 2,
                g.y() + (g.height() - dlg.height()) // 2,
            )

            if dlg.exec() != QDialog.DialogCode.Accepted:
                return

            # ── User confirmed ──────────────────────────────────────────────
            # Cancel pending queue removal timers first (also done inside
            # _stop_now()/_play_item(), but harmless to do here too).
            if self._queue_remove_timer.isActive():
                self._queue_remove_timer.stop()
            self._countdown_display_timer.stop()

            # NOTE: We intentionally do NOT call self._stop_now() here.
            #
            # This used to call _stop_now(keep_pending=False) directly at
            # this point, BEFORE _play_item(qi) below. That fully tore down
            # yt_w (HWND detach + background libVLC stop thread) and reset
            # self._mode to "idle" / self._current to None right here — so
            # by the time _play_item(qi) ran, its own hot-switch detection
            # (mode == "youtube" and current is not None) could never fire,
            # because we'd already erased the very state it checks. That
            # early, unconditional teardown — followed a few lines later by
            # re-attaching the HWND and playing again — is what caused the
            # MP4-to-MP4 instant-switch freeze (and the stuck last frame).
            #
            # _play_item() already calls _stop_now() itself, WITH proper
            # hot-switch detection: if the current item and the next item
            # are both MP4, it skips the yt_w teardown entirely and
            # swaps media directly on the still-live player via
            # switch_media() — no stop(), no HWND detach, no freeze. For a
            # CDG item it behaves exactly as before (full stop then start).
            # So we simply let _play_item(qi) below handle the stop.

            # NOTE: processEvents() intentionally NOT called here.
            # See class docstring for the full explanation.

        # ── Start playing — item stays in queue until remove timer fires ──────
        # _play_item internally calls _stop_now(keep_pending=False) itself.
        self._starting_item = item
        self._play_item(qi)
        self._starting_item = None
        if self._current is qi:
            self._set_playing_item(item)
        if self._auto_advance:
            self._queue_pending_item = item
            self._start_countdown_display(qi.title)
            self._queue_remove_timer.start(self._queue_remove_delay_secs * 1000)
        else:
            self._queue_pending_item = None
            self.status_bar.showMessage(f"Now playing: {qi.title[:52]}", 5000)

        self._q_cnt_update()
        self._save_queue()

    # ── History ───────────────────────────────────────────────────────────────
    def _queue_from_history(self, entry):
        src=entry.get('song_source',''); title=entry.get('song_title','Unknown')
        singer=entry.get('singer_name','')
        saved_key = int(entry.get('key_change', 0) or 0)
        if src=='youtube':
            # Old history entry from before YouTube was removed (V2.5).
            self.status_bar.showMessage(
                "That was a YouTube song — YouTube is no longer supported "
                "in KaraokeMax Pro.", 5000
            )
            return
        else:
            cdg=entry.get('cdg_path',''); audio=entry.get('audio_path',''); zs=entry.get('zip_source','')
            if not cdg or (not cdg.startswith('ZIP::') and not os.path.isfile(cdg)):
                if zs and os.path.isfile(zs): cdg=f'ZIP::{zs}'; audio=f'ZIP::{zs}'
                else: self.status_bar.showMessage("File no longer exists.",5000); return
            self._enqueue(QItem(QItem.CDG,title,singer=singer,cdg=cdg,audio=audio,
                                zip_src=zs,key=saved_key))
            self.tabs.setCurrentIndex(0)

    # ── Audience / CDG window ─────────────────────────────────────────────────
    def _toggle_audience_window(self):
        if self._mode in ("cdg", "youtube"):
            if not (self._audience and self._audience.isVisible()):
                dlg = PlayingWarningDialog(parent=self)
                dlg.exec()
                return

        if self._audience and self._audience.isVisible():
            self._audience.close()
            return

        self._open_audience_window()

    def _open_audience_window(self):
        """
        Create and show the AudienceWindow, restoring its last saved
        position/size/fullscreen state — a window dragged onto a second
        monitor or TV reopens there automatically. Shared by the manual
        Open CDG Window button and by the automatic startup open.
        """
        if self._audience and self._audience.isVisible():
            return

        self._audience = AudienceWindow(parent=None)
        self._audience.closed.connect(self._on_audience_closed)

        if getattr(self._audience, '_saved_fullscreen', False):
            self._audience.showFullScreen()
        else:
            self._audience.show()

        self.aud_fs_btn.setEnabled(True)
        self.aud_open_btn.setText("Close CDG Window")
        self.aud_status_lbl.setText("CDG window: open")
        self._push_audience_extras()          # V2.7
        QTimer.singleShot(0, lambda: (_iconize(self._audience), _fit_buttons(self._audience)))

        if self._mode == "cdg":
            QTimer.singleShot(100, lambda: self._audience.attach_deck(self.deck))
            self._audience.show_cdg(self._current.title, self._current.singer or "")
        elif self._mode == "youtube" and self._current:
            # MP4 / video playing on the VLC video surface
            url  = self._current.url
            self._audience.show_youtube(url, [],self._current.title, self._current.singer or "")

    def _auto_open_audience_window(self):
        """
        Opens the CDG/Audience window automatically shortly after launch,
        restoring its last saved position — e.g. a window previously
        dragged onto a connected TV reopens there without the host
        needing to click Open CDG Window every night.
        """
        if self._audience and self._audience.isVisible():
            return
        try:
            self._open_audience_window()
        except Exception as e:
            print(f'[Startup] Auto-open CDG window failed: {e}')

    def _on_audience_closed(self):
        """
        CLASS: KaraokeMaxPro

        Called when the AudienceWindow emits its closed signal.

        """
        if self._audience:
            try:
                self._audience.detach_deck(self.deck)
            except Exception as ex:
                print(f'[AudienceClosed] detach error: {ex}')

        self.aud_fs_btn.setEnabled(False)
        self.aud_open_btn.setText("Open CDG Window")
        self.aud_status_lbl.setText("CDG window: closed")

    def _audience_fullscreen(self):
        if self._audience and self._audience.isVisible():
            self._audience.toggle_fullscreen()

    
    def _open_log_viewer(self):
        dlg = LogViewerDialog(parent=self)
        dlg.exec()        

    def _load_font_settings(self):
        """Load persisted font family/size and apply it at startup."""
        global CURRENT_FONT_FAMILY, CURRENT_FONT_PT
        try:
            if FONT_SETTINGS_FILE and FONT_SETTINGS_FILE.exists():
                with open(str(FONT_SETTINGS_FILE), 'r', encoding='utf-8') as fh:
                    data = json.load(fh)
                fam = data.get('family', DEFAULT_FONT_FAMILY)
                pt  = data.get('size',   DEFAULT_FONT_PT)
                if isinstance(fam, str) and fam.strip():
                    CURRENT_FONT_FAMILY = fam
                if isinstance(pt, int) and 9 <= pt <= 22:
                    CURRENT_FONT_PT = pt
                print(f'[Font] Loaded — {CURRENT_FONT_FAMILY} {CURRENT_FONT_PT}pt')
        except Exception as e:
            print(f'[Font] Load error (using defaults): {e}')
        # Apply whatever we ended up with (default or loaded).
        self._apply_font(CURRENT_FONT_FAMILY, CURRENT_FONT_PT, persist=False)

    def _save_font_settings(self):
        try:
            if not FONT_SETTINGS_FILE:
                return
            _atomic_write_json(
                FONT_SETTINGS_FILE,
                {'family': CURRENT_FONT_FAMILY, 'size': CURRENT_FONT_PT},
                indent=2,
            )
            print(f'[Font] Saved — {CURRENT_FONT_FAMILY} {CURRENT_FONT_PT}pt')
        except Exception as e:
            print(f'[Font] Save error: {e}')

    def _apply_font(self, family: str, pt: int, persist: bool = True):
        """
        Apply a font family and base size across the whole application.
        Rebuilds the stylesheet string and re-applies it. Nothing else —
        no UI rebuild, no hide/show, no manual repaint.
        """
        global SS, CURRENT_FONT_FAMILY, CURRENT_FONT_PT
        CURRENT_FONT_FAMILY = family or DEFAULT_FONT_FAMILY
        CURRENT_FONT_PT     = pt if (9 <= pt <= 22) else DEFAULT_FONT_PT

        SS = _build_stylesheet(CURRENT_FONT_FAMILY, CURRENT_FONT_PT)

        app = QApplication.instance()
        if app is not None:
            app.setFont(QFont(CURRENT_FONT_FAMILY, CURRENT_FONT_PT))

        self.setStyleSheet(SS)

        try:
            self._apply_normal_tab_style()
            for _i in range(self.tabs.count()):
                self.tabs.tabBar().setTabTextColor(_i, QColor(TEXT_SECONDARY))
        except Exception:
            pass

        # V2.7: grow fixed-size buttons so their text fits the new font
        def _refit():
            _iconize(self)
            self._size_fair_btn()
            _fit_buttons(self)
            _fit_rows(self)
            for w in QApplication.topLevelWidgets():
                if w is not self and w.isVisible():
                    _iconize(w)
                    _fit_buttons(w)
                    _fit_rows(w)
            # queue rows: new fonts / height
            try:
                _warm_queue_icons()
                self.queue_w.doItemsLayout()
                self.queue_w.viewport().update()
            except Exception:
                pass
        QTimer.singleShot(0, _refit)

        if persist:
            self._save_font_settings()

    def _open_font_settings(self):
        dlg = FontSettingsDialog(
            CURRENT_FONT_FAMILY, CURRENT_FONT_PT, parent=self
        )
        # Live preview — persist=False so scrolling the list does NOT hit disk.
        dlg.font_changed.connect(
            lambda fam, pt: self._apply_font(fam, pt, persist=False)
        )
        dlg.font_reset.connect(
            lambda: self._apply_font(
                DEFAULT_FONT_FAMILY, DEFAULT_FONT_PT, persist=False
            )
        )
        if dlg.exec() == QDialog.DialogCode.Accepted:
            fam, pt = dlg.get_result()
            self._apply_font(fam, pt, persist=True)   # save only on Apply
        else:
            self._apply_font(
                CURRENT_FONT_FAMILY, CURRENT_FONT_PT, persist=False
            )

    def _open_panel_width(self):
        dlg = PanelWidthDialog(self._panel_width, parent=self)
        dlg.width_changed.connect(
            lambda w: self._apply_panel_width(w, persist=False)
        )
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self._apply_panel_width(dlg.get_value(), persist=True)
            self.status_bar.showMessage(
                f"Panel width set to {dlg.get_value()} px.", 4000
            )
        else:
            self._apply_panel_width(self._panel_width, persist=False)

    def _follow_library_renames(self):
        """V2.9: apply library renames (logged by the database trigger) to
        the songs waiting in the queue. Read-only on its own connection with
        a short timeout, so a running scan or import never stalls the UI."""
        try:
            if self._rn_con is None:
                self._rn_con = sqlite3.connect(str(DB_PATH), timeout=0.2,
                                               check_same_thread=False)
            con = self._rn_con
            top = con.execute("SELECT COALESCE(MAX(id), 0) FROM rename_log").fetchone()[0]
            if self._rn_seen is None:          # first look: start from now
                self._rn_seen = top
                return
            if top <= self._rn_seen:
                return
            rows = con.execute(
                "SELECT id, old_path, new_path FROM rename_log "
                "WHERE id > ? ORDER BY id LIMIT 2000", (self._rn_seen,)).fetchall()
        except Exception:
            return
        if not rows:
            return
        self._rn_seen = rows[-1][0]
        moved = {}
        for _id, old, new in rows:              # follow chains a→b→c
            for k, v in list(moved.items()):
                if v == old:
                    moved[k] = new
            moved[old] = new
        changed = 0
        for i in range(self.queue_w.count()):
            it = self.queue_w.item(i)
            qi = it.data(Qt.ItemDataRole.UserRole) if it else None
            if qi is None or getattr(qi, 'kind', '') == QItem.YT:
                continue
            path = qi.url if qi.kind == QItem.MP4 else (qi.cdg or '')
            if path not in moved:
                continue
            new = moved[path]
            try:
                r = self._rn_con.execute(
                    "SELECT title, artist, disc, track, cdg_path, audio_path, zip_source "
                    "FROM songs WHERE cdg_path = ?", (new,)).fetchone()
            except Exception:
                r = None
            if not r:
                continue
            e = dict(zip(('title', 'artist', 'disc', 'track', 'cdg_path',
                          'audio_path', 'zip_source'), r))
            fresh = _entry_to_qitem(e)
            qi.title  = fresh.title
            qi.disc   = fresh.disc
            qi.track  = fresh.track
            qi.audio  = fresh.audio
            if qi.kind == QItem.MP4:
                qi.url = fresh.url
            else:
                qi.cdg     = fresh.cdg
                qi.zip_src = fresh.zip_src
            qi._meta_key = ''
            qi._meta_key = _meta_key_for_qi(qi)   # note follows the new path
            it.setData(Qt.ItemDataRole.UserRole, qi)
            changed += 1
        if changed:
            print(f'[Queue] Updated {changed} renamed song(s) in the queue')
            self.queue_w.doItemsLayout()
            self.queue_w.viewport().update()
            self._save_queue()
            try:
                self._push_audience_extras()       # "Next up" text
            except Exception:
                pass

    def _save_queue(self):
        """Persist the current queue to disk so it survives app restarts."""
        try:
            # V2.7: shared with Export; also keeps 'played', and saves the
            # YouTube WATCH url (not a resolved stream url that expires).
            items = self._queue_entries()
            _atomic_write_json(QUEUE_FILE, items, indent=2)
        except Exception as e:
            print(f'[Queue] Save error: {e}')

    def _load_queue(self):
        """Restore queue from disk on startup."""
        if not QUEUE_FILE.exists():
            return
        try:
            with open(str(QUEUE_FILE), 'r', encoding='utf-8') as fh:
                items = json.load(fh)
            if not items:
                return
            if self.queue_w.count():
                # Songs were added before the delayed restore ran — the
                # file already holds this queue, so don't add it twice.
                return
            n = 0
            dropped_yt = 0
            for qi in self._queue_items_from_entries(items, keep_youtube=True):
                # YouTube entries saved by an older version are dropped —
                # YouTube playback was removed in V2.5.
                if _is_youtube_item(qi):
                    dropped_yt += 1
                    print(f'[Queue] Dropped old YouTube item: {qi.title}')
                    continue
                n += 1
                self.queue_w.addItem(self._make_queue_list_item(qi))
            self._q_cnt_update()
            self._schedule_duration_probe()
            msg = f"Queue restored — {n} song{'s' if n != 1 else ''} from last session."
            if dropped_yt:
                msg += (f"  {dropped_yt} YouTube song{'s' if dropped_yt != 1 else ''} "
                        f"removed (YouTube is no longer supported).")
                # Rewrite the saved queue without them so they don't come back.
                self._save_queue()
            self.status_bar.showMessage(msg, 8000 if dropped_yt else 6000)
            print(f'[Queue] Restored {n} items from disk'
                  + (f' ({dropped_yt} YouTube dropped)' if dropped_yt else ''))
            self._refresh_queue_counts()
        except Exception as e:
            print(f'[Queue] Load error: {e}')

    # =========================================================================
    #  Crash recovery — "now playing" snapshot
    # =========================================================================

    def _save_nowplaying_state(self):
        """
        CLASS: KaraokeMaxPro
        
        """
        if self._mode == 'idle' or self._current is None:
            return

        qi = self._current

        try:
            if self._mode == 'cdg':
                position = getattr(self.deck, 'position', 0) or 0
            else:   # 'youtube' — local MP4 files on the VLC video surface
                position = self.yt_w.position() or 0
        except Exception:
            position = 0

        try:
            data = {
                'mode':        self._mode,
                'position_ms': int(position),
                'saved_at':    datetime.now(timezone.utc).isoformat(),
                'item': {
                    'kind':         qi.kind,
                    'title':        qi.title,
                    'singer':       qi.singer,
                    'url':          qi.url,
                    'cdg':          qi.cdg,
                    'audio':        qi.audio,
                    'duration':     qi.duration,
                    'zip_src':      qi.zip_src,
                    'disc':         qi.disc,
                    'track':        qi.track,
                    'instructions': getattr(qi, 'instructions', ''),
                    'key':          getattr(qi, 'key', 0),
                },
            }
            _atomic_write_json(NOWPLAYING_FILE, data)
        except Exception as e:
            print(f'[Recovery] Save error: {e}')

    def _clear_nowplaying_state(self):
        """
        Delete the crash-recovery snapshot. Called on every clean stop,
        natural song end, and clean app shutdown — a leftover file at the
        NEXT launch therefore always means the previous run ended
        abnormally rather than cleanly.
        """
        try:
            if NOWPLAYING_FILE.exists():
                NOWPLAYING_FILE.unlink()
        except Exception as e:
            print(f'[Recovery] Clear error: {e}')

    def _check_crash_recovery(self):
        """
        CLASS: KaraokeMaxPro
        
        """
        if not NOWPLAYING_FILE.exists():
            return

        try:
            with open(str(NOWPLAYING_FILE), 'r', encoding='utf-8') as fh:
                data = json.load(fh)
        except Exception as e:
            print(f'[Recovery] Could not read crash-recovery file: {e}')
            self._clear_nowplaying_state()
            return

        item_data = data.get('item') or {}

        # A YouTube song saved by an older version can't be resumed — YouTube
        # was removed in V2.5. Discard the snapshot without asking.
        if _is_youtube_item(QItem(
                item_data.get('kind', QItem.CDG),
                item_data.get('title', ''),
                url=item_data.get('url', '') or '')):
            print('[Recovery] Previous session was a YouTube song — discarded '
                  '(YouTube is no longer supported)')
            self._clear_nowplaying_state()
            return

        title      = item_data.get('title', 'Unknown') or 'Unknown'
        position   = int(data.get('position_ms', 0) or 0)
        mins, secs = divmod(max(0, position) // 1000, 60)

        msg = QMessageBox(self)
        msg.setWindowTitle("Resume Previous Session?")
        msg.setIcon(QMessageBox.Icon.Question)
        msg.setStyleSheet(SS)
        msg.setText(
            "KaraokeMax Pro closed unexpectedly while playing:<br><br>"
            f"<b>{title}</b><br>"
            f"at {mins}:{secs:02d}<br><br>"
            "Resume playback from where it left off?"
        )
        resume_btn  = msg.addButton("Resume", QMessageBox.ButtonRole.AcceptRole)
        discard_btn = msg.addButton("Discard",   QMessageBox.ButtonRole.RejectRole)
        msg.setDefaultButton(resume_btn)

        g = self.geometry()
        msg.show()
        msg.move(
            g.x() + (g.width()  - msg.width())  // 2,
            g.y() + (g.height() - msg.height()) // 2,
        )
        msg.exec()

        if msg.clickedButton() is resume_btn:
            self._resume_crashed_session(data)
        else:
            self.status_bar.showMessage("Previous session discarded.", 4000)

        # Whichever choice was made, the stale snapshot from the previous
        # (crashed) run is now handled — clear it so it isn't offered again.
        self._clear_nowplaying_state()

    def _resume_crashed_session(self, data: dict):
        """
        Rebuild the QItem from the crash-recovery snapshot and start
        playing it. The actual seek is deferred to _try_resume_seek since
        CDG loading (possible ZIP extraction) and video loading are
        asynchronous — the track is essentially never ready the instant
        _play_item() returns.
        """
        item_data = data.get('item') or {}
        mode      = data.get('mode', '')
        position  = int(data.get('position_ms', 0) or 0)

        # Rewind a couple of seconds so playback resumes just before the
        # moment of the crash rather than picking up mid-syllable.
        position = max(0, position - 2000)

        kind = item_data.get('kind', QItem.CDG)
        qi = QItem(
            kind         = kind,
            title        = item_data.get('title', 'Unknown'),
            singer       = item_data.get('singer', ''),
            url          = item_data.get('url', ''),
            cdg          = item_data.get('cdg', ''),
            audio        = item_data.get('audio', ''),
            duration     = item_data.get('duration', 0),
            zip_src      = item_data.get('zip_src', ''),
            disc         = item_data.get('disc', ''),
            track        = item_data.get('track', ''),
            instructions = item_data.get('instructions', ''),
            key          = item_data.get('key', 0),
        )

        # Sanity checks — refuse to resume if the essential path/URL is
        # simply not there rather than attempting to play an empty item.
        if _is_youtube_item(qi):
            return
        if kind == QItem.CDG and not qi.cdg:
            self.status_bar.showMessage(
                "Could not resume — no file path was recorded for the "
                "previous track.", 7000
            )
            return
        if kind == QItem.MP4 and not (qi.url or qi.audio):
            self.status_bar.showMessage(
                "Could not resume — no file path was recorded for the "
                "previous track.", 7000
            )
            return

        self.status_bar.showMessage(f"Resuming: {qi.title}…", 4000)

        self._play_item(qi)

        self._pending_resume_seek   = position
        self._pending_resume_mode   = mode
        self._resume_seek_attempts  = 0
        QTimer.singleShot(500, self._try_resume_seek)

    def _try_resume_seek(self):
        """
        Poll until the resumed track has actually finished loading and
        begun playback, then seek to the saved position. CDG loads (ZIP
        extraction) and video loads are both asynchronous, so
        the track is rarely ready the instant _play_item() returns.
        Retries every 500ms for roughly 10 seconds before giving up
        quietly — the track still plays from the start in that case, it
        just won't have auto-seeked.
        """
        self._resume_seek_attempts = getattr(self, '_resume_seek_attempts', 0) + 1
        if self._resume_seek_attempts > 20:
            return

        target_ms = getattr(self, '_pending_resume_seek', 0)
        if target_ms <= 0:
            return

        ready = False
        try:
            if self._mode == 'cdg' and self.deck.is_loaded and self.deck.duration > 0:
                ready = True
            elif self._mode == 'youtube' and self.yt_w.duration() > 0:
                ready = True
        except Exception:
            ready = False

        if ready:
            self._on_seek(target_ms)
            self._pending_resume_seek = 0
            return

        QTimer.singleShot(500, self._try_resume_seek)

    def _on_queue_list_changed(self):
        # V2.7: an edited slip may now point at a different track
        try:
            self._apply_meta([self.queue_w.item(i).data(Qt.ItemDataRole.UserRole)
                              for i in range(self.queue_w.count())])
            self._schedule_duration_probe()
        except Exception as e:
            print(f'[Queue] Notes refresh error: {e}')
        self._q_cnt_update()
        self._refresh_queue_counts()
        self._save_queue()

    def _on_lib_sort(self, _col: int, _order):
        """
        Preserve the selected row across a column sort.
        Called just before QTableWidget re-orders rows.
       
        """
        # Snapshot identity of the currently selected row
        selected_path = None
        row = self.lib_list.currentRow()
        if row >= 0:
            item = self.lib_list.item(row, 0)
            if item:
                entry = item.data(Qt.ItemDataRole.UserRole)
                if entry:
                    selected_path = entry.get('cdg_path', '')

        if not selected_path:
            return

        def _restore():
            for r in range(self.lib_list.rowCount()):
                item = self.lib_list.item(r, 0)
                if not item:
                    continue
                entry = item.data(Qt.ItemDataRole.UserRole)
                if entry and entry.get('cdg_path', '') == selected_path:
                    self.lib_list.selectRow(r)
                    self.lib_list.scrollTo(
                        self.lib_list.model().index(r, 0),
                        QAbstractItemView.ScrollHint.EnsureVisible
                    )
                    break

        QTimer.singleShot(0, _restore)

    def resizeEvent(self, event):
        """
        Force VLC native surfaces to repaint on window resize/maximize.
        Without this, VLC's D3D9 renderer leaves a ghost of the previous
        frame buffer at the old dimensions on Win11.
        """
        super().resizeEvent(event)
        # Keep CDG overlay covering the CDG widget exactly
        if hasattr(self, '_cdg_overlay') and hasattr(self, 'cdg_container'):
            self._cdg_overlay.setGeometry(
                0, 0,
                self.cdg_container.width(),
                self.cdg_container.height()
            )
        # Force both native surfaces to update their geometry
        if hasattr(self, 'cdg_w') and self.cdg_w.isVisible():
            self.cdg_w.update()
            self.cdg_w.repaint()
        if hasattr(self, 'yt_w') and self.yt_w.isVisible():
            self.yt_w.update()
            self.yt_w.repaint()
        # Tell VLC deck players to reattach to the resized window handle
        if hasattr(self, 'deck') and self._mode == 'cdg':
            try:
                wid = int(self.cdg_w.winId())
                for vp in self.deck._video_players.values():
                    if sys.platform == 'win32':
                        vp.set_hwnd(wid)
            except Exception:
                pass
        # Audience window if open
        if self._audience and self._audience.isVisible():
            try:
                self._audience.update()
            except Exception:
                pass
        self._schedule_geometry_save()

    def moveEvent(self, event):
        """
        Persist window position changes the same way resizeEvent persists
        size changes — see _schedule_geometry_save for the reasoning.
        """
        super().moveEvent(event)
        self._schedule_geometry_save()

    def _schedule_geometry_save(self):
        """
        CLASS: KaraokeMaxPro

        """
        if not getattr(self, '_startup_complete', False):
            return

        timer = getattr(self, '_geometry_save_timer', None)
        if timer is None:
            timer = QTimer(self)
            timer.setSingleShot(True)
            timer.setInterval(600)
            timer.timeout.connect(self._save_app_settings)
            self._geometry_save_timer = timer

        timer.start()

    def changeEvent(self, event):
        """
        Catch window state changes (minimise, maximise, restore) and force
        a full repaint of VLC surfaces so no ghost frame is left behind.
        """
        super().changeEvent(event)
        from PyQt6.QtCore import QEvent
        if event.type() == QEvent.Type.WindowStateChange:
            QTimer.singleShot(50, self._force_vlc_repaint)

    def _force_vlc_repaint(self):
        """Deferred repaint after window state change — gives Qt time to
        finish resizing all child widgets before we touch VLC surfaces."""
        if hasattr(self, 'cdg_w'):
            self.cdg_w.update()
            self.cdg_w.repaint()
        if hasattr(self, 'yt_w'):
            self.yt_w.update()
            self.yt_w.repaint()
        if hasattr(self, 'deck') and self._mode == 'cdg':
            try:
                wid = int(self.cdg_w.winId())
                for vp in self.deck._video_players.values():
                    if sys.platform == 'win32':
                        vp.set_hwnd(wid)
            except Exception:
                pass
                            
    def _queue_from_request(self, entry: dict):
        """
        Called when RequestsTab emits add_to_queue.
        Two paths:
          1. _from_request=True  — came via Find & Queue dialog, lib_row has the file
          2. plain entry         — direct add from context menu (no file match yet)
        """
        if entry.get('_from_request'):
            lib_row = entry.get('_lib_row', {})
            singer  = entry.get('_singer',  '')
            if not lib_row:
                return
            cdg_path = lib_row.get('cdg_path', '')

            # If the cdg_path doesn't exist locally it came from the remote
            # request Filepath field — look up the real local path instead
            if (not cdg_path) or (not os.path.isfile(cdg_path) and not cdg_path.startswith('ZIP::')):
                try:
                    con   = get_db()
                    found = None
                    disc  = lib_row.get('disc',  '') or ''
                    if disc.strip().upper() == 'NOT IN LIBRARY':
                        disc = ''
                    artist= lib_row.get('artist', '') or ''
                    title = lib_row.get('title',  '') or ''

                    if artist and title:
                        found = con.execute(
                            "SELECT cdg_path, audio_path, zip_source, disc, track, title, artist "
                            "FROM songs WHERE artist=? COLLATE NOCASE AND title=? COLLATE NOCASE "
                            "ORDER BY disc COLLATE NOCASE LIMIT 1",
                            (artist.strip(), title.strip())
                        ).fetchone()

                    # Try disc match first — most specific
                    if not found and disc:
                        found = con.execute(
                            "SELECT cdg_path, audio_path, zip_source, disc, track, title, artist "
                            "FROM songs WHERE disc=? COLLATE NOCASE "
                            "ORDER BY CAST(track AS INTEGER) LIMIT 1",
                            (disc,)
                        ).fetchone()

                    # Fall back to artist + title
                    if not found and artist and title:
                        found = con.execute(
                            "SELECT cdg_path, audio_path, zip_source, disc, track, title, artist "
                            "FROM songs "
                            "WHERE LOWER(artist) LIKE ? AND LOWER(title) LIKE ? "
                            "ORDER BY disc COLLATE NOCASE LIMIT 1",
                            (f"%{artist.lower()}%", f"%{title.lower()}%")
                        ).fetchone()

                    con.close()

                    if found:
                        lib_row = dict(found)
                        cdg_path = lib_row.get('cdg_path', '')
                        print(f'[Queue] Resolved local path: {cdg_path}')
                    else:
                        print(f'[Queue] Could not resolve local path for: {title}')

                except Exception as e:
                    print(f'[Queue] Path resolve error: {e}')

            req_entry = entry.get('_request_entry', {})

            # Key and instructions may come from SlipEditDialog or from the request
            key   = entry.get('_key', 0) or 0
            instr = (entry.get('_instructions', '')
                     or req_entry.get('Instructions', '') or '')

            artist = lib_row.get('artist', '') or ''
            title  = lib_row.get('title',  '') or lib_row.get('title', 'Unknown')
            display = f"{artist} — {title}" if artist else title

            if _is_video_file(cdg_path):
                self._enqueue(QItem(
                    QItem.MP4, display,
                    singer       = singer,
                    url          = cdg_path,
                    audio        = lib_row.get('audio_path', '') or cdg_path,
                    disc         = lib_row.get('disc',  ''),
                    track        = lib_row.get('track', ''),
                    instructions = instr,
                    key          = key,
                ))
            else:
                self._enqueue(QItem(
                    QItem.CDG, display,
                    singer       = singer,
                    cdg          = cdg_path,
                    audio        = lib_row.get('audio_path', ''),
                    zip_src      = lib_row.get('zip_source', ''),
                    disc         = lib_row.get('disc',  ''),
                    track        = lib_row.get('track', ''),
                    instructions = instr,
                    key          = key,
                ))
            self.tabs.setCurrentIndex(0)
            return

        # Plain add — no file, just a reminder
        title  = entry.get('TrackName',   '') or 'Unknown'
        artist = entry.get('ArtistName',  '') or ''
        singer = entry.get('Singer',      '') or ''
        disc   = entry.get('DiscName',    '') or ''
        track  = entry.get('TrackNo',     '') or ''

        display = f"{artist} — {title}" if artist else title
        self._enqueue(QItem(
            QItem.CDG, display,
            singer = singer,
            cdg    = '',
            audio  = '',
            disc   = disc,
            track  = track,
        ))
        self.status_bar.showMessage(
            f"Queued reminder: {display} — locate manually in Local CDG.", 6000
        )
        self.tabs.setCurrentIndex(0)

    def _apply_preset_key(self, key: int):
        if self._mode == 'cdg' and self.deck.is_loaded:
            self.deck.set_key_change(key)
            self.status_bar.showMessage(
                f"Pre-set key applied: {key:+d}", 4000
            )

    def _on_cdg_file_not_found(self, qi: QItem):
        """
        File missing on disk — warn host and let them find an alternate version.
        """
        reply = QMessageBox.question(
            self,
            "File Not Found",
            f"<b>{qi.title}</b><br><br>"
            "The file for this song could not be found on this computer.<br><br>"
            "Would you like to search your local library for a matching version?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply != QMessageBox.StandardButton.Yes:
            self.status_bar.showMessage(
                f"Skipped — file not found: {qi.title}", 6000
            )
            return

        dlg = SlipEditDialog(qi, parent=self)
        g   = self.geometry()
        dlg.move(
            g.x() + (g.width()  - dlg.width())  // 2,
            g.y() + (g.height() - dlg.height()) // 2,
        )
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return

        updated_qi = dlg.apply_to_qi()
        if not updated_qi.cdg:
            self.status_bar.showMessage(
                "No song selected — use Find Song to pick a version.", 5000
            )
            return

        self._play_item(updated_qi)

    def _on_cdg_load_failed(self, qi: QItem):
        """
        deck.load_file() returned False — corrupt ZIP, bad CRC, missing audio
        sidecar, 7-Zip failure, etc. Same recovery flow as file-not-found.
        """
        reply = QMessageBox.question(
            self,
            "File Load Failed",
            f"<b>{qi.title}</b><br><br>"
            "This file could not be loaded. It may be corrupted, incomplete, "
            "or the ZIP archive contains a bad CRC.<br><br>"
            "Would you like to search your local library for an alternate version?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply != QMessageBox.StandardButton.Yes:
            self.status_bar.showMessage(
                f"Skipped — could not load: {qi.title}", 6000
            )
            return

        dlg = SlipEditDialog(qi, parent=self)
        g   = self.geometry()
        dlg.move(
            g.x() + (g.width()  - dlg.width())  // 2,
            g.y() + (g.height() - dlg.height()) // 2,
        )
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return

        updated_qi = dlg.apply_to_qi()
        if not updated_qi.cdg:
            self.status_bar.showMessage(
                "No song selected — use Find Song to pick a version.", 5000
            )
            return

        self._play_item(updated_qi)

    def _on_remote_progress(self, inserted: int, _total: int, status: str):
        """Called by LibraryScanWorker and AddZipsWorker as remote batches complete."""
        self.remote_sync_lbl.setText(f"{status}")
        self.status_bar.showMessage(status, 3000)

    
    def _lib_edit_track(self, entry: dict):
        """
        Edit track metadata from the Local CDG context menu.
        ZIP entries  → optional file rename via ZipRenameWorker.
        Video (MP4)  → optional file rename via Mp4RenameWorker.
        CDG entries  → metadata-only via LocalLibraryEditWorker.
        Blocks if the track is currently playing.
        """
        cdg_path = entry.get('cdg_path',  '') or ''
        zip_src  = entry.get('zip_source','') or ''

        # ── Block if playing ──────────────────────────────────────────────
        if self._current is not None:
            cur_cdg = getattr(self._current, 'cdg', '') or ''
            cur_zip = getattr(self._current, 'zip_src', '') or ''
            cur_url = getattr(self._current, 'url', '') or ''
            if ((cdg_path and (cdg_path == cur_cdg or cdg_path == cur_url)) or
                    (zip_src and (zip_src == cur_zip or
                                  f'ZIP::{zip_src}' == cur_cdg))):
                QMessageBox.warning(
                    self,
                    "Track Currently Playing",
                    "This track is currently playing and cannot be edited.\n\n"
                    "Stop playback first, then try again."
                )
                return

        # ── Open edit dialog ──────────────────────────────────────────────
        dlg = LocalTrackEditDialog(entry, parent=self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return

        result    = dlg.get_result()
        do_rename = dlg.get_rename()
        is_zip    = dlg._is_zip
        is_video  = getattr(dlg, '_is_video', False)

        user_id   = getattr(self.req_tab, '_user_id',  '') or ''
        username  = getattr(self.req_tab, '_username', '') or ''
        signed_in = bool(user_id and username)

        if self._lib_edit_worker and self._lib_edit_worker.isRunning():
            self.status_bar.showMessage(
                "Please wait — previous edit still saving.", 3000
            )
            return

        # ── Ask about remote sync ─────────────────────────────────────────
        msg = QMessageBox(self)
        msg.setWindowTitle("Save Track Changes")
        msg.setIcon(QMessageBox.Icon.Question)

        if is_zip and do_rename:
            rename_note = "<br><i>The ZIP file on disk will also be renamed.</i>"
        elif is_video and do_rename:
            rename_note = "<br><i>The video file on disk will also be renamed.</i>"
        else:
            rename_note = ""

        if signed_in:
            msg.setText(
                f"<b>{result['artist']}  —  {result['title']}</b><br><br>"
                f"Save changes to your local library only, or also update "
                f"your online SongSlipDB library (<b>{username}</b>)?"
                f"{rename_note}"
            )
            local_btn  = msg.addButton(
                "Local Only", QMessageBox.ButtonRole.AcceptRole
            )
            both_btn   = msg.addButton(
                "Local + Online", QMessageBox.ButtonRole.AcceptRole
            )
            cancel_btn = msg.addButton(QMessageBox.StandardButton.Cancel)
        else:
            msg.setText(
                f"<b>{result['artist']}  —  {result['title']}</b><br><br>"
                f"Save changes to your local library?{rename_note}<br><br>"
                f"<i style='color:{TEXT_SECONDARY};'>"
                "Sign in via the Requests tab to also update your online "
                "library.</i>"
            )
            local_btn  = msg.addButton(
                "Save Local", QMessageBox.ButtonRole.AcceptRole
            )
            both_btn   = None
            cancel_btn = msg.addButton(QMessageBox.StandardButton.Cancel)

        g = self.geometry()
        msg.show()
        msg.move(
            g.x() + (g.width()  - msg.width())  // 2,
            g.y() + (g.height() - msg.height()) // 2,
        )
        msg.exec()

        clicked = msg.clickedButton()
        if clicked is cancel_btn or clicked is None:
            return

        do_remote = signed_in and (clicked is both_btn)

        # ── Resolve rename path before starting worker ────────────────────
        new_path = ''
        if (is_zip or is_video) and do_rename:
            old_path = (
                zip_src if zip_src else
                (cdg_path[5:] if cdg_path.startswith('ZIP::') else cdg_path)
            )
            if is_zip:
                new_stem = _build_zip_filename(
                    result['disc'], result['track_no'],
                    result['artist'], result['title']
                )
            else:
                ext = os.path.splitext(old_path)[1] or '.mp4'
                new_stem = _build_media_filename(
                    result['disc'], result['track_no'],
                    result['artist'], result['title'], ext
                )
            new_path = _resolve_rename_path(old_path, new_stem, self)
            if new_path == '':
                return   # user cancelled the conflict dialog

        self.status_bar.showMessage("Saving track changes…")

        # ── Choose worker ─────────────────────────────────────────────────
        if is_zip and do_rename:
            self._lib_edit_worker = ZipRenameWorker(
                entry, new_path,
                result['artist'], result['title'],
                result['disc'],   result['track_no'],
                remote_user_id  = user_id  if do_remote else '',
                remote_username = username if do_remote else '',
            )
            self._lib_edit_worker.done.connect(
                lambda lok, rok, rrows, np, op, err:
                    self._on_zip_rename_done(
                        lok, rok, rrows, np, op, err,
                        result, do_remote, username
                    )
            )
        elif is_video and do_rename:
            self._lib_edit_worker = Mp4RenameWorker(
                entry, new_path,
                result['artist'], result['title'],
                result['disc'],   result['track_no'],
                remote_user_id  = user_id  if do_remote else '',
                remote_username = username if do_remote else '',
            )
            # Reuses the ZIP rename confirmation handler — identical signature.
            self._lib_edit_worker.done.connect(
                lambda lok, rok, rrows, np, op, err:
                    self._on_zip_rename_done(
                        lok, rok, rrows, np, op, err,
                        result, do_remote, username
                    )
            )
        else:
            self._lib_edit_worker = LocalLibraryEditWorker(
                entry,
                result['artist'], result['title'],
                result['disc'],   result['track_no'],
                remote_user_id  = user_id  if do_remote else '',
                remote_username = username if do_remote else '',
            )
            self._lib_edit_worker.done.connect(
                lambda lo, ro, ra, err:
                    self._on_lib_edit_done(
                        lo, ro, ra, err,
                        result, do_remote, username
                    )
            )

        self._lib_edit_worker.start()

    def _lib_swap_title_artist(self, entries: list):
        """
        Right-click → Swap Title/Artist, from the Local CDG tab context
        menu, right under Edit Track Info. Works on the whole current
        selection — one track or twenty-plus — swapping the Title and
        Artist fields for each. Fixes tracks that were mislabeled on
        import in bulk instead of one at a time via Edit Track Info.

        Runs entirely on SwapTitleArtistWorker (a background QThread) —
        never blocks the UI, however large the batch.
        """
        if not entries:
            return

        # ── Block if any selected track is currently playing ──────────────
        if self._current is not None:
            cur_cdg = getattr(self._current, 'cdg',     '') or ''
            cur_zip = getattr(self._current, 'zip_src', '') or ''
            cur_url = getattr(self._current, 'url',     '') or ''
            for e in entries:
                cdg_path = e.get('cdg_path',   '') or ''
                zip_src  = e.get('zip_source', '') or ''
                if ((cdg_path and (cdg_path == cur_cdg or cdg_path == cur_url)) or
                        (zip_src and (zip_src == cur_zip or
                                      f'ZIP::{zip_src}' == cur_cdg))):
                    QMessageBox.warning(
                        self, "Track Currently Playing",
                        "One of the selected tracks is currently playing "
                        "and can't be edited.\n\n"
                        "Stop playback first, then try again."
                    )
                    return

        n = len(entries)
        preview_lines = [
            f"• {e.get('artist','')}  —  {e.get('title','')}   →   "
            f"{e.get('title','')}  —  {e.get('artist','')}"
            for e in entries[:5]
        ]
        preview = "\n".join(preview_lines)
        if n > 5:
            preview += f"\n…and {n - 5} more"

        reply = QMessageBox.question(
            self, "Swap Title / Artist",
            f"Swap the Title and Artist fields for {n} selected track"
            f"{'s' if n != 1 else ''}?\n\n{preview}\n\n"
            f"ZIP and video files will also be renamed on disk to match — "
            f"otherwise a future folder rescan would read the old order "
            f"back out of the filename and undo this.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Cancel
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        if self._swap_worker and self._swap_worker.isRunning():
            self.status_bar.showMessage(
                "Please wait — previous swap still in progress.", 3000
            )
            return

        user_id  = getattr(self.req_tab, '_user_id',  '') or ''
        username = getattr(self.req_tab, '_username', '') or ''

        self.status_bar.showMessage(f"Swapping title/artist for {n} track(s)…")

        self._swap_worker = SwapTitleArtistWorker(
            entries,
            remote_user_id  = user_id  if (user_id and username) else '',
            remote_username = username if (user_id and username) else '',
        )
        self._swap_worker.progress.connect(self._on_swap_progress)
        self._swap_worker.finished_all.connect(self._on_swap_done)
        self._swap_worker.start()

    def _on_swap_progress(self, done_count: int, total_count: int):
        self.status_bar.showMessage(
            f"Swapping title/artist…  {done_count}/{total_count}"
        )

    def _on_swap_done(self, result: dict):
        self._lib_search()

        lines = [f"{result['local_ok']}/{result['total']} updated locally."]
        if result.get('renamed'):
            lines.append(
                f"{result['renamed']} file(s) renamed on disk to match."
            )
        if result['local_failed']:
            lines.append(f"{result['local_failed']} local update(s) failed.")
        if result['remote_requested']:
            lines.append(
                f"{result['remote_ok']}/{result['total']} synced online."
            )
            if result['remote_failed']:
                lines.append(f"{result['remote_failed']} online sync(s) failed.")
        else:
            lines.append(
                "(Sign in via the Requests tab to also sync your online library.)"
            )

        all_ok = not result['local_failed'] and not result['remote_failed']

        result_box = QMessageBox(self)
        result_box.setWindowTitle("Swap Complete")
        result_box.setIcon(
            QMessageBox.Icon.Information if all_ok else QMessageBox.Icon.Warning
        )
        text = "<br>".join(lines)
        if result['errors']:
            err_preview = "<br>".join(f"• {x}" for x in result['errors'][:5])
            if len(result['errors']) > 5:
                err_preview += f"<br>…and {len(result['errors']) - 5} more"
            text += f"<br><br><b>Details:</b><br>{err_preview}"
        result_box.setText(text)
        result_box.setStandardButtons(QMessageBox.StandardButton.Ok)

        g = self.geometry()
        result_box.show()
        result_box.move(
            g.x() + (g.width()  - result_box.width())  // 2,
            g.y() + (g.height() - result_box.height()) // 2,
        )
        result_box.exec()

    def _lib_delete_track(self, entry: dict):
        """
        Delete Track — from the Local CDG context menu, right after
        Edit Track Info.

        Gives the user three explicit choices, exactly mirroring how
        _clear_lib()'s confirmation box already offers Local-only vs
        Local+Online: "Offline Only" (local library), "Online Only"
        (SongSlipDB library), and "Complete Delete" (both, PLUS the
        actual file(s) on disk — irreversible, double-confirmed).
        """
        cdg_path = entry.get('cdg_path',  '') or ''
        zip_src  = entry.get('zip_source','') or ''

        # ── Block if currently playing ──────────────────────────────────
        if self._current is not None:
            cur_cdg = getattr(self._current, 'cdg', '') or ''
            cur_zip = getattr(self._current, 'zip_src', '') or ''
            cur_url = getattr(self._current, 'url', '') or ''
            if ((cdg_path and (cdg_path == cur_cdg or cdg_path == cur_url)) or
                    (zip_src and (zip_src == cur_zip or
                                  f'ZIP::{zip_src}' == cur_cdg))):
                QMessageBox.warning(
                    self,
                    "Track Currently Playing",
                    "This track is currently playing and cannot be deleted.\n\n"
                    "Stop playback first, then try again."
                )
                return

        # ── Work out which physical file(s) this entry actually is ────────
        is_zip   = bool(zip_src or cdg_path.startswith('ZIP::'))
        is_video = _is_video_file(cdg_path) or _is_video_file(zip_src)

        if is_zip:
            file_paths = [zip_src if zip_src else
                          (cdg_path[5:] if cdg_path.startswith('ZIP::') else cdg_path)]
        elif is_video:
            file_paths = [cdg_path or zip_src]
        else:
            audio_path = entry.get('audio_path', '') or ''
            file_paths = [p for p in (cdg_path, audio_path) if p]

        user_id   = getattr(self.req_tab, '_user_id',  '') or ''
        username  = getattr(self.req_tab, '_username', '') or ''
        signed_in = bool(user_id and username)

        if self._delete_track_worker and self._delete_track_worker.isRunning():
            self.status_bar.showMessage(
                "Please wait — previous delete still in progress.", 3000
            )
            return

        # ── Choice dialog: Offline / Online / Complete Delete ─────────────
        remote_line = (
            "" if signed_in else
            "\n\n<i>Sign in via the Requests tab to also remove it from "
            "your online library.</i>"
        )

        msg = QMessageBox(self)
        msg.setWindowTitle("Delete Track")
        msg.setIcon(QMessageBox.Icon.Warning)
        msg.setText(
            f"<b>{entry.get('artist','')}  —  {entry.get('title','')}</b><br><br>"
            f"How do you want to delete this track?"
            f"{remote_line}"
        )
        msg.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, False)

        offline_btn = msg.addButton(
            "Offline Only", QMessageBox.ButtonRole.AcceptRole
        )
        online_btn = msg.addButton(
            "Online Only", QMessageBox.ButtonRole.AcceptRole
        ) if signed_in else None
        complete_btn = msg.addButton(
            "Complete Delete", QMessageBox.ButtonRole.DestructiveRole
        )
        cancel_btn = msg.addButton(QMessageBox.StandardButton.Cancel)

        g = self.geometry()
        msg.show()
        msg.move(
            g.x() + (g.width()  - msg.width())  // 2,
            g.y() + (g.height() - msg.height()) // 2,
        )
        msg.exec()

        clicked = msg.clickedButton()
        if clicked is cancel_btn or clicked is None:
            return

        do_local  = clicked is offline_btn or clicked is complete_btn
        do_remote = signed_in and (clicked is online_btn or clicked is complete_btn)
        do_file   = clicked is complete_btn

        # ── Extra confirmation for the irreversible file deletion ─────────
        if do_file:
            file_list_html = "<br>".join(
                f"• {os.path.basename(p)}" for p in file_paths
            )
            reply = QMessageBox.warning(
                self, "Permanently Delete File(s)?",
                f"This will also permanently delete the following file(s) "
                f"from disk — this CANNOT be undone:<br><br>"
                f"{file_list_html}<br><br>"
                f"Continue?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
                QMessageBox.StandardButton.Cancel
            )
            if reply != QMessageBox.StandardButton.Yes:
                return

        self.status_bar.showMessage("Deleting track…")

        self._delete_track_worker = DeleteTrackWorker(
            entry, file_paths,
            do_local  = do_local,
            do_remote = do_remote,
            do_file   = do_file,
            remote_user_id  = user_id  if do_remote else '',
            remote_username = username if do_remote else '',
        )
        self._delete_track_worker.done.connect(self._on_delete_track_done)
        self._delete_track_worker.start()

    def _on_delete_track_done(self, result: dict):
        self._lib_search()

        lines = []
        if result['local_requested']:
            lines.append(
                "Removed from offline library." if result['local_ok']
                else "Offline removal failed."
            )
        if result['remote_requested']:
            lines.append(
                "Removed from online SongSlipDB library." if result['remote_ok']
                else f"Online removal failed: {result['remote_err']}"
            )
        if result['file_requested']:
            if result['file_ok']:
                lines.append("File(s) deleted from disk.")
            else:
                err_list = "<br>".join(f"• {e}" for e in result['file_errors'])
                lines.append(f"Some file(s) could not be deleted:<br>{err_list}")

        all_ok = (
            (result['local_ok']  if result['local_requested']  else True) and
            (result['remote_ok'] if result['remote_requested'] else True) and
            (result['file_ok']   if result['file_requested']   else True)
        )

        result_box = QMessageBox(self)
        result_box.setWindowTitle("Track Deleted")
        result_box.setIcon(
            QMessageBox.Icon.Information if all_ok else QMessageBox.Icon.Warning
        )
        result_box.setText("<br>".join(lines) if lines else "Nothing was deleted.")
        result_box.setStandardButtons(QMessageBox.StandardButton.Ok)

        g = self.geometry()
        result_box.show()
        result_box.move(
            g.x() + (g.width()  - result_box.width())  // 2,
            g.y() + (g.height() - result_box.height()) // 2,
        )
        result_box.exec()

    


    def _on_zip_rename_done(self, local_ok: bool, remote_ok: bool,
                            remote_rows: int, new_path: str, old_path: str,
                            remote_err: str,
                            result: dict, do_remote: bool, username: str):
        """Confirmation dialog after a ZIP rename completes."""

        old_name = os.path.basename(old_path)
        new_name = os.path.basename(new_path)
        renamed  = (os.path.normcase(old_path) != os.path.normcase(new_path))

        local_line = (
            f"Local library updated.<br>"
            f"{'File renamed: <b>' + old_name + '</b> → <b>' + new_name + '</b>' if renamed else 'File path unchanged (metadata only).'}"
            if local_ok else
            "Local library update failed."
        )

        if not do_remote:
            remote_line = (
                f"<i style='color:{TEXT_SECONDARY};'>"
                "Sign in via the Requests tab to also update your online library.</i>"
            )
        elif remote_ok and remote_rows > 0:
            remote_line = (
                f"Online library updated (<b>{username}</b> — "
                f"{remote_rows} row{'s' if remote_rows != 1 else ''} updated)."
            )
        elif remote_ok and remote_rows == 0:
            remote_line = (
                f"Online library: no matching FilePath found for "
                f"<b>{username}</b>.<br>"
                "The file may not have been uploaded yet — "
                "rescan your folder with online sync enabled."
            )
        else:
            remote_line = f"Online library update failed: {remote_err}"

        all_ok = local_ok and (remote_ok if do_remote else True)

        mb = QMessageBox(self)
        mb.setWindowTitle("Track Renamed" if renamed else "Track Updated")
        mb.setIcon(
            QMessageBox.Icon.Information if all_ok
            else QMessageBox.Icon.Warning
        )
        mb.setText(
            f"<b>{result.get('artist', '')}  —  {result.get('title', '')}</b>"
            f"<br><br>{local_line}<br>{remote_line}"
        )
        mb.setStandardButtons(QMessageBox.StandardButton.Ok)
        g = self.geometry()
        mb.show()
        mb.move(
            g.x() + (g.width()  - mb.width())  // 2,
            g.y() + (g.height() - mb.height()) // 2,
        )
        mb.exec()

        self._lib_search()
        self.status_bar.showMessage(
            "Track renamed and saved." if (renamed and all_ok) else
            "Track saved." if all_ok else
            "Track saved with warnings — check log.",
            5000
        )    


    def _on_lib_edit_done(self, local_ok: bool, remote_ok: bool,
                          remote_rows: int, remote_err: str,
                          result: dict, do_remote: bool, username: str):
        """Show confirmation and refresh the library table."""

        # ── Build confirmation lines ──────────────────────────────────────
        local_line = (
            "Local library updated successfully."
            if local_ok else
            "Local library update failed."
        )

        if not do_remote:
            remote_line = (
                f"<i style='color:{TEXT_SECONDARY};'>"
                "Sign in via the Requests tab to also update your online library.</i>"
            )
        elif remote_ok and remote_rows > 0:
            remote_line = (
                f"Online library updated  "
                f"(<b>{username}</b> — {remote_rows} row updated)."
            )
        elif remote_ok and remote_rows == 0:
            remote_line = (
                f"Online library: no matching FilePath found for  "
                f"<b>{username}</b>.<br>"
                "The file may not have been uploaded yet — "
                "rescan your folder with online sync enabled."
            )
        else:
            remote_line = (
                f"Online library update failed: {remote_err}"
            )

        all_ok = local_ok and (remote_ok if do_remote else True)

        msg = QMessageBox(self)
        msg.setWindowTitle("Track Updated")
        msg.setIcon(
            QMessageBox.Icon.Information if all_ok
            else QMessageBox.Icon.Warning
        )
        msg.setText(
            f"<b>{result.get('artist', '')}  —  {result.get('title', '')}</b>"
            f"<br><br>{local_line}<br>{remote_line}"
        )
        msg.setStandardButtons(QMessageBox.StandardButton.Ok)
        g = self.geometry()
        msg.show()
        msg.move(
            g.x() + (g.width()  - msg.width())  // 2,
            g.y() + (g.height() - msg.height()) // 2,
        )
        msg.exec()

        # Refresh library so updated values appear immediately in the table
        self._lib_search()

        self.status_bar.showMessage(
            "Track updated." if all_ok else
            "Track updated with warnings — check log.",
            5000
        )

    def _dequeue_pending(self):
        self._countdown_display_timer.stop()
        self._countdown_remaining = 0
        if self._queue_pending_item is not None:
            row = self._qrow(self._queue_pending_item)
            if row >= 0:
                self.queue_w.takeItem(row)
                self._q_cnt_update()
                self._save_queue()
            self._queue_pending_item = None

    def _start_countdown_display(self, title: str):
        
        self._countdown_remaining = self._queue_remove_delay_secs
        if self._countdown_remaining > 0:
            self.status_bar.showMessage(
                f"{title[:52]} — removes from queue in "
                f"{self._countdown_remaining}s  (Stop to keep)"
            )
            self._countdown_display_timer.start()
        else:
            # Delay set to 0 — remove is immediate, show standard message.
            self.status_bar.showMessage(f"Now playing: {title[:52]}", 5000)
                    

    def _update_countdown_display(self):
        
        self._countdown_remaining -= 1
        if self._countdown_remaining <= 0:
            self._countdown_display_timer.stop()
            if self._current:
                self.status_bar.showMessage(
                    f"Now playing: {self._current.title[:52]}", 5000
                )
            return
        if self._current:
            self.status_bar.showMessage(
                f"{self._current.title[:52]} — removes from queue in "
                f"{self._countdown_remaining}s  (Stop to keep)"
            )        


   
        
    def _on_new_requests(self, count: int):
        import time
        req_idx = self._requests_tab_index()
        if req_idx < 0:
            return

        if count == 0:
            # Always apply the visual clear unconditionally — do not gate on
            # _req_flash_timer.isActive() or _req_tab_is_amber.
            # Reason: _stop_requests_flash sets _req_tab_is_amber=False before
            # the visual actually clears under DWM deferral during rubberband
            # CPU load.  Subsequent count=0 signals then see both flags False
            # and skip the clear entirely, leaving the tab permanently amber.
            # _apply_normal_tab_style is idempotent — calling it when already
            # normal costs one stylesheet set and one repaint, nothing more.
            if self._req_flash_timer.isActive():
                self._req_flash_timer.stop()
            self._req_flash_on     = False
            self._req_flash_count  = 0
            self._req_tab_is_amber = False
            print('[ReqFlash] Clear signal — applying normal style')
            self._apply_normal_tab_style()
            return

        if self.tabs.currentIndex() == req_idx:
            return

        self._req_flash_count   = count
        self._req_flash_on      = False
        self._req_flash_started = time.monotonic()

        if not self._req_flash_timer.isActive():
            self._req_flash_timer.start()

        print(f'[ReqFlash] Started — {count} request(s) awaiting attention')


    def _requests_tab_index(self) -> int:
        """
        CLASS: KaraokeMaxPro

        Return the current index of the Requests tab by scanning tab text
        for the emoji.  Returns -1 if not found.
        Using text search rather than a hardcoded index means the method is
        robust to any future tab reordering.
        """
        for i in range(self.tabs.count()):
            if 'Requests' in self.tabs.tabText(i):
                return i
        return -1
    
    def _apply_normal_tab_style(self):
        tab_bar = self.tabs.tabBar()
        tab_bar.setStyleSheet(
            f"QTabBar::tab{{"
            f"background:{CARD_BG};"
            f"color:{TEXT_SECONDARY};"
            f"border:1px solid {BORDER};"
            f"padding:6px 10px;"
            f"border-bottom:none;"
            f"border-radius:4px 4px 0 0;"
            f"margin-right:2px;"
            f"font-size:12px;"
            f"}}"
            f"QTabBar::tab:selected{{"
            f"background:{PANEL_BG};"
            f"color:{ACCENT2};"
            f"}}"
        )
        tab_bar.update()
        tab_bar.repaint()

    def _flash_requests_tab(self):
        if not self._req_flash_timer.isActive():
            return

        self._req_flash_on = not self._req_flash_on

        if self._req_flash_on:
            self._req_tab_is_amber = True
            last_bg     = '#3d2600'
            last_color  = '#f0a500'
            last_border = '#f0a500'
            last_weight = 'bold'
        else:
            self._req_tab_is_amber = False
            last_bg     = CARD_BG
            last_color  = TEXT_SECONDARY
            last_border = BORDER
            last_weight = 'normal'

        self.tabs.tabBar().setStyleSheet(
            f"QTabBar::tab{{"
            f"background:{CARD_BG};"
            f"color:{TEXT_SECONDARY};"
            f"border:1px solid {BORDER};"
            f"padding:6px 10px;"
            f"border-bottom:none;"
            f"border-radius:4px 4px 0 0;"
            f"margin-right:2px;"
            f"font-size:12px;"
            f"}}"
            f"QTabBar::tab:selected{{"
            f"background:{PANEL_BG};"
            f"color:{ACCENT2};"
            f"}}"
            f"QTabBar::tab:last{{"
            f"background:{last_bg};"
            f"color:{last_color};"
            f"border:1px solid {last_border};"
            f"font-weight:{last_weight};"
            f"}}"
            f"QTabBar::tab:last:selected{{"
            f"background:{PANEL_BG};"
            f"color:{ACCENT2};"
            f"border:1px solid {BORDER};"
            f"font-weight:normal;"
            f"}}"
        )

    
    def _stop_requests_flash(self):
        if self._req_flash_timer.isActive():
            self._req_flash_timer.stop()

        self._req_flash_on     = False
        self._req_flash_count  = 0
        self._req_tab_is_amber = False

        print('[ReqFlash] _stop_requests_flash called')
        self._apply_normal_tab_style()
        
     
    def eventFilter(self, obj, event):
        if obj is self.tabs.tabBar():
            if event.type() == event.Type.MouseButtonPress:
                self._req_tab_clicked = True
        return super().eventFilter(obj, event)

    def _on_tab_changed(self, index: int):
        req_idx = self._requests_tab_index()

        if req_idx < 0:
            return

        if index == req_idx:
            if self._req_tab_clicked:
                self._req_tab_clicked = False
                if self._req_flash_timer.isActive():
                    self._stop_requests_flash()
                
            else:
                print('[ReqFlash] _on_tab_changed suppressed — not a real click')


    # =========================================================================
    #  V2.7 — queue: played songs, rotation, durations, notes, import/export
    # =========================================================================

    def _qrow(self, it) -> int:
        """Row of a queue item, or -1 (also when the item was deleted)."""
        if it is None:
            return -1
        try:
            return self.queue_w.row(it)
        except RuntimeError:
            return -1

    def _first_played_row(self) -> int:
        """Played songs live at the bottom — new songs go in above them."""
        for i in range(self.queue_w.count()):
            qi = self.queue_w.item(i).data(Qt.ItemDataRole.UserRole)
            if qi is not None and getattr(qi, 'played', False):
                return i
        return self.queue_w.count()

    def _next_queue_row(self) -> int:
        """First song that has not been sung and is not playing right now."""
        for i in range(self.queue_w.count()):
            it = self.queue_w.item(i)
            qi = it.data(Qt.ItemDataRole.UserRole) if it else None
            if qi is None or getattr(qi, 'played', False):
                continue
            if it is self._playing_item:
                continue
            return i
        return -1

    def _fair_insert_row(self, qi) -> int:
        """
        Fair Rotation: a singer's 2nd, 3rd… song goes into the 2nd, 3rd…
        round, so one person can't fill the queue. A new singer's first
        song lands at the end of the current round, ahead of anyone's
        second song. Never inserts above the song that is playing.
        """
        end   = self._first_played_row()
        start = 0
        pr = self._qrow(self._playing_item)
        if 0 <= pr < end:
            start = pr + 1
        singer = (qi.singer or '').strip().lower()
        if not singer or singer == 'unknown':
            return end
        seen, rounds = {}, []
        for i in range(start, end):
            q = self.queue_w.item(i).data(Qt.ItemDataRole.UserRole)
            s = (getattr(q, 'singer', '') or '').strip().lower()
            if not s or s == 'unknown':
                s = f'__anon_{i}'
            n = seen.get(s, 0)
            rounds.append((i, n))
            seen[s] = n + 1
        mine = seen.get(singer, 0)
        pos  = start
        for i, n in rounds:
            if n <= mine:
                pos = i + 1
        return pos

    def _make_queue_list_item(self, qi) -> QListWidgetItem:
        _fm = QFontMetrics(QFont("Segoe UI", 12, QFont.Weight.Bold))
        disc_t    = (f"[{qi.disc}-{qi.track}]  "
                     if getattr(qi, 'disc', '') and getattr(qi, 'track', '') else
                     (f"[{qi.track}]  " if getattr(qi, 'track', '') else ""))
        key_badge = f"  [Key: {qi.key:+d}]" if getattr(qi, 'key', 0) else ""
        k         = getattr(qi, 'kind', '')
        icon      = "" if k == QItem.YT else ("" if k == QItem.MP4 else "")
        text      = f"{icon}  {disc_t}{qi.title}{key_badge}"
        it = QListWidgetItem()
        it.setText(text)
        it.setData(Qt.ItemDataRole.UserRole, qi)
        it.setSizeHint(QSize(max(_fm.horizontalAdvance(text) + 24, 300), QueueDelegate.row_h()))
        return it

    def _apply_meta(self, items):
        """Fill comment / favourite / known length onto QItems (one DB read)."""
        items = [q for q in items if q is not None]
        for q in items:
            if not getattr(q, '_meta_key', ''):
                q._meta_key = _meta_key_for_qi(q)
        meta = _meta_get_many([q._meta_key for q in items])
        for q in items:
            m = meta.get(q._meta_key)
            if not m:
                continue
            q.comment  = m['comment']
            q.favorite = m['favorite']
            if not q.duration and m['duration_ms']:
                q.duration = m['duration_ms'] // 1000

    def _refresh_queue_row(self, it):
        try:
            if it is not None and self._qrow(it) >= 0:
                it.setData(Qt.ItemDataRole.UserRole, it.data(Qt.ItemDataRole.UserRole))
                self.queue_w.update(self.queue_w.indexFromItem(it))
        except RuntimeError:
            pass

    def _set_playing_item(self, it):
        """Called once a queue song has really started."""
        self._playing_item = it
        qi = it.data(Qt.ItemDataRole.UserRole) if it is not None else None
        if qi is not None and getattr(qi, 'played', False):
            qi.played = False
            self._refresh_queue_row(it)
        self._q_cnt_update()

    def _finish_playing_item(self, moved_on: bool):
        """
        The queue song that was playing has ended, or another song was
        started. With AutoRemove OFF it is marked played, dimmed and moved
        to the bottom (it used to stay on top and Next played it again).
        With AutoRemove ON the existing timed removal handles it. A manual
        Stop (moved_on=False) keeps it where it is, for a replay.
        """
        it = self._playing_item
        self._playing_item = None
        if it is None or not moved_on or self._auto_advance:
            return
        if it is getattr(self, '_starting_item', None):
            return                      # the same song is being restarted
        row = self._qrow(it)
        if row < 0:
            return
        qi = it.data(Qt.ItemDataRole.UserRole)
        if qi is None:
            return
        qi.played = True
        taken = self.queue_w.takeItem(row)
        self.queue_w.addItem(taken)
        self._q_cnt_update()
        self._refresh_queue_counts()
        self._save_queue()

    def _queue_ctx_action(self, name: str, it):
        """Extra right-click actions from QueueList."""
        if self._qrow(it) < 0:
            return
        qi = it.data(Qt.ItemDataRole.UserRole)
        if qi is None:
            return
        if name == 'play_next':
            if getattr(qi, 'played', False):
                qi.played = False
            row = self._qrow(it)
            pr  = self._qrow(self._playing_item)
            target = pr + 1 if pr >= 0 and pr != row else 0
            t = self.queue_w.takeItem(row)
            if target > row:
                target -= 1
            self.queue_w.insertItem(target, t)
            self.queue_w.setCurrentRow(target)
        elif name == 'comment':
            text, ok = QInputDialog.getText(
                self, "Track Comment",
                f"Note for this exact version of\n{qi.title}\n"
                "(leave empty to clear):",
                QLineEdit.EchoMode.Normal, getattr(qi, 'comment', '') or ''
            )
            if not ok:
                return
            self._set_track_note(_meta_key_for_qi(qi), comment=text.strip())
            return
        elif name == 'favorite':
            self._set_track_note(_meta_key_for_qi(qi),
                                 favorite=not getattr(qi, 'favorite', False))
            return
        elif name == 'played':
            row = self._qrow(it)
            t = self.queue_w.takeItem(row)
            if getattr(qi, 'played', False):
                qi.played = False
                self.queue_w.insertItem(self._first_played_row(), t)
            else:
                qi.played = True
                if t is self._playing_item:
                    self._playing_item = None
                self.queue_w.addItem(t)
        self._q_cnt_update()
        self._refresh_queue_counts()
        self._save_queue()

    def _set_track_note(self, key: str, **fields):
        """Save a comment/favourite and show it on every queue row of that
        track and in the library list."""
        if not key:
            self.status_bar.showMessage("This item has no file to attach a note to.", 4000)
            return
        _meta_set(key, **fields)
        for i in range(self.queue_w.count()):
            it = self.queue_w.item(i)
            q  = it.data(Qt.ItemDataRole.UserRole)
            if q is not None and _meta_key_for_qi(q) == key:
                if 'comment' in fields:
                    q.comment = fields['comment']
                if 'favorite' in fields:
                    q.favorite = bool(fields['favorite'])
                self._refresh_queue_row(it)
        if 'comment' in fields:
            self.status_bar.showMessage(
                "Comment saved." if fields['comment'] else "Comment cleared.", 3000)
        else:
            self.status_bar.showMessage(
                "Marked as favourite" if fields.get('favorite') else "Favourite removed.", 3000)
        try:
            self._lib_search(reset=False)
        except Exception:
            pass

    def _size_fair_btn(self):
        """Width that fits the longest label in bold (the checked style is
        bold), so the button keeps one size in both states and any font."""
        b = getattr(self, '_fair_btn', None)
        if b is None:
            return
        b.ensurePolished()
        f = QFont(b.font())
        f.setBold(True)
        fm = QFontMetrics(f)
        w = max(fm.horizontalAdvance(t) for t in ("Rotation: Normal", "Rotation: Fair"))
        b.setFixedWidth(w + 34)
        b.setFixedHeight(max(26, fm.height() + 12))

    def _toggle_fair_rotation(self, on: bool):
        self._fair_rotation = bool(on)
        self._fair_btn.setText("Rotation: Fair" if on else "Rotation: Normal")
        self._save_queue_settings()
        self.status_bar.showMessage(
            "Fair Rotation ON — a singer's extra songs go into later rounds."
            if on else "Normal order — songs are added at the end.", 4000)

    def _queue_entries(self) -> list:
        items = []
        for i in range(self.queue_w.count()):
            qi = self.queue_w.item(i).data(Qt.ItemDataRole.UserRole)
            if not qi:
                continue
            items.append({
                'kind':         qi.kind,
                'title':        qi.title,
                'singer':       qi.singer,
                'url':          getattr(qi, '_watch_url', '') or qi.url,
                'cdg':          qi.cdg,
                'audio':        qi.audio,
                'duration':     qi.duration,
                'zip_src':      qi.zip_src,
                'disc':         qi.disc,
                'track':        qi.track,
                'instructions': getattr(qi, 'instructions', ''),
                'key':          getattr(qi, 'key', 0),
                'played':       bool(getattr(qi, 'played', False)),
            })
        return items

    def _queue_items_from_entries(self, entries, keep_youtube: bool = False) -> list:
        out = []
        for entry in entries or []:
            if not isinstance(entry, dict):
                continue
            try:
                key = int(entry.get('key', 0) or 0)
            except (TypeError, ValueError):
                key = 0
            qi = QItem(
                kind         = entry.get('kind',         QItem.CDG),
                title        = entry.get('title',        'Unknown'),
                singer       = entry.get('singer',       ''),
                url          = entry.get('url',          ''),
                cdg          = entry.get('cdg',          ''),
                audio        = entry.get('audio',        ''),
                duration     = entry.get('duration',     0) or 0,
                zip_src      = entry.get('zip_src',      ''),
                disc         = entry.get('disc',         ''),
                track        = entry.get('track',        ''),
                instructions = entry.get('instructions', ''),
                key          = key,
            )
            qi.played = bool(entry.get('played', False))
            if not keep_youtube and _is_youtube_item(qi):
                continue            # YouTube is not part of this build
            out.append(qi)
        self._apply_meta(out)
        return out

    def _replace_queue(self, qitems):
        # Timers/pointers must let go of the old rows first — clear()
        # deletes them, and a later row() on a deleted item crashes.
        self._drop_queue_pointers()
        self.queue_w.clear()
        unplayed = [q for q in qitems if not q.played]
        played   = [q for q in qitems if q.played]
        for qi in unplayed + played:
            self.queue_w.addItem(self._make_queue_list_item(qi))
        self._q_cnt_update()
        self._refresh_queue_counts()
        self._save_queue()
        self._schedule_duration_probe()

    def _drop_queue_pointers(self):
        if self._queue_remove_timer.isActive():
            self._queue_remove_timer.stop()
        self._countdown_display_timer.stop()
        self._countdown_remaining = 0
        self._queue_pending_item  = None
        self._playing_item        = None

    def _q_export(self):
        if self.queue_w.count() == 0:
            self.status_bar.showMessage("The queue is empty — nothing to export.", 3000)
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Export Queue",
            str(APP_DIR / f"queue_{datetime.now().strftime('%Y-%m-%d')}.kmqueue"),
            "KaraokeMax queue (*.kmqueue);;JSON (*.json)"
        )
        if not path:
            return
        try:
            _atomic_write_json(Path(path), {
                'app': 'KaraokeMaxPro', 'version': APP_VERSION,
                'queue': self._queue_entries(),
            }, indent=2)
            self.status_bar.showMessage(f"Queue exported: {os.path.basename(path)}", 5000)
        except Exception as e:
            QMessageBox.warning(self, "Export Failed", f"Could not save the queue.\n\n{e}")

    def _q_import(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Import Queue", str(APP_DIR),
            "KaraokeMax queue (*.kmqueue *.json);;All (*)"
        )
        if not path:
            return
        try:
            with open(path, 'r', encoding='utf-8') as fh:
                data = json.load(fh)
            entries = data.get('queue', []) if isinstance(data, dict) else data
            qitems  = self._queue_items_from_entries(entries)
        except Exception as e:
            QMessageBox.warning(self, "Import Failed", f"That file could not be read.\n\n{e}")
            return
        if not qitems:
            QMessageBox.information(self, "Import Queue", "No songs were found in that file.")
            return
        if self.queue_w.count() and QMessageBox.question(
            self, "Replace Queue?",
            f"Replace the current queue ({self.queue_w.count()} songs) with "
            f"{len(qitems)} songs from {os.path.basename(path)}?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        ) != QMessageBox.StandardButton.Yes:
            return
        self._replace_queue(qitems)
        self.status_bar.showMessage(f"Imported {len(qitems)} songs.", 5000)

    # ── durations ─────────────────────────────────────────────────────────
    def _schedule_duration_probe(self):
        self._dur_probe_timer.start()

    def _start_duration_probe(self):
        if self._dur_worker is not None and self._dur_worker.isRunning():
            self._dur_probe_timer.start()
            return
        jobs = []
        for i in range(self.queue_w.count()):
            qi = self.queue_w.item(i).data(Qt.ItemDataRole.UserRole)
            if qi is None or qi.duration or qi.kind != QItem.CDG:
                continue
            key = _meta_key_for_qi(qi)
            if not key or key in self._dur_tried:
                continue
            self._dur_tried.add(key)
            jobs.append((key, qi.cdg or '', qi.audio or '', qi.zip_src or ''))
        if not jobs:
            return
        self._dur_worker = DurationProbeWorker(jobs)
        self._dur_worker.measured.connect(self._on_durations_measured)
        self._dur_worker.start()

    def _on_durations_measured(self, found: dict):
        if found:
            for i in range(self.queue_w.count()):
                it = self.queue_w.item(i)
                qi = it.data(Qt.ItemDataRole.UserRole)
                if qi is None or qi.duration:
                    continue
                ms = found.get(_meta_key_for_qi(qi))
                if ms:
                    qi.duration = ms // 1000
                    self._refresh_queue_row(it)
            self._q_cnt_update()
            self._save_queue()

    def _remember_duration(self, qi, ms: int):
        """Store the real length of a song that just played/loaded."""
        if qi is None or ms <= 0:
            return
        if not qi.duration:
            qi.duration = ms // 1000
            _meta_set(_meta_key_for_qi(qi), duration_ms=int(ms))
            self._q_cnt_update()

    # ── songs dropped from Explorer onto the queue ────────────────────────
    def _on_files_dropped(self, paths: list):
        audio_exts = ('.mp3', '.wav', '.ogg', '.flac', '.m4a')
        built = []
        try:
            con = get_db()
        except Exception:
            con = None
        for p in paths:
            ext = os.path.splitext(p)[1].lower()
            if not os.path.isfile(p):
                continue
            stem = Path(p).stem
            row  = None
            if con is not None:
                lookup = f'ZIP::{p}' if ext == '.zip' else p
                try:
                    r = con.execute(
                        "SELECT title, artist, disc, track, cdg_path, audio_path, zip_source "
                        "FROM songs WHERE cdg_path=?", (lookup,)
                    ).fetchone()
                    row = dict(r) if r else None
                except Exception:
                    row = None
            if row:
                built.append(_entry_to_qitem(row))
                continue
            if ext == '.zip':
                d, t, a, ti = parse_zip_filename(stem)
                built.append(QItem(QItem.CDG, f"{a} — {ti}" if a else ti,
                                   cdg=f'ZIP::{p}', audio=f'ZIP::{p}', zip_src=p,
                                   disc=d, track=t))
            elif ext == '.cdg':
                audio = find_audio_for_cdg(p)
                if not audio:
                    self.status_bar.showMessage(f"No matching audio for {os.path.basename(p)}", 5000)
                    continue
                d, t, a, ti = parse_artist_title(stem)
                built.append(QItem(QItem.CDG, f"{a} — {ti}" if a else ti,
                                   cdg=p, audio=audio, disc=d, track=t))
            elif _is_video_file(p):
                d, t, a, ti = parse_artist_title(stem)
                built.append(QItem(QItem.MP4, f"{a} — {ti}" if a else ti,
                                   url=p, audio=p, disc=d, track=t))
            elif ext in audio_exts:
                d, t, a, ti = parse_artist_title(stem)
                built.append(QItem(QItem.CDG, f"{a} — {ti}" if a else ti,
                                   cdg=p, audio=p, disc=d, track=t))
        if con is not None:
            try:
                con.close()
            except Exception:
                pass
        if not built:
            self.status_bar.showMessage(
                "Nothing to add — drop karaoke ZIP, CDG, MP4 or audio files.", 5000)
            return
        label = built[0].title if len(built) == 1 else f"{len(built)} songs"
        dlg = AddToQueueDlg(label, self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        singer = dlg.singer()
        for qi in built:
            qi.singer = singer
            self._enqueue(qi)
        self.tabs.setCurrentIndex(0)

    # ── singer renamed in the History tab ─────────────────────────────────
    def _on_singer_renamed(self, old: str, new: str):
        n = 0
        for i in range(self.queue_w.count()):
            it = self.queue_w.item(i)
            qi = it.data(Qt.ItemDataRole.UserRole)
            if qi is not None and (qi.singer or '').strip().lower() == old.strip().lower():
                qi.singer = new
                self._refresh_queue_row(it)
                n += 1
        if self._current is not None and (self._current.singer or '').strip().lower() == old.strip().lower():
            self._current.singer = new
            self.now_playing.show_item(self._current)
        if n:
            self._refresh_queue_counts()
            self._save_queue()
        self.status_bar.showMessage(
            f"Renamed {old} → {new}" + (f" (and {n} queued song{'s' if n != 1 else ''})" if n else ""),
            5000)

    # =========================================================================
    #  V2.7 — Next Singer, request QR, meters
    # =========================================================================

    def _next_up_text(self) -> str:
        row = self._next_queue_row()
        if row < 0:
            return ''
        qi = self.queue_w.item(row).data(Qt.ItemDataRole.UserRole)
        if qi is None:
            return ''
        title = (qi.title or '').strip()
        return f"Next up:  {qi.singer}   —   {title}" if qi.singer else f"Next up:  {title}"

    def _update_next_singer_display(self):
        aud = self._audience
        if not (aud and aud.isVisible()):
            return
        text = self._next_up_text()
        aud.set_next_up(text)
        secs = int(self._next_singer_secs or 0)
        show = False
        if text and secs > 0 and self._current is not None:
            if self._mode == 'cdg' and self.deck.is_playing:
                left = self.deck.effective_duration() - self.deck.position
                show = 0 < left <= secs * 1000
            elif self._mode == 'youtube':
                d, p = self.yt_w.duration(), self.yt_w.position()
                show = d > 0 and 0 < d - p <= secs * 1000
        if show:
            aud.show_next_banner(text)
        else:
            aud.hide_next_banner()

    def _vu_tick(self):
        self._sync_song_check()                 # V2.9.2
        if self._mode != 'youtube' and getattr(self, '_lvl_src', ''):
            self._video_levels_reset()
        if self._mode == 'cdg' and self.deck.is_playing:
            self.transport.vu.set_levels(self.deck.peak_l, self.deck.peak_r)
            return
        if self._mode == 'youtube':
            self._video_levels_check()
            lv = getattr(self, '_lvl_data', None)
            if lv is not None and self._video_is_playing():
                i = int(self.yt_w.position() // 20)
                pl, pr = lv
                if 0 <= i < pl.size:
                    j = min(pl.size, i + 3)                    # the 50 ms since last tick
                    g = self.transport.vol.value() / 100.0
                    self.transport.vu.set_levels(float(pl[i:j].max()) * g,
                                                 float(pr[i:j].max()) * g)
                    return
        self.transport.vu.set_levels(0.0, 0.0)

    # ── V2.7: waveform + VU for MP4 / YouTube ─────────────────────────────────
    _VIDEO_START_TIMEOUT_S = 25

    def _video_start_failed(self) -> bool:
        """V2.7: a YouTube stream that is refused (or a bad video file) used
        to leave the player 'active' with nothing playing, so the next song
        asked to stop it first. If VLC reports an error, or nothing has
        played within 25 s of loading, stop it like the Stop button does
        (the song stays in the queue) and tell the host."""
        src = getattr(self.yt_w, '_media_src', '') or ''
        if not src or self._current is None:
            return False
        if src != getattr(self, '_vstart_src', None):
            self._vstart_src = src
            self._vstart_t0  = time.monotonic()
            self._vstart_ok  = False
            return False
        if self._vstart_ok:
            return False
        p = getattr(self.yt_w, '_player', None)
        try:
            st = p.get_state() if p is not None else None
            if (st in (vlc.State.Playing, vlc.State.Paused)
                    or (p is not None and p.get_time() > 0)):
                self._vstart_ok = True
                return False
        except Exception:
            return False
        age    = time.monotonic() - self._vstart_t0
        failed = (st == vlc.State.Error
                  or (st in (vlc.State.Ended, vlc.State.Stopped) and age > 3.0))
        timed  = age > self._VIDEO_START_TIMEOUT_S
        if not (failed or timed):
            return False
        qi    = self._current
        title = getattr(qi, 'title', '') or 'This song'
        print(f'[Player] Video never started ({"VLC error" if failed else "timeout"}) — releasing: {src[:90]}')
        self._vstart_ok = True                  # report once
        self.yt_w._end_done = True              # not a real "song ended"
        try:
            self.now_playing.clear_resolving()
        except Exception:
            pass
        self._on_stop()
        is_yt = getattr(qi, 'kind', None) == getattr(QItem, 'YT', object())
        self.status_bar.showMessage(f"Could not play: {title}", 10000)
        QMessageBox.warning(
            self, "Could Not Play",
            f"{title}\n\n"
            + ("YouTube refused this video, so it could not be played.\n"
               "It is still in the queue — try it again in a moment, or pick "
               "another version of the song."
               if is_yt else
               "This video file could not be played. It may be damaged or "
               "in a format the player can't read.\n"
               "It is still in the queue — pick another version of the song."))
        return True

    # ── V2.9.2: Sync ───────────────────────────────────────────────────────────
    SYNC_LIMIT_MS = 2000

    def _sync_nudge(self, delta: int):
        self._sync_set(self._sync_ms + int(delta))

    def _sync_set(self, new: int, save: bool = True):
        new = max(-self.SYNC_LIMIT_MS, min(self.SYNC_LIMIT_MS, int(new)))
        if self._current is None or self._mode not in ('cdg', 'youtube'):
            self.status_bar.showMessage("Sync works while a song is playing.", 3000)
            self.transport.set_sync(0)
            return
        delta = new - self._sync_ms
        if self._mode == 'cdg':
            self.deck.nudge_sync(delta)
        else:
            self.yt_w.set_audio_delay_ms(-new)   # lyrics later = sound earlier
        self._sync_ms = new
        self.transport.set_sync(new)
        if save:
            self._sync_save_qi = self._current
            self._sync_save_timer.start()        # write once you stop pressing

    def _sync_save(self):
        qi = getattr(self, '_sync_save_qi', None)
        if qi is None or qi is not self._current:
            return
        key = _meta_key_for_qi(qi)
        if key:
            _meta_set(key, sync_ms=self._sync_ms)
            print(f'[Sync] Saved {self._sync_ms:+d} ms for: {getattr(qi, "title", "")}')

    def _sync_song_check(self):
        """Every tick: a new song starts at 0, then gets its remembered
        offset (if any) once it is playing."""
        cur = self._current
        if cur is self._sync_for:
            return
        self._sync_for = cur
        self._sync_ms = 0
        self.transport.set_sync(0)
        if cur is None:
            return
        key = _meta_key_for_qi(cur)
        stored = int((_meta_get_many([key]).get(key) or {}).get('sync_ms', 0)) if key else 0
        if stored:
            def _apply(q=cur, v=stored):
                if self._current is q and self._sync_ms == 0 and self._mode in ('cdg', 'youtube'):
                    self._sync_set(v, save=False)
                    print(f'[Sync] Using saved {v:+d} ms for: {getattr(q, "title", "")}')
            QTimer.singleShot(1500, _apply)

    def _video_is_playing(self) -> bool:
        try:
            p = self.yt_w._player
            return bool(p is not None and p.is_playing())
        except Exception:
            return False

    def _video_levels_reset(self):
        w = getattr(self, '_lvl_worker', None)
        if w is not None:
            _retire_worker(w)
        self._lvl_worker = None
        self._lvl_src    = ''
        self._lvl_data   = None
        self._lvl_tried  = False

    def _video_levels_check(self):
        """Called every 50 ms in video mode: notices a new video and starts
        the one-off audio analysis once its file is fully on disk."""
        src = getattr(self.yt_w, '_media_src', '') or ''
        if src != getattr(self, '_lvl_src', ''):
            self._video_levels_reset()
            self._lvl_src = src
            self.transport.set_waveform(None)
            self.yt_w.apply_eq()
            if getattr(self, '_sync_ms', 0):
                self.yt_w.set_audio_delay_ms(-self._sync_ms)
        if getattr(self, '_lvl_tried', False) or not src or '://' in src or not os.path.isfile(src):
            return
        # A YouTube pre-buffer is still downloading: wait for the whole file.
        if (src == getattr(self, '_yt_prebuffer_path', None)
                and not getattr(self, '_yt_prebuffer_complete', True)):
            return
        ff = getattr(self.deck, '_ffmpeg_path', '') or ''      # found once at startup
        self._lvl_tried = True
        if not ff:
            return
        self._lvl_worker = VideoLevelAnalyzer(ff, src, self)
        self._lvl_worker.done.connect(self._on_video_levels)

    def _on_video_levels(self, src, env, pl, pr):
        if src != getattr(self, '_lvl_src', '') or self._mode != 'youtube':
            return
        self._lvl_worker = None
        if env is None:
            return
        self._lvl_data = (pl, pr)
        self.transport.set_waveform(env, 1.0)

    def _check_request_qr(self):
        rt = getattr(self, 'req_tab', None)
        dj = str(getattr(rt, '_user_id', '') or '') if getattr(rt, '_logged_in', False) else ''
        if dj == self._qr_dj_id:
            return
        self._qr_dj_id = dj
        if not dj:
            self._qr_pm, self._qr_lines = None, []
            self._push_audience_extras()
            return
        self._qr_worker = RequestQrWorker(dj)
        self._qr_worker.done.connect(self._on_request_qr)
        self._qr_worker.start()

    def _on_request_qr(self, dj: str, path: str):
        if dj != self._qr_dj_id:
            return
        pm = QPixmap(path) if path else QPixmap()
        if pm.isNull():
            self._qr_pm, self._qr_lines = None, []
        else:
            self._qr_pm    = pm
            self._qr_lines = ["Scan to request a song", f"DJ ID: {dj}"]
        self._push_audience_extras()

    def _push_audience_extras(self):
        aud = self._audience
        if aud is None:
            return
        try:
            aud.set_request_qr(self._qr_pm, self._qr_lines)
            aud.set_next_up(self._next_up_text())
        except RuntimeError:
            pass

    # =========================================================================
    #  V2.7 — break music
    # =========================================================================

    def _open_break_music(self):
        if self._bg_dialog is None:
            self._bg_dialog = BreakMusicDialog(self._bg, parent=self)
            self._bg_dialog.changed.connect(self._save_break_music)
        self._bg_dialog.show()
        self._bg_dialog.raise_()
        self._bg_dialog.activateWindow()

    def _bg_toggle(self):
        if not self._bg.files:
            self._open_break_music()
            return
        self._bg.toggle()

    def _bg_on_state(self, playing: bool):
        self.bg_play_btn.setIcon(fa_icon('pause' if playing else 'play'))

    def _bg_on_track(self, name: str):
        self.bg_play_btn.setToolTip(f"Break music: {name}" if name else "Play / pause break music")

    def _bg_fade_out_for_singer(self):
        if self._bg.is_playing():
            self._bg.pause(fade_ms=BreakMusicPlayer.FADE_MS)

    def _bg_schedule_resume(self):
        QTimer.singleShot(max(0, int(self._bg.start_delay_ms)), self._bg_resume_between_singers)

    def _bg_resume_between_singers(self):
        if (self._mode == 'idle' and self._current is None and self._bg.autoplay
                and self._bg.files and not self._bg.is_playing()):
            self._bg.play(fade_ms=max(0, int(self._bg.fade_in_ms)))

    def _load_break_music(self):
        data = (_atomic_read_json(APP_SETTINGS_FILE) or {}).get('break_music') or {}
        files = data.get('files') or []
        if isinstance(files, list):
            self._bg.set_files([str(f) for f in files if isinstance(f, str)])
        self._bg.autoplay = bool(data.get('autoplay', True))
        self._bg.set_shuffle(bool(data.get('shuffle', True)))
        try:
            self._bg.set_volume(int(data.get('volume', 60)))
        except (TypeError, ValueError):
            pass
        try:
            self._bg.start_delay_ms = max(0, min(10000, int(data.get('start_delay_ms', 300))))
            self._bg.fade_in_ms     = max(0, min(8000,  int(data.get('fade_in_ms', 2000))))
        except (TypeError, ValueError):
            pass
        # Start the music engine now, so the first fade-in has no load delay.
        if self._bg.files:
            QTimer.singleShot(3000, self._bg._ensure)

    def _save_break_music(self):
        self._save_app_setting('break_music', {
            'files':    list(self._bg.files),
            'autoplay': bool(self._bg.autoplay),
            'shuffle':  bool(self._bg.shuffle),
            'volume':   int(self._bg.volume),
            'start_delay_ms': int(self._bg.start_delay_ms),
            'fade_in_ms':     int(self._bg.fade_in_ms),
        })

    # =========================================================================
    #  V2.7 — settings, update check, library notes
    # =========================================================================

    def _save_app_setting(self, key: str, value):
        try:
            data = _atomic_read_json(APP_SETTINGS_FILE) or {}
            data[key] = value
            _atomic_write_json(APP_SETTINGS_FILE, data, indent=2)
        except Exception as e:
            print(f'[App] Setting save error ({key}): {e}')

    def _set_next_singer_secs(self):
        v, ok = QInputDialog.getInt(
            self, "Next Singer Notice",
            "Show \"Next up\" on the audience screen this many seconds\n"
            "before a song ends (0 = off). It always shows between songs.",
            int(self._next_singer_secs), 0, 20, 1
        )
        if ok:
            self._next_singer_secs = v
            self._save_app_setting('next_singer_secs', v)
            self.status_bar.showMessage(
                f"Next Singer notice: {v} s before the end." if v else "Next Singer notice before the end: off.",
                4000)

    def _toggle_auto_cue(self, on: bool):
        self._auto_cue = bool(on)
        self.deck.auto_cue_enabled = self._auto_cue
        self._save_app_setting('auto_cue', self._auto_cue)

    def _toggle_silence_end(self, on: bool):
        self._silence_end = bool(on)
        self.deck.silence_end = self._silence_end
        self._save_app_setting('silence_end', self._silence_end)

    def _auto_update_check(self):
        try:
            last = float((_atomic_read_json(APP_SETTINGS_FILE) or {}).get('last_update_check', 0) or 0)
        except (TypeError, ValueError):
            last = 0.0
        if time.time() - last < 24 * 3600:
            return
        self._check_updates(manual=False)

    def _check_updates(self, manual: bool = True):
        if self._update_worker is not None and self._update_worker.isRunning():
            return
        self._update_worker = UpdateCheckWorker()
        self._update_worker.result.connect(
            lambda info, err, m=manual: self._on_update_result(info, err, m))
        self._update_worker.start()
        if manual:
            self.status_bar.showMessage("Checking for updates…", 3000)

    def _on_update_result(self, info: dict, err: str, manual: bool):
        if not err:
            self._save_app_setting('last_update_check', time.time())
        if err:
            print(f'[Update] Check failed: {err}')
            if manual:
                QMessageBox.information(self, "Check for Updates",
                                        "Could not check for updates right now.\n\n"
                                        "Please make sure you are online and try again later.")
            return
        latest = str(info.get('version', ''))
        if _version_tuple(latest) <= _version_tuple(APP_VERSION):
            if manual:
                QMessageBox.information(self, "Check for Updates",
                                        f"You have the latest version (V{APP_VERSION}).")
            return
        yt = KMP_VARIANT == 'yt' and info.get('url_yt')
        url = (info.get('url_yt') if yt else info.get('url')) or ''
        sha = str((info.get('sha256_yt') if yt else info.get('sha256')) or '')
        notes = str(info.get('notes', '') or '').strip()
        box = QMessageBox(self)
        box.setWindowTitle("Update Available")
        box.setIcon(QMessageBox.Icon.Information)
        box.setText(f"KaraokeMax Pro V{latest} is available (you have V{APP_VERSION}).")
        box.setInformativeText(
            (notes[:1500] + "\n\n" if notes else "") +
            "Update Now downloads it, closes KaraokeMax Pro, installs it and "
            "opens it again. Your library and settings are kept.")
        now_b = box.addButton("Update Now", QMessageBox.ButtonRole.AcceptRole) if url else None
        box.addButton("Later", QMessageBox.ButtonRole.RejectRole)
        box.exec()
        if now_b is not None and box.clickedButton() is now_b:
            self._start_auto_update(url, sha, latest)

    # ── V2.7: automatic update ────────────────────────────────────────────
    def _start_auto_update(self, url: str, sha: str, latest: str):
        if self._mode != 'idle' or self._current is not None:
            QMessageBox.information(
                self, "Update",
                "A song is playing. Stop playback first, then choose\n"
                "Settings → Check for Updates → Update Now.")
            return
        if getattr(self, '_upd_dl_worker', None) is not None and self._upd_dl_worker.isRunning():
            return
        prog = QProgressDialog(f"Downloading KaraokeMax Pro V{latest}…", "Cancel", 0, 100, self)
        prog.setWindowTitle("Updating KaraokeMax Pro")
        prog.setWindowModality(Qt.WindowModality.WindowModal)
        prog.setMinimumDuration(0)
        prog.setAutoClose(False)
        prog.setAutoReset(False)
        prog.setValue(0)
        self._upd_prog = prog
        w = UpdateDownloadWorker(url, sha)
        self._upd_dl_worker = w

        def _progress(got, total):
            if total > 0:
                prog.setValue(int(got * 100 / total))
                prog.setLabelText(f"Downloading KaraokeMax Pro V{latest}…  "
                                  f"{got / 1048576:.1f} of {total / 1048576:.1f} MB")
            else:
                prog.setLabelText(f"Downloading KaraokeMax Pro V{latest}…  {got / 1048576:.1f} MB")

        w.progress.connect(_progress)
        w.done.connect(lambda inst, err, v=latest: self._on_update_downloaded(inst, err, v))
        prog.canceled.connect(w.cancel)
        w.start()

    def _on_update_downloaded(self, installer: str, err: str, latest: str):
        try:
            self._upd_prog.close()
        except Exception:
            pass
        if err:
            if err != 'cancelled':
                print(f'[Update] Download failed: {err}')
                QMessageBox.warning(self, "Update",
                                    f"The update could not be downloaded:\n{err}\n\n"
                                    "Please try again later, or download it from songslipdb.com.")
            shutil.rmtree(_update_work_dir(), ignore_errors=True)
            return
        if self._mode != 'idle' or self._current is not None:
            QMessageBox.information(self, "Update",
                                    "A song started while downloading. Stop playback, "
                                    "then choose Update Now again.")
            return
        if QMessageBox.question(
            self, "Install Update",
            f"KaraokeMax Pro V{latest} is ready.\n\n"
            "KaraokeMax Pro will close, install the update and open again by itself.\n"
            "Your library and settings are kept.\n\nInstall now?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        ) != QMessageBox.StandardButton.Yes:
            return
        try:
            self._save_queue()
            flags = 0
            if sys.platform == 'win32':
                flags = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
            subprocess.Popen([installer, '--update'], cwd=str(Path(installer).parent),
                             creationflags=flags, close_fds=True)
        except (OSError, ValueError) as e:
            QMessageBox.warning(self, "Update", f"The installer could not be started:\n{e}")
            return
        print(f'[Update] Installer started: {installer}')
        QTimer.singleShot(300, self.close)       # the installer waits for us to exit

    def _cleanup_update_files(self):
        """Delete the unzipped update left in %TEMP% by the last update."""
        try:
            d = _update_work_dir()
            if d.exists():
                shutil.rmtree(d, ignore_errors=True)
                print('[Update] Cleaned up the previous update files')
        except Exception:
            pass

    def _lib_export(self):
        _start_db_transfer(self, 'library', 'export')

    def _lib_import(self):
        if self._scan_worker is not None and self._scan_worker.isRunning():
            QMessageBox.information(self, "Import Library",
                                    "Please wait for the folder scan to finish first.")
            return
        _start_db_transfer(self, 'library', 'import', lambda ok: self._lib_search())

    def _lib_edit_comment(self, e: dict):
        key = _meta_key_for_entry(e)
        cur = _meta_get_many([key]).get(key, {}).get('comment', '')
        text, ok = QInputDialog.getText(
            self, "Track Comment",
            f"Note for this exact version of\n{e.get('artist', '')} — {e.get('title', '')}\n"
            "(leave empty to clear):",
            QLineEdit.EchoMode.Normal, cur
        )
        if ok:
            self._set_track_note(key, comment=text.strip())

    def _lib_toggle_fav(self, e: dict):
        key = _meta_key_for_entry(e)
        cur = _meta_get_many([key]).get(key, {}).get('favorite', False)
        self._set_track_note(key, favorite=not cur)

    # ── Dep check ─────────────────────────────────────────────────────────────
    def _check_deps(self):
        missing = []
        if not VLC_AVAILABLE:         missing.append("VLC media library")
        if not SOUNDDEVICE_AVAILABLE: missing.append("audio engine")
        if not find_ffmpeg():         missing.append("ffmpeg (key changer)")

        if missing:
            self.status_bar.showMessage(
                "Components unavailable: " + ", ".join(missing), 10000
            )
        else:
            self.status_bar.showMessage("All systems OK", 5000)

    
    # ── Close ─────────────────────────────────────────────────────────────────
    def closeEvent(self, e):
        # Persist window geometry (size / position) before teardown.
        try:
            self._save_app_settings()
        except Exception as _ex:
            print(f'[App] Geometry save on close failed: {_ex}')

        # ── 0. Kill any in-flight ssdb_helper child process(es) FIRST ─────────
        # Must happen before any QThread teardown below. Several SsdbXxxWorker
        # threads (status/fetch/ticker/delete/fix/dismiss/fetch-errors, in
        # RequestsTab and the To-Fix tab) call _run_helper(), which blocks the
        # thread inside a child python.exe subprocess. terminate()-ing one of
        # those threads later in this method kills the Qt thread but NOT that
        # already-spawned child process — it was left running as an orphan,
        # holding a handle into the compiled folder and blocking deletion.
        # See the _LIVE_HELPER_PROCS docstring near _run_helper() for the
        # full explanation.
        try:
            _kill_all_live_helper_procs()
        except Exception as ex:
            print(f'[Close] Helper process kill error: {ex}')

        # ── 1. Stop all QTimers immediately ───────────────────────────────────
        for timer in [
            getattr(self, '_pos_timer',                None),
            getattr(self, '_hist_timer',               None),
            getattr(self, '_queue_remove_timer',       None),
            getattr(self, '_countdown_display_timer',  None),
            getattr(self, '_req_flash_timer',          None),
            getattr(self, '_vu_timer',                 None),
            getattr(self, '_dur_probe_timer',          None),
        ]:
            try:
                if timer is not None and timer.isActive():
                    timer.stop()
            except Exception:
                pass

        # ── 2. Stop current playback synchronously ────────────────────────────
        try:
            if hasattr(self, '_cdg_overlay'):
                self._cdg_overlay.hide()
            if self._mode == "youtube":
                self.yt_w.stop()
            elif self._mode == "cdg":
                self.deck.stop()
            self._mode = "idle"
        except Exception as ex:
            print(f'[Close] Playback stop error: {ex}')

        # ── 3. Write SSDB offline status synchronously ────────────────────────
        try:
            if hasattr(self, 'req_tab'):
                self.req_tab.cleanup_sync()
        except Exception as ex:
            print(f'[Close] Requests cleanup error: {ex}')

        # ── 4. Cancel and join all background QThreads ────────────────────────
        workers = [
            '_scan_worker', '_zip_worker', '_lib_search_worker',
            '_save_hist_worker', '_add_zips_worker', '_clear_lib_worker',
            '_lib_edit_worker', '_delete_track_worker', '_swap_worker',
            # V2.7
            '_dur_worker', '_qr_worker', '_update_worker', '_open_file_worker',
            '_upd_dl_worker', '_lvl_worker',
            '_xfer_worker',
        ]
        try:
            if hasattr(self, 'hist_tab'):
                workers += ['hist_tab._del_worker', 'hist_tab._clear_worker',
                            'hist_tab._xfer_worker']
        except Exception:
            pass
        for attr in workers:
            if '.' in attr:
                obj_attr, sub_attr = attr.split('.', 1)
                host = getattr(self, obj_attr, None)
                w = getattr(host, sub_attr, None) if host is not None else None
            else:
                w = getattr(self, attr, None)
            if w is None:
                continue
            try:
                if hasattr(w, 'cancel'):
                    w.cancel()
                if hasattr(w, 'stop'):
                    w.stop()
                if hasattr(w, 'isRunning') and w.isRunning():
                    w.quit()
                    if not w.wait(3000):
                        w.terminate()
                        w.wait(1000)
            except Exception as ex:
                print(f'[Close] Worker {attr} stop error: {ex}')

        # Cancel KaraokeDeck's internal pitch QThreadPool workers.
        try:
            for pw in self.deck._active_workers.values():
                pw.cancel()
            self.deck._active_workers.clear()
            self.deck._thread_pool.waitForDone(3000)
        except Exception as ex:
            print(f'[Close] PitchWorker cancel error: {ex}')

       # ── 5. Release KaraokeDeck (audio stream + VLC CDG players) ──────────
        try:
            self.deck.cleanup()
        except Exception as ex:
            print(f'[Close] Deck cleanup error: {ex}')

        try:
            self.yt_w.release()
        except Exception as ex:
            print(f'[Close] yt_w release error: {ex}')

        try:
            self._bg.release()                # V2.7: break music engine
        except Exception as ex:
            print(f'[Close] Break music release error: {ex}')

        # ── 6. Close audience window ──────────────────────────────────────────
        try:
            if self._audience:
                self._audience.stop_youtube()
                self._audience.yt_surface.release()
                self._audience.close()
        except Exception as ex:
            print(f'[Close] Audience close error: {ex}')

        # ── 7. Wipe temp dirs ─────────────────────────────────────────────────
        try:
            if CACHE_DIR.exists():
                shutil.rmtree(str(CACHE_DIR), ignore_errors=True)
                print(f'[Close] Cache wiped: {CACHE_DIR}')
        except Exception as ex:
            print(f'[Close] Cache wipe error: {ex}')

        # Cancel any remaining library search worker last
        try:
            if self._lib_search_worker and self._lib_search_worker.isRunning():
                self._lib_search_worker.cancel()
                self._lib_search_worker.wait(2000)
        except Exception:
            pass

        # Clean shutdown reached the end of teardown — clear the
        # crash-recovery snapshot so next launch does not offer to resume
        # a session that closed normally.
        try:
            self._clear_nowplaying_state()
        except Exception as ex:
            print(f'[Close] Crash-recovery clear error: {ex}')

        # ── Final safety net ────────────────────────────────────────────────
        # In case anything spawned a fresh ssdb_helper call during the
        # teardown steps above (e.g. cleanup_sync()'s own offline-status
        # write should already be finished by now, but this costs nothing
        # and guarantees nothing is left running).
        try:
            _kill_all_live_helper_procs()
        except Exception as ex:
            print(f'[Close] Final helper process kill error: {ex}')

        print('[Close] Teardown complete')
        e.accept()


# =============================================================================
#  Entry point
# =============================================================================
def main():
    # V2.7: QApplication and the splash were already created by _early_boot()
    # at the very top of the file, before the heavy imports.
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName(f"KaraokeMax Pro V{APP_VERSION}")
    try:
        app.installEventFilter(_ButtonFitFilter(app))
    except Exception as e:
        print(f'[Startup] Button-fit filter not installed: {e}')
    pal = QPalette()
    pal.setColor(QPalette.ColorRole.Window,          QColor(DARK_BG))
    pal.setColor(QPalette.ColorRole.WindowText,      QColor(TEXT_PRIMARY))
    pal.setColor(QPalette.ColorRole.Base,            QColor(CARD_BG))
    pal.setColor(QPalette.ColorRole.Text,            QColor(TEXT_PRIMARY))
    pal.setColor(QPalette.ColorRole.Button,          QColor(CARD_BG))
    pal.setColor(QPalette.ColorRole.ButtonText,      QColor(TEXT_PRIMARY))
    pal.setColor(QPalette.ColorRole.Highlight,       QColor(ACCENT))
    pal.setColor(QPalette.ColorRole.HighlightedText, QColor("#ffffff"))
    app.setPalette(pal)

    # ── Splash screen ─────────────────────────────────────────────────────────
    splash = _EARLY_SPLASH
    if splash is None:
        splash = _make_splash()
        if splash:
            splash.show()
    if splash:
        try:
            splash.showMessage(
                "Starting audio and video engines…",
                Qt.AlignmentFlag.AlignBottom | Qt.AlignmentFlag.AlignHCenter,
                QColor("#888888"),
            )
        except Exception:
            pass
        app.processEvents()

    win = KaraokeMaxPro()
    global _main_window_ref
    _main_window_ref = win

    if splash:
        # finish() raises the main window when the timer fires; the window
        # is already maximized at that point so it appears correctly sized.
        # The splash has been up since launch now, so a shorter hold is
        # enough once the main window exists.
        QTimer.singleShot(1500, lambda: splash.finish(win))

    # showMaximized() instead of show() so the window is always full-screen
    # on first launch.  The splash screen remains on top during the 3.5 s
    # display period; when finish() is called the maximized window is raised.
    win.showMaximized()
    win._startup_complete = True
    QTimer.singleShot(2500, _warm_up_heavy_modules)

    sys.exit(app.exec())


if __name__ == "__main__":
    main()