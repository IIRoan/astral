# Solace

The [Focus bar](../focus.toml), Noctalia panels, window borders and linked apps
share the [Solace palette](Solace.json). Inbox uses the light and dark
[Solace Mail colors](https://github.com/IIRoan/solace/blob/ce3780ac1fbe160e75f0095b76828b04f4c4cd1e/apps/web/app/globals.css)
and [Inter Variable](../astral/fonts/LICENSE.txt). The bar sets its own font
so changing it leaves the [Frame greeter](../frame) and lock screen fonts alone.

## First login

Choose **Astral** at login to use the [Niri layout](solace.kdl), [Noctalia
profile](solace.toml), plugin, palette and Ruins wallpaper. The session keeps
its Noctalia configuration, data and state in an `astral/desktop` directory
under the corresponding XDG locations. Ordinary Niri keeps its own config.
Set Astral overrides in `~/.config/astral/desktop/niri/local.kdl`.

**Super+Space** opens the centered Simple launcher with search at the bottom
and no category strip. Start typing in the Niri overview to search. Session
actions are also searchable. Panels have no border or shadow. The session
menu floats, the screen corners are 8 px and the lock screen fades in.

Astral reads these defaults on each login from the image. An existing Astral
profile that still links to the image picks up changes on update. Choices
saved in Noctalia Settings and user-owned profiles take precedence. No
launcher history, pins, location, accounts or monitor names are imported.

Astral adds read-only defaults for Foot, GTK 3 and GTK 4 to the session's
XDG search paths. It advertises a dark preference to apps through GSettings.
The [image build](defaults.py) reads the same palette as the shell. Personal
Foot settings and explicit desktop preferences take precedence. At logout
Astral restores the original search paths for activated apps.

Applications with their own theme engines can still look different. App
templates and desktop color-scheme sync stay off by default. Enable specific
templates in Noctalia Settings only if you want to change the corresponding
app across sessions.

Niri starts [the layout helper](layout.py) with the active outputs. It renders
private artwork under `$XDG_DATA_HOME/astral/desktop/noctalia/solace` using
a generic icon if the account has no portrait. It writes `zz-astral-frame.toml`
in Astral's Noctalia config directory. Remove the first comment to manage
that file yourself. The layout refreshes on the next Astral login.
If any display is smaller than 1280 × 720 logical pixels or outside the
supported aspect ratios (1.59 to 1.90), Noctalia uses its regular lock screen.

## Manual setup for an older installation

Copy `Solace.json` into `~/.config/noctalia/palettes/` and select **Solace**
under custom palettes in Noctalia. Choose the Ruins image from
`/usr/local/bin/astral-frame/assets/wallpaper-ruins.jpg` for the desktop.
Check per-display overrides when switching the wallpaper.

Noctalia can generate matching styles for Niri, GTK 3 and 4, Foot and btop.
Starship, Zen, Zed and Discord use community templates. For a Flatpak Zen
profile, point the Zen templates at its own `chrome` directory and import
their outputs from `userChrome.css` and `userContent.css`. For Vesktop,
use [vesktop.css](vesktop.css) as a user template, output it to
`$XDG_CONFIG_HOME/vesktop/themes/Solace.theme.css` and select Solace in Themes.
Keep profile-specific paths in the local Noctalia configuration.

### Command+L on an older installation

The shortcut calls Noctalia's session lock. Its wallpaper is generated once
from the installed Frame artwork, Astral logo and local AccountsService avatar.
Run as the desktop user from this directory after installing Frame, and rerun
after changing the avatar.

```sh
dest="${XDG_DATA_HOME:-$HOME/.local/share}/noctalia/solace"
install -d -m 700 "$dest"
node layout.cjs "$dest/frame.svg"
```

Keep the generated SVG private. Merge the visual settings in
[lockscreen.toml](lockscreen.toml) with the existing lock settings using
the absolute SVG path. The example uses one 1920 × 1080 output. Use the
connector name in place of `DP-3` in the widget IDs and output fields.
For additional displays, repeat the three widgets with unique IDs and
append those IDs to the same `widget_order` list.

Noctalia draws the date, time and compact unlock controls over the artwork.
With `show_unlock_hint = false`, the idle hint and routine authentication
prompts stay hidden. Errors and Caps Lock warnings still appear above
the centered field in stock Noctalia. Set the shell font to Adwaita Sans
for matching panels, the password field and the synced greeter.
The compact layout omits media, weather and the power menu. The boot greeter
has its own account, session and power controls.
