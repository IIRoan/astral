# Astral for Noctalia

## Focus · Inbox

The [Focus layout](../focus.toml) uses a 36-pixel bar with Slim and Meters.
Inbox uses Solace’s Inter Variable for the entire bar. The image installs
the [font](fonts/LICENSE.txt) through fontconfig. Standalone plugin copies
load it directly in Noctalia.
The clock and window title use semibold text.
Each display shows its own active window and numbered Niri workspaces.
A small filled square marks the active workspace.
The [Solace theme](../solace) supplies the bar, panel and meter colors.

| Control | Action |
| --- | --- |
| Time or date | Open the calendar |
| CPU, memory or temperature meter | Open the system monitor |
| Watts or bolt | Open the power history. Right-click any performance meter for the same view |
| Workspace number | Click to focus or scroll to cycle through this display's workspaces |
| App icon or name | Show the workspace's windows, launcher actions and column controls |
| Window title or magnifier | Open the native launcher. Scroll to cycle windows in column order |
| Tray icons | Use each running app’s own actions and menu |
| Tailscale dots beside Network | Hover for your IP and exit node. Click to open Tailscale and choose direct internet or an exit node. |
| Volume | Scroll to adjust. Right-click or middle-click to mute |
| Brightness | Scroll to adjust on displays that Noctalia can control |
| Plane beside the battery | Hover for the last verified Travel Mode status. Open Travel Mode in the launcher to check the disk |
| Battery | Open Noctalia’s Power tab |
| Power profile beside the battery | Click to cycle forward, right-click to go back, or scroll. Middle-click to return to Balanced |
| Sliders | Click for Control Center or right-click for full settings |

The dots dim when disconnected and use the accent color for an active exit
node or the error color for an offline one. Click an IP or DNS name to copy it.
Devices includes ping, SSH and Taildrop. Accounts shows the current login without authentication. Choose Switch account to list saved profiles.
Preferences reads the installed client's settings. Tools includes diagnostics,
file receipt, the admin console and a command list from the installed CLI.
Text settings, file paths and advanced commands open in Foot for input.
Tailscale is off on a new install. Open the panel, choose **Turn on Tailscale**
and then **Connect** to sign in. It then starts with the computer.
Tailscale may ask for administrator authentication when changing settings or
listing profiles. You have one minute to answer before Noctalia cancels the
change. Reopen the panel to refresh after external changes. All bars share one
status check every 15 seconds, or every minute while Tailscale is not running.
Changes made in the panel show at once.

Focus listens to Niri's event stream. It reads Noctalia's cached system
metrics every two seconds. Each meter has ten segments spanning 0–100%
for CPU and memory, or 0–100 °C for temperature. The readings
and meter segments gradually turn red between the activity
and critical thresholds in `[system.monitor]`. Memory uses the percentage
of installed RAM for color and shows the amount used in GiB. Plugin
labels inherit the bar’s font family, size and weight. Below 1360 logical
pixels, the bar keeps the numbers and drops the meter segments. The center
narrows to keep workspace buttons clear of the readings. Temperature and
brightness appear only when the corresponding hardware is available.

Noctalia’s tray shows registered apps inline, including passive ones. Focus
hides the Fcitx keyboard indicator. The battery icon and percentage
share one button and tooltip. The widget reads status and capacity from
Linux sysfs every five seconds and shows a bolt only while charging. On a
laptop with two batteries it shows their combined charge, weighted by capacity.

