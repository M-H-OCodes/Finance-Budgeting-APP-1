"""Check every text/background colour pair in tokens.css against WCAG AA (E6).

Run:  python tools/check_contrast.py
WCAG contrast ratio = (L1 + 0.05) / (L2 + 0.05), where L is the "relative
luminance" of the lighter (L1) and darker (L2) colour. AA needs 4.5 for
normal text. The script exits with an error if any pair fails.
"""
import re
import sys
from pathlib import Path

PAIRS = [("--text", "--bg"), ("--text", "--surface"), ("--muted", "--bg"), ("--muted", "--surface"),
         ("--muted", "--surface-2"), ("--accent", "--surface"), ("--accent", "--accent-soft"),
         ("--on-accent", "--accent"), ("--ok", "--ok-soft"), ("--warning", "--warning-soft"),
         ("--danger", "--danger-soft"), ("--info", "--info-soft"), ("--income", "--surface"),
         ("--danger", "--surface"), ("--text", "--warning-soft"), ("--text", "--danger-soft")]


def luminance(hex_colour: str) -> float:
    """Relative luminance from the WCAG 2 formula."""
    channels = [int(hex_colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    linear = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def ratio(a: str, b: str) -> float:
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def tokens(block: str) -> dict[str, str]:
    return dict(re.findall(r"(--[\w-]+):\s*(#[0-9A-Fa-f]{6})", block))


def main() -> int:
    css = (Path(__file__).resolve().parent.parent / "static/css/tokens.css").read_text()
    light = tokens(css.split(':root[data-theme="dark"]')[0])
    dark = {**light, **tokens(css.split(':root[data-theme="dark"]')[1].split("@media")[0])}
    failures = 0
    for name, theme in (("light", light), ("dark", dark)):
        print(f"\n{name.upper()} THEME")
        for fg, bg in PAIRS:
            r = ratio(theme[fg], theme[bg])
            ok = r >= 4.5
            failures += not ok
            print(f"  {'PASS' if ok else 'FAIL'}  {r:5.2f}:1  {fg} on {bg}")
    print(f"\n{'All pairs meet WCAG AA.' if not failures else f'{failures} pair(s) fail.'}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
