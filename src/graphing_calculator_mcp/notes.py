"""Turn Markdown notes into a program with a menu and pages, in TI-BASIC or Python."""

import json
import re
import textwrap
import unicodedata
from string import ascii_uppercase, digits

from .basic import encode
from .devices import Device

REPLACE = {
    '"': "'", "“": "'", "”": "'", "‘": "'", "’": "'", "–": "-", "—": "-", "−": "-", "•": "-",
    "→": ">", "⇒": ">", "←": "<", "×": "*", "·": "*", "÷": "/", "≈": "approx ", "∞": "inf", "√": "sqrt",
    "∫": "int ", "∑": "sum ", "±": "+/-", "…": "...", "\t": " ", "\u00a0": " ", "₀": "0", "~": "-",
}  # fmt: skip
SEQUENCES = {"<->": "<>", "->": ">", "=>": ">", "<=": "≤", ">=": "≥", "!=": "≠"}
ASCII = {
    "“": '"', "”": '"', "‘": "'", "’": "'", "–": "-", "—": "-", "−": "-", "•": "-", "→": "->", "⇒": "=>",
    "←": "<-", "×": "*", "·": "*", "÷": "/", "≈": "~", "∞": "inf", "√": "sqrt", "∫": "int ", "∑": "sum ",
    "±": "+-", "…": "...", "\t": " ", "\u00a0": " ", "≤": "<=", "≥": ">=", "≠": "!=", "°": " deg",
    "α": "alpha", "β": "beta", "γ": "gamma", "δ": "delta", "Δ": "Delta", "ε": "epsilon", "θ": "theta",
    "λ": "lambda", "μ": "mu", "π": "pi", "ρ": "rho", "σ": "sigma", "Σ": "Sigma", "φ": "phi", "ω": "omega", "Ω": "Ohm",
}  # fmt: skip
PLAIN_POWER = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁽⁾ⁿⁱˣ", "0123456789+-()nix")
SUPERSCRIPTS = re.compile("[⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁽⁾ⁿⁱˣ]+")
LABEL_CHARS = ascii_uppercase + digits
MENU_SIZE = 7


def _power(match: re.Match) -> str:
    """Write a run of superscripts as one power: xⁿ⁻¹ is x^(n-1), not x^n^-1."""
    plain = match[0].translate(PLAIN_POWER)
    return "^" + (plain if len(plain) == 1 else f"({plain})")


def _encodes(char: str, device: Device) -> bool:
    try:
        encode('"' + char, device)
        return True
    except ValueError:
        return False


def clean(text: str, device: Device) -> tuple[str, set[str]]:
    """Make text displayable. Returns it with the characters that had to become '?'."""
    text = unicodedata.normalize("NFC", text)
    if device.basic:
        replace = REPLACE
        # TI has real characters for these two; any other superscript would lose its meaning.
        text = SUPERSCRIPTS.sub(lambda m: m[0] if m[0] in ("²", "³") else _power(m), text)
        for old, new in SEQUENCES.items():
            text = text.replace(old, new)
    else:
        replace = ASCII
        text = SUPERSCRIPTS.sub(_power, text)
    known: dict[str, str] = {"\n": "\n"}
    lost: set[str] = set()
    for char in set(text) - {"\n"}:
        new = replace.get(char, char)
        if not (_encodes(new, device) if device.basic and len(new) == 1 else new.isascii()):
            new = unicodedata.normalize("NFKD", new).encode("ascii", "ignore").decode()
            if device.basic and not _encodes(new, device):
                new = new.upper()  # the TI-83 has no lowercase letters
            if not new:
                new = "?"
                lost.add(char)
        known[char] = new if not device.basic or _encodes(new, device) else new.upper()
    return re.sub("(?i)(approx) +", r"\1 ", "".join(known[c] for c in text)), lost


def _strip_markdown(line: str) -> str:
    line = re.sub(r"(\*\*|__|`)(.+?)\1", r"\2", line)
    return re.sub(r"^(\s*)[*+] ", r"\1- ", line)


def parse(markdown: str) -> list[tuple[str, str]]:
    """Split Markdown into (heading, body) sections."""
    sections: list[tuple[str, list[str]]] = []
    for line in markdown.strip().splitlines():
        if heading := re.match(r"#{1,6}\s+(.+?)\s*#*$", line):
            sections.append((_strip_markdown(heading[1]), []))
        else:
            if not sections:
                sections.append(("Notes", []))
            sections[-1][1].append(_strip_markdown(line.rstrip()))
    return [(title, body) for title, lines in sections if (body := "\n".join(lines).strip("\n"))]


