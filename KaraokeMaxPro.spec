# =============================================================================
#  KaraokeMax Pro V2.6 — PyInstaller spec  (Windows 11 x64, one-folder build)
#  YouTube removed (V2.5+): no yt-dlp, no deno, no cookie handling.
#  MySQL removed: the app and ssdb_helper.py talk to kmapi.php over HTTPS.
#
#  Build (from the folder holding this spec, KaraokeMaxProV6_10.py and
#  ssdb_helper.py):
#      (only the stdlib files ssdb_helper.py needs are bundled — see below)
#      pyinstaller KaraokeMaxPro.spec --clean --noconfirm
#
#  NEVER use --onefile: the app finds ffmpeg, python.exe and ssdb_helper.py
#  inside _internal\.
#
#  Rebuilt Nov 17, 2026 after the SSD crash from the chat history.
# =============================================================================
import sys, os
from PyInstaller.utils.hooks import collect_submodules, collect_data_files

block_cipher = None

APP_SCRIPT   = 'KaraokeMaxProV6_29.py'
OUTPUT_NAME  = 'KaraokeMax Pro V2.9.2'
SPEC_DIR     = os.path.dirname(os.path.abspath(SPEC))   # PyInstaller sets SPEC

# The Python that runs PyInstaller is the one bundled for ssdb_helper.py
# (it was hard-coded to C:\Users\cguay\AppData\Local\Programs\Python\Python312;
# this finds the same folder on any PC).
PY_DIR = sys.base_prefix
print(f"[spec] Python dir = {PY_DIR}")


def need(path):
    """A file/folder the build can't do without — stop with a clear message."""
    full = path if os.path.isabs(path) else os.path.join(SPEC_DIR, path)
    if not os.path.exists(full):
        raise SystemExit(f"[spec] MISSING: {full}")
    return path


def optional(path):
    """True if an optional file/folder exists (skipped with a note if not)."""
    full = path if os.path.isabs(path) else os.path.join(SPEC_DIR, path)
    if os.path.exists(full):
        return True
    print(f"[spec] (skipped, not found) {full}")
    return False


# ---------------------------------------------------------------------------
# Locate VLC
# ---------------------------------------------------------------------------
import vlc as _vlc_mod

VLC_DIR = None
try:
    _cdll = getattr(_vlc_mod, 'dll', None)
    if _cdll is not None:
        _dll_path = getattr(_cdll, '_name', None)
        if _dll_path and os.path.isfile(str(_dll_path)):
            VLC_DIR = os.path.dirname(str(_dll_path))
except Exception:
    pass

if VLC_DIR is None:
    _candidates = [
        r'C:\Program Files\VideoLAN\VLC',
        r'C:\Program Files (x86)\VideoLAN\VLC',
        os.path.join(os.environ.get('PROGRAMFILES', ''), 'VideoLAN', 'VLC'),
    ]
    VLC_DIR = next(
        (p for p in _candidates if os.path.isfile(os.path.join(p, 'libvlc.dll'))),
        None
    )

if VLC_DIR is None:
    raise RuntimeError(
        "Could not find libvlc.dll. Install VLC (64-bit) from https://www.videolan.org/"
    )

print(f"[spec] VLC_DIR = {VLC_DIR}")

# ---------------------------------------------------------------------------
# Binaries
# ---------------------------------------------------------------------------
binaries = [
    (os.path.join(VLC_DIR, 'libvlc.dll'),     '.'),
    (os.path.join(VLC_DIR, 'libvlccore.dll'), '.'),
    # Bundled Python that runs ssdb_helper.py (HTTPS calls to kmapi.php)
    (need(os.path.join(PY_DIR, 'python.exe')),    '.'),
    (need(os.path.join(PY_DIR, 'python312.dll')), '.'),
    # Live key change (Signalsmith Stretch, MIT) - see kmp_keyshift_LICENSE.txt
    (need('kmp_keyshift.dll'), '.'),
]
if optional(os.path.join(PY_DIR, 'python3.dll')):
    binaries.append((os.path.join(PY_DIR, 'python3.dll'), '.'))

