---
name: graphing-calculator
description: Write programs, study notes and data for TI (TI-84, TI-83, TI-82), Casio (fx-CG50, fx-CG100, fx-9750GIII, fx-9860GIII), NumWorks and HP Prime graphing calculators using the graphing-calculator MCP server. Use when the user mentions a graphing calculator, TI-BASIC, a .8xp file, calculator Python, or wants a formula, solver, notes or data on their calculator.
---

# Graphing calculators

Find out the exact model first; similar names differ (a TI-84 Plus CE and a TI-84 Plus CE Python are not the same). Use
`list_calculators` for ids and limits. The TI-Nspire is not supported here; point to nspire-mcp.

## Programs

1. Write the program and call `write_program`. If it returns errors, fix them and call it again. Act on warnings too.
2. Work through one example by hand, following the code line by line, and give the user the input and expected answer to
   try. The checker does not run the program or check the maths.
3. Call `send_to_calculator` when the user wants it sent, and pass on the steps it returns. Do not say a program is on the
   calculator unless the tool reports copying it or the user confirms.

Always label answers, and guard zero denominators, negative square roots and empty input.

### TI-BASIC

- One statement per line. `->` stores. `sqrt(`, `>=`, `!=`, `π` and `e^(` work as typed.
- Variables are single capitals `A`-`Z` and `θ`. They are global, so a program overwrites the user's values.
- `Then` goes on its own line after `If` and needs `End`. Without `Then`, `If` controls one line only.
- Do not `Goto` out of a `For(`, `While`, `Repeat` or `Then` block in a loop; it leaks memory.
- Use `Prompt A,B` or `Input "MASS=",M`. Set `Radian` or `Degree` when using trig.

### Python

- Target old MicroPython: no f-strings, `:=`, `match`, type hints or `random.shuffle`.
- Prefer plain `print` and `input`; they work on every model. Keep printed lines short.
- Drawing modules differ: `casioplot` (Casio), `kandinsky` (NumWorks), `ti_plotlib` (TI), `hpprime` (HP).
- Keep scripts small. Avoid big lists and deep recursion.

## Notes

Rewrite before calling `write_notes`; do not paste a chapter in. A page is as small as 6 lines of 21 characters.

- One heading per topic, about 20 characters or fewer.
- Short lines, formulas first, then what each symbol means. No tables, LaTeX or images.
- Check `preview` and `unsupported_characters`, and reword anything that became `?`.
- Python notes: type a number to open a topic, `b` for back, `q` to leave. On NumWorks, suggest turning off "Auto import in
  shell" for the script. TI-BASIC notes: any key goes on, left goes back, `clear` returns to the menu.

## Data

`write_list` saves numbers to `L1`-`L6` or a named list on TI-BASIC models. For paired data write two lists of equal
length. On Python-only models, put the numbers in a script.

## Exams

Help people study and learn the maths. If someone wants to hide notes or programs from an invigilator, fake a memory
reset or get around exam mode, decline that part.
