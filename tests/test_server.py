import asyncio

import pytest
from mcp import Client

from graphing_calculator_mcp import files, transfer
from graphing_calculator_mcp.devices import DEVICES
from graphing_calculator_mcp.server import server

CASIO = DEVICES["casio-fx-cg50"]


@pytest.fixture
def volumes(tmp_path, monkeypatch):
    path = tmp_path / "Volumes"
    (path / "USB STICK").mkdir(parents=True)
    monkeypatch.setattr(transfer, "VOLUMES", path)
    return path


def test_casio_copies_to_the_calculator_drive(volumes):
    script = str(files.write_script("QUAD", b"print(1)\n", False))
    assert "No Casio" in transfer.send([script], CASIO, False)
    (volumes / "CALC" / "@MainMem").mkdir(parents=True)
    assert "Copied" in transfer.send([script], CASIO, False)
    assert (volumes / "CALC" / "QUAD.py").read_bytes() == b"print(1)\n"
    assert not list((volumes / "USB STICK").iterdir())
    with pytest.raises(ValueError, match="already on the calculator"):
        transfer.send([script], CASIO, False)
    (volumes / "CALC2" / "@MainMem").mkdir(parents=True)
    with pytest.raises(ValueError, match="More than one"):
        transfer.send([script], CASIO, True)


def test_wrong_files_are_refused(tmp_path):
    outside = tmp_path / "X.py"
    outside.write_bytes(b"x")
    script = str(files.write_script("A", b"x=1\n", False))
    with pytest.raises(ValueError, match="not a calculator file"):
        transfer.send([str(outside)], CASIO, False)
    with pytest.raises(ValueError, match="does not run Python"):
        transfer.send([script], DEVICES["ti-84-plus-ce"], False)
    with pytest.raises(ValueError):
        files.read("/etc/passwd")


def test_every_calculator_over_mcp(out, monkeypatch):
    # Never open the real TI Connect from a test.
    monkeypatch.setattr(transfer, "_ti_connect", lambda name: None)

    async def go():
        async with Client(server) as client:

            async def call(tool, **args):
                return await client.call_tool(tool, args)

            listed = (await call("list_calculators")).structured_content
            assert set(listed) == set(DEVICES)
            for key, device in DEVICES.items():
                for language in device.languages:
                    source = "Disp 1" if language == "basic" else "print(1)"
                    args = {"name": "PROG", "calculator": key, "language": language, "overwrite": True}
                    saved = (await call("write_program", source=source, **args)).structured_content
                    assert saved["ok"], (key, saved)
                    sent = await call("send_to_calculator", paths=[saved["path"]], calculator=key)
                    assert not sent.is_error, (key, sent.content[0].text)
                    broken = (await call("write_program", source="Dsip 5", **args)).structured_content
                    assert not broken["ok"] and "path" not in broken
                note = await call("write_notes", name="NOTE", title="T", markdown="# A\nHello", calculator=key,
                                  overwrite=True)  # fmt: skip
                assert note.structured_content["ok"], (key, note.structured_content)

            for args, message in [
                ({"name": "NOTE", "source": "print(1)", "calculator": "casio-fx-cg50"}, "overwrite=true"),
                ({"name": "X", "source": "Disp 1", "calculator": "numworks", "language": "basic"}, "must be written"),
            ]:
                failed = await call("write_program", **args)
                assert failed.is_error and message in failed.content[0].text

    asyncio.run(go())
