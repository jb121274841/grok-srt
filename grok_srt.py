#!/usr/bin/env python3
"""
grok-srt — Translate and proofread SRT subtitles with Grok (xAI).

Uses the Grok API (OpenAI-compatible) to translate subtitles into Chinese
or proofread existing Chinese subtitles, with context across lines so names
and terms stay consistent. SRT timing and numbering are preserved.

Usage:
    export GROK_API_KEY="xai-..."
    python grok_srt.py input.srt -o output.srt --mode translate --source-lang en
    python grok_srt.py input.srt -o output.srt --mode proofread

    # Translate Japanese subtitles to Chinese
    python grok_srt.py input.srt -o output.srt --mode translate --source-lang ja

API docs: https://docs.x.ai/
"""

import argparse
import json
import os
import re
import sys
import time
import urllib.request

API_URL = "https://api.x.ai/v1/chat/completions"
DEFAULT_MODEL = "grok-4"
BATCH_SIZE = 20  # subtitle entries per API call (keeps context, limits size)


# ---------------------------------------------------------------- SRT parsing

SRT_BLOCK = re.compile(
    r"(\d+)\s*\n"
    r"(\d{2}:\d{2}:\d{2},\d{3}\s*-->\s*\d{2}:\d{2}:\d{2},\d{3})\s*\n"
    r"(.*?)(?=\n\s*\n\d+\s*\n|\Z)",
    re.DOTALL,
)


def parse_srt(text):
    """Return a list of dicts: {index, timing, text}."""
    entries = []
    for m in SRT_BLOCK.finditer(text.strip() + "\n\n"):
        entries.append({
            "index": int(m.group(1)),
            "timing": m.group(2).strip(),
            "text": m.group(3).strip(),
        })
    if not entries:
        raise ValueError("No subtitle entries found — is this an SRT file?")
    return entries


def render_srt(entries):
    out = []
    for i, e in enumerate(entries, 1):
        out.append(f"{i}\n{e['timing']}\n{e['text']}\n")
    return "\n".join(out)


# ---------------------------------------------------------------- Grok API

def grok_chat(api_key, model, messages, temperature=0.3):
    payload = json.dumps({
        "model": model,
        "messages": messages,
        "temperature": temperature,
    }).encode()
    req = urllib.request.Request(
        API_URL,
        data=payload,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=120) as resp:
        data = json.load(resp)
    return data["choices"][0]["message"]["content"]


# ---------------------------------------------------------------- Prompts

LANG_NAMES = {"en": "English", "ja": "Japanese", "ko": "Korean",
              "zh": "Chinese", "fr": "French", "de": "German", "es": "Spanish"}


def translate_prompt(source_lang, target_lang="zh"):
    src = LANG_NAMES.get(source_lang, source_lang)
    tgt = LANG_NAMES.get(target_lang, target_lang)
    return (
        f"You are a professional subtitle translator. Translate the following "
        f"{src} subtitles into natural, colloquial {tgt} as spoken in films and TV. "
        f"Rules:\n"
        f"- Keep each line short and speakable; split long lines only if needed.\n"
        f"- Keep proper names, brand names and technical terms consistent across lines.\n"
        f"- Do not add explanations, notes or extra lines.\n"
        f"- Do not change the meaning, tone or speaker intent.\n"
        f"- Return ONLY a JSON array of strings, one translated string per input line, "
        f"in the same order. Example: [\"你好\", \"最近怎么样？\"]"
    )


PROOFREAD_PROMPT = (
    "You are a professional Chinese subtitle editor. Proofread the following "
    "Chinese subtitles and fix errors: wrong characters, awkward phrasing, "
    "inconsistent names/terms, missing punctuation, and lines that are too long "
    "to read in time. Keep the meaning and tone unchanged, keep each line short "
    "and speakable.\n"
    "Rules:\n"
    "- Do not add explanations, notes or extra lines.\n"
    "- Return ONLY a JSON array of strings, one corrected string per input line, "
    "in the same order. Example: [\"你好\", \"最近怎么样？\"]"
)


def extract_json_array(text):
    """Pull a JSON array out of the model reply, tolerating code fences."""
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    start, end = text.find("["), text.rfind("]")
    if start == -1 or end == -1:
        raise ValueError(f"Model did not return a JSON array:\n{text[:500]}")
    return json.loads(text[start:end + 1])


# ---------------------------------------------------------------- Processing

def process_entries(entries, api_key, model, mode, source_lang, batch_size=BATCH_SIZE):
    system = (translate_prompt(source_lang) if mode == "translate"
              else PROOFREAD_PROMPT)
    total = len(entries)
    for start in range(0, total, batch_size):
        batch = entries[start:start + batch_size]
        lines = [e["text"].replace("\n", " / ") for e in batch]
        user = "Translate/proofread these subtitle lines:\n" + "\n".join(
            f"{i + 1}. {t}" for i, t in enumerate(lines))
        for attempt in range(3):
            try:
                reply = grok_chat(api_key, model, [
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ])
                results = extract_json_array(reply)
                if len(results) != len(batch):
                    raise ValueError(
                        f"Expected {len(batch)} lines, got {len(results)}")
                for e, r in zip(batch, results):
                    e["text"] = r.strip()
                break
            except Exception as exc:
                if attempt == 2:
                    raise
                print(f"  retry {attempt + 1}/3 after error: {exc}",
                      file=sys.stderr)
                time.sleep(2 ** attempt)
        print(f"  {min(start + batch_size, total)}/{total} lines done",
              file=sys.stderr)
    return entries


def main():
    ap = argparse.ArgumentParser(
        description="Translate / proofread SRT subtitles with Grok.")
    ap.add_argument("input", help="Input .srt file")
    ap.add_argument("-o", "--output", help="Output .srt file "
                    "(default: <input>.zh.srt or <input>.fixed.srt)")
    ap.add_argument("--mode", choices=["translate", "proofread"],
                    default="translate",
                    help="translate: into Chinese; proofread: fix Chinese "
                    "subtitles (default: translate)")
    ap.add_argument("--source-lang", default="en",
                    help="Source language code: en, ja, ko, ... "
                    "(default: en)")
    ap.add_argument("--model", default=DEFAULT_MODEL,
                    help=f"Grok model (default: {DEFAULT_MODEL})")
    ap.add_argument("--api-key", default=os.environ.get("GROK_API_KEY"),
                    help="xAI API key (or set GROK_API_KEY)")
    ap.add_argument("--batch-size", type=int, default=BATCH_SIZE,
                    help=f"Lines per API call (default: {BATCH_SIZE})")
    args = ap.parse_args()

    if not args.api_key:
        ap.error("No API key: pass --api-key or set GROK_API_KEY "
                 "(get one at https://console.x.ai/)")

    with open(args.input, encoding="utf-8-sig") as f:
        entries = parse_srt(f.read())
    print(f"Loaded {len(entries)} subtitle entries from {args.input}",
          file=sys.stderr)

    entries = process_entries(entries, args.api_key, args.model,
                              args.mode, args.source_lang, args.batch_size)

    if not args.output:
        base = os.path.splitext(args.input)[0]
        suffix = ".zh.srt" if args.mode == "translate" else ".fixed.srt"
        args.output = base + suffix
    with open(args.output, "w", encoding="utf-8") as f:
        f.write(render_srt(entries))
    print(f"Wrote {args.output}", file=sys.stderr)


if __name__ == "__main__":
    main()
