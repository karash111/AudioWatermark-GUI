# 随包组件、下载地址和重建方法

[Windows x64 安装程序](https://github.com/karash111/AudioWatermark-GUI/releases/download/v4.1.1/AudioWatermark-4.1.1-win64-setup.exe) 已包含下列音频工具。单独开发时可用 [Windows 引擎包](https://github.com/karash111/AudioWatermark-GUI/releases/download/v4.1.1/AudioWatermark-4.1.1-tools.zip)，将其中 bin 目录解压到源码根目录，保持 EXE 和 DLL 同目录。上述文件由本项目构建。

[对应音频依赖源码和构建脚本](https://github.com/karash111/AudioWatermark-GUI/releases/download/v4.1.1/AudioWatermark-4.1.1-sources.zip) 与 [前端源码](https://github.com/karash111/AudioWatermark-GUI/archive/refs/tags/v4.1.1.zip) 均可免费下载。许可证副本见安装目录 LICENSE、licenses 及各源码包内的 COPYING、LICENSE 和版权声明。各组件保留各自的许可和作者署名。

## 音频程序

- [audiowmark 0.6.5](https://github.com/swesterfeld/audiowmark/tree/0.6.5)，Stefan Westerfeld 及贡献者，[GPL-3.0-or-later](https://github.com/swesterfeld/audiowmark/blob/0.6.5/src/audiowmark.cc)。本项目以独立命令行进程调用 gen-key、add、get。Windows 编译参考[上游说明](https://github.com/swesterfeld/audiowmark/blob/0.6.5/docs/win-x64-build-guide.txt)。
- [zita-resampler 1.11.2](https://deb.debian.org/debian/pool/main/z/zita-resampler/zita-resampler_1.11.2.orig.tar.xz)，Fons Adriaensen，GPL-3.0-or-later。编入水印工具，用于重采样。
- [Cygwin](https://cygwin.com/) 提供运行环境。[cygwin1.dll](https://cygwin.com/licensing.html) 适用 LGPL-3.0-or-later 及其例外。FFTW、libsndfile、libgcrypt、mpg123、GCC 运行库等各有独立许可。具体 DLL 和版本、对应源码链接、SHA-512 见引擎包 licenses/Cygwin-packages.txt 与源码包 packages.txt。[Cygwin 包索引](https://cygwin.com/packages/)。
- 本软件使用 [FFmpeg 8.0.4](https://ffmpeg.org/releases/ffmpeg-8.0.4.tar.xz)，版权归 FFmpeg 开发者所有。本构建启用 version3，按 LGPL v3 或更高版本提供，未启用 GPL、nonfree 或网络功能。参阅 [FFmpeg 许可](https://ffmpeg.org/legal.html)。这是面向音频的精简版本，不保证支持每种容器的全部编码。
- MP3 编码采用 [LAME](https://lame.sourceforge.io/) 项目的 [libmp3lame 3.100](https://deb.debian.org/debian/pool/main/l/lame/lame_3.100.orig.tar.gz)，LGPL，见 LAME-COPYING。可使用所附完整源码重新构建、修改或重新链接 FFmpeg 和 LAME。允许为调试这类修改进行逆向工程。

## 桌面环境

- [Python](https://www.python.org/downloads/windows/) 3.13 及 [Tcl/Tk](https://www.tcl-lang.org/)，许可见 Python-LICENSE.txt 和随附的 license.terms。
- [tkinterdnd2 0.7.0](https://pypi.org/project/tkinterdnd2/0.7.0/) 及 [TkDND](https://github.com/petasis/tkdnd)，拖放支持，保留包装库许可和 TkDND 脚本内声明。
- [PyInstaller](https://pyinstaller.org/en/stable/license.html) 打包程序，许可含 bootloader 分发例外，详见 pyinstaller-COPYING.txt。
- [rclone](https://rclone.org/) 是可选网盘客户端，未随包分发。默认关闭，不影响本地使用。

## 重建

1. 获取本版本前端及依赖源码。在 Windows x64 参考 .github/workflows/engines.yml，安装 Cygwin 编译依赖。依赖源码包中 installed.txt 记录版本，Cygwin 源码归档含对应补丁及 cygport 配方。将水印和重采样库的归档置于 payload/sources，使用 Cygwin Bash 运行 packaging/engine.sh。运行库收集由 packaging/runtime.py 完成。
2. 在 Ubuntu 24.04 安装 gcc-mingw-w64-x86-64，执行 bash packaging/ffmpeg.sh。若使用本地源码，跳过脚本开头的下载命令，在 payload/sources 放置相同文件名的归档。修改依赖时请同步调整校验值。重新链接时也可在构建 LAME 后替换 libs 中的头文件和静态库，再执行 FFmpeg 部分。
3. 合并两个 payload 目录。在干净 Windows 环境按 .github/workflows/release.yml 运行测试和打包步骤。用户可在程序关闭时替换安装目录 _internal/bin 下的兼容引擎及运行库。不要混合不同版本的 Cygwin DLL。
