# 外部依赖与 Windows 配置

源码包只包含前端代码、测试、构建配置和文档。所有外部组件均由使用者另行取得。

## audiowmark

水印算法和命令行引擎由 Stefan Westerfeld 及上游贡献者开发。参考 [0.6.5 源码](https://github.com/swesterfeld/audiowmark/tree/0.6.5)、[命令行程序的许可声明](https://github.com/swesterfeld/audiowmark/blob/0.6.5/src/audiowmark.cc)（GPL-3.0-or-later）及 [COPYING](https://github.com/swesterfeld/audiowmark/blob/0.6.5/COPYING)。

1. 在上游 0.6.5 版本的说明中找到 [Windows/Cygwin 编译章节](https://github.com/swesterfeld/audiowmark/tree/0.6.5#compiling-from-source-on-windowscygwin)，按其链接配置 Cygwin、编译工具和依赖。Windows 属于上游非正式支持平台。
2. 在 Cygwin 中检出指定版本。Git 源码通常需要先运行 ./autogen.sh，再按上游指引运行 ./configure 和 make。构建后可用 cygcheck 检查可执行文件依赖的 DLL。
3. 将编译出的 audiowmark.exe 和对应运行库放入本地 bin 目录。不要把任意来源的同名 DLL 混用。添加下面的 FFmpeg 后再运行完整测试。

本地测试引擎报告 0.6.5，帮助中还有 aclip-add 和 aclip-get 扩展命令，确切源码修订未确认。前端只调用 gen-key、add 和 get。尚未以原版源码重新编译验证，不能据此认定该本地构建与上游完全一致。

## 其他工具

- [FFmpeg](https://ffmpeg.org/download.html) 用于解码、编码和合成测试音频。本地验证使用 8.1.1。请根据[官方许可说明](https://ffmpeg.org/legal.html)核对实际构建选项。将 ffmpeg.exe 和所需运行库放入同一个 bin 目录。
- [Python 与 Tk](https://www.python.org/downloads/windows/) 用于运行前端。[tkinterdnd2](https://pypi.org/project/tkinterdnd2/) 提供文件拖放，含 TkDND 组件。
- [rclone](https://rclone.org/) 仅在主动开启上传时使用，须自行安装并配置。
- [PyInstaller](https://pyinstaller.org/) 仅用于本地构建。安装程序会包含 Python、Tk、拖放库和其他自动收集的文件。

## 本机验证

在项目根目录的 PowerShell 中运行以下命令。使用用户目录存放依赖时，请替换前两行的 bin 路径。

~~~powershell
.\bin\audiowmark.exe --version
.\bin\ffmpeg.exe -version
python -m unittest -v test_watermark
~~~

确认 test_audio 显示 ok。若显示 skipped，请检查工具位置。公开分发任何二进制前，须逐一核对实际打包组件的许可证、声明和对应源码提供要求。尤其应先确认引擎所用源码、补丁及构建脚本，不能仅根据版本号推断来源。
