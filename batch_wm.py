# SPDX-License-Identifier: GPL-3.0-or-later
"""批量嵌入并验证音频水印。"""
import argparse
from pathlib import Path

from watermark import DEFAULT_KEY, embed, ensure_key, read_names


def main():
    parser = argparse.ArgumentParser(description="批量音频水印工具 — 标识嵌入")
    parser.add_argument("-f", "--fans", required=True, help="标识名单文件（每行一个名字）")
    parser.add_argument("-a", "--audio", nargs='+', required=True, help="歌曲文件列表")
    parser.add_argument("-o", "--output", default="output/batch", help="输出目录")
    parser.add_argument("-k", "--key", default=str(DEFAULT_KEY), help="水印密钥文件")
    parser.add_argument("--format", dest="fmt", default="wav",
                        choices=["wav", "flac", "mp3"], help="输出音频格式")
    parser.add_argument("--strength", type=int, default=25,
                        help="水印嵌入强度 1~100（默认 25，越高抗压缩越强但可闻性越高）")
    args = parser.parse_args()

    try:
        if not 1 <= args.strength <= 100:
            raise ValueError("强度应为 1 到 100")
        names = read_names(args.fans)
        sources = list(map(Path, args.audio))
        if len({p.stem.casefold() for p in sources}) != len(sources):
            raise ValueError("音频文件主名重复，请先重命名")
        for src in sources:
            if not src.is_file():
                raise FileNotFoundError(str(src))
        out = Path(args.output)
        for name in names:
            if (out / name).exists():
                raise FileExistsError(f"目录已存在，请更换输出目录 {out / name}")
        key = ensure_key(args.key)
        failed = 0
        for name in names:
            folder = out / name
            folder.mkdir(parents=True)
            for src in sources:
                dest = folder / f"{src.stem}.{args.fmt}"
                try:
                    embed(src, dest, name, key, args.strength)
                    print(f"验证通过 {dest}")
                except Exception as exc:
                    print(f"失败 {dest} {exc}")
                    failed += 1
        return int(bool(failed))
    except (ValueError, OSError, RuntimeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    raise SystemExit(main())
