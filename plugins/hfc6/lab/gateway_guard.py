"""Copied as sitecustomize.py into the short-lived, loopback-only gateway test."""
import json
import os
from pathlib import Path
import socket
import sys
from urllib.parse import urlsplit


def start():
    root = Path.cwd().resolve()
    state = Path(os.environ["HERMES_HOME"]).resolve()
    domain = os.environ.pop("HFC_LAB_DOMAIN")
    assert state == root / "state" and (root / ".lab").is_file()
    assert Path.home().resolve() == root / "home" and sys.flags.dont_write_bytecode
    assert urlsplit(domain).hostname == "127.0.0.1" and urlsplit(domain).scheme == "http"

    runtime = Path(os.environ["XDG_RUNTIME_DIR"]).resolve()
    assert runtime.parent == Path("/tmp").resolve() and runtime.name.startswith("hfc6-gw.")
    assert runtime.stat().st_uid == os.getuid() and not runtime.stat().st_mode & 0o077

    capture = os.environ.get("HFC_LAB_CAPTURE_PLUGINS") == "1"
    peer_port = urlsplit(domain).port

    def registration():
        # Inspect a running Gateway at the loopback peer. Its normal hard
        # exit bypasses atexit. Never discover plugins from this probe.
        manager = getattr(sys.modules.get("hermes_cli.plugins"), "_plugin_manager", None)
        registry = getattr(sys.modules.get("gateway.platform_registry"), "platform_registry", None)
        entry = registry.get("feishu") if registry else None
        if manager is None or entry is None:
            return
        owner = entry.plugin_name
        rows = {r["key"]: r for r in manager.list_plugins() if "feishu" in r["key"]}
        if owner not in rows or "hermes-feishu-card" not in rows:
            return
        v5 = rows["hermes-feishu-card"]
        result = dict(pid=os.getpid(), provider=owner, hooks=rows[owner]["hooks"],
                      tools=rows[owner]["tools"], v5_hooks=v5["hooks"],
                      v5_version=v5["version"], v5_source=v5["source"],
                      v5_loaded="hermes_feishu_card.hermes_plugin" in sys.modules,
                      enabled=sorted(k for k, row in rows.items() if row["enabled"]))
        try:
            with (root / "registration.json").open("x") as file:
                json.dump(result, file)
        except FileExistsError:
            pass

    def local(path):
        if isinstance(path, (str, bytes, os.PathLike)):
            file = Path(os.fsdecode(path))
            if not any(file.resolve().is_relative_to(d) for d in (root, runtime)) and str(file) != os.devnull:
                raise PermissionError("test filesystem boundary")

    def guard(event, args):
        if event in ("socket.connect", "socket.bind", "socket.sendto"):
            sock, address = args[0], args[-1]
            if sock.family in (socket.AF_INET, socket.AF_INET6):
                if address[0] != "127.0.0.1":
                    raise PermissionError("test network boundary")
                if capture and event == "socket.connect" and address[1] == peer_port:
                    registration()
            else:
                local(address)
        elif event == "socket.getaddrinfo" and args[0] not in ("127.0.0.1", "localhost", None):
            raise PermissionError("test name resolution boundary")
        elif event == "open" and args[2] & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC):
            local(args[0])
        elif event in ("os.remove", "os.rmdir", "os.chmod", "os.mkdir", "os.truncate"):
            local(args[0])
        elif event in ("os.link", "os.rename", "os.symlink"):
            local(args[0])
            local(args[1])
            if event == "os.rename" and Path(os.fsdecode(args[1])).suffix == ".hfc6":
                file = Path(os.fsdecode(args[1]))
                assert file.parent.resolve() == root
                with (root / "writes").open("a") as audit:
                    audit.write(file.name + "\n")
        elif event == "os.kill" and (args[0] != os.getpid() and args[1] != 0):
            raise PermissionError("test process boundary")
        elif event in ("os.system", "os.exec", "os.posix_spawn", "subprocess.Popen"):
            if Path(os.fsdecode(args[0])).name not in ("ps", "uname", "sw_vers", "sysctl", "which"):
                raise PermissionError("test subprocess boundary")

    sys.addaudithook(guard)
    from lark_oapi.core import const
    const.FEISHU_DOMAIN = domain
    (root / "guard-ready").write_text(str(os.getpid()))


if __name__ == "sitecustomize":
    try:
        start()
    except BaseException:
        os.write(2, b"isolated launcher failed\n")
        os._exit(78)
