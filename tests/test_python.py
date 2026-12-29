import json
import shutil
import subprocess
from pathlib import Path

import pytest

from graphing_calculator_mcp import notes
from graphing_calculator_mcp.devices import DEVICES
from graphing_calculator_mcp.python import check_name, compile_python

CASIO, MONO, NUMWORKS = DEVICES["casio-fx-cg50"], DEVICES["casio-fx-9750giii"], DEVICES["numworks"]
TI, HP = DEVICES["ti-84-plus-ce-python"], DEVICES["hp-prime"]
PYTHON = [d for d in DEVICES.values() if d.python]
HERE = Path(__file__).parent


def errors(source, device=CASIO):
    return " | ".join(compile_python(source, device)[1].errors)


def warnings(source, device=CASIO):
    return " | ".join(compile_python(source, device)[1].warnings)


@pytest.mark.parametrize("device", PYTHON, ids=lambda d: d.label)
def test_plain_script_is_accepted_everywhere(device):
    source = "from math import *\nx = float(input('x='))\nprint('root', sqrt(x))\n"
    data, report = compile_python(source, device)
    assert data.decode() == source and not report.errors and not report.warnings


@pytest.mark.parametrize(
    "source, expected",
    [
        ("print(f'{1}')", "f-strings"),
        ("x: int = 1", "type hints"),
        ("if (n := 1): pass", "':='"),
        ("match 1:\n  case 1: pass", "match"),
        ("a = b @ c", "'@'"),
        ("async def f(): pass", "async"),
        ("def f(a, /): pass", "'/'"),
        ("import numpy", "no 'numpy' module"),
        ("from kandinsky import *", "no 'kandinsky' module"),
        ("from . import x", "relative"),
        ("x = 1\nprint('é')", "line 2: only plain ASCII"),
        ("def f(:", "line 1"),
        ("", "empty"),
        ("x = '" + "a" * 40_000 + "'", "under 30000"),
    ],
)
def test_errors(source, expected):
    assert expected in errors(source)


def test_warnings():
    assert "math.factorial" in warnings("import math\nmath.factorial(3)")
    assert "math.factorial" in warnings("import math as m\nm.factorial(3)")
    assert "random.shuffle" in warnings("from random import shuffle")
    assert "math.gcd" in warnings("from math import gcd") and not warnings("from math import gcd", NUMWORKS)
    assert "installed" in warnings("import matplotl")
    assert "22 characters" in warnings("print('" + "a" * 22 + "')") and not warnings("print('" + "a" * 21 + "')")
    assert "151 lines" in warnings("x=1\n" * 151, MONO) and not warnings("x=1\n" * 151)


def test_modules_differ_by_calculator():
    assert not errors("from kandinsky import *", NUMWORKS)
    assert not errors("import matplotlib.pyplot as plt", NUMWORKS)
    assert not errors("from ti_system import *", TI) and errors("from ti_system import *", NUMWORKS)
    assert not errors("print('é')", NUMWORKS)
    # The HP module list is not official, so an unknown module is only a warning.
    assert not errors("import time", HP) and "may not exist" in warnings("import time", HP)


def test_names():
    assert check_name("Quad.py", CASIO.python) == "QUAD"
    assert check_name("QUAD", NUMWORKS.python) == "quad"
    for bad in ("1A", "TOOLONGNAME", "a b", "if", "None", "math", "Turtle", "../x"):
        with pytest.raises(ValueError):
            check_name(bad, CASIO.python)


NOTES = """
# Derivatives
**Power rule**: d/dx xⁿ = n·xⁿ⁻¹. “Quoted” → arrow, π ≈ 3.14159, x² ≥ 0 \\ back
- a long bullet point that certainly needs to wrap on to another line
""" + "".join(f"\n## Topic {i}\nBody of topic {i}\n" + "word " * 60 for i in range(12))


@pytest.mark.parametrize("device", [d for d in PYTHON if not d.basic], ids=lambda d: d.label)
def test_notes(device):
    source, info = notes.build("Calculus", NOTES, device)
    report = compile_python(source, device)[1]
    assert not report.errors and source.isascii()
    assert not info["unsupported_characters"] and len(info["sections"]) == 13
    assert max(map(len, source.splitlines())) <= 127


def test_powers_keep_their_meaning():
    clean = lambda text: notes.clean(text, CASIO)[0]  # noqa: E731
    assert clean("n·xⁿ⁻¹") == "n*x^(n-1)"
    assert clean("x² + 2⁻¹ + 10²³") == "x^2 + 2^(-1) + 10^(23)"


ready = shutil.which("node") and (HERE / "node_modules").is_dir()


@pytest.mark.skipif(not ready, reason="run 'npm install' in tests/ to test in real MicroPython")
@pytest.mark.parametrize("device", [d for d in PYTHON if not d.basic], ids=lambda d: d.label)
def test_notes_run_in_micropython(device):
    source, info = notes.build("Calculus", NOTES, device)
    pages = info["sections"][0]["pages"]
    assert pages >= 2 or device.cols > 21
    # Unknown key pages the menu; open topic 1, read to the end, open 13, go back out, leave.
    keys = ["", "1", *[""] * pages, "13", "b", "q"]
    run = subprocess.run(
        ["node", str(HERE / "run_micropython.mjs")],
        input=json.dumps({"source": source, "keys": keys}), capture_output=True, text=True, timeout=30,
    )  # fmt: skip
    assert run.returncode == 0, run.stderr
    printed = json.loads(run.stdout)
    text = "\n".join(printed)
    assert "\n".join(info["preview"]) in text and "Body of topic 11" in text
    assert all(len(line) <= device.cols for line in printed)
