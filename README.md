# auto-subtitle

Generate subtitles for a video, on your own computer, with [WhisperX](https://github.com/m-bain/whisperX).

It transcribes the video in the language spoken, then makes the subtitles easier to read: at most two lines at a time, and no captions lingering through silences. It can also [translate them](#translate) with Claude.

## Install

On an Apple Silicon Mac with [Homebrew](https://brew.sh):

```sh
brew install ffmpeg uv
uv tool install --python 3.12 git+https://github.com/benthamite/auto-subtitle
uv tool update-shell
```

Then open a new terminal window. Other systems should work too, once ffmpeg and [uv](https://docs.astral.sh/uv/) are installed, but are untested.

## Use

```sh
auto-subtitle film.mp4 fr
```

`fr` is the language spoken in the video (`en`, `es`, `de`, `ja`, …). This writes two files next to the video:

- `film.srt`: the subtitles. Most players load them automatically.
- `film.original.srt`: WhisperX's output before the clean-up.

To write them to another folder, add it at the end: `auto-subtitle film.mp4 fr ~/Desktop`. Running the command again replaces both files.

The first run downloads the speech model (about 3 GB). Transcription runs on the CPU, so long videos take a while.

WhisperX prints a long warning about `torchcodec` and FFmpeg versions. It is harmless: the subtitles are ready when the last line says how many captions came out.

To clean up subtitles you already have, run `srt-tighten film.srt`.

## Translate

```sh
auto-subtitle film.mp4 fr --to es
```

This also writes `film.es.srt`, the subtitles translated into Spanish. Use a language code: `en`, `es`, `pt-BR`, and so on.

Translation uses [Claude](https://platform.claude.com), so it sends the text of the subtitles (not the video) to Anthropic, and you pay for what you use. You need a Claude API account, which is separate from a claude.ai subscription. To sign in:

```sh
brew install anthropics/tap/ant
ant auth login
```

Or create an [API key](https://platform.claude.com/settings/keys) and set it as `ANTHROPIC_API_KEY`.

To translate subtitles you already have, without transcribing again, run `srt-translate film.original.srt es`.

## Update or uninstall

```sh
uv tool upgrade auto-subtitle
uv tool uninstall auto-subtitle
```

## License

GPL-3.0-or-later
