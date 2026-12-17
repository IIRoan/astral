#!/usr/bin/python3 -I
"""Install Frame alongside the stock Astral greeter. Never restart greetd."""
from hashlib import sha256
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import tomllib

HERE = Path(__file__).resolve().parent
BASE = Path("/usr/local/bin/astral-frame")
FACTORY = Path("/etc/greetd/config.toml")
CONFIG = FACTORY.with_name("astral-frame.toml")
OVERRIDE = Path("/etc/systemd/system/greetd.service.d/80-astral-frame.conf")
ORIGINAL = "/usr/libexec/astral/noctalia-greeter-guard"
ASSETS = Path("/usr/share/noctalia-greeter/assets")
WALL = "50a7788c5d54feeb2cbc0705eb4468a563e4a95e3dadcab16512cb1272079052"
STOCK = {
    "/usr/bin/noctalia-greeter": "3f87686e4b191cca135d5f26b1712fca32284dc5001f1939d12f11fc3e973cbc",
    "/usr/bin/noctalia-greeter-compositor": "23b0a1aad8ce6fb26c4e989a657cdaef6561bba64374cfe9e034b4374921d5e4",
    "/usr/bin/noctalia-greeter-session": "45fdea665cc0048c46e91bb0d3db816e3ff41d661955ad98802b7e761b5668ab",
    ORIGINAL: "3197b51ef22c81743a6d7b807211adee7f90444a6c397d9f99f3c37e1930f14b",
    str(ASSETS / "noctalia.svg"): "eb619ea9d78c0306324e275e170d1d81712e12fa0cfce22c155cfb449cdc3c78",
}


def checked(path, expected):
    data = path.read_bytes()
    if sha256(data).hexdigest() != expected:
        raise SystemExit(f"Unexpected build or modified file: {path}")
    return data


def prepare(pkg, digest):
    for name, value in STOCK.items():
        checked(Path(name), value)
    factory = checked(FACTORY, "f7dbae692f70dabb81e79217721645fc469966e3facc10f3fa29efa472a58887")
    config = factory.replace(ORIGINAL.encode(), bytes(BASE / "guard"))
    session = tomllib.loads(config.decode())["default_session"]
    if session["user"] != "greeter" or not session["command"].endswith(" --session Niri"):
        raise SystemExit("Unexpected Astral session")
    client = checked(pkg / "noctalia-greeter", digest)
    wallpaper = checked(pkg / "assets/wallpaper-ruins.jpg", WALL)
    guard = checked(HERE / "guard", "d444e2a829b48383c025aef88fb92e5a1333a19b989bf24363b8e4d0229bbb69")
    dropin = checked(HERE / OVERRIDE.name, "f7ac7bcd1a6c65bcc6d429423ede318dc5af3a1ee50d4edc05eb4d70312c6145")
    hashes = {**STOCK, BASE / "noctalia-greeter": digest, BASE / "assets/wallpaper-ruins.jpg": WALL}
    manifest = "".join(f"{h}  {p}\n" for p, h in hashes.items()).encode()
    return {
        BASE / "noctalia-greeter": (client, 0o755),
        BASE / "assets/wallpaper-ruins.jpg": (wallpaper, 0o644),
        BASE / "assets/fonts": (ASSETS / "fonts", None),
        BASE / "assets/noctalia.svg": (ASSETS / "noctalia.svg", None),
        BASE / "expected.sha256": (manifest, 0o644),
        BASE / "guard": (guard, 0o755),
        CONFIG: (config, 0o644),
        OVERRIDE: (dropin, 0o644),
    }


def write_new(path, data, mode):
    if mode is None:
        path.symlink_to(data)
        return
    # Link only complete files. Never follow or replace existing targets.
    with tempfile.NamedTemporaryFile(dir=path.parent) as tmp:
        tmp.write(data)
        tmp.flush()
        os.fchmod(tmp.fileno(), mode)
        os.fsync(tmp.fileno())
        os.link(tmp.name, path)


