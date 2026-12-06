import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest import mock

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from auto_subtitle import cli, tighten as t, translate as tr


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


class TranslateTest(unittest.TestCase):
    """Translate with a fake API whose answers each test scripts."""

    def client(self, answer):
        self.asked = []

        def create(**kwargs):
            prompt = kwargs["messages"][0]["content"]
            numbers = [int(n) for n in prompt.rsplit(": ", 1)[1].rstrip(".").split(", ")]
            self.asked.append(numbers)
            stop, captions = answer(numbers)
            text = json.dumps({"captions": [{"number": n, "text": f"T{n}"} for n in captions]})
            return NS(stop_reason=stop, content=[NS(type="thinking"), NS(type="text", text=text)])
        return NS(beta=NS(messages=NS(create=create)))

    def entries(self, count):
        return [(n, n + 1, f"text {n}") for n in range(1, count + 1)]

    def test_keeps_order_and_timings_across_batches(self):
        out = tr.translate_entries(self.client(lambda ns: ("end_turn", ns[::-1])),
                                   self.entries(250), "es")
        self.assertEqual(out, [(n, n + 1, f"T{n}") for n in range(1, 251)])
        self.assertEqual([len(a) for a in self.asked], [100, 100, 50])

    def test_asks_again_for_missing_captions_only(self):
        answers = iter([("end_turn", [1, 3]), ("end_turn", [2])])
        out = tr.translate_entries(self.client(lambda ns: next(answers)), self.entries(3), "es")
        self.assertEqual([text for _, _, text in out], ["T1", "T2", "T3"])
        self.assertEqual(self.asked, [[1, 2, 3], [2]])

    def test_truncated_answer_is_retried_in_smaller_requests(self):
        client = self.client(lambda ns: ("max_tokens", []) if len(ns) > 30 else ("end_turn", ns))
        self.assertEqual(len(tr.translate_entries(client, self.entries(100), "es")), 100)

    def test_failures_are_errors_not_partial_files(self):
        for answer in [("refusal", []), ("end_turn", [1])]:
            with self.assertRaises(tr.TranslationError):
                tr.translate_entries(self.client(lambda ns: answer), self.entries(2), "es")

    def test_language_codes(self):
        for code in ["es", "pt-BR", "zh-Hant"]:
            self.assertEqual(tr.language_code(code), code)
        for bad in ["Spanish", "../x", "", "e"]:
            with self.assertRaises(ValueError):
                tr.language_code(bad)


if __name__ == "__main__":
    unittest.main()
