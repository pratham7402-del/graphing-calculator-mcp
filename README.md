# graphing-calculator-mcp

An MCP server and skill that let Claude write programs, study notes and data for your graphing calculator.
It covers 17 calculator families from TI, Casio, NumWorks and HP.

> "Make a quadratic solver for my TI-84."
> "Put these biology notes on my Casio."
> "Load this experiment data into L1 and L2."

Claude writes the program, the server checks it against what your model can run, and you send it over USB. There is no
soldering, Wi-Fi board or API key.

## Calculators

| Calculator | TI-BASIC | Python | Sending |
|---|:-:|:-:|---|
| TI-84 Plus CE / CE-T | ✓ | | TI Connect CE |
| TI-84 Plus CE Python / CE-T Python | ✓ | ✓ | TI Connect CE |
| TI-83 Premium CE | ✓ | | TI Connect CE |
| TI-83 Premium CE Edition Python | ✓ | ✓ | TI Connect CE |
| TI-82 Advanced Edition Python | ✓ | ✓ | TI Connect CE |
| TI-84 Plus C Silver Edition | ✓ | | TI Connect CE |
| TI-84 Evo | | ✓ | TI Connect Evo |
| TI-84 Plus / Silver Edition / Plus T | ✓ | | TI Connect CE |
| TI-83 Plus / Silver Edition | ✓ | | TI Connect 4 or TiLP |
| TI-82 Advanced | ✓ | | TI Connect CE |
| TI-83 / TI-82 Stats | ✓ | | TI Connect 4 or TiLP |
| Casio fx-CG50 / Graph 90+E | | ✓ | Copied to the USB drive (automatic on macOS) |
| Casio fx-CG100 / Graph Math+ | | ✓ | Copied to the USB drive (automatic on macOS) |
| Casio fx-9750GIII | | ✓ | Copied to the USB drive (automatic on macOS) |
| Casio fx-9860GIII / Graph 35+E II | | ✓ | Copied to the USB drive (automatic on macOS) |
| NumWorks | | ✓ | my.numworks.com |
| HP Prime (Python app) | | ✓ | HP Connectivity Kit |

**Status: early.** The Python notes reader runs in the makers' own simulators for NumWorks and HP Prime
([what was checked](docs/calculators.md)). No model has been confirmed on real hardware yet. If you have one
of these calculators, [a two-minute test report](../../issues/new?template=hardware-report.yml) is the most useful
contribution you can make.

For the TI-Nspire, use [nspire-mcp](https://github.com/MattFor/nspire-mcp). For HP Prime programs in PPL, use
[hp-prime-kit](https://github.com/JordiRigau/hp-prime-kit).

## Why it checks first

Code that looks right often fails on a calculator, and typing fixes on a tiny keypad is slow.

- **TI-BASIC:** compilers usually accept `Dsip 5` and turn it into loose letters. `Y1` can silently become Y×1, and `1E5`
  become 1×E×5. This server reads the compiled result, fixes what is unambiguous and refuses the rest. It also catches
  missing labels, unclosed blocks, off-screen text and commands your model lacks.
- **Python:** calculators run a small, old MicroPython. The server rejects f-strings, `:=`, `match`, missing modules and
  non-ASCII text on Casio, and warns about functions such as `random.shuffle` that are often absent.

It does not run your program or check the maths, so try an example you know the answer to.

## Install

You need Python 3.11 or newer. On macOS or Linux:

```sh
git clone https://github.com/pratham7402-del/graphing-calculator-mcp
cd graphing-calculator-mcp
python3 -m venv .venv    # must be 3.11 or newer: check with python3 --version
.venv/bin/pip install .
claude mcp add --scope user graphing-calculator -- "$PWD/.venv/bin/graphing-calculator-mcp"
mkdir -p ~/.claude/skills && cp -r skills/graphing-calculator ~/.claude/skills/
```

It is a standard MCP server over stdio, so other MCP clients can run the same `graphing-calculator-mcp` command.

## Tools

| Tool | What it does |
|---|---|
| `list_calculators` | Supported models, languages, screens and Python modules |
| `check_program` | Check TI-BASIC or Python without saving |
| `write_program` | Check, then save a calculator file |
| `write_notes` | Turn Markdown notes into a program with a menu and pages |
| `write_list` | Save numbers as a TI list for statistics and plots |
| `read_calculator_file` | Read a Python script or a TI file |
| `send_to_calculator` | Copy to a Casio, open TI Connect, or explain the steps |

Files are saved in `~/Calculators`. Set `CALCULATOR_OUTPUT_DIR` to change that. Existing files are not replaced unless
Claude passes `overwrite`.

## Exams

This is a study tool. Many exams restrict stored programs and notes, so check the rules and clear your calculator when
they say to. It has no features for hiding files or getting around exam mode, and will not gain any.

## Contributing

Adding a calculator is usually one entry in [`devices.py`](src/graphing_calculator_mcp/devices.py). See
[CONTRIBUTING.md](CONTRIBUTING.md), and [docs/calculators.md](docs/calculators.md) for where each limit comes from.

TI files are built with [tivars](https://github.com/TI-Toolkit/tivars_lib_py). MIT licensed. Not affiliated with Texas
Instruments, Casio, NumWorks or HP; their names are trademarks of their owners.
