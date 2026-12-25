# Frame for Astral

Image builds run `/usr/libexec/astral/noctalia-greeter-guard --check` to
verify that Frame can start with the packaged greeter version and assets.
A missing asset or session fails the build. A new greeter version in Fedora
does not: the image ships with the stock login screen and CI shows a warning,
so other updates keep arriving. To bring Frame back, review the patch and
refresh the pinned source, checksum and guard together.

Astral builds Frame from [Noctalia Greeter 1.7.3](https://github.com/noctalia-dev/noctalia-greeter/tree/v1.7.3) as part of the bootc image. The factory login manager launches it automatically. The image keeps the distribution's compositor, greeter and Niri session launcher. If the installed greeter version changes, an asset is missing or Frame exits with an error, the guard falls back to the packaged greeter. Both clients require a discoverable Niri session. Astral is the factory default. The session picker also offers ordinary Niri and other installed desktops. If the Astral entry is missing, the guard selects Niri.
It uses Astral's packaged logo and [Ruins from Solace](https://github.com/IIRoan/solace/blob/a1759cc578427ee7504957ffea8afb8e0ed621ba/apps/web/public/assets/wallpaper-ruins.jpg).
The image is downloaded at build time. The installed greeter needs no network or access to the user's home directory. The [Solace desktop theme](../solace) reuses the installed image for the desktop and lock screen.

The left pane fits the painting to each display and keeps its figure clear of the clock. The right pane uses Noctalia's account picker, password field, session chooser and power actions. Below 820 × 500 logical pixels the panel uses the upstream centered layout. The default and synced palettes get Frame's dark surfaces and warm accent. Other palettes remain selectable. The native greeter still reads synced preferences. Frame does not modify desktop wallpaper, lock screen, PAM, account selection, session launch code or the sync service.

## Remove an old standalone installation

Early versions of Frame were installed by hand under `/usr/local/bin`. The
image now provides Frame, so remove that copy. The commands also work from a
text console. Save your work and reboot normally afterwards. Restarting greetd
from a running desktop can end the session.

```sh
sudo rm /etc/systemd/system/greetd.service.d/80-astral-frame.conf
sudo systemctl daemon-reload
sudo rm /etc/greetd/astral-frame.toml
sudo rm -r /usr/local/bin/astral-frame
```

Upstream license terms are in `LICENSE.noctalia`. The artwork retains its original ownership.