# ---------------------------------------------------------------------------
# scipy, PyQt6   (yt_dlp / yt-dlp.exe / deno removed — YouTube dropped in V2.5)
# ---------------------------------------------------------------------------
# PyInstaller's own scipy / PyQt6 hooks pull in only the parts the player
# imports. (The old build used collect_submodules() on both, which dragged
# in every scipy sub-package and every Qt module — WebEngine, 3D, etc.)

# ---------------------------------------------------------------------------
# datas
# ---------------------------------------------------------------------------
datas = [
    (os.path.join(VLC_DIR, 'plugins'), 'plugins'),
    (need('assets'),             'assets'),
    (need('assets/img'),         'assets/img'),
    (need('ffmpeg/ffmpeg.exe'),  'ffmpeg'),
    (need('ffmpeg/ffprobe.exe'), 'ffmpeg'),
    (need('ssdb_helper.py'),     '.'),
    *collect_data_files('sounddevice'),
]
# ---------------------------------------------------------------------------
# Minimal standard library for the bundled python.exe
# ---------------------------------------------------------------------------
# The bundled python.exe only runs ssdb_helper.py (os, sys, json, traceback,
# ssl, urllib.request, urllib.error). Instead of copying the whole Lib folder
# (52,000+ files incl. site-packages), we trace exactly which stdlib modules
# the helper pulls in and copy just those (~400 .py files) plus the C modules
# (.pyd) and OpenSSL DLLs they load. The player itself doesn't use this —
# PyInstaller packs the player's own imports into the exe archive.
import modulefinder

_STD_LIB = os.path.join(PY_DIR, 'Lib')
_STD_DLL = os.path.join(PY_DIR, 'DLLs')
_HELPER  = need('ssdb_helper.py')

_mf = modulefinder.ModuleFinder(path=[_STD_LIB, _STD_DLL])   # never site-packages
_mf.run_script(os.path.join(SPEC_DIR, _HELPER))
for _m in ('site', 'encodings', 'codecs', 'io', 'abc', 'stat', 'genericpath',
           'ntpath', 'posixpath', 'os', '_collections_abc', '_sitebuiltins',
           'linecache', 'tokenize', 'token'):
    try:
        _mf.import_hook(_m)        # startup modules python.exe always loads
    except ImportError:
        pass

# encodings: codecs are looked up by NAME at runtime (e.g. 'idna' for every
# hostname urllib connects to), so trace every codec module AND what it
# imports (encodings.idna needs stringprep + unicodedata).
_enc = os.path.join(_STD_LIB, 'encodings')
for _fn in os.listdir(_enc):
    if _fn.endswith('.py') and _fn != '__init__.py':
        try:
            _mf.import_hook('encodings.' + _fn[:-3])
        except Exception:
            pass
for _m in ('stringprep', 'unicodedata', 'mimetypes', 'http.cookiejar',
           'email.parser', 'email.feedparser', 'calendar'):
    try:
        _mf.import_hook(_m)
    except Exception:
        pass

_py_files, _pyd_files = set(), set()
for _mod in _mf.modules.values():
    _f = getattr(_mod, '__file__', None)
    if not _f:
        continue
    _f = os.path.abspath(_f)
    if _f.startswith(_STD_LIB + os.sep) and 'site-packages' not in _f.lower():
        _py_files.add(_f)
    elif _f.startswith(_STD_DLL + os.sep):
        _pyd_files.add(_f)


# C modules the HTTPS path always needs, plus the OpenSSL/libffi DLLs they load
for _fn in os.listdir(_STD_DLL):
    _low = _fn.lower()
    if (_low.startswith(('libssl', 'libcrypto', 'libffi'))
            or _low in ('_ssl.pyd', '_socket.pyd', 'select.pyd', '_hashlib.pyd',
                        'unicodedata.pyd', '_bz2.pyd', '_lzma.pyd')):
        _pyd_files.add(os.path.join(_STD_DLL, _fn))

for _f in sorted(_py_files):
    _rel = os.path.relpath(os.path.dirname(_f), _STD_LIB)
    datas.append((_f, 'Lib' if _rel == '.' else os.path.join('Lib', _rel)))
