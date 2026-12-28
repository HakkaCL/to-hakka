"""Command-line interface for `to-hakka`."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence

import to_hakka

_IPA_STYLES = {
    "ipa": "class",
    "ipa-value": "value",
    "ipa-chao": "chao",
}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="to-hakka",
        description="Convert Chinese text to Standard Huiyang Hakka (H++ / Ruby / IPA).",
    )
    parser.add_argument("--version", action="version", version=f"to-hakka {to_hakka.__version__}")
    parser.add_argument(
        "text",
        nargs="?",
        default=None,
        help="Input Chinese text (Traditional or Simplified)",
    )
    parser.add_argument("--stdin", action="store_true", help="Read input text from stdin")
    parser.add_argument("--inline", action="store_true", help="Annotate characters inline")
    parser.add_argument(
        "--format",
        choices=("hpp", "toneless", "ruby", "ipa", "ipa-value", "ipa-chao"),
        default="hpp",
        help="Output phonetic format (default: hpp)",
    )
    parser.add_argument("--nl-fuzzy", action="store_true", help="Fold leading n- (not ng-) to l-")
    parser.add_argument("--narrow", action="store_true", help="Use narrow IPA transcription")
    parser.add_argument(
        "--tokens",
        action="store_true",
        help="With --json, output segmented word/char tokens with provenance source",
    )
    parser.add_argument("--json", action="store_true", help="Output JSON token list")
    return parser


def _render_text(
    text: str,
    *,
    fmt: str,
    inline: bool,
    nl_fuzzy: bool,
    narrow: bool,
) -> str:
    if fmt == "hpp":
        return (
            to_hakka.get_hakka_text(text, nl_fuzzy=nl_fuzzy)
            if inline
            else to_hakka.get_hakka(text, nl_fuzzy=nl_fuzzy)
        )
    if fmt == "toneless":
        if inline:
            parts: list[str] = []
            for ch, pr in to_hakka.get_hakka_list(text, nl_fuzzy=nl_fuzzy):
                parts.append(f"{ch}({to_hakka.strip_tone(pr)})" if pr is not None else ch)
            return "".join(parts)
        return to_hakka.get_hakka(text, nl_fuzzy=nl_fuzzy, toneless=True)
    if fmt == "ruby":
        return to_hakka.get_ruby_html(text, nl_fuzzy=nl_fuzzy)
    style = _IPA_STYLES[fmt]
    return (
        to_hakka.get_ipa_text(text, tone_style=style, narrow=narrow, nl_fuzzy=nl_fuzzy)
        if inline
        else to_hakka.get_ipa(text, tone_style=style, narrow=narrow, nl_fuzzy=nl_fuzzy)
    )


def _render_json(
    text: str,
    *,
    fmt: str,
    nl_fuzzy: bool,
    narrow: bool,
    tokens: bool,
) -> str:
    if tokens:
        rows = [
            {"text": tok.text, "prons": list(tok.prons), "source": tok.source}
            for tok in to_hakka.get_hakka_tokens(text, nl_fuzzy=nl_fuzzy)
        ]
        return json.dumps(rows, ensure_ascii=False, indent=2)
    if fmt == "hpp":
        pairs = to_hakka.get_hakka_list(text, nl_fuzzy=nl_fuzzy)
    elif fmt == "toneless":
        pairs = [
            (ch, to_hakka.strip_tone(pr) if pr is not None else None)
            for ch, pr in to_hakka.get_hakka_list(text, nl_fuzzy=nl_fuzzy)
        ]
    elif fmt == "ruby":
        pairs = to_hakka.get_hakka_list(text, nl_fuzzy=nl_fuzzy)
    else:
        style = _IPA_STYLES[fmt]
        pairs = to_hakka.get_ipa_list(text, tone_style=style, narrow=narrow, nl_fuzzy=nl_fuzzy)
    return json.dumps(
        [{"char": ch, "pron": pr} for ch, pr in pairs],
        ensure_ascii=False,
        indent=2,
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.text is None and not args.stdin:
        parser.error("the following arguments are required: text")

    if args.stdin:
        raw = sys.stdin.read()
        if args.json:
            text = raw.removesuffix("\n").removesuffix("\r")
            print(
                _render_json(
                    text,
                    fmt=args.format,
                    nl_fuzzy=args.nl_fuzzy,
                    narrow=args.narrow,
                    tokens=args.tokens,
                )
            )
            return 0
        for line in raw.splitlines():
            print(
                _render_text(
                    line,
                    fmt=args.format,
                    inline=args.inline,
                    nl_fuzzy=args.nl_fuzzy,
                    narrow=args.narrow,
                )
            )
        return 0

    text = args.text
    if args.json:
        print(
            _render_json(
                text,
                fmt=args.format,
                nl_fuzzy=args.nl_fuzzy,
                narrow=args.narrow,
                tokens=args.tokens,
            )
        )
        return 0

    print(
        _render_text(
            text,
            fmt=args.format,
            inline=args.inline,
            nl_fuzzy=args.nl_fuzzy,
            narrow=args.narrow,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
