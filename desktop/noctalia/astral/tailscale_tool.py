"""Interactive prompts for Tailscale actions that need text or file paths."""

import shlex
import subprocess
import sys
from pathlib import Path


def main(mode, argument=None):
    if mode == "set":
        subprocess.run(["tailscale", "get", argument], check=True)
        value = input(f"New {argument} (empty to clear): ")
        args = ["set", f"--{argument}={value}"]
    elif mode in ("send", "receive"):
        value = input("File to send: " if mode == "send" else "Destination directory: ")
        if not value:
            return
        path = Path(value).expanduser()
        if mode == "send" and path.is_file():
            args = ["file", "cp", str(path.resolve()), argument + ":"]
        elif mode == "receive" and path.is_dir():
            args = ["file", "get", str(path.resolve())]
        else:
            sys.exit("Invalid path")
    elif mode == "cli":
        subprocess.run(["tailscale", argument, "--help"])
        args = [argument, *shlex.split(input(f"tailscale {argument} "))]
    else:
        sys.exit("Unknown action")

    print(shlex.join(["tailscale", *args]))
    if input("Run this command? [y/N] ").lower() != "y":
        return
    result = subprocess.run(["tailscale", *args])
    if result.returncode and mode == "set" and input("Retry as administrator? [y/N] ").lower() == "y":
        result = subprocess.run(["pkexec", "/usr/bin/tailscale", *args])
    return result.returncode


if __name__ == "__main__":
    try:
        sys.exit(main(*sys.argv[1:]))
    except (KeyboardInterrupt, EOFError):
        sys.exit(1)
