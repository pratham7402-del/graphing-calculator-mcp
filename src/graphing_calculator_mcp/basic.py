"""Compile TI-BASIC, catching mistakes the tokenizer encodes without complaint.

The tokenizer turns a typo such as `Dsip 5` into five loose letters and reports
success; the user only finds out on the calculator. Everything here works on the
token stream, so it sees exactly what the calculator will see.
"""

import re
from dataclasses import dataclass
from functools import lru_cache

from tivars.tokenizer import decode
from tivars.types import TIProgram

from .devices import DEVICES, Device
from .report import Report

STO, QUOTE, SPACE, COLON, NEWLINE = b"\x04", b"\x2a", b"\x29", b"\x3e", b"\x3f"
MINUS, NEGATE, COMMA = b"\x71", b"\xb0", b"\x2b"
IF, THEN, ELSE, WHILE, REPEAT, FOR, END = (bytes([b]) for b in range(0xCE, 0xD5))
LBL, GOTO, PRGM, SMALL_L = b"\xd6", b"\xd7", b"\x5f", b"\xeb"
OUTPUT, MENU, DISP = b"\xe0", b"\xe6", b"\xde"

NAME = re.compile(r"[A-Zθ][A-Z0-9θ]{0,7}")
OPERATORS = set("+-*/^=<>≤≥≠,({[") | {"⁻", "ᴇ"}

# tivars 1.1.1 decodes the pi token but leaves "π" out of its lookup tables.
for _device in DEVICES.values():
    if _device.basic:
        _trie = _device.basic.tokens.tries["en"]
        if "π" not in _trie.children:
            _node = _trie.children["π"] = type(_trie)()
            _node.token = _device.basic.tokens[b"\xac"]

# Plain spellings that would compile to something else, e.g. Y1 to Y*1. Names come first so they are left alone.
SPELLINGS = re.compile(
    r"(?P<name>(?:prgm|Lbl |Goto |ʟ)\w+)"
    r"|(?<![A-Za-z{|])Y(?P<y>\d)(?!\d)"
    r"|(?<=\d)(?P<e>E)(?=[-~⁻−]?\d)"
    r"|(?<![A-Za-z\[])(?P<exp>e\^)"
    r"|(?P<minus>−)"
)
FUNCTION_STRING = re.compile(r'\s*"[^"]*"?\s*(?:→|->)\s*(?:Y\d|Y[₀-₉]|\{Y\d\})\s*')


@dataclass
class Tok:
    bits: bytes
    text: str
    line: int
    quoted: bool


def check_name(name: str) -> str:
    name = name.strip().upper()
    if not NAME.fullmatch(name):
        raise ValueError(f"'{name}' is not a valid program name: use 1-8 letters or digits, starting with a letter.")
    return name


def encode(source: str, device: Device, mode: str | None = None) -> bytes:
    return TIProgram.encode(source, model=device.basic, lang="en", mode=mode)


def shown(token) -> str:
    """The characters a token puts on screen."""
    return "'" if token.bits == b"\xae" else token.langs["en"].display


def _respell(line: str, number: int, report: Report) -> str:
    def swap(m: re.Match) -> str:
        if m["name"]:
            return m[0]
        if m["minus"]:
            return "-"
        new = "Y" + "₀₁₂₃₄₅₆₇₈₉"[int(m["y"])] if m["y"] else "ᴇ" if m["e"] else "𝑒^"
        report.fixes.append(f"line {number}: read '{m[0]}' as '{new}'")
        return new

    if "Menu(" in line:
        return line
    if FUNCTION_STRING.fullmatch(line):
        return SPELLINGS.sub(swap, line)
    parts = line.split('"')
    parts[::2] = [SPELLINGS.sub(swap, part) for part in parts[::2]]
    return '"'.join(parts)


def tokens(data: bytes) -> list[Tok]:
    out, line, quoted = [], 1, False
    for token in decode(data)[0]:
        bits = bytes(token.bits)
        if bits == NEWLINE:
            quoted = False
        elif bits == STO:
            quoted = False
        out.append(Tok(bits, shown(token), line, quoted or bits == QUOTE))
        if bits == QUOTE:
            quoted = not quoted
        elif bits == NEWLINE:
            line += 1
    return out


def _statements(toks: list[Tok]) -> list[list[Tok]]:
    out: list[list[Tok]] = [[]]
    for t in toks:
        if t.bits == NEWLINE or (t.bits == COLON and not t.quoted):
            out.append([])
        else:
            out[-1].append(t)
    return [s for s in out if s]


