# KaraokeMax Pro

Free karaoke hosting player for Windows 10/11 (64-bit), made for working KJs.
Plays CDG + MP3/ZIP karaoke and MP4 videos, with singer rotation, live key
change, a second audience screen, and live guest song requests through
[SongSlipDB](https://www.songslipdb.com).

Download the ready-to-install app at https://www.songslipdb.com.

## Licence

KaraokeMax Pro is free software under the **GNU General Public License v3**
(see `LICENSE`).

Copyright (C) 2026 SongSlipDB Digital Platforms Inc.

Additional term (GPL v3 section 7e): no rights are granted to use the names
"KaraokeMax Pro" and "SongSlipDB" or their logos. If you publish a modified
version, please give it a different name and logo.

Third-party components keep their own licences. A full list is built into
`_internal\licenses\THIRD-PARTY-NOTICES.txt` of every release.

## Files

| File | What it is |
|---|---|
| `KaraokeMaxProV6_29.py` | The player |
| `ssdb_helper.py` | Talks to the SongSlipDB web API (bundled with the player) |
| `install.py`, `uninstall.py` | Setup and Remove programs |
| `KaraokeMaxPro.spec` | PyInstaller build for the player |
| `install.spec`, `uninstall.spec` | PyInstaller builds for Setup and Remove |
| `keyshift/` | Source and build steps for `kmp_keyshift.dll` (live key change) |
| `assets/` | Icons and images used by the app |

## Building (Windows 11, 64-bit)

1. Install Python 3.12 (64-bit) and VLC (64-bit).
2. `pip install PyQt6 python-vlc numpy scipy sounddevice soundfile pyinstaller`
3. In the folder holding the spec, add:
   - `ffmpeg\ffmpeg.exe` and `ffmpeg\ffprobe.exe` (64-bit Windows build), plus FFmpeg's licence files
   - `kmp_keyshift.dll` (see `keyshift/BUILD.md`) and `kmp_keyshift_LICENSE.txt`
   - optional: `7z\7z.exe` + `7z\7z.dll` + `7z\License.txt` from 7-Zip
4. `pyinstaller KaraokeMaxPro.spec --clean --noconfirm`
