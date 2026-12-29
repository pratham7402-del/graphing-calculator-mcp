// Runs a script in MicroPython. stdin: {"source": "...", "keys": ["1", "q"]}. stdout: what the script printed.
import { readFileSync } from "node:fs";
import { loadMicroPython } from "@micropython/micropython-webassembly-pyscript/micropython.mjs";

const { source, keys } = JSON.parse(readFileSync(0, "utf8"));
const lines = [];
const mp = await loadMicroPython({ stdout: (line) => lines.push(line), linebuffer: true });
mp.globals.set("_keys", JSON.stringify(keys));
mp.runPython(`
import json, builtins
_keys = json.loads(_keys)
def _input(prompt=""):
    print(prompt)
    if not _keys:
        raise RuntimeError("script asked for more input than expected")
    return _keys.pop(0)
builtins.input = _input
`);
mp.runPython(source);
console.log(JSON.stringify(lines));
