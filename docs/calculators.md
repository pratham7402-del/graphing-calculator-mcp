# Where the limits come from

Each limit in `devices.py` should have a source here. "Estimate" means nobody has confirmed it; corrections are welcome.

## TI-BASIC models

- File format, tokens and which command exists on which model: [tivars](https://github.com/TI-Toolkit/tivars_lib_py).
- Screen: 26 x 10 on colour models, 16 x 8 on monochrome ones.
- Largest program: estimate, set below free RAM so the program has room to run.
- TI-82 (original): not supported. TI-84 Evo: Python only, because its other file formats are not documented.

## TI Python models

- Modules `math random time ti_system ti_plotlib ti_hub ti_rover`: TI's Python programming guide. `ti_draw`, `ti_image`
  and `turtle` are add-ons the user installs.
- TI Connect CE converts `.py` files when sending: same guide.
- TI-84 Evo takes `.py` files through TI Connect Evo: community reports. Its module list is an estimate, so unknown
  modules are warnings, not errors.

## Casio

- [fx-CG50 software guide](https://www.casio.com/content/dam/casio/global/support/manuals/calculators/pdf/004-en/f/fx-CG50_Soft_v360_EN.pdf),
  chapter 17: MicroPython 1.9.4, ASCII only, names up to 8 letters or digits, 300 lines of 255 characters.
- [fx-9750GIII / fx-9860GIII software guide](https://www.casio.com/content/dam/casio/global/support/manuals/calculators/pdf/004-en/f/fx-9750GIII_Soft_v350_EN.pdf),
  chapter 14: the same, with 150 lines of 127 characters.
- [fx-CG100 guide](https://support.casio.com/global/en/calc/manual/fx-CG100_1AUGRAPH_en/BONDSYlkjdoxxc.html): 300 lines of
  255 characters.
- The USB drive holds an `@MainMem` folder: both software guides, and the fx-CG100 guide. This is how a connected
  calculator is recognised.
- Screen of 21 x 7: estimate, chosen to be safe on all four.

## NumWorks

- [Python manual](https://www.numworks.com/manual/python/): MicroPython 1.17 and the module list.
- Sending: [support page](https://www.numworks.com/support/handheld/script/).
- Screen of 28 x 10: a full page of notes fits in NumWorks' online simulator (Epsilon 26.3.0, 29 Dec 2026).
- Checked there: the script pastes in and runs; menu, next page, back and quit work. Sending to a calculator was not.

## HP Prime

- Modules: [hp-prime-kit](https://github.com/JordiRigau/hp-prime-kit/blob/main/docs/topics/micropython.md), partly
  measured on a G2. There is no official list, so unknown modules are warnings.
- Screen of 32 x 10: a full page of notes fits in the HP Prime Virtual Calculator (Mac, 9 Sep 2026 build, checked
  29 Dec 2026). Its font is proportional, so 32 is a safe width, not an exact one.
- Checked there: the script runs as `main.py` in a copy of the Python app; menu, next page and quit work. Sending with
  the Connectivity Kit was not.

## All Python models

- Available `math` and `random` functions: the NumWorks manual plus standard MicroPython builds. Others are warnings.
- Largest script of 30,000 bytes: estimate.
