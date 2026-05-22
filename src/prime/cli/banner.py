from __future__ import annotations

from pathlib import Path

from rich.console import Console
from rich.text import Text

console = Console()

_MARKER = Path.home() / ".config" / "prime" / "banner_shown"

PRIME_ASCII = r"""
██████╗ ██████╗ ██╗███╗   ███╗███████╗
██╔══██╗██╔══██╗██║████╗ ████║██╔════╝
██████╔╝██████╔╝██║██╔████╔██║█████╗  
██╔═══╝ ██╔══██╗██║██║╚██╔╝██║██╔══╝  
██║     ██║  ██║██║██║ ╚═╝ ██║███████╗
╚═╝     ╚═╝  ╚═╝╚═╝╚═╝     ╚═╝╚══════╝
""".strip("\n")


def _hex_to_rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def _lerp(a: int, b: int, t: float) -> int:
    return int(a + (b - a) * t)


def _gradient_text(s: str, start_hex: str, end_hex: str) -> Text:
    start = _hex_to_rgb(start_hex)
    end = _hex_to_rgb(end_hex)

    # Color only non-newline characters so the gradient spans visible glyphs.
    visible_chars = [ch for ch in s if ch != "\n"]
    n = max(len(visible_chars), 1)

    out = Text()
    idx = 0

    for ch in s:
        if ch == "\n":
            out.append("\n")
            continue

        t = idx / (n - 1) if n > 1 else 0.0
        r = _lerp(start[0], end[0], t)
        g = _lerp(start[1], end[1], t)
        b = _lerp(start[2], end[2], t)

        out.append(ch, style=f"rgb({r},{g},{b})")
        idx += 1

    return out


def print_banner(force: bool = False) -> None:
    """Print the banner on first run only (or always when force=True)."""
    if not force and _MARKER.exists():
        return
    banner = _gradient_text(PRIME_ASCII, "#9b5cff", "#ff4fd8")
    console.print(banner)
    console.print(
        "[bold green]✔ Ready.[/bold green] "
        "[dim]Offline · SEBI-safe · Deterministic[/dim]\n"
    )
    # Mark as shown
    _MARKER.parent.mkdir(parents=True, exist_ok=True)
    _MARKER.touch()