def _args(stmt: list[Tok]) -> list[list[Tok]]:
    """Split a command's tokens into its top-level arguments."""
    args: list[list[Tok]] = [[]]
    depth = 0
    for t in stmt[1:]:
        if not t.quoted:
            if t.text.endswith(("(", "{", "[")):
                depth += 1
            elif t.text in (")", "}", "]"):
                if depth == 0:
                    break
                depth -= 1
            elif t.bits == COMMA and depth == 0:
                args.append([])
                continue
        args[-1].append(t)
    return args


def _text(toks: list[Tok]) -> str:
    return "".join(t.text for t in toks)


def _literal(arg: list[Tok]) -> str | None:
    """The contents of an argument that is just one quoted string."""
    if arg and arg[0].bits == QUOTE and all(t.quoted for t in arg):
        return _text([t for t in arg if t.bits != QUOTE])
    return None


@lru_cache
def _commands(device: Device) -> dict[str, str]:
    """Command names in capitals, with their real spelling: {"DISP": "Disp"}."""
    names = {shown(t).strip(" (") for t in device.basic.tokens.bytes.values()}
    return {n.upper(): n for n in names if len(n) > 1 and n.isascii() and n.isalpha() and n != n.upper()}


def _check_capitals(toks: list[Tok], device: Device, report: Report) -> None:
    """DISP, END and IF are loose letters to the calculator. Runs before spaces go, as they separate the words."""
    known = _commands(device)
    start, i = True, 0  # start: at the beginning of a statement
    while i < len(toks):
        t = toks[i]
        if t.bits in (PRGM, SMALL_L, LBL, GOTO):  # a name follows, and names may be any letters
            i += 1
            while i < len(toks) and toks[i].text.isalnum() and len(toks[i].text) == 1:
                i += 1
            start = False
            continue
        j = i
        while j < len(toks) and not toks[j].quoted and re.fullmatch("[A-Z]", toks[j].text):
            j += 1
        word = "".join(x.text for x in toks[i:j])
        spaced = j + 1 < len(toks) and toks[j].bits == SPACE
        after = toks[j + 1].text if spaced else ""
        if word in known and (len(word) > 2 or (start and spaced)):
            report.errors.append(f"line {t.line}: '{word}' is not a command (write '{known[word]}').")
        elif len(word) > 2 and start and spaced and (after.isalnum() or after == '"'):
            report.errors.append(f"line {t.line}: '{word}' is not a command on this model (check spelling).")
        if j > i:
            start, i = False, j
        else:
            start = t.bits == NEWLINE or (t.bits == COLON and not t.quoted) or (start and t.bits == SPACE)
            i += 1


def _strip_spaces(toks: list[Tok], report: Report) -> list[Tok]:
    """Spaces outside strings are syntax errors on the calculator, so indentation must go."""
    out, removed = [], 0
    for t in toks:
        if t.bits == SPACE and not t.quoted:
            removed += 1
            continue
        out.append(t)
    if removed:
        report.fixes.append(f"removed {removed} space(s) outside strings")
    return out


def _fix_negatives(toks: list[Tok], report: Report) -> None:
    prev: Tok | None = None
    for t in toks:
        if not t.quoted:
            fresh = (
                prev is None
                or prev.bits in (NEWLINE, COLON, STO)
                or prev.text in OPERATORS
                or prev.text.endswith(("(", " "))
            )
            if t.bits == MINUS and fresh:
                t.bits, t.text = NEGATE, "⁻"
                report.fixes.append(f"line {t.line}: changed '-' to the negative sign '⁻'")
            elif t.bits == NEGATE and not fresh:
                report.warnings.append(f"line {t.line}: '⁻' after a value multiplies; use '-' to subtract.")
        prev = t


def _check_words(stmts: list[list[Tok]], report: Report) -> None:
    for stmt in stmts:
        run, line = "", stmt[0].line
        for t in [*stmt, Tok(b"", "", line, False)]:
            if not t.quoted and len(t.text) == 1 and t.text.isascii() and t.text.isalpha():
                run += t.text
                continue
            if re.search("[a-z]", run):
                report.errors.append(f"line {line}: '{run}' is not a TI-BASIC command on this model (check spelling).")
            run = ""


def _check_strings(toks: list[Tok], report: Report) -> None:
    for t in toks:
        if t.bits != STO:
            continue
        line = [x for x in toks if x.line == t.line and x.bits != NEWLINE]
        before = sum(x.bits == QUOTE for x in line[: next(j for j, x in enumerate(line) if x is t)])
        after = sum(x.bits == QUOTE for x in line) - before
        if before % 2 and after:
            report.errors.append(f"line {t.line}: '→' inside a string ends the string; use '>' instead.")


