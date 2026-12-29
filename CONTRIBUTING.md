# Contributing

## Test on a real calculator

This is what the project needs most. Pick your model, follow the steps in the
[hardware report](../../issues/new?template=hardware-report.yml), and say what happened. A photo of the screen helps.

## Add a calculator

1. Add an entry to `DEVICES` in `src/graphing_calculator_mcp/devices.py`.
2. Add its sources to `docs/calculators.md`. Mark anything you could not confirm as an estimate.
3. Add it to the table in `README.md`.

The tests run against every entry, so there is usually nothing to add there. A new file format also needs a writer in
`files.py`, and a new way of sending needs an entry in `transfer.py`.

## Run the tests

```sh
python3 -m venv .venv
.venv/bin/pip install -e '.[dev]'
(cd tests && npm install)   # optional: runs generated scripts in real MicroPython
.venv/bin/pytest
.venv/bin/ruff check . && .venv/bin/ruff format --check .
```

## What we will not add

Features that hide files from an invigilator, fake a memory reset or get around exam mode.