for _f in sorted(_pyd_files):
    datas.append((_f, 'DLLs'))
print(f"[spec] helper stdlib: {len(_py_files)} .py + {len(_pyd_files)} DLLs files "
      f"(instead of the whole Lib folder)")

if optional('ffmpeg/ffplay.exe'):
    datas.append(('ffmpeg/ffplay.exe', 'ffmpeg'))
# 7-Zip fallback for karaoke ZIPs Python can't open (DEFLATE64, LZMA, BZip2,
# PPMd). The player looks for _internal\7z\7z.exe first, then a system
# 7-Zip install. Copy 7z.exe AND 7z.dll from C:\Program Files\7-Zip into a
# 7z folder next to this spec to bundle it.
if optional('7z/7z.exe'):
    datas.append(('7z/7z.exe', '7z'))
    if optional('7z/7z.dll'):
        datas.append(('7z/7z.dll', '7z'))
    else:
        print("[spec] WARNING: 7z/7z.exe found without 7z.dll — 7z.exe can't open archives without it")
if optional('kmp_keyshift_LICENSE.txt'):
    datas.append(('kmp_keyshift_LICENSE.txt', '.'))
if optional('assets/library'):
    datas.append(('assets/library', 'assets/library'))

# Old runtime hook (lived in ...\Karaoke YouTube Plaver\Hooks). Used only if
# you still have it next to this spec in a Hooks folder.
_hook = os.path.join(SPEC_DIR, 'Hooks', 'redirect_stdout.py')
runtime_hooks = [_hook] if optional(_hook) else []
hookspath = [os.path.join(SPEC_DIR, 'Hooks')] if os.path.isdir(os.path.join(SPEC_DIR, 'Hooks')) else []

# ---------------------------------------------------------------------------
# Analysis
# ---------------------------------------------------------------------------
a = Analysis(
    [need(APP_SCRIPT)],
    pathex=[SPEC_DIR],
    binaries=binaries,
    datas=datas,
    hiddenimports=[
        'sounddevice',
        'soundfile',
        '_sounddevice',
        'cffi',
        'pycparser',
        'scipy.signal',
        'scipy.signal.windows',
        'numpy',
        'numpy.core',
        'numpy.core._multiarray_umath',
        'PyQt6.QtCore',
        'PyQt6.QtGui',
        'PyQt6.QtWidgets',
        'sqlite3',
        'shutil',
        'tempfile',
        'concurrent.futures',
        'subprocess',
        'threading',
        '_thread',
        'multiprocessing',
        'pathlib',
        'traceback',
        'json',
        'zipfile',
        're',
        'urllib.request',
        'urllib.parse',
        'ssl',
        'vlc',
        'webbrowser',
        'ctypes',
        'ctypes.wintypes',
    ],
    hookspath=hookspath,
    hooksconfig={},
    runtime_hooks=runtime_hooks,
    excludes=[
        'tkinter',
        'matplotlib',
        'IPython',
        'notebook',
        'PIL',
        'Pillow',
        'yt_dlp',          # YouTube removed — never bundle it even if installed
        'mysql',           # no longer used (kmapi.php over HTTPS)
        'pandas', 'pytest', 'setuptools', 'pip', 'wheel', 'jedi', 'pydoc_data',
        'lib2to3', 'idlelib', 'turtledemo', 'unittest.test', 'test',
        'PyQt6.QtWebEngineCore', 'PyQt6.QtWebEngineWidgets', 'PyQt6.Qt3DCore',
        'PyQt6.QtQuick', 'PyQt6.QtQml', 'PyQt6.QtDesigner', 'PyQt6.QtBluetooth',
    ],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

# ---------------------------------------------------------------------------
# Pull in portaudio DLL for sounddevice
# ---------------------------------------------------------------------------
import sounddevice as _sd_mod
_sd_dir = os.path.dirname(_sd_mod.__file__)
for _fname in os.listdir(_sd_dir):
    _fpath = os.path.join(_sd_dir, _fname)
    if not os.path.isfile(_fpath):
        continue
    if _fname.lower().startswith('_sounddevice') or 'portaudio' in _fname.lower():
        a.binaries += [(_fname, _fpath, 'BINARY')]
_sd_data = os.path.join(_sd_dir, '_sounddevice_data', 'portaudio-binaries')
if os.path.isdir(_sd_data):
    for _fname in os.listdir(_sd_data):
        if _fname.lower().endswith('.dll'):
            a.binaries += [(os.path.join('_sounddevice_data', 'portaudio-binaries', _fname),
                            os.path.join(_sd_data, _fname), 'BINARY')]

# Remove duplicate binaries (same destination listed twice breaks COLLECT)
_seen = set()
a.binaries = [b for b in a.binaries if not (b[0].lower() in _seen or _seen.add(b[0].lower()))]

# ---------------------------------------------------------------------------
# Third-party licences -> _internal\licenses   (collected on every build)
# ---------------------------------------------------------------------------
# Copies the licence files of every Python package that ended up in this
# build, plus Python, VLC, FFmpeg, 7-Zip and the key-shift DLL, into one
# "licenses" folder and writes THIRD-PARTY-NOTICES.txt listing them all.
# Set SOURCE_URL once the KaraokeMax Pro source is published (GPL v3).
SOURCE_URL = ''

import shutil as _sh, importlib.metadata as _md
_LIC_DIR = os.path.join(SPEC_DIR, 'build', '_licenses')
_sh.rmtree(_LIC_DIR, ignore_errors=True)
os.makedirs(_LIC_DIR, exist_ok=True)
_LIC_WORDS = ('license', 'licence', 'copying', 'notice', 'authors', 'copyright')
_lic_index = []          # (name, version, licence, [files])


def _lic_copy(src, name):
    """Copy one licence file into licenses\\<name>\\ (keeps the file name)."""
    d = os.path.join(_LIC_DIR, name)
    os.makedirs(d, exist_ok=True)
    dst = os.path.join(d, os.path.basename(src))
    if os.path.exists(dst):           # two files with the same name
        dst = os.path.join(d, os.path.basename(os.path.dirname(src)) + '_' + os.path.basename(src))
    _sh.copyfile(src, dst)
    return os.path.basename(dst)


def _lic_note(name, text):
    d = os.path.join(_LIC_DIR, name)
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, 'NOTICE.txt'), 'w', encoding='utf-8') as f:
        f.write(text.strip() + '\n')
    return 'NOTICE.txt'


