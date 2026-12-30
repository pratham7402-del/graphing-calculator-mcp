import re

import pytest
from tivars.types import TIEntry, TIProgram

from graphing_calculator_mcp import files, notes
from graphing_calculator_mcp.basic import check_name, compile_basic
from graphing_calculator_mcp.devices import DEVICES

CE, OLD = DEVICES["ti-84-plus-ce"], DEVICES["ti-84-plus"]


def errors(source, device=CE):
    return " | ".join(compile_basic(source, device)[1].errors)


def text(source, device=CE):
    data, report = compile_basic(source, device)
    assert not report.errors, report.errors
    return TIProgram.decode(data)


QUAD = """
ClrHome
Prompt A,B,C
B^2-4*A*C -> D
If D < 0
Then
  Disp "NO REAL ROOTS"
Else
  Disp (-B+sqrt(D))/(2A)
  Disp (-B-sqrt(D))/(2A)
End
"""


def test_good_program_is_normalised():
    assert text(QUAD).split("\n") == [
        "ClrHome", "Prompt A,B,C", "B^2-4*A*C→D", "If D<0", "Then", 'Disp "NO REAL ROOTS"', "Else",
        "Disp (⁻B+√(D))/(2A)", "Disp (⁻B-√(D))/(2A)", "End",
    ]  # fmt: skip


@pytest.mark.parametrize(
    "source, expected",
    [
        ("Dsip 5", "'Dsip'"),
        ("DISP 5", "'DISP' is not a command"),
        ("Goto A", "label 'A' does not exist"),
        ("Lbl ABC", "1-2 capital"),
        ("Lbl A\nLbl A", "already defined"),
        ("For(I,1,5)\nDisp I", "never closed"),
        ("Disp 1\nThen\nEnd", "straight after an If"),
        ("Else", "without a matching Then"),
        ('Disp "A→B"', "ends the string"),
        ("Output(11,1,5)", "row 11"),
        ("Output(1,27,5)", "column 27"),
        ('Menu("T","A",Z)', "'Z' does not exist"),
        ('Lbl A\nMenu("T"' + ',"X",A' * 8 + ")", "at most 7"),
        ("Disp 1\nDisp ☃", "line 2"),
        ("", "empty"),
    ],
)
def test_errors(source, expected):
    assert expected in errors(source)


@pytest.mark.parametrize(
    "source",
    ['"HELLO→Str1', '"HELLO"→Str1', "prgmABC", "Lbl A\nGoto A", 'Disp "a: b (c), d"', "π→X", "{1,⁻2}→L₁",
     "If X=1:Then:Disp X:End", "While X>2 and Y<3\nX-1→X\nEnd", "ʟDATA(1)→X", 'Input "X=",X'],
)  # fmt: skip
def test_valid_code_is_not_flagged(source):
    assert not errors(source)


def test_minus_signs():
    assert text("5-3→X") == "5-3→X"
    assert text("(X)-1→Y") == "(X)-1→Y"
    assert text("X--1→Y") == "X-⁻1→Y"
    assert text("max(-1,-2)→X") == "max(⁻1,⁻2)→X"
    assert "multiplies" in compile_basic("X⁻1→Y", CE)[1].warnings[0]


@pytest.mark.parametrize(
    "source, expected",
    [
        ("1E5→X", "1ᴇ5→X"),
        ("1E-5→X", "1ᴇ⁻5→X"),
        ("Y1(3)→X", "Y₁(3)→X"),
        ("e^(X)→Y", "𝑒^(X)→Y"),
        ('"sin(X)"→Y1', '"sin(X)"→Y₁'),
        ("Lbl Y1\nGoto Y1", "Lbl Y1\nGoto Y1"),
        ("prgmA5E3", "prgmA5E3"),
        ('Disp "Y1 1E5"', 'Disp "Y1 1E5"'),
    ],
)
def test_plain_spellings(source, expected):
    assert text(source) == expected


def test_function_strings_hold_function_tokens():
    assert b"\xc2" in compile_basic('"sin(X)"→Y1', CE)[0]


def test_model_limits():
    assert not errors("Output(10,26,5)")
    assert "row 10" in errors("Output(10,16,5)", OLD)
    assert "Wait" in errors("Wait 1", OLD)
    assert not errors("Wait 1")


def test_ti83_has_no_lowercase():
    ti83 = DEVICES["ti-83"]
    assert "no lowercase" in errors('Disp "Hello"', ti83) and not errors('Disp "HELLO"', ti83)
    assert notes.clean("Hello ≈ x²", ti83) == ("HELLO APPROX X²", set())


def test_names():
    assert check_name("quad") == "QUAD"
    for bad in ("", "1AB", "TOOLONGNAME", "A B", "../X"):
        with pytest.raises(ValueError):
            check_name(bad)


NOTES = """
# Derivatives
**Power rule**: d/dx x^n = n*x^(n-1). “Quoted” → arrow, π ≈ 3.14159
- a long bullet point that certainly needs to wrap on to another line
""" + "".join(f"\n## Topic {i}\nBody of topic {i}\n" + "word " * 120 for i in range(8))


