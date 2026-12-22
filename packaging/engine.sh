#!/usr/bin/env bash
set -euo pipefail
export PATH=/usr/bin:/bin
r=$PWD
mkdir -p payload/{bin,licenses,sources}
tar xf payload/sources/audiowmark-0.6.5.tar.gz
tar xf payload/sources/zita-resampler-1.11.2.tar.xz
cp audiowmark-0.6.5/COPYING payload/licenses/audiowmark-COPYING
cp zita-resampler-1.11.2/COPYING payload/licenses/zita-COPYING
cd audiowmark-0.6.5/src
printf '#define VERSION "0.6.5"\n#define HAVE_FFMPEG 0\n' > config.h
z=../../zita-resampler-1.11.2/source
for f in *.cc "$z"/*.cc; do
    case "$f" in test*|hlsoutputstream.cc) continue ;; esac
    echo "$f"
done | xargs -n1 -P4 g++ -D_GNU_SOURCE -std=gnu++17 -O2 -pthread -I. -I"$z" -include cstdint -include cstring -include algorithm -c
g++ -s -pthread -o "$r/payload/bin/audiowmark.exe" *.o -lsndfile -lfftw3f -lfftw3 -lgcrypt -lmpg123
cd "$r"
cygcheck -c -d > payload/sources/installed.txt
payload/bin/audiowmark.exe --version
