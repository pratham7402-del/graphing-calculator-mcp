"""Every supported calculator. To add one, add an entry to DEVICES and its source to docs/calculators.md."""

from dataclasses import dataclass
from typing import Literal

from tivars import models as ti
from tivars.models import TIModel

Language = Literal["basic", "python"]
Transfer = Literal["ti-connect-ce", "ti-connect-classic", "ti-connect-evo", "casio-usb", "numworks", "hp-kit"]

MATH = frozenset(
    "acos acosh asin asinh atan atan2 atanh ceil copysign cos cosh degrees e erf erfc exp expm1 fabs floor fmod "
    "frexp gamma isfinite isinf isnan ldexp lgamma log log10 log2 modf pi pow radians sin sinh sqrt "
    "tan tanh trunc".split()
)
RANDOM = frozenset("choice getrandbits randint random randrange seed uniform".split())


@dataclass(frozen=True)
class Python:
    """What a calculator's Python can do."""

    modules: frozenset[str]
    addons: frozenset[str] = frozenset()  # importable only once the user has installed them
    math: frozenset[str] = MATH
    ascii_only: bool = False
    max_lines: int | None = None
    max_line_length: int | None = None
    max_bytes: int = 30_000
    lowercase_name: bool = False
    modules_confirmed: bool = True  # False: the module list is not documented, so only warn


@dataclass(frozen=True)
class Device:
    label: str
    cols: int
    rows: int
    transfer: Transfer
    basic: TIModel | None = None
    basic_max_bytes: int = 0  # leaves room in RAM to run the program
    python: Python | None = None

    @property
    def languages(self) -> list[Language]:
        return [name for name, on in (("basic", self.basic), ("python", self.python)) if on]


def _modules(names: str) -> frozenset[str]:
    return frozenset(names.split())


CE_PYTHON = Python(
    _modules("math random time ti_system ti_plotlib ti_hub ti_rover"),
    addons=_modules("ti_draw ti_image turtle ce_box ce_chart ce_quivr microbit"),
)
EVO_PYTHON = Python(_modules("math random time"), modules_confirmed=False)
CASIO = _modules("math random casioplot")
CASIO_ADDONS = _modules("matplotl turtle")
CASIO_COLOR = Python(CASIO, CASIO_ADDONS, ascii_only=True, max_lines=300, max_line_length=255)
CASIO_MONO = Python(CASIO, CASIO_ADDONS, ascii_only=True, max_lines=150, max_line_length=127)
NUMWORKS = Python(
    _modules("math cmath matplotlib random turtle ion time kandinsky"),
    math=MATH | {"gcd"},
    lowercase_name=True,
)
HP = Python(
    _modules("math cmath hpprime micropython array gc sys urandom random linalg graphic cas"), modules_confirmed=False
)

DEVICES: dict[str, Device] = {
    # Texas Instruments, colour
    "ti-84-plus-ce": Device("TI-84 Plus CE / CE-T", 26, 10, "ti-connect-ce", ti.TI_84PCE, 60_000),
    "ti-84-plus-ce-python": Device(
        "TI-84 Plus CE Python / CE-T Python", 26, 10, "ti-connect-ce", ti.TI_84PCEPY, 60_000, CE_PYTHON
    ),
    "ti-83-premium-ce": Device("TI-83 Premium CE", 26, 10, "ti-connect-ce", ti.TI_83PCE, 60_000),
    "ti-83-premium-ce-python": Device(
        "TI-83 Premium CE Edition Python", 26, 10, "ti-connect-ce", ti.TI_83PCEEP, 60_000, CE_PYTHON
    ),
    "ti-82-advanced-python": Device(
        "TI-82 Advanced Edition Python", 26, 10, "ti-connect-ce", ti.TI_82AEP, 60_000, CE_PYTHON
    ),
    "ti-84-plus-c-se": Device("TI-84 Plus C Silver Edition", 26, 10, "ti-connect-ce", ti.TI_84PCSE, 15_000),
    "ti-84-evo": Device("TI-84 Evo", 26, 10, "ti-connect-evo", python=EVO_PYTHON),
    # Texas Instruments, monochrome
    "ti-84-plus": Device("TI-84 Plus / Silver Edition / Plus T", 16, 8, "ti-connect-ce", ti.TI_84P, 20_000),
    "ti-83-plus": Device("TI-83 Plus / Silver Edition", 16, 8, "ti-connect-classic", ti.TI_83P, 20_000),
    "ti-82-advanced": Device("TI-82 Advanced", 16, 8, "ti-connect-ce", ti.TI_82A, 15_000),
    "ti-83": Device("TI-83 / TI-82 Stats", 16, 8, "ti-connect-classic", ti.TI_83, 20_000),
    # Casio
    "casio-fx-cg50": Device("Casio fx-CG50 / Graph 90+E", 21, 7, "casio-usb", python=CASIO_COLOR),
    "casio-fx-cg100": Device("Casio fx-CG100 / Graph Math+", 21, 7, "casio-usb", python=CASIO_COLOR),
    "casio-fx-9750giii": Device("Casio fx-9750GIII", 21, 7, "casio-usb", python=CASIO_MONO),
    "casio-fx-9860giii": Device("Casio fx-9860GIII / Graph 35+E II", 21, 7, "casio-usb", python=CASIO_MONO),
    # Others
    "numworks": Device("NumWorks", 28, 10, "numworks", python=NUMWORKS),
    "hp-prime": Device("HP Prime (Python app)", 32, 10, "hp-kit", python=HP),
}


def get_device(key: str) -> Device:
    try:
        return DEVICES[key]
    except KeyError:
        raise ValueError(f"Unknown calculator '{key}'. Use one of: {', '.join(DEVICES)}.") from None


def pick_language(device: Device, language: Language | None) -> Language:
    if language is None:
        return device.languages[0]
    if language not in device.languages:
        raise ValueError(f"{device.label} programs must be written in {device.languages[0]}, not {language}.")
    return language
