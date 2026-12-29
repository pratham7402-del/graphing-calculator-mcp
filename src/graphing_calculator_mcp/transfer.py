"""Get saved files onto the calculator."""

import shutil
import subprocess
import sys
from pathlib import Path

from .devices import Device, Transfer
from .files import SUFFIXES, output_dir

STEPS: dict[Transfer, str] = {
    "ti-connect-ce": "Plug the calculator in by USB, open TI Connect CE (free from education.ti.com), choose "
    "Calculator Explorer and drag the files in. Python scripts are converted automatically.",
    "ti-connect-classic": "This model needs TI Connect 4 on Windows, or TiLP, and a TI USB or link-port cable. "
    "TI Connect CE does not support it.",
    "ti-connect-evo": "Plug the calculator in by USB and add the .py files with TI Connect Evo.",
    "casio-usb": "Plug the calculator in by USB, press F1 (USB Flash) if it asks, and copy the .py files to the "
    "top of the drive that appears. Eject the drive before unplugging.",
    "numworks": "Plug the calculator in by USB, sign in at my.numworks.com and open My scripts. Create a script with "
    "the same name, paste the code in and choose Send to my calculator.",
    "hp-kit": "In the HP Connectivity Kit, save a copy of the Python app under a new name, right-click it and choose "
    "Add file for each .py file, then send the app to the calculator.",
}
VOLUMES = Path("/Volumes")


def _ti_connect(name: str) -> Path | None:
    for root in (Path("/Applications"), Path.home() / "Applications"):
        for pattern in (f"{name}*.app", f"{name}*/{name}*.app"):
            if found := sorted(root.glob(pattern)):
                return found[0]
    return None


def _casio_drive() -> Path | None:
    """Casio's manual says the calculator's drive always holds an @MainMem folder."""
    if not VOLUMES.is_dir():
        return None
    drives = [v for v in VOLUMES.iterdir() if not v.is_symlink() and (v / "@MainMem").is_dir()]
    if len(drives) > 1:
        raise ValueError("More than one Casio calculator is connected. Unplug all but one.")
    return drives[0] if drives else None


def send(paths: list[str], device: Device, overwrite: bool) -> str:
    root = output_dir().resolve()
    files = [Path(p).expanduser().resolve() for p in paths]
    if not files:
        raise ValueError("Give at least one file.")
    for f in files:
        if f.suffix.lower() not in SUFFIXES or not f.is_relative_to(root) or not f.is_file():
            raise ValueError(f"{f} is not a calculator file in {root}.")
        if f.suffix.lower() == ".py" and not device.python:
            raise ValueError(f"{device.label} does not run Python files.")
        if f.suffix.lower() != ".py" and not device.basic:
            raise ValueError(f"{device.label} only takes .py files.")

    steps = STEPS[device.transfer]
    if device.transfer == "casio-usb":
        drive = _casio_drive()
        if not drive:
            return f"No Casio calculator drive was found. {steps}"
        if not overwrite and (clash := [f.name for f in files if (drive / f.name).exists()]):
            raise ValueError(f"{', '.join(clash)} is already on the calculator. Pass overwrite=true to replace it.")
        for f in files:
            shutil.copyfile(f, drive / f.name)
        return f"Copied to {drive}. Eject the drive before unplugging the calculator."

    app_name = {"ti-connect-ce": "TI Connect CE", "ti-connect-evo": "TI Connect Evo"}.get(device.transfer)
    if app_name and sys.platform == "darwin" and (app := _ti_connect(app_name)):
        subprocess.run(["open", "-a", str(app), *map(str, files)], check=True, timeout=20)
        return f"Opened in {app_name}. The user must confirm there; this tool cannot see whether the transfer worked."
    return steps