The device, calendar and session widgets use Noctalia's own controls. The launcher
handles keyboard input because [bar widgets cannot take keyboard focus](https://docs.noctalia.dev/noctalia/v5.7.0/plugins/development/declarative-ui/).

## Power profiles and CPU watts

The [power profile widget](https://docs.noctalia.dev/noctalia/v5.7.0/bar/widgets/power-profile/)
uses the modes exposed by UPower. Astral maps Power Saver, Balanced and
Performance to the corresponding TuneD profiles. Switching modes works
independently of the optional wattage service.

The bolt beside the temperature shows average CPU package power over two
seconds. It uses the change in the [Intel RAPL package energy counter](https://docs.kernel.org/power/powercap/powercap.html).
TDP and profile power limits describe design targets and limits. Battery
drain and wall power cover different devices. Hover over the meters to see
the package reading on displays narrower than 1800 logical pixels.
Missing or stale samples disappear automatically.

Click the bolt to open a standalone CPU package power graph. Select **1 min**
or **5 min** and hover over the graph to read a sampled value and time.
The average and peak use only available samples in the selected window.
The bottom row shows the current sustained and boost limits separately.
History lives in memory and starts over after a reload, suspend or a long
gap in the readings. Click the CPU, memory or temperature meter to open
Noctalia’s System tab.

The image starts the [sampler](../power/cpu_power.py) with the user manager
on systems with an Intel `package-0` counter. It requires a private primary group
named after the user with the same numeric ID (1000 or higher).
Systemd opens the counter read-only and passes it to an unprivileged process.
The process writes only rounded watts in `/run/astral-cpu-power-$UID/watts`
for that group. The raw sensor permissions stay unchanged.

On an older image without the service, review the
[unit](../power/astral-cpu-power@.service) and sampler first.

```bash
sudo install -D -m 0644 desktop/noctalia/power/cpu_power.py /usr/local/libexec/astral/cpu_power.py
sed 's|/usr/libexec/astral/cpu_power.py|/usr/local/libexec/astral/cpu_power.py|g' \
    desktop/noctalia/power/astral-cpu-power@.service | sudo tee /etc/systemd/system/astral-cpu-power@.service >/dev/null
sudo systemctl daemon-reload
sudo systemctl enable --now "astral-cpu-power@$USER.service"
cat "/run/astral-cpu-power-$USER/watts"   # first sample after two seconds
```

To remove that manual instance from startup, run
`sudo systemctl disable --now "astral-cpu-power@$USER.service"`. Then remove
`/etc/systemd/system/astral-cpu-power@.service`, which would otherwise replace
the unit from newer images.
The bar keeps the other meters and the profile switcher.

## Launcher

Move windows between Niri workspaces and displays from Noctalia's launcher.
The plugin adds two [launcher providers](https://docs.noctalia.dev/noctalia/v5.7.0/plugins/development/entries/).
They only run when you type their prefix.

| In the launcher | Press Enter to |
| --- | --- |
| `/bring` or `/bring firefox` | Bring a window from another workspace here and focus it |
| `/send` or `/send 2` | Send the active window to a destination and stay here |
| `/send HDMI` | Find destinations by display name |
| Noctalia's built-in `/win` | Go to an existing window where it is |

Use **Super+Space** to open the launcher on Astral. Use the arrow keys to select
a row and Esc to cancel. A number after `/send` matches only that workspace
number. When displays share a number, the current display comes first.
Check the connector shown on the row before pressing Enter.

## Try the local checkout

The Astral session already has the plugin, bar and palette. The following
instructions modify the ordinary Noctalia profile for development or older
installations without a plugin link.

Tested with Noctalia 5.8.0, Niri 26.04 and Python 3. From the Astral repository
root, make a [local plugin link](https://docs.noctalia.dev/noctalia/v5.7.0/plugins/development/workflow/)
and enable it in the current Noctalia session.

```bash
plugins="${XDG_DATA_HOME:-$HOME/.local/share}/noctalia/plugins"
mkdir -p "$plugins"
ln -sT "$PWD/desktop/noctalia/astral" "$plugins/astral"
noctalia msg plugins enable iiroan/astral
```

The link points to this checkout. Luau edits can reload in a running session.

To use Focus, enable the plugin first, then merge the bar and widget sections
from `desktop/noctalia/focus.toml` into your Noctalia settings. Back up
`~/.local/state/noctalia/settings.toml` first. Settings there take precedence
over files in `~/.config/noctalia/`. Replace the existing `[bar.default]`
layout and merge any existing widget tables by name to avoid duplicate TOML
keys. Run `noctalia msg config-reload` to apply the layout. The launcher
providers also work independently of the bar.

To remove this copy, restore your previous bar and reload Noctalia before
running the following from the same repository root.

```bash
plugins="${XDG_DATA_HOME:-$HOME/.local/share}/noctalia/plugins"
noctalia msg plugins disable iiroan/astral
if [ "$(readlink "$plugins/astral")" = "$PWD/desktop/noctalia/astral" ]; then
    unlink "$plugins/astral"
fi
```

## How window moves work

Noctalia renders and ranks the results. The Luau providers share a short-lived
snapshot per search and coalesce overlapping requests. The Python helper talks
to [Niri's IPC socket](https://github.com/niri-wm/niri/blob/v26.04/niri-ipc/src/lib.rs)
using the standard library. It uses workspace IDs because positional indices
can repeat across displays. It checks that the original move still makes sense
when you press Enter, then verifies the destination before focusing a window.
Window moves require no polling, background helper or change to Niri's bindings.

## Check the plugin

```bash
noctalia plugins lint desktop/noctalia/astral
for test in tests/test_astral_*.lua; do luajit "$test"; done
SRCDIR="$PWD" build-scripts/ensure-tool luau
python3 -B -m unittest discover -s tests -p 'test_astral_*.py' -v
python3 -B -m unittest discover -s tests -p 'test_noctalia_setup.py' -v
```

The unit tests use scripted compositor replies. For a live check, open two
windows on different workspaces. Bring the other window here, then send it
back. Confirm that the original window regains focus and the workspace stays
put.
