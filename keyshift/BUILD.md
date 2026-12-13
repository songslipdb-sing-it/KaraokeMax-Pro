# kmp_keyshift.dll — live key change

Small C interface to **Signalsmith Stretch** (MIT licence) used by KaraokeMax Pro
to change the key of a song while it plays, without changing its speed.

## Sources

- Signalsmith Stretch: https://github.com/Signalsmith-Audio/signalsmith-stretch (commit 88061fd)
- Signalsmith Linear: https://github.com/Signalsmith-Audio/linear (tag 0.6.6)

## Build (64-bit Windows DLL, from Linux with MinGW-w64)

```
git clone https://github.com/Signalsmith-Audio/signalsmith-stretch.git ss
git clone --branch 0.6.6 https://github.com/Signalsmith-Audio/linear.git linear
x86_64-w64-mingw32-g++-posix -O2 -std=c++14 -shared \
    -Iss -Ilinear/include -Ilinear \
    kmp_keyshift.cpp -o kmp_keyshift.dll \
    -static -static-libgcc -static-libstdc++
```

Put `kmp_keyshift.dll` next to the main script before running PyInstaller.
If the DLL is missing, KaraokeMax Pro falls back to its older FFmpeg key change.