def _check_labels(stmts: list[list[Tok]], report: Report) -> None:
    defined: dict[str, int] = {}
    used: list[tuple[str, int]] = []
    for s in stmts:
        head, line = s[0].bits, s[0].line
        if head in (LBL, GOTO):
            name = _text(s[1:])
            if not re.fullmatch(r"[A-Z0-9θ]{1,2}", name):
                report.errors.append(f"line {line}: label '{name}' must be 1-2 capital letters or digits.")
            elif head == GOTO:
                used.append((name, line))
            elif name in defined:
                report.errors.append(f"line {line}: label '{name}' is already defined on line {defined[name]}.")
            else:
                defined[name] = line
        elif head == MENU:
            args = _args(s)
            if len(args) < 3 or len(args) % 2 == 0:
                report.errors.append(f"line {line}: Menu( needs a title, then pairs of option text and label.")
                continue
            if len(args) > 15:
                report.errors.append(f"line {line}: Menu( allows at most 7 options, this has {(len(args) - 1) // 2}.")
            used += [(_text(a), line) for a in args[2::2]]
    for name, line in used:
        if name not in defined:
            report.errors.append(f"line {line}: label '{name}' does not exist.")


def _check_blocks(stmts: list[list[Tok]], report: Report) -> None:
    stack: list[tuple[str, int]] = []
    prev = b""
    for s in stmts:
        head, line = s[0].bits, s[0].line
        if head == THEN:
            if prev != IF:
                report.errors.append(f"line {line}: Then must come straight after an If line.")
            stack.append(("Then", line))
        elif head in (WHILE, REPEAT, FOR):
            stack.append((s[0].text.strip(" ("), line))
        elif head == ELSE and (not stack or stack[-1][0] != "Then"):
            report.errors.append(f"line {line}: Else without a matching Then.")
        elif head == END:
            if stack:
                stack.pop()
            else:
                report.warnings.append(f"line {line}: End without a block to close.")
        prev = head
    report.errors += [f"line {line}: {name} is never closed with End." for name, line in stack]


def _check_screen(stmts: list[list[Tok]], device: Device, report: Report) -> None:
    for s in stmts:
        line = s[0].line
        if s[0].bits == DISP:
            for arg in _args(s):
                text = _literal(arg)
                if text and len(text) > device.cols:
                    report.warnings.append(
                        f"line {line}: text is {len(text)} characters, the screen shows {device.cols}."
                    )
        elif s[0].bits == OUTPUT:
            args = _args(s)
            if len(args) != 3:
                report.errors.append(f"line {line}: Output( needs a row, a column and a value.")
                continue
            for arg, limit, what in ((args[0], device.rows, "row"), (args[1], device.cols, "column")):
                value = _text(arg)
                if value.isdigit() and not 1 <= int(value) <= limit:
                    report.errors.append(f"line {line}: Output( {what} {value} is outside 1-{limit}.")
            text, column = _literal(args[2]), _text(args[1])
            if text and column.isdigit() and int(column) + len(text) - 1 > device.cols:
                report.warnings.append(
                    f"line {line}: text runs past column {device.cols}, so the rest lands on the next row."
                )


def compile_basic(source: str, device: Device) -> tuple[bytes, Report]:
    """Return the token bytes and a report. The bytes are only safe to use if there are no errors."""
    report = Report()
    if device.basic is None:
        raise ValueError(f"{device.label} does not run TI-BASIC.")
    source = "\n".join(line.strip() for line in source.strip().splitlines())
    if not source:
        report.errors.append("the program is empty.")
        return b"", report
    raw = b""
    # Encode line by line so an unknown character is reported against its line.
    for number, line in enumerate(source.split("\n"), 1):
        try:
            line = _respell(line, number, report)
            # A string stored to a Y= function must hold real function tokens, not letters.
            mode = "max" if FUNCTION_STRING.fullmatch(line) else None
            raw += (NEWLINE if number > 1 else b"") + encode(line, device, mode)
        except ValueError as e:
            where = str(e).partition(": ")[2]
            hint = " It has no lowercase letters." if re.search("[a-z]", where[:2]) else ""
            report.errors.append(f"line {number}: the {device.label} cannot read this text: {where}.{hint}")
    if report.errors:
        return b"", report

    toks = tokens(raw)
    _check_capitals(toks, device, report)
    toks = _strip_spaces(toks, report)
    _fix_negatives(toks, report)
    stmts = _statements(toks)
    _check_words(stmts, report)
    _check_strings(toks, report)
    _check_labels(stmts, report)
    _check_blocks(stmts, report)
    _check_screen(stmts, device, report)
    data = b"".join(t.bits for t in toks)
    if len(data) > device.basic_max_bytes:
        report.errors.append(f"program is {len(data)} bytes; the limit for {device.label} is {device.basic_max_bytes}.")
    return data, report
