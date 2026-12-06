import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from auto_subtitle import cli, tighten as t


class TightenTest(unittest.TestCase):
    def test_keeps_captions_in_any_script(self):
        for text in ["Hello", "Привет", "こんにちは", "مرحبا", "Γειά σου", "שלום", "1984"]:
            self.assertEqual([c for _, _, c in t.process([(0, 2, text)])], [text])

    def test_drops_captions_without_text(self):
        self.assertEqual(t.process([(0, 2, "... ... ...")]), [])

    def test_wraps_without_losing_text(self):
        for text in ["some words here " * 20, "字幕を作る" * 30]:
            out = t.process([(0, 30, text)])
            lines = [line for _, _, c in out for line in c.split("\n")]
            self.assertEqual("".join("".join(lines).split()), "".join(text.split()))
            self.assertTrue(all(t.text_width(line) <= t.MAX_LINE_WIDTH for line in lines))
            self.assertTrue(all(c.count("\n") < t.MAX_LINES for _, _, c in out))

    def test_caps_lingering_captions(self):
        self.assertEqual(t.process([(0, 60, "Hi")]), [(0, 1.0, "Hi")])

    def test_time_rounding_carries(self):
        self.assertEqual(t.fmt_time(59.9996), "00:01:00,000")


class CliTest(unittest.TestCase):
    def run_cli(self, video, text):
        def fake(cmd):
            out = Path(cmd[cmd.index("--output_dir") + 1]) / f"{video.stem}.srt"
            out.write_text(f"1\n00:00:00,000 --> 00:00:02,000\n{text}\n", encoding="utf-8")
            return 0
        with mock.patch.object(cli, "run_filtered", fake), \
             mock.patch.object(cli.shutil, "which", return_value="ffmpeg"), \
             mock.patch.object(sys, "argv", ["auto-subtitle", str(video), "en"]):
            cli.main()

    def test_second_run_uses_the_new_transcription(self):
        with tempfile.TemporaryDirectory() as tmp:
            video = Path(tmp) / "my film.v2.mp4"
            video.touch()
            for text in ["first", "second"]:
                self.run_cli(video, text)
                for name in ["my film.v2.srt", "my film.v2.original.srt"]:
                    self.assertIn(text, (Path(tmp) / name).read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
