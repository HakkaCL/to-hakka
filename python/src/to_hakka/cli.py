"""Command-line interface for `to-hakka`."""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence

import to_hakka


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="to-hakka",
        description="Convert Chinese text to Standard Huiyang Hakka (H++ / IPA).",
    )
    parser.add_argument("--version", action="version", version=f"to-hakka {to_hakka.__version__}")
    parser.add_argument("text", help="Input Chinese text (Traditional or Simplified)")
    parser.add_argument("--inline", action="store_true", help="Annotate characters inline")
    parser.add_argument(
        "--format",
        choices=("hpp", "hps", "ipa", "ipa-value", "ipa-chao"),
        default="hpp",
        help="Output phonetic format (default: hpp)",
    )
    parser.add_argument("--json", action="store_true", help="Output JSON token list")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.json:
        if args.format in ("hpp", "hps"):
            pairs = to_hakka.get_hakka_list(args.text)
        else:
            style = {"ipa": "class", "ipa-value": "value", "ipa-chao": "chao"}[args.format]
            pairs = to_hakka.get_ipa_list(args.text, tone_style=style)
        print(
            json.dumps(
                [{"char": ch, "pron": pr} for ch, pr in pairs],
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0

    if args.format in ("hpp", "hps"):
        out = to_hakka.get_hakka_text(args.text) if args.inline else to_hakka.get_hakka(args.text)
    else:
        style = {"ipa": "class", "ipa-value": "value", "ipa-chao": "chao"}[args.format]
        out = (
            to_hakka.get_ipa_text(args.text, tone_style=style)
            if args.inline
            else to_hakka.get_ipa(args.text, tone_style=style)
        )
    print(out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