# 1) Every Python package PyInstaller bundled (found from the modules in a.pure
#    and the compiled extensions in a.binaries)
_top = set()
for _e in list(a.pure) + list(a.binaries):
    _top.add(_e[0].replace('\\', '/').split('/')[0].split('.')[0])
try:
    _pkg_map = _md.packages_distributions()
except Exception:
    _pkg_map = {}
_dists = set()
for _t in _top:
    for _d in _pkg_map.get(_t, []):
        _dists.add(_d)
for _extra in ('PyQt6-Qt6', 'PyQt6_sip', 'PyQt6-sip', 'pyinstaller'):
    try:
        _md.distribution(_extra); _dists.add(_extra)
    except Exception:
        pass
_dists.discard('pyinstaller')        # bootloader licence allows bundling without notice

_done = set()
for _dn in sorted(_dists, key=str.lower):
    try:
        _dist = _md.distribution(_dn)
    except Exception:
        continue
    _name = _dist.metadata.get('Name') or _dn
    _key = _name.lower().replace('-', '_')
    if _key in _done:
        continue
    _done.add(_key)
    _ver  = _dist.version
    _cls = [c.split('::')[-1].strip() for c in (_dist.metadata.get_all('Classifier') or []) if c.startswith('License ::')]
    _short = (_dist.metadata.get('License') or '').strip()
    if len(_short) > 60 or '\n' in _short or _short.lower().startswith('copyright'):
        _short = ''                       # full licence text pasted in - files cover it
    _lic = (_dist.metadata.get('License-Expression') or '').strip() or ', '.join(_cls) or _short
    _files = []
    for _f in (_dist.files or []):
        _p = str(_f).replace('\\', '/')
        _base = _p.split('/')[-1].lower()
        if (any(w in _base for w in _LIC_WORDS) or '/licenses/' in _p.lower()) \
                and not _base.endswith(('.py', '.pyc', '.pyd', '.dll', '.so')):
            _src = str(_f.locate())
            if os.path.isfile(_src):
                _files.append(_lic_copy(_src, _name))
    # sounddevice / soundfile ship PortAudio / libsndfile inside their data folders
    _own_data = {'sounddevice': '_sounddevice_data', 'soundfile': '_soundfile_data'}.get(_name.lower())
    for _sub in ([_own_data] if _own_data else []):
        try:
            _dd = os.path.join(str(_dist.locate_file('')), _sub)
            if os.path.isdir(_dd):
                for _r, _ds, _fs in os.walk(_dd):
                    for _fn in _fs:
                        if any(w in _fn.lower() for w in _LIC_WORDS) or _fn.lower().startswith('readme'):
                            _files.append(_lic_copy(os.path.join(_r, _fn), _name))
        except Exception:
            pass
    _lic_index.append((_name, _ver, _lic or 'see files', sorted(set(_files))))

