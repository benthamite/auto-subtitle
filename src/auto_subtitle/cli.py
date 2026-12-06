"""auto-subtitle: transcribe a video with WhisperX and tighten the result."""

import argparse
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from auto_subtitle.tighten import tighten
from auto_subtitle.translate import TranslationError, connect, language_code, translate

# Known-harmless stderr noise: ObjC duplicate-class warnings from PyAV's bundled
# ffmpeg colliding with Homebrew's, and Lightning's checkpoint-upgrade notice.
NOISE = re.compile(rb"^objc\[\d+\]: |Lightning automatically upgraded")


def run_filtered(cmd):
    """Run CMD, passing its stderr through without NOISE; return its exit code.

    Carriage returns end a line too, so that progress bars show as they move.
    """
    proc = subprocess.Popen(cmd, stderr=subprocess.PIPE)
    pending = b""
    while chunk := os.read(proc.stderr.fileno(), 65536):
        *lines, pending = re.split(rb"(?<=[\r\n])", pending + chunk)
        for line in lines:
            emit(line)
    emit(pending)
    return proc.wait()


def emit(line):
    if not NOISE.search(line):
        sys.stderr.buffer.write(line)
        sys.stderr.buffer.flush()


def transcribe(video, language, out_dir):
    """Write WhisperX's SRT for VIDEO to OUT_DIR and return its path."""
    code = run_filtered([
        sys.executable, "-m", "whisperx", str(video),
        "--model", "large-v3",
        "--language", language,
        "--device", "cpu",
        "--compute_type", "int8",
        "--batch_size", "16",
        "--threads", str(min(8, os.cpu_count() or 1)),
        "--output_format", "srt",
        "--output_dir", str(out_dir),
    ])
    srt = Path(out_dir) / f"{video.stem}.srt"
    if code != 0 or not srt.exists():
        sys.exit(f"auto-subtitle: WhisperX failed (exit status {code})")
    return srt


def main():
    parser = argparse.ArgumentParser(
        prog="auto-subtitle",
        description="Transcribe a video with WhisperX and write readable subtitles.",
    )
    parser.add_argument("video", type=Path, help="video or audio file")
    parser.add_argument("language", help="language spoken, as a code (en, es, fr, ...)")
    parser.add_argument("output_dir", type=Path, nargs="?",
                        help="where to write the subtitles (default: next to the video)")
    parser.add_argument("--to", metavar="LANGUAGE",
                        help="also translate the subtitles into this language with Claude "
                             "(sends their text to Anthropic; needs a Claude API account)")
    args = parser.parse_args()

    video = args.video.expanduser().resolve()
    if not video.is_file():
        parser.error(f"no such file: {args.video}")
    if not shutil.which("ffmpeg"):
        parser.error("ffmpeg is not installed (on a Mac: brew install ffmpeg)")
    out_dir = (args.output_dir or args.video.parent).expanduser().resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    if args.to:
        # Find a missing account now, not after a long transcription.
        try:
            language_code(args.to)
            client = connect()
        except (TranslationError, ValueError) as e:
            parser.error(str(e))

    # Transcribe elsewhere first: a failed run leaves earlier subtitles alone,
    # and a repeated run replaces both the subtitles and the untouched original.
    original = out_dir / f"{video.stem}.original.srt"
    with tempfile.TemporaryDirectory() as tmp:
        shutil.copyfile(transcribe(video, args.language, tmp), original)
    tighten(original, out_dir / f"{video.stem}.srt")
    if args.to:
        try:
            translate(client, original, out_dir / f"{video.stem}.{args.to}.srt", args.to)
        except TranslationError as e:
            retry = shlex.join(["srt-translate", str(original), args.to])
            sys.exit(f"auto-subtitle: {e}\nThe transcription is saved. To translate it, run: {retry}")


if __name__ == "__main__":
    main()
