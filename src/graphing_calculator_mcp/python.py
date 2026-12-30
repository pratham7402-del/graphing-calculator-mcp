"""Check a Python script against what a calculator's MicroPython can run.

Calculators ship a small, old MicroPython. Code that runs on a computer often
fails there: f-strings, `random.shuffle` and `math.factorial` are typical.
"""

import ast
import keyword
import re

from .devices import RANDOM, Device, Python
from .report import Report

NAME = re.compile(r"[A-Za-z][A-Za-z0-9]{0,7}")
FORBIDDEN: dict[type[ast.AST], str] = {
    ast.JoinedStr: "f-strings do not work; use str() or '{}'.format()",
    ast.NamedExpr: "':=' does not work; assign on its own line",
    ast.AnnAssign: "variable type hints do not work; remove them",
    ast.MatMult: "the '@' operator does not work",
    ast.AsyncFunctionDef: "async does not work",
}
for _name, _why in (
    ("Match", "match does not work; use if/elif"),
    ("TryStar", "except* does not work"),
    ("TypeAlias", "'type' aliases do not work"),
):
    if hasattr(ast, _name):
        FORBIDDEN[getattr(ast, _name)] = _why

MISSING_METHODS = {"zfill", "ljust", "rjust", "casefold", "removeprefix", "removesuffix", "isidentifier", "expandtabs"}


def check_name(name: str, spec: Python) -> str:
    name = name.strip().removesuffix(".py")
    if not NAME.fullmatch(name):
        raise ValueError(f"'{name}' is not a valid script name: use 1-8 letters or digits, starting with a letter.")
    lower = name.lower()
    if keyword.iskeyword(lower) or lower in {"true", "false", "none"}:
        raise ValueError(f"'{name}' is a Python keyword, so the calculator cannot run a script with that name.")
    if lower in spec.modules | spec.addons:
        raise ValueError(f"'{name}' would hide the calculator's own {lower} module.")
    return lower if spec.lowercase_name else name.upper()


def _check_import(module: str, line: int, spec: Python, report: Report) -> None:
    root = module.split(".")[0]
    if root in spec.modules:
        return
    if root in spec.addons:
        report.warnings.append(f"line {line}: '{root}' only works if it has been installed on the calculator.")
    elif spec.modules_confirmed:
        report.errors.append(
            f"line {line}: this calculator has no '{root}' module. It has: {', '.join(sorted(spec.modules))}."
        )
    else:
        report.warnings.append(f"line {line}: '{root}' may not exist on this calculator.")


def _check_names(tree: ast.AST, spec: Python, report: Report) -> None:
    known = {"math": spec.math, "random": RANDOM}
    aliases: dict[str, str] = {}

    def check(module: str, name: str, line: int) -> None:
        if name != "*" and name not in known[module]:
            report.warnings.append(f"line {line}: {module}.{name} is probably missing here; write it yourself.")

    nodes = list(ast.walk(tree))
    for node in nodes:
        if isinstance(node, ast.Import):
            for alias in node.names:
                _check_import(alias.name, node.lineno, spec, report)
                if alias.name in known:
                    aliases[alias.asname or alias.name] = alias.name
        elif isinstance(node, ast.ImportFrom):
            if node.level or not node.module:
                report.errors.append(f"line {node.lineno}: relative imports do not work.")
                continue
            _check_import(node.module, node.lineno, spec, report)
            for alias in node.names if node.module in known else ():
                check(node.module, alias.name, node.lineno)
    for node in nodes:
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id in aliases:
            check(aliases[node.value.id], node.attr, node.lineno)


def _check_width(tree: ast.AST, device: Device, report: Report) -> None:
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id in ("print", "input")
            and len(node.args) == 1
            and isinstance(node.args[0], ast.Constant)
            and isinstance(node.args[0].value, str)
        ):
            longest = max((len(line) for line in node.args[0].value.split("\n")), default=0)
            if longest > device.cols:
                report.warnings.append(
                    f"line {node.lineno}: text is {longest} characters; keep lines to about {device.cols}."
                )


def compile_python(source: str, device: Device) -> tuple[bytes, Report]:
    """Return the file contents and a report. The bytes are only safe to use if there are no errors."""
    spec, report = device.python, Report()
    if spec is None:
        raise ValueError(f"{device.label} does not run Python.")
    lines = [line.rstrip().expandtabs(4) for line in source.strip("\n").splitlines()]
    source = "\n".join(lines) + "\n"
    if not source.strip():
        report.errors.append("the script is empty.")
        return b"", report
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError) as e:
        report.errors.append(f"line {getattr(e, 'lineno', None) or '?'}: {getattr(e, 'msg', None) or e}.")
        return b"", report

    for node in ast.walk(tree):
        for kind, why in FORBIDDEN.items():
            if isinstance(node, kind):
                report.errors.append(f"line {getattr(node, 'lineno', '?')}: {why}.")
        if isinstance(node, ast.arguments) and node.posonlyargs:
            report.errors.append(f"line {node.posonlyargs[0].lineno}: '/' in parameters does not work.")
        if getattr(node, "type_params", None):
            report.errors.append(f"line {node.lineno}: type parameters in [ ] do not work.")
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in MISSING_METHODS:
            report.warnings.append(f"line {node.lineno}: .{node.func.attr}() is probably missing here.")
    _check_names(tree, spec, report)
    _check_width(tree, device, report)

    if spec.ascii_only:
        for number, line in enumerate(lines, 1):
            if bad := sorted({c for c in line if ord(c) > 126}):
                report.errors.append(f"line {number}: only plain ASCII works on this calculator, found {' '.join(bad)}")
    if spec.max_lines and len(lines) > spec.max_lines:
        report.warnings.append(
            f"{len(lines)} lines; above {spec.max_lines} it may run, but cannot be opened for editing."
        )
    if spec.max_line_length and (long := [i for i, x in enumerate(lines, 1) if len(x) > spec.max_line_length]):
        report.warnings.append(
            f"line {long[0]}: longer than {spec.max_line_length} characters, so it cannot be opened for editing."
        )
    data = source.encode()
    if len(data) > spec.max_bytes:
        report.errors.append(f"script is {len(data)} bytes; keep it under {spec.max_bytes} to fit in memory.")
    return data, report
