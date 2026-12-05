import json
import os
import struct
import threading

from tabwright import cli, live, model, native_host
from tests.test_snss import sample


def fake_extension(host_in, host_out, replies):
    """Play the browser side of the native pipe: answer each request with replies[op](msg)."""
    with open(host_in, "wb", buffering=0) as w, open(host_out, "rb", buffering=0) as r:
        native_host.write_msg(w, {"hello": "test"})
        while (msg := native_host.read_msg(r)) is not None:
            if msg["op"] not in replies:
                native_host.write_msg(w, {"id": msg["id"], "ok": False, "error": "no such op"})
                break
            native_host.write_msg(w, {"id": msg["id"], "ok": True, "result": replies[msg["op"]](msg)})


def bridge(tmp_path, monkeypatch, replies):
    sock = tmp_path / "t.sock"
    monkeypatch.setenv("TABWRIGHT_SOCKET", str(sock))
    r_in, w_in = os.pipe()  # extension -> host
    r_out, w_out = os.pipe()  # host -> extension
    ready = threading.Event()
    t = threading.Thread(
        target=native_host.serve,
        args=(sock, open(r_in, "rb", buffering=0), open(w_out, "wb", buffering=0), None, ready),  # noqa: SIM115
        daemon=True,
    )
    t.start()
    e = threading.Thread(target=fake_extension, args=(w_in, r_out, replies), daemon=True)
    e.start()
    assert ready.wait(5)
    return t


def test_snapshot_apply_and_cli(tmp_path, monkeypatch, capsys):
    snap = model.to_dict(sample())
    seen = {}

    def apply(msg):
        seen["session"] = msg["session"]
        return msg["session"]

    bridge(
        tmp_path,
        monkeypatch,
        {"snapshot": lambda m: snap, "apply": apply, "ping": lambda m: {"id": "x", "version": "0"}},
    )
    s = live.snapshot("brave")
    assert len(s.windows) == 2 and s.browser == "brave"
    cli.main(["live", "status"])
    assert "companion 0" in capsys.readouterr().out
    cli.main(["dedupe", "--live", "--apply"])
    assert "applied live" in capsys.readouterr().err
    assert len(seen["session"]["windows"]) == 2


def test_error_and_disconnect(tmp_path, monkeypatch):
    t = bridge(tmp_path, monkeypatch, {})
    try:
        live.request("snapshot", "brave")
    except SystemExit as e:
        assert "no such op" in str(e)
    else:
        raise AssertionError("expected refusal")
    t.join(5)  # extension closed the pipe after the failure -> host exits
    assert not t.is_alive()


def test_framing_roundtrip(tmp_path):
    p = tmp_path / "f"
    with open(p, "wb") as f:
        native_host.write_msg(f, {"a": 1})
    raw = p.read_bytes()
    assert struct.unpack("=I", raw[:4])[0] == len(raw) - 4 and json.loads(raw[4:]) == {"a": 1}
    with open(p, "rb") as f:
        assert native_host.read_msg(f) == {"a": 1} and native_host.read_msg(f) is None


def test_install_writes_manifest(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "share"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    wrapper, manifest = live.install("brave")
    assert manifest.parent == tmp_path / "config/BraveSoftware/Brave-Browser/NativeMessagingHosts"
    m = json.loads(manifest.read_text())
    assert m["path"] == str(wrapper) and os.access(wrapper, os.X_OK)
    assert m["allowed_origins"] == [f"chrome-extension://{live.extension_id()}/"]
    assert len(live.extension_id()) == 32 and set(live.extension_id()) <= set("abcdefghijklmnop")
    assert wrapper.read_text().endswith("native_host brave\n")


def test_push_json(tmp_path, monkeypatch, capsys):
    seen = {}
    bridge(tmp_path, monkeypatch, {"apply": lambda m: seen.setdefault("s", m["session"])})
    f = tmp_path / "s.json"
    f.write_text(model.dumps(sample()))
    cli.main(["push", "-f", str(f), "--live"])
    assert "applied live" in capsys.readouterr().err and len(seen["s"]["windows"]) == 2


def test_request_id_param_does_not_clobber_sequence(tmp_path, monkeypatch):
    bridge(tmp_path, monkeypatch, {"set_extension": lambda m: {"ext": m["ext"], "seq": m["id"]}})
    r = live.set_extension("abc", False, "brave")
    assert r["ext"] == "abc" and isinstance(r["seq"], int)


def test_firefox_install_and_policy(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "share"))
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setattr("pathlib.Path.home", lambda: tmp_path)
    _wrapper, manifest = live.install("firefox")
    assert manifest == tmp_path / ".mozilla/native-messaging-hosts/com.mostlyharmless.tabwright.json"
    assert json.loads(manifest.read_text())["allowed_extensions"] == [live.GECKO_ID]
    cli.main(["policy", "-b", "firefox", "--force", "uBlock0@raymondhill.net", "--block", "bad@x"])
    out = json.loads(capsys.readouterr().out)
    assert out["policies"]["ExtensionSettings"]["bad@x"]["installation_mode"] == "blocked"
    cli.main(["policy", "-b", "brave", "--block", "abc"])
    assert json.loads(capsys.readouterr().out) == {"ExtensionInstallBlocklist": ["abc"]}