def verify_unit(unit_dir):
    env = {"PATH": "/usr/bin", "SYSTEMD_UNIT_PATH": f"{unit_dir}:"}
    subprocess.run(["/usr/bin/systemd-analyze", "verify", "greetd.service"], env=env, check=True)


def install(files, root):
    live = root == Path("/")
    target = lambda p: root / p.relative_to("/")
    if any(os.path.lexists(target(p)) for p in (BASE, CONFIG, OVERRIDE)):
        raise SystemExit("Frame files already exist. Refusing to overwrite them.")
    created = []
    try:
        for directory in (BASE, BASE / "assets", OVERRIDE.parent):
            path = target(directory)
            if directory == OVERRIDE.parent and path.is_dir() and not path.is_symlink():
                continue
            path.mkdir(mode=0o755, parents=not live)
            created.append(path)
        for dest, (data, mode) in files.items():
            path = target(dest)
            if not live:
                path.parent.mkdir(parents=True, exist_ok=True)
                if dest in (BASE / "guard", BASE / "expected.sha256", CONFIG):
                    data = data.replace(bytes(BASE), bytes(target(BASE)))
            if dest == OVERRIDE:
                if live:
                    subprocess.run(["/usr/bin/restorecon", "-R", str(BASE.resolve()), str(CONFIG)], check=True)
                    if OVERRIDE.parent in created:
                        subprocess.run(["/usr/bin/restorecon", str(OVERRIDE.parent)], check=True)
                    subprocess.run(["/usr/bin/setpriv", "--reuid=greeter", "--regid=greeter", "--clear-groups",
                                    str(BASE / "guard"), "--check"], cwd="/", env={"PATH": "/usr/bin"}, check=True)
                else:
                    subprocess.run([target(BASE) / "guard", "--check"], check=True)
            write_new(path, data, mode)
            created.append(path)
        if live:
            subprocess.run(["/usr/bin/restorecon", str(OVERRIDE)], check=True)
        verify_unit(target(OVERRIDE).parent.parent)
        if live:
            subprocess.run(["/usr/bin/systemctl", "daemon-reload"], check=True)
    except BaseException:
        for path in reversed(created):
            if path.is_symlink() or path.is_file():
                path.unlink()
            elif path.is_dir():
                path.rmdir()
        if live:
            subprocess.run(["/usr/bin/systemctl", "daemon-reload"], check=False)
        raise


def main():
    if len(sys.argv) != 4 or sys.argv[1] not in ("check", "install"):
        raise SystemExit("Usage: install.py check|install /absolute/path/to/pkg <binary-sha256>")
    os.umask(0o022)
    files = prepare(Path(sys.argv[2]), sys.argv[3])
    if sys.argv[1] == "check":
        if os.getuid() == 0:
            raise SystemExit("Run check as your normal user")
        with tempfile.TemporaryDirectory() as root:
            install(files, Path(root))
            base = Path(root) / BASE.relative_to("/")
            (base / "assets/wallpaper-ruins.jpg").unlink()
            if subprocess.run([base / "guard", "--check"]).returncode == 0:
                raise SystemExit("Guard failed to reject a missing wallpaper")
        # A failed preflight must not leave the service override or any payload.
        with tempfile.TemporaryDirectory() as root:
            broken = {**files, BASE / "expected.sha256": (b"bad manifest\n", 0o644)}
            try:
                install(broken, Path(root))
            except subprocess.CalledProcessError:
                if any((Path(root) / path.relative_to("/")).exists() for path in files):
                    raise SystemExit("Partial install remained after rollback")
            else:
                raise SystemExit("Guard accepted an invalid manifest")
        print("Frame manifest, Niri discovery and systemd override passed.")
    elif os.getuid() == 0:
        install(files, Path("/"))
        print("Installed Frame. The active session was left running.")
    else:
        raise SystemExit("Installation requires administrator authorization.")


if __name__ == "__main__":
    main()
