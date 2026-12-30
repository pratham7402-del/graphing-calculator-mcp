"""Read and write calculator files."""

import math
import os
import re
import warnings
from pathlib import Path

from tivars.types import TIEntry, TIProgram, TIRealList

from .devices import Device

SUFFIXES = {".py", *(f".{m}{t}" for m in ("8x", "83", "82") for t in "plsnmyc")}
COMPILED = (b"\xbb\x6d", b"\xef\x7b", b"\xef\x69")
LIST_NAME = re.compile(r"L[1-6]|[A-Zθ][A-Z0-9θ]{0,4}")


def output_dir() -> Path:
    path = Path(os.environ.get("CALCULATOR_OUTPUT_DIR", "~/Calculators")).expanduser()
    path.mkdir(parents=True, exist_ok=True)
    return path


def _write(filename: str, data: bytes, overwrite: bool) -> Path:
    path = output_dir() / filename
    try:
        with open(path, "wb" if overwrite else "xb") as f:
            f.write(data)
    except FileExistsError:
        raise ValueError(f"{path} already exists. Pass overwrite=true to replace it.") from None
    return path


def _write_entry(entry: TIEntry, name: str, device: Device, overwrite: bool) -> Path:
    data = entry.export(model=device.basic).bytes()
    return _write(f"{name}.{entry.get_extension(device.basic)}", data, overwrite)


def write_program(name: str, data: bytes, device: Device, archived: bool, overwrite: bool) -> Path:
    entry = TIProgram(name=name, archived=archived)
    entry.data = data
    entry.version = entry.get_version()
    return _write_entry(entry, name, device, overwrite)


def write_script(name: str, data: bytes, overwrite: bool) -> Path:
    return _write(f"{name}.py", data, overwrite)


def write_list(name: str, values: list[float], device: Device, overwrite: bool) -> Path:
    if not device.basic:
        raise ValueError(f"{device.label} has no list files here; put the numbers in a Python list inside a script.")
    name = name.strip().upper()
    if not LIST_NAME.fullmatch(name):
        raise ValueError("List name must be L1-L6, or 1-5 letters or digits starting with a letter.")
    if not 1 <= len(values) <= 999:
        raise ValueError(f"A list holds 1-999 numbers, got {len(values)}.")
    if bad := [v for v in values if not math.isfinite(v) or abs(v) >= 1e100]:
        raise ValueError(f"The calculator cannot store {bad[0]}.")
    # The calculator has nothing between 0 and 1E-99.
    entry = TIRealList([float(v) if abs(v) >= 1e-99 else 0.0 for v in values], name=name)
    return _write_entry(entry, name, device, overwrite)


def _checksum_ok(data: bytes) -> bool:
    """A TI file ends with the sum of its data section, which starts after a 55-byte header."""
    return len(data) > 57 and sum(data[55:-2]) & 0xFFFF == int.from_bytes(data[-2:], "little")


def read(path: str) -> dict:
    file = Path(path).expanduser()
    if file.suffix.lower() not in SUFFIXES:
        raise ValueError(f"Can only read {', '.join(sorted(SUFFIXES))} files.")
    if file.suffix.lower() == ".py":
        data = file.read_bytes()
        return {"name": file.stem, "type": "Python", "bytes": len(data), "content": data.decode("utf-8", "replace")}
    with warnings.catch_warnings(record=True) as problems:
        warnings.simplefilter("always", BytesWarning)
        entry = TIEntry.open(str(file))
        compiled = isinstance(entry, TIProgram) and bytes(entry.data)[:2] in COMPILED
        content = "(compiled program, no readable source)" if compiled else entry.string().replace("\\'", "'")
        damaged = {str(w.message) for w in problems if issubclass(w.category, BytesWarning)}
        if not _checksum_ok(file.read_bytes()):
            damaged.add("its checksum is wrong.")
        return {
            "name": entry.name,
            "type": type(entry).__name__.removeprefix("TI"),
            "archived": bool(entry.archived),
            "bytes": len(entry.data),
            "content": content,
            **({"warnings": ["The file looks damaged: " + text for text in sorted(damaged)]} if damaged else {}),
        }
