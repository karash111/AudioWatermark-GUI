# SPDX-License-Identifier: GPL-3.0-or-later
"""Shared audio processing and validation."""
import os
import re
import subprocess
import tempfile
from pathlib import Path

DATA = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "AudioWatermark"
BIN = Path(__file__).resolve().parent / "bin"
if not BIN.exists():
    BIN = DATA / "bin"
AUDIOWMARK = BIN / "audiowmark.exe"
FFMPEG = BIN / "ffmpeg.exe"
DEFAULT_KEY = DATA / "watermark.key"


def run(*args, timeout=600):
    result = subprocess.run(list(map(str, args)), capture_output=True,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                            timeout=timeout, encoding="utf8", errors="replace")
    if result.returncode:
        raise RuntimeError((result.stderr or result.stdout or f"退出码 {result.returncode}")[-500:])
    return result.stdout


def ensure_key(path=DEFAULT_KEY):
    path = Path(path)
    if path == DEFAULT_KEY and not path.exists():
        DATA.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=DATA) as td:
            tmp = Path(td) / "new.key"
            run(AUDIOWMARK, "gen-key", tmp)
            try:
                os.link(tmp, path)
            except FileExistsError:
                pass
    if not path.is_file():
        raise FileNotFoundError(f"找不到密钥 {path}")
    return path.resolve()


def component(name):
    if (not name or name.endswith((" ", ".")) or re.search(r'[<>:"/\\|?*\x00-\x1f]', name)
            or re.fullmatch(r'CON|PRN|AUX|NUL|(?:COM|LPT)[0-9¹²³]', name.split('.')[0].rstrip(), re.I)):
        raise ValueError(f"无效的目录名 {name!r}")
    return name


def name_to_hex(name):
    try:
        raw = component(name).encode("gbk")
    except UnicodeEncodeError:
        raise ValueError(f"标识含 GBK 不支持的字符 {name!r}") from None
    if len(raw) > 16:
        raise ValueError(f"标识超过 16 字节 {name!r}")
    return raw.ljust(16, b"\0").hex()


def hex_to_name(payload, legacy=False):
    raw = bytes.fromhex(payload)
    if legacy and b"\0" not in raw:
        for n in range(1, len(raw)):
            if (raw[:n] * 16)[:16] == raw:
                try:
                    return raw[:n].decode("gbk")
                except UnicodeDecodeError:
                    continue
    return raw.rstrip(b"\0").decode("gbk")


def read_names(path):
    names = [s.strip() for s in Path(path).read_text(encoding="utf-8-sig").splitlines() if s.strip()]
    if not names:
        raise ValueError("名单为空")
    seen = set()
    for name in names:
        name_to_hex(name)
        if name.casefold() in seen:
            raise ValueError(f"重复标识 {name!r}")
        seen.add(name.casefold())
    return names


def decode(src, dst):
    run(FFMPEG, "-nostdin", "-v", "error", "-xerror", "-i", Path(src).resolve(),
        "-map", "0:a:0", "-map_metadata", "-1", "-c:a", "pcm_s16le", dst)


def embed(src, dest, name, key, strength=25):
    dest = Path(dest)
    codec = {".mp3": ["-c:a", "libmp3lame", "-q:a", "2"],
             ".flac": ["-c:a", "flac"], ".wav": []}[dest.suffix]
    with tempfile.TemporaryDirectory(dir=dest.parent) as td:
        source = Path(td) / "input.wav"
        marked = Path(td) / "marked.wav"
        decode(src, source)
        run(AUDIOWMARK, "add", "--key", key, "--strength", strength,
            source, marked, name_to_hex(name))
        if codec:
            output = marked.with_suffix(dest.suffix)
            run(FFMPEG, "-nostdin", "-v", "error", "-i", marked, *codec, output)
            marked = output
        if detect(marked, key) != name_to_hex(name):
            raise RuntimeError("未检出预期水印，请检查音频时长和强度")
        if dest.exists():
            raise FileExistsError(str(dest))
        marked.rename(dest)


def parse_patterns(text):
    candidates = []
    for line in text.splitlines():
        parts = line.split()
        if len(parts) >= 5 and parts[0] == "pattern" and re.fullmatch("[a-fA-F0-9]{32}", parts[2]):
            try:
                score = float(parts[3])
                error = float(parts[4])
            except ValueError:
                continue
            # Conservative heuristic. Unmarked audio can also yield CLIP candidates.
            if score >= 0.5 and 0 <= error < 0.4:
                candidates.append((score, parts[2].lower()))
    return max(candidates, default=(0., ""))[1]


def detect(src, key):
    with tempfile.TemporaryDirectory() as td:
        wav = Path(td) / "audio.wav"
        decode(src, wav)
        return parse_patterns(run(AUDIOWMARK, "get", "--key", key, wav))
