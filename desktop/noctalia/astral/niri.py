"""One-shot Niri IPC for Astral's Noctalia launcher providers and Focus bar."""

import json
import os
import socket
import sys


def request(stream, message):
    stream.write(json.dumps(message).encode() + b"\n")
    stream.flush()
    reply = json.loads(stream.readline())
    if "Ok" not in reply:
        raise ValueError("Niri rejected the request")
    return reply["Ok"]


def label(workspace):
    number = str(workspace["idx"])
    name = workspace["name"]
    title = f"{number} · {name}" if name and name != number else f"Workspace {number}"
    return f"{title} · {workspace['output']}"


def window_title(window):
    return window["title"] or window["app_id"] or "Untitled window"


def choices(mode, workspaces, windows):
    if mode not in ("bring", "send"):
        raise ValueError("Unknown launcher action")
    here = next((ws for ws in workspaces if ws["is_focused"]), None)
    if not here:
        return {"error": "No workspace has focus"}
    others = {
        ws["id"]: ws for ws in workspaces if ws["output"] and ws["id"] != here["id"]
    }
    rows = []
    if mode == "bring":
        for window in windows:
            source = others.get(window["workspace_id"])
            if not source:
                continue
            title = window_title(window)
            app = window["app_id"] or ""
            subtitle = " · ".join(filter(None, (app, label(source))))
            rows.append({
                "id": f"{window['id']}:{source['id']}:{here['id']}",
                "title": title, "subtitle": subtitle, "icon": app or None,
                "search": f"{app} {title} {label(source)}",
            })
    else:
        by_id = {w["id"]: w for w in windows}
        # A layer-shell launcher can take keyboard focus from the active window.
        active = by_id.get(here["active_window_id"])
        if not active or active["workspace_id"] != here["id"]:
            return {"error": "No active window to send"}
        def display_order(ws):
            return ws["output"] != here["output"], ws["output"], ws["idx"]

        for ws in sorted(others.values(), key=display_order):
            occupant = by_id.get(ws["active_window_id"])
            preview = window_title(occupant) if occupant else "Empty"
            rows.append({
                "id": f"{active['id']}:{here['id']}:{ws['id']}",
                "title": label(ws), "subtitle": f"Send {window_title(active)} · {preview}",
                "number": str(ws["idx"]), "search": f"{label(ws)} {preview}",
            })
    return {"rows": rows}


def run(stream, mode, selection=None):
    if mode == "focus":
        # A compositor ID still identifies the right monitor if its indices change.
        target = int(selection)
        request(stream, {"Action": {"FocusWorkspace": {"reference": {"Id": target}}}})
        return {"ok": True}

    spaces = request(stream, "Workspaces")["Workspaces"]
    # Niri's column actions have no window argument. If focus moved while
    # the menu was open, never apply them to the new active window.
    columns = {"left": "MoveColumnLeft", "right": "MoveColumnRight", "maximize": "MaximizeColumn"}
    if mode in columns:
        if not any(ws["is_focused"] and ws["active_window_id"] == int(selection) for ws in spaces):
            return {"error": "Focus that window first, then reopen its menu."}
        request(stream, {"Action": {columns[mode]: {}}})
        return {"ok": True}

    windows = request(stream, "Windows")["Windows"]
    options = choices(mode, spaces, windows)
    if selection is None:
        return options

    # Revalidate the source, destination and active workspace at activation time.
    if not any(row["id"] == selection for row in options.get("rows", [])):
        return {"error": "The window or workspace changed. Search again."}
    window, _, target = map(int, selection.split(":"))
    # Numeric CLI indices refer to the source monitor. The IPC Id is unique
    # across monitors and stays stable when empty workspaces are removed.
    request(stream, {"Action": {"MoveWindowToWorkspace": {
        "window_id": window, "reference": {"Id": target}, "focus": False,
    }}})
    moved = request(stream, "Windows")["Windows"]
    if not any(w["id"] == window and w["workspace_id"] == target for w in moved):
        return {"error": "The window could not be moved. Search again."}
    if mode == "bring":
        request(stream, {"Action": {"FocusWindow": {"id": window}}})
    return {"ok": True}


if __name__ == "__main__":
    try:
        with socket.socket(socket.AF_UNIX) as sock:
            sock.settimeout(1)
            sock.connect(os.environ["NIRI_SOCKET"])
            with sock.makefile("rwb") as stream:
                print(json.dumps(run(stream, *sys.argv[1:])))
    except (OSError, KeyError, ValueError):
        print(json.dumps({"error": "Could not complete the request in Niri."}))
