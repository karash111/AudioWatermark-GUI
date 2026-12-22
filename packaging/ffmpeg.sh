#!/usr/bin/env bash
set -euo pipefail
root=$PWD
mkdir -p payload/{bin,sources,licenses}
curl -fsSL --retry 4 https://deb.debian.org/debian/pool/main/l/lame/lame_3.100.orig.tar.gz -o payload/sources/lame-3.100.tar.gz
curl -fsSL --retry 4 https://ffmpeg.org/releases/ffmpeg-8.0.4.tar.xz -o payload/sources/ffmpeg-8.0.4.tar.xz
sha256sum -c <<'CHECK'
ddfe36cab873794038ae2c1210557ad34857a4b6bdc515785d1da9e175b1da1e  payload/sources/lame-3.100.tar.gz
4ac09a40b68b0d5328c195b264ed92021d821bfc26dfba80c3be25c47aec2e3a  payload/sources/ffmpeg-8.0.4.tar.xz
CHECK
tar xf payload/sources/lame-3.100.tar.gz
tar xf payload/sources/ffmpeg-8.0.4.tar.xz
cp lame-3.100/COPYING payload/licenses/LAME-COPYING
cp lame-3.100/LICENSE payload/licenses/LAME-LICENSE
cp ffmpeg-8.0.4/COPYING* ffmpeg-8.0.4/LICENSE.md payload/licenses/
export CFLAGS="-O2 -ffile-prefix-map=$root=."
cd lame-3.100
./configure --host=x86_64-w64-mingw32 --prefix="$root/libs" --enable-static --disable-shared --disable-frontend --disable-decoder --disable-asm
make -j4
make install
cd ../ffmpeg-8.0.4
./configure --arch=x86_64 --target-os=mingw32 --cross-prefix=x86_64-w64-mingw32- \
  --enable-cross-compile --disable-autodetect --disable-network --disable-doc --disable-debug \
  --disable-x86asm --disable-ffplay --disable-ffprobe --disable-everything --enable-ffmpeg \
  --enable-version3 --enable-libmp3lame --extra-cflags="-I$root/libs/include" --extra-ldflags="-L$root/libs/lib -static" \
  --enable-protocol=file,pipe --enable-indev=lavfi --enable-filter=anoisesrc,aresample,aformat,anull,atrim,asetpts,pan,volume \
  --enable-muxer=wav,mp3,flac --enable-encoder=pcm_s16le,libmp3lame,flac \
  --enable-demuxer=wav,mp3,flac,ogg,aiff,mov,asf,wv,ape,aac --enable-parser=aac,flac,mpegaudio,opus,vorbis,ac3 \
  --enable-decoder='pcm_*,mp3*,mp2*,aac*,alac,flac,vorbis,opus,wma*,wavpack,ape,ac3,adpcm_*'
make -j4 ffmpeg.exe
cp ffmpeg.exe "$root/payload/bin/"
x86_64-w64-mingw32-strip "$root/payload/bin/ffmpeg.exe"