# 2) Python itself (bundled python.exe). Its LICENSE.txt also covers OpenSSL,
#    libffi, bzip2, xz and the other libraries in the Windows build.
for _fn in ('LICENSE.txt', 'LICENSE', 'LICENCE.txt'):
    _p = os.path.join(PY_DIR, _fn)
    if os.path.isfile(_p):
        _lic_index.append(('Python', sys.version.split()[0], 'PSF License (+ OpenSSL, libffi and others inside)', [_lic_copy(_p, 'Python')]))
        break

# 3) VLC (libvlc, libvlccore and plugins)
_vf = []
for _fn in ('COPYING.txt', 'COPYING.LIB.txt', 'COPYING', 'COPYING.LIB', 'AUTHORS.txt', 'NEWS.txt'):
    _p = os.path.join(VLC_DIR, _fn)
    if os.path.isfile(_p) and not _fn.startswith('NEWS'):
        _vf.append(_lic_copy(_p, 'VLC'))
_vf.append(_lic_note('VLC', """
libVLC, libVLCcore and most VLC plugins: GNU LGPL v2.1 or later. Some plugins: GNU GPL v2 or later.
KaraokeMax Pro uses the unmodified VLC 64-bit Windows release, loaded as separate DLLs.
VLC source code: https://www.videolan.org/vlc/download-sources.html
"""))
_lic_index.append(('VLC media player (libVLC)', '', 'LGPL 2.1+ / GPL 2+ (some plugins)', _vf))

# 4) FFmpeg - put the LICENSE file from your FFmpeg download in the ffmpeg folder
_ff = []
for _fn in ('LICENSE', 'LICENSE.txt', 'LICENSE.md', 'COPYING.GPLv3', 'COPYING.GPLv2', 'COPYING.LGPLv2.1', 'README.txt'):
    _p = os.path.join(SPEC_DIR, 'ffmpeg', _fn)
    if os.path.isfile(_p):
        _ff.append(_lic_copy(_p, 'FFmpeg'))
if not _ff:
    print("[spec] WARNING: no FFmpeg LICENSE file in the ffmpeg folder - copy it from your FFmpeg download")
_ff.append(_lic_note('FFmpeg', """
FFmpeg (ffmpeg.exe, ffprobe.exe) is run as a separate program, unmodified.
Licence: LGPL 2.1+, or GPL if the build was configured with --enable-gpl (run: ffmpeg -version).
FFmpeg source code: https://ffmpeg.org/download.html
"""))
_lic_index.append(('FFmpeg', '', 'LGPL 2.1+ or GPL (depends on build)', _ff))

# 4b) KaraokeMax Pro itself (GPL v3) - the LICENSE file next to this spec
if optional('LICENSE'):
    _lic_index.append(('KaraokeMax Pro', '', 'GNU GPL v3' + (' - source: ' + SOURCE_URL if SOURCE_URL else ''),
                       [_lic_copy(os.path.join(SPEC_DIR, 'LICENSE'), 'KaraokeMax Pro')]))

