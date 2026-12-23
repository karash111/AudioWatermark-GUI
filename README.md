## English overview

**AudioWatermark-GUI** is the open-source Windows GUI for **audiowmark**.
It batch-embeds a unique 128-bit watermark into each audio file from a
UTF-8 name list, verifies every output by reading the watermark back,
and exports WAV / MP3 / FLAC. It supports layered ZIP packaging and
optional rclone upload.

**Keywords:** audio watermarking, audio watermark GUI, audiowmark GUI,
batch audio watermarking, Windows desktop app, 128-bit watermark,
watermark detection, copyright protection, content provenance.

### What it is not

- Not a DRM system.
- Not an AI-generated-audio detector.
- It does not preserve the input's metadata: the FFmpeg decode step
  strips metadata.

### FAQ

**Does it require audiowmark?** The installer bundles it; source runs
need `audiowmark` and `ffmpeg` in `bin/` or the configured directory.

**Can I embed an arbitrary 32-hex payload or HMAC?** No. The GUI maps
each name (GBK, max 16 bytes) to a 16-byte watermark message. Use the
audiowmark CLI directly for arbitrary HMAC/random 128-bit payloads.

**Does it work on Linux?** No, the GUI is Windows x64 only.
# Audio Watermark GUI

Windows 桌面前端与批处理工具 · v4.1.1 · [GPL-3.0-or-later](LICENSE)

本项目通过命令行调用 Stefan Westerfeld 的 [audiowmark](https://github.com/swesterfeld/audiowmark) 嵌入和检测水印，通过 [FFmpeg](https://ffmpeg.org/) 转码。仓库提供图形界面、名单编码、任务管理、结果校验、打包和可选上传功能。它是独立维护的前端，与上游项目无隶属关系。

## 下载安装

**[下载 Windows x64 离线安装程序](https://github.com/karash111/AudioWatermark-GUI/releases/download/v4.1.1/AudioWatermark-4.1.1-win64-setup.exe)**

下载后运行安装程序，选择安装目录，等待读写自检完成即可。无需配置 Python、编译器或音频运行库。安装程序未签名，请从 [GitHub Releases](https://github.com/karash111/AudioWatermark-GUI/releases/tag/v4.1.1) 获取并对照 SHA256SUMS 核验。另提供 [audiowmark.exe、ffmpeg.exe 和 DLL 压缩包](https://github.com/karash111/AudioWatermark-GUI/releases/download/v4.1.1/AudioWatermark-4.1.1-tools.zip)。

本程序使用 [FFmpeg](https://ffmpeg.org/)（LGPL v3 或更高版本）和 audiowmark（GPL v3 或更高版本）。[对应音频源码](https://github.com/karash111/AudioWatermark-GUI/releases/download/v4.1.1/AudioWatermark-4.1.1-sources.zip) · [来源、许可和构建说明](THIRD_PARTY.md)

Windows 批量音频水印工具。按名单为每段音频生成带标识的副本，可导出 WAV、MP3、FLAC，支持桌面检测、分层 ZIP 和可选的 rclone 上传。生成后自动回读，未匹配预期标识的文件不会作为成功结果交付。

## 从源码运行（仅开发者需要）

在 Windows 上使用自带 Tk 的 Python 3.11 或更高版本。本次测试使用 Python 3.13。解压后在项目目录运行以下命令。

```powershell
python -m pip install -r requirements.txt
python wm_gui_new.py
```

需要另外准备 audiowmark.exe、ffmpeg.exe 和对应的运行库。将它们放在同一个目录中，优先读取源码旁的 bin，若该目录不存在则读取 %LOCALAPPDATA%\AudioWatermark\bin。打包版优先检查 _internal\bin。Git 源码树不附带二进制文件，安装版已内置。audiowmark 需要支持 gen-key、add、get，输出形如 pattern 时间 32位十六进制标识 同步分数 误差。FFmpeg 需要支持 libmp3lame、FLAC 和 PCM。

## 批量生成

1. 创建 UTF-8 名单文件，每行一个匿名标识，例如 A001 和 A002。按 GBK 编码最多 16 字节，纯中文最多 8 字。避免重名、表情符号、路径分隔符和 Windows 保留文件名。
2. 选择名单、音频和输出目录。右侧设置区可用滚动条查看全部选项。首次使用默认密钥时，程序会在 %LOCALAPPDATA%\AudioWatermark\watermark.key 创建密钥。请单独备份，换电脑时用“选择密钥”载入。
3. 点击“开始嵌入”。同名任务会自动创建带编号的新目录。暂停和终止在当前处理步骤结束后生效。等待结束再关闭窗口。
4. 如需验证，在“检测水印”页添加解压后的音频，使用嵌入时的密钥。旧版循环填充的标识需要勾选旧版解码，重复字符可能存在歧义。

检测采用经验阈值。很短、静音、重压缩或被剪辑的音频可能无法检出，偶尔也可能误报。请用有代表性的音频复测。

### 命令行

```powershell
python batch_wm.py -f names.txt -a song.wav music.mp3 -o results --format flac --strength 25
```

使用 -k 指定已有密钥文件。命令行拒绝覆盖已有标识目录或处理同名主文件。退出码 0 表示全部通过，1 表示部分处理失败，2 表示参数或输入错误。

### 数据与上传

标识会出现在目录名、日志和水印中。请勿使用真实姓名、联系方式等敏感数据。上传默认关闭。启用前需要自行安装并配置 rclone，确认远程名称和目录。每个标识的文件全部成功后才执行上传，保留本地副本。远端存在内容不同的同名文件时可能失败。

## 测试和打包

```powershell
python -m unittest -v test_watermark
python -m pip install pyinstaller==6.22.3 zstandard==0.25.0
python -m PyInstaller --clean AudioWatermark.spec
python packaging/stage.py
python -m PyInstaller --clean 音频水印工具_安装程序.spec
```

打包前先按 [第三方构建说明](THIRD_PARTY.md) 准备 payload 目录。安装器会包含整个 dist/AudioWatermark 目录，请使用干净的工作区。不要放入密钥、名单或私人文件。

## 测试说明

运行测试前请检查音频依赖已就绪。仅安装 Python 依赖的 GitHub Actions 会运行单元测试，跳过需要外部引擎的集成测试。完整测试使用临时密钥和合成音频，不需要真实名单或私人音频。

## 许可证

本项目自有源码使用 GNU 通用公共许可证第 3 版或任何后续版本（GPL-3.0-or-later），按现状提供，不作担保。详见 [LICENSE](LICENSE)。外部组件由各自权利人按各自许可提供，详见 [THIRD_PARTY.md](THIRD_PARTY.md)。

提交问题时，请提供系统、Python 和工具版本、复现步骤及脱敏后的错误信息。请勿上传密钥、真实名单、私人音频或包含本机路径的完整日志。
