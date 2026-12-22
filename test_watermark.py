# SPDX-License-Identifier: GPL-3.0-or-later
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

import watermark as wm


class Tests(unittest.TestCase):
    def test_roundtrip(self):
        for name in ("abc", "测试测试", "A" * 16, "水" * 8):
            self.assertEqual(wm.hex_to_name(wm.name_to_hex(name)), name)
        self.assertEqual(wm.hex_to_name("61" * 16, legacy=True), "a")

    def test_invalid(self):
        for name in ("", "..", "../a", "NUL.txt", "C:foo", "bad.", "a" * 17, "😀"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                wm.name_to_hex(name)

    def test_names(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "list.txt"
            path.write_text("AB", encoding="utf-8-sig")
            self.assertEqual(wm.read_names(path), ["AB"])
            path.write_text("AB\nab", encoding="utf8")
            with self.assertRaises(ValueError):
                wm.read_names(path)

    def test_patterns(self):
        weak = "pattern 0:00 " + "af" * 16 + " 0.21 0.45 CLIP-B"
        self.assertFalse(wm.parse_patterns(weak))
        good = "pattern all " + "61" * 16 + " 3.5 0.02 AB"
        self.assertEqual(wm.parse_patterns(weak + "\n" + good), "61" * 16)

    def test_remote_paths(self):
        from wm_gui_new import remote_prefix
        self.assertEqual(remote_prefix("drive", ""), "drive:")
        self.assertEqual(remote_prefix("drive", "/music/"), "drive:music/")
        with self.assertRaises(ValueError):
            remote_prefix("drive", "../music")

    def test_nested_zip(self):
        from wm_gui_new import pack
        with tempfile.TemporaryDirectory() as td:
            folder = Path(td) / "group"
            track = folder / "album" / "track.wav"
            track.parent.mkdir(parents=True)
            track.write_bytes(b"audio")
            with ZipFile(pack(folder, [track])) as z:
                self.assertEqual(z.read("album/track.wav"), b"audio")

    @unittest.skipUnless(wm.AUDIOWMARK.exists() and wm.FFMPEG.exists(), "缺少音频依赖")
    def test_audio(self):
        with tempfile.TemporaryDirectory() as td:
            key = Path(td) / "test.key"
            src = Path(td) / "audio.wav"
            wm.run(wm.AUDIOWMARK, "gen-key", key)
            wm.run(wm.FFMPEG, "-f", "lavfi", "-i", "anoisesrc=d=60:r=44100:a=0.2", src)
            self.assertFalse(wm.detect(src, key))
            for ext in ("wav", "mp3", "flac"):
                out = Path(td) / ("result." + ext)
                wm.embed(src, out, "测试测试", key)
                self.assertEqual(wm.detect(out, key), wm.name_to_hex("测试测试"))

