# grok-srt

Translate and proofread SRT subtitles with [Grok](https://x.ai/) (xAI).

Built for adding Chinese subtitles to videos that don't have them — translate
English / Japanese / Korean subtitles into natural, colloquial Chinese, or
proofread existing Chinese subtitles. Subtitle timing and numbering are
preserved; translation is done in batches so names and terms stay consistent
across lines.

## Install

Python 3.9+, no third-party dependencies (standard library only).

```bash
git clone https://github.com/jb121274841/grok-srt.git
cd grok-srt
```

## Setup

Get an API key at [console.x.ai](https://console.x.ai/) and set it:

```bash
export GROK_API_KEY="xai-..."
```

## Usage

```bash
# Translate English subtitles to Chinese
python grok_srt.py movie.en.srt -o movie.zh.srt --mode translate --source-lang en

# Translate Japanese subtitles to Chinese
python grok_srt.py movie.ja.srt -o movie.zh.srt --mode translate --source-lang ja

# Proofread / fix existing Chinese subtitles
python grok_srt.py movie.zh.srt -o movie.fixed.srt --mode proofread

# Use a different model or batch size
python grok_srt.py input.srt --model grok-3 --batch-size 10
```

If `-o` is omitted, output defaults to `<input>.zh.srt` (translate) or
`<input>.fixed.srt` (proofread).

| Option | Default | Description |
| --- | --- | --- |
| `--mode` | `translate` | `translate` (into Chinese) or `proofread` (fix Chinese) |
| `--source-lang` | `en` | Source language: `en`, `ja`, `ko`, `fr`, `de`, `es`… |
| `--model` | `grok-4` | Grok model to use |
| `--api-key` | `$GROK_API_KEY` | xAI API key |
| `--batch-size` | `20` | Subtitle lines per API call |

## How it works

1. Parses the SRT into entries (index, timestamp, text).
2. Sends batches of lines to the Grok API with a translator/editor system
   prompt, asking for a JSON array back in the same order.
3. Replaces the text, keeps the original timing, and writes a new SRT.

Translation prompts ask for short, speakable lines; proofreading fixes wrong
characters, awkward phrasing, inconsistent names, and over-long lines.

## Example

Input (`example.en.srt`):

```srt
1
00:00:01,000 --> 00:00:03,500
Good morning. How are you doing today?

2
00:00:04,000 --> 00:00:06,000
I'm doing well, thanks for asking.
```

Output:

```srt
1
00:00:01,000 --> 00:00:03,500
早上好，今天过得怎么样？

2
00:00:04,000 --> 00:00:06,000
我挺好的，谢谢关心。
```

## License

MIT