# 5) Live key change DLL
if optional('kmp_keyshift_LICENSE.txt'):
    _lic_index.append(('Signalsmith Stretch + Linear (kmp_keyshift.dll)', '', 'MIT',
                       [_lic_copy(os.path.join(SPEC_DIR, 'kmp_keyshift_LICENSE.txt'), 'Signalsmith')]))

# 6) 7-Zip (only if bundled)
if os.path.isfile(os.path.join(SPEC_DIR, '7z', '7z.exe')):
    _sz = [_lic_copy(os.path.join(SPEC_DIR, '7z', _fn), '7-Zip') for _fn in ('License.txt', 'license.txt', 'readme.txt')
           if os.path.isfile(os.path.join(SPEC_DIR, '7z', _fn))]
    if not _sz:
        print("[spec] WARNING: copy License.txt from C:\\Program Files\\7-Zip into the 7z folder")
    _lic_index.append(('7-Zip', '', 'GNU LGPL + unRAR restriction + BSD', _sz))

# 7) Font Awesome Free (icons embedded in the app)
_lic_index.append(('Font Awesome Free', '', 'Icons: CC BY 4.0, Font: SIL OFL 1.1', [_lic_note('Font Awesome', """
Font Awesome Free by Fonticons, Inc. - https://fontawesome.com
Icons: CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/)
Font: SIL Open Font License 1.1 (https://openfontlicense.org)
Code: MIT License
""")]))

# 8) YouTube build only: yt-dlp.exe and deno.exe
if os.path.isfile(os.path.join(SPEC_DIR, 'yt-dlp.exe')):
    _lic_index.append(('yt-dlp (yt-dlp.exe)', '', 'Unlicense (public domain)', [_lic_note('yt-dlp', """
yt-dlp - https://github.com/yt-dlp/yt-dlp
Released under the Unlicense (public domain). The standalone build includes
third-party components listed at https://github.com/yt-dlp/yt-dlp/blob/master/THIRD_PARTY_LICENSES.txt
""")]))
if os.path.isfile(os.path.join(SPEC_DIR, 'deno', 'deno.exe')):
    _dn = [_lic_copy(os.path.join(SPEC_DIR, 'deno', _fn), 'Deno') for _fn in ('LICENSE', 'LICENSE.md', 'LICENSE.txt')
           if os.path.isfile(os.path.join(SPEC_DIR, 'deno', _fn))]
    _dn.append(_lic_note('Deno', "Deno - https://deno.com - MIT License. Source: https://github.com/denoland/deno"))
    _lic_index.append(('Deno (deno.exe)', '', 'MIT', _dn))

# THIRD-PARTY-NOTICES.txt - the index
_lines = ['KaraokeMax Pro - third-party software', '=' * 38, '',
          'KaraokeMax Pro is built with the software listed below. Each one keeps its own',
          'licence; the full licence texts are in the folders next to this file.', '']
if SOURCE_URL:
    _lines += ['KaraokeMax Pro source code (GNU GPL v3): ' + SOURCE_URL, '']
for _n, _v, _l, _fs in sorted(_lic_index, key=lambda x: x[0].lower()):
    _lines.append(f"- {_n}{' ' + _v if _v else ''}  [{_l}]")
    if _fs:
        _lines.append(f"    files: {', '.join(_fs)}")
with open(os.path.join(_LIC_DIR, 'THIRD-PARTY-NOTICES.txt'), 'w', encoding='utf-8') as _f:
    _f.write('\n'.join(_lines) + '\n')

for _r, _ds, _fs in os.walk(_LIC_DIR):
    for _fn in _fs:
        _src = os.path.join(_r, _fn)
        a.datas.append((os.path.join('licenses', os.path.relpath(_src, _LIC_DIR)), _src, 'DATA'))
print(f"[spec] licences: {len(_lic_index)} components -> _internal\\licenses")


# ---------------------------------------------------------------------------
# Package
# ---------------------------------------------------------------------------
pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='KaraokeMaxPro',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,                 # UPX corrupts Qt/VLC DLLs on Windows 11
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=need('assets/img/icon.ico'),
    icon_resources=[(1, 'assets/img/icon.ico')],
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name=OUTPUT_NAME,
)
