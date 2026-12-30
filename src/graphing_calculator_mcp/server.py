"""The MCP tools."""

import functools
import subprocess
from typing import Annotated, Any, Literal

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import Field

from . import __version__, basic, files, notes, python, transfer
from .devices import DEVICES, Device, Language, get_device, pick_language

Calculator = Annotated[Literal[tuple(DEVICES)], Field(description="Calculator id, from list_calculators")]
Name = Annotated[str, Field(description="1-8 letters or digits, starting with a letter")]
Overwrite = Annotated[bool, Field(description="Replace an existing file of the same name")]
Lang = Annotated[Language | None, Field(description="Defaults to the calculator's first language")]
READ = ToolAnnotations(read_only_hint=True, open_world_hint=False)
WRITE = ToolAnnotations(read_only_hint=False, destructive_hint=True, open_world_hint=False)

server = MCPServer(
    "graphing-calculator",
    version=__version__,
    instructions="Makes programs, study notes and data files for TI, Casio, NumWorks and HP graphing calculators. "
    "Ask which calculator the user has if they have not said. Files are saved on this computer until they are sent.",
)


def tool(annotations: ToolAnnotations):
    """Register a tool whose expected errors reach Claude as readable text; the SDK hides any other exception."""

    def wrap(fn):
        @functools.wraps(fn)
        def call(*args, **kwargs):
            try:
                return fn(*args, **kwargs)
            except (ValueError, OSError, subprocess.SubprocessError) as e:
                raise ToolError(str(e)) from e
            except (RecursionError, MemoryError) as e:
                raise ToolError("This source is nested too deeply to check.") from e

        return server.tool(annotations=annotations)(call)

    return wrap


def _compile(source: str, device: Device, language: Language) -> tuple[bytes, dict[str, Any]]:
    compiler = basic.compile_basic if language == "basic" else python.compile_python
    data, report = compiler(source, device)
    return data, {
        "ok": not report.errors,
        "language": language,
        "bytes": len(data),
        "errors": report.errors,
        "warnings": report.warnings,
        "fixes": report.fixes,
    }


def _save(name: str, source: str, device: Device, language: Language, overwrite: bool) -> dict[str, Any]:
    is_basic = language == "basic"
    name = basic.check_name(name) if is_basic else python.check_name(name, device.python)
    data, result = _compile(source, device, language)
    if result["ok"]:
        path = (
            files.write_program(name, data, device, False, overwrite)
            if is_basic
            else files.write_script(name, data, overwrite)
        )
        result["path"] = str(path)
    return result


@tool(READ)
def list_calculators() -> dict[str, Any]:
    """List supported calculators with their languages, screen size and Python modules."""
    return {
        key: {
            "name": d.label,
            "languages": d.languages,
            "screen": f"{d.cols} columns x {d.rows} rows",
            **({"python_modules": sorted(d.python.modules)} if d.python else {}),
        }
        for key, d in DEVICES.items()
    }


@tool(READ)
def check_program(source: str, calculator: Calculator, language: Lang = None) -> dict[str, Any]:
    """Check TI-BASIC or Python source for a calculator without saving it."""
    device = get_device(calculator)
    return _compile(source, device, pick_language(device, language))[1]


@tool(WRITE)
def write_program(
    name: Name,
    source: Annotated[str, Field(description="TI-BASIC (one statement per line, '->' to store) or MicroPython")],
    calculator: Calculator,
    language: Lang = None,
    overwrite: Overwrite = False,
) -> dict[str, Any]:
    """Check a program and save it as a calculator file. Nothing is saved if there are errors."""
    device = get_device(calculator)
    return _save(name, source, device, pick_language(device, language), overwrite)


@tool(WRITE)
def write_notes(
    name: Name,
    title: str,
    markdown: Annotated[str, Field(description="Notes. Each heading becomes a menu entry; no tables or LaTeX")],
    calculator: Calculator,
    overwrite: Overwrite = False,
) -> dict[str, Any]:
    """Turn study notes into a program with a menu and pages. In TI-BASIC it uses the variable K."""
    device = get_device(calculator)
    source, summary = notes.build(title, markdown, device)
    return _save(name, source, device, device.languages[0], overwrite) | summary


@tool(WRITE)
def write_list(
    name: Annotated[str, Field(description="L1-L6, or a custom name of 1-5 characters")],
    values: list[float],
    calculator: Calculator,
    overwrite: Overwrite = False,
) -> dict[str, Any]:
    """Save numbers as a list file for statistics and plots. TI calculators with TI-BASIC only."""
    path = files.write_list(name, values, get_device(calculator), overwrite)
    return {"path": str(path), "count": len(values)}


@tool(READ)
def read_calculator_file(path: str) -> dict[str, Any]:
    """Read a Python script, or a TI program, list, string, number, matrix or equation file."""
    return files.read(path)


@tool(WRITE)
def send_to_calculator(
    paths: list[str],
    calculator: Calculator,
    overwrite: Annotated[bool, Field(description="Replace files of the same name on a Casio calculator")] = False,
) -> str:
    """Send saved files: copies to a connected Casio, opens TI Connect for TI, or returns the steps to follow."""
    return transfer.send(paths, get_device(calculator), overwrite)


def main() -> None:
    server.run()


if __name__ == "__main__":
    main()