@pytest.mark.parametrize("device", [d for d in DEVICES.values() if d.basic], ids=lambda d: d.label)
def test_notes_fit_and_link(device):
    source, info = notes.build("Calculus", NOTES, device)
    data, report = compile_basic(source, device)
    assert (report.errors, report.warnings, report.fixes) == ([], [], [])
    # What the calculator shows must be exactly what was laid out.
    shown = TIProgram.decode(data).replace("\\'", "'")
    assert re.findall(r'Output\((\d+),1,"(.*?)"\)', shown) == re.findall(r'Output\((\d+),1,"(.*?)"\)', source)
    for row, line in re.findall(r'Output\((\d+),1,"(.*?)"\)', shown):
        assert 1 <= int(row) <= device.rows and 1 <= len(line) <= device.cols
    assert len(info["sections"]) == 9 and shown.count("Menu(") == 2


def test_clean_reports_lost_characters():
    assert notes.clean('"a" → b ☃', CE) == ("'a' > b ?", {"☃"})
    assert notes.clean("x² ≥ 2", CE) == ("x² ≥ 2", set())
    with pytest.raises(ValueError):
        notes.build("T", " ", CE)


@pytest.mark.parametrize(
    "source", ["STOP", "CLRHOME", "PAUSE", "END", 'OUTPUT(1,1,"HI")', 'DISP"HI"', "IF X=1", "DSIP 5"]
)
def test_commands_in_capitals_are_errors(source):
    assert "is not a command" in errors(source)


@pytest.mark.parametrize(
    "source", ["ʟDATA + 1->X", "ʟDATA -> ʟOUT", "prgmABC : Disp 1", "ABC = 1", "ʟEND -> X", "I F->X", "Lbl IF"]
)
def test_names_in_capitals_are_fine(source):
    assert not errors(source)


def test_output_past_the_edge_is_a_warning():
    assert "next row" in compile_basic('Output(1,20,"HELLO WORLD LONG TEXT")', CE)[1].warnings[0]


@pytest.mark.parametrize(
    "before, after",
    [
        ("½ m v²", "(1/2) m v²"), ("1¾", "1+(3/4)"), ("eᵏᵗ", "e^(kt)"), ("xᵃ", "x^a"), ("x −> y", "x > y"),
        ("a –> b", "a > b"), ("café", "café"), ("A \\ B", "A \\ B"), ("10²³", "10^(23)"),
    ],
)  # fmt: skip
def test_notes_keep_the_maths(before, after):
    assert notes.clean(before, CE) == (after, set())


def test_notes_report_what_they_cannot_show():
    assert notes.clean("x ≮ 3", CE) == ("x ? 3", {"≮"})
    text, lost = notes.clean("5% a_b #1 | \\", DEVICES["ti-83"])
    assert lost == {"%", "_", "#", "|", "\\"} and text == "5? A?B ?1 ? ?"


def test_notes_markdown():
    assert notes.parse("x**2 + y**2 is **bold** and __too__")[0][1] == "x**2 + y**2 is bold and too"
    assert notes.parse("# E = mc^2\n# Group\n## Ohm: V=IR\n```\n# comment\n```") == [
        ("E = mc^2", "E = mc^2"), ("Ohm: V=IR", "# comment"),
    ]  # fmt: skip


def test_notes_show_a_backslash():
    source, _ = notes.build("T", "# A\nx \\ y", CE)
    assert 'x \\ y"' in text(source)


def test_tiny_numbers_and_damaged_files(tmp_path, monkeypatch):
    monkeypatch.setenv("CALCULATOR_OUTPUT_DIR", str(tmp_path))
    path = files.write_list("L1", [1e-150, 2], CE, False)
    good = files.read(str(path))
    assert good["content"] == "[0, 2]" and "warnings" not in good
    path.write_bytes(path.read_bytes()[:-1] + b"\x7f")
    assert "damaged" in files.read(str(path))["warnings"][0]


def test_powers_keep_their_meaning():
    assert notes.clean("x² x³ x⁻¹ x⁴ xⁿ⁻¹", CE)[0] == "x² x³ x^(-1) x^4 x^(n-1)"


def test_files_round_trip():
    data, _ = compile_basic(QUAD, CE)
    path = files.write_program("QUAD", data, CE, False, False)
    entry = TIEntry.open(str(path))
    assert bytes(entry.data) == data and entry.name == "QUAD"
    assert files.read(str(path))["content"] == TIProgram.decode(data)
    with pytest.raises(ValueError, match="already exists"):
        files.write_program("QUAD", data, CE, False, False)
    files.write_program("QUAD", data, CE, False, True)


@pytest.mark.parametrize("device", [d for d in DEVICES.values() if d.basic], ids=lambda d: d.label)
def test_file_header_matches_model(device):
    data, report = compile_basic("Disp 1", device)
    assert not report.errors
    path = files.write_program("A", data, device, False, True)
    raw = path.read_bytes()
    old = device.label.startswith("TI-83 /")
    assert path.suffix == (".83p" if old else ".8xp")
    assert raw.startswith(b"**TI83**" if old else b"**TI83F*")
    # Independent of tivars: the last two bytes are the sum of everything after the 55-byte header.
    assert int.from_bytes(raw[-2:], "little") == sum(raw[55:-2]) & 0xFFFF
    assert files.read(str(path))["content"] == "Disp 1"


def test_lists():
    for name in ("L1", "DATA"):
        path = files.write_list(name, [1, 2.5, -3e-5], CE, False)
        assert [float(x) for x in TIEntry.open(str(path)).list()] == [1, 2.5, -3e-5]
    for bad in ([], [float("nan")], [1e100], [1] * 1000):
        with pytest.raises(ValueError):
            files.write_list("L2", bad, CE, False)
