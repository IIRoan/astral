"""Build read-only application defaults for the Astral session in the image."""

import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


def foot_config(colors):
    term = colors["terminal"]
    lines = ["font=Maple Mono NF:size=14", "", "[colors-dark]"]
    for key in ("foreground", "background"):
        lines.append(f"{key}={term[key][1:]}")
    for group, prefix in (("normal", "regular"), ("bright", "bright")):
        for i, key in enumerate(("black", "red", "green", "yellow", "blue", "magenta", "cyan", "white")):
            lines.append(f"{prefix}{i}={term[group][key][1:]}")
    lines.extend([
        f"selection-foreground={term['selection_fg'][1:]}",
        f"selection-background={term['selection_bg'][1:]}",
        f"cursor={term['cursor_text'][1:]} {term['cursor'][1:]}",
    ])
    return "\n".join(lines) + "\n"


def gtk_css(colors, version):
    base = "Adwaita/gtk-dark.css" if version == 3 else "Default/Default-dark.css"
    lines = [f'@import url("resource:///org/gtk/libgtk/theme/{base}");']
    roles = {
        "accent_color": "primary", "accent_bg_color": "primary", "accent_fg_color": "on_primary",
        "error_bg_color": "error", "error_fg_color": "on_error",
        "theme_selected_bg_color": "primary", "theme_selected_fg_color": "on_primary",
        "theme_bg_color": "surface", "theme_fg_color": "on_surface",
        "theme_base_color": "surface", "theme_text_color": "on_surface",
    }
    for role in ("window", "view", "headerbar", "sidebar", "popover", "card", "dialog"):
        raised = role in ("sidebar", "popover", "card") or (role == "headerbar" and version == 3)
        roles[f"{role}_bg_color"] = "surface_container" if raised else "surface"
        roles[f"{role}_fg_color"] = "on_surface"
    for name, key in roles.items():
        lines.append(f"@define-color {name} {colors[key]};")
    if version == 4:
        lines.append(":root {")
        for name, key in roles.items():
            lines.append(f"  --{name.replace('_', '-')}: {colors[key]};")
        lines.append("}")
    lines.extend([
        ".background, .background:backdrop, .view { background-color: @window_bg_color; color: @window_fg_color; }",
        "headerbar { background: @headerbar_bg_color; color: @headerbar_fg_color; }",
        ".sidebar { background-color: @sidebar_bg_color; color: @sidebar_fg_color; }",
        "selection, row:selected { background-color: @accent_bg_color; color: @accent_fg_color; }",
    ])
    return "\n".join(lines) + "\n"


def build(root):
    colors = json.loads(Path(__file__).with_name("Solace.json").read_text())["dark"]
    foot = root / "xdg/foot"
    foot.mkdir(parents=True, exist_ok=True)
    (foot / "foot.ini").write_text(foot_config(colors))
    # GTK 4 can start before a settings portal is available.
    gtk = root / "xdg/gtk-4.0"
    gtk.mkdir(parents=True, exist_ok=True)
    (gtk / "settings.ini").write_text("[Settings]\ngtk-theme-name=Solace\n")
    for version in (3, 4):
        theme = root / f"share/themes/Solace/gtk-{version}.0"
        theme.mkdir(parents=True, exist_ok=True)
        (theme / "gtk.css").write_text(gtk_css(colors, version))

    # Compile Fedora's own interface schema in a private data directory. Only
    # defaults change. Existing user and administrator values remain in dconf.
    dest = root / "share/glib-2.0/schemas"
    dest.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as work:
        for file in ("org.gnome.desktop.interface.gschema.xml", "org.gnome.desktop.enums.xml"):
            shutil.copyfile(Path("/usr/share/glib-2.0/schemas") / file, Path(work) / file)
        (Path(work) / "90-astral.gschema.override").write_text(
            "[org.gnome.desktop.interface]\ncolor-scheme='prefer-dark'\ngtk-theme='Solace'\n"
        )
        subprocess.run(["glib-compile-schemas", "--strict", "--targetdir", dest, work], check=True)


if __name__ == "__main__":
    build(Path(sys.argv[1]))