def paginate(body: str, device: Device) -> list[list[str]]:
    lines: list[str] = []
    for raw in body.split("\n"):
        indent = "  " if raw.startswith("- ") else ""
        lines += textwrap.wrap(raw, device.cols, subsequent_indent=indent, break_on_hyphens=False) or [""]
    # The bottom row holds the page number.
    size = device.rows - 1
    pages = [lines[i : i + size] for i in range(0, len(lines), size)]
    return [p for p in pages if any(p)]


def _layout(title: str, markdown: str, device: Device) -> tuple[str, list[tuple[str, list[list[str]]]], set[str]]:
    title, lost = clean(title, device)
    sections = []
    for heading, body in parse(markdown):
        heading, lost_a = clean(heading, device)
        body, lost_b = clean(body, device)
        lost |= lost_a | lost_b
        if pages := paginate(body, device):
            sections.append((heading, pages))
    if not sections:
        raise ValueError("There is no text under any heading.")
    return title, sections, lost


def build(title: str, markdown: str, device: Device) -> tuple[str, dict]:
    """Return source for a notes reader in the calculator's first language, and a summary of what is in it."""
    title, sections, lost = _layout(title, markdown, device)
    source = (_basic if device.basic else _python)(title, sections, device)
    return source, {
        "sections": [{"title": h, "pages": len(p)} for h, p in sections],
        "unsupported_characters": sorted(lost),
        "preview": sections[0][1][0],
    }


READER = """
def show(pages):
    i = 0
    while 0 <= i < len(pages):
        print("\\n" * {rows})
        print(pages[i])
        k = input(str(i + 1) + "/" + str(len(pages)) + " b q >")
        if k == "q":
            return
        i += -1 if k == "b" else 1


def menu():
    top = 0
    while True:
        print(T)
        for i in range(top, min(top + {size}, len(S))):
            print(str(i + 1) + " " + S[i][0])
        k = input("No. or q >")
        if k == "q":
            return
        if k.isdigit() and 0 < int(k) <= len(S):
            show(S[int(k) - 1][1])
        else:
            top = top + {size} if top + {size} < len(S) else 0


menu()
"""


def _python(title: str, sections: list, device: Device) -> str:
    """A reader that uses only print and input, so it runs on every calculator with Python."""
    out = ["T = " + json.dumps(title[: device.cols]), "S = ["]
    for heading, pages in sections:
        out.append("(" + json.dumps(heading[: device.cols - 3]) + ", [")
        for page in pages:
            # Join short lines, but stay well inside the shortest editor limit (127 characters).
            chunk = ""
            for i, line in enumerate(page):
                piece = line + ("\n" if i < len(page) - 1 else "")
                if chunk and len(json.dumps(chunk + piece)) > 100:
                    out.append(json.dumps(chunk))
                    chunk = ""
                chunk += piece
            out.append(json.dumps(chunk) + ",")
        out.append("]),")
    out.append("]")
    return "\n".join(out) + "\n" + READER.format(rows=device.rows, size=device.rows - 2)


def _basic(title: str, sections: list, device: Device) -> str:
    names = (a + b for a in ascii_uppercase for b in LABEL_CHARS)
    try:
        quit_label = next(names)
        # Six sections per menu, leaving the seventh slot for More or Quit.
        groups = [sections[i : i + MENU_SIZE - 1] for i in range(0, len(sections), MENU_SIZE - 1)]
        menus = [next(names) for _ in groups]
        labels = [[[next(names) for _ in pages] for _, pages in group] for group in groups]
    except StopIteration:
        raise ValueError("Too many pages for one program; split the notes into several.") from None

    out: list[str] = []
    for g, group in enumerate(groups):
        last = g == len(groups) - 1
        options = [(h[: device.cols - 2], labels[g][s][0]) for s, (h, _) in enumerate(group)]
        options.append(("QUIT", quit_label) if last else ("MORE", menus[g + 1]))
        out.append(f"Lbl {menus[g]}")
        out.append(f'Menu("{title[: device.cols]}",' + ",".join(f'"{t}",{lb}' for t, lb in options) + ")")
        for s, (_, pages) in enumerate(group):
            own = labels[g][s]
            for p, page in enumerate(pages):
                out += [f"Lbl {own[p]}", "ClrHome"]
                out += [f'Output({r},1,"{text}")' for r, text in enumerate(page, 1) if text]
                out.append(f'Output({device.rows},1,"{p + 1}/{len(pages)}")')
                out += ["Repeat K", "getKey→K", "End"]
                # Left or up goes back, CLEAR returns to the menu, anything else goes on.
                out += ["If K=24 or K=25", f"Goto {own[p - 1] if p else menus[g]}"]
                out += ["If K=45", f"Goto {menus[g]}"]
                out.append(f"Goto {own[p + 1] if p + 1 < len(pages) else menus[g]}")
    out += [f"Lbl {quit_label}", "ClrHome"]
    return "\n".join(out)
