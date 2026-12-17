# Frame for Astral

Image builds run `/usr/libexec/astral/noctalia-greeter-guard --check` to
verify that Frame can start with the packaged greeter version and assets.
When updating the package, review the patch and refresh the pinned source,
checksum and guard together. The runtime fallback stays available after an
incompatible local update.

Astral builds Frame from [Noctalia Greeter 1.7.3](https://github.com/noctalia-dev/noctalia-greeter/tree/v1.7.3) as part of the bootc image. The factory login manager launches it automatically. The image keeps the distribution's compositor, greeter and Niri session launcher. If the installed greeter version changes, an asset is missing or Frame exits with an error, the guard falls back to the packaged greeter. Both clients require a discoverable Niri session. Astral is the factory default. The session picker also offers ordinary Niri and other installed desktops. If the Astral entry is missing, the guard selects Niri.
It uses Astral's packaged logo and [Ruins from Solace](https://github.com/IIRoan/solace/blob/a1759cc578427ee7504957ffea8afb8e0ed621ba/apps/web/public/assets/wallpaper-ruins.jpg).
The image is downloaded at build time. The installed greeter needs no network or access to the user's home directory. The [Solace desktop theme](../solace) reuses the installed image for the desktop and lock screen.

The left pane fits the painting to each display and keeps its figure clear of the clock. The right pane uses Noctalia's account picker, password field, session chooser and power actions. Below 820 × 500 logical pixels the panel uses the upstream centered layout. The default and synced palettes get Frame's dark surfaces and warm accent. Other palettes remain selectable. The native greeter still reads synced preferences. Frame does not modify desktop wallpaper, lock screen, PAM, account selection, session launch code or the sync service.

## Manual installation on a previous image with Greeter 1.7.2

The following steps apply only to the earlier standalone installation on the pinned 1.7.2 image. Skip them on images that already ship Frame.

### Rebuild

Run from this directory on the matching Astral Fedora 45 image. The build downloads and checks the source archive and illustration, then compiles and runs 11 tests in rootless Podman with networking disabled. For offline rebuilds, set `FRAME_SOURCES` to an absolute directory containing `upstream.tar.gz` and `wallpaper-ruins.jpg` and use a local build image via `FRAME_IMAGE`.

```sh
~/.local/bin/zeron-check --memory 4G --timeout 600s -- bash build.sh
```

The last lines print the package directory and binary SHA-256. Review the patch and set `pkg` and `digest` to those values. The test deliberately removes a temporary image and supplies a bad checksum manifest to exercise fallback and cleanup. Two checksum errors are expected during this test.

```sh
~/.local/bin/zeron-check --memory 2G --timeout 60s -- /usr/bin/python3 -I install.py check "$pkg" "$digest"
pkexec /usr/bin/python3 -I "$PWD/install.py" install "$pkg" "$digest"
```

The installer pins the tested Astral files and refuses to replace an existing installation. It writes the greeter under `/usr/local/bin/astral-frame`, copies the factory config to `/etc/greetd/astral-frame.toml` with only the greeter path changed, and adds `80-astral-frame.conf` to greetd's systemd overrides. It checks Niri discovery as the greeter user before activation. It reloads unit definitions and leaves the active login service running. The new configuration takes effect at the next normal boot.

### Verify or roll back the standalone installation

```sh
/usr/local/bin/astral-frame/guard --check
systemctl cat greetd.service
```

The guard delegates to the packaged Astral guard if the pinned package changes, assets are missing, Niri is unavailable or Frame exits with an error. Rebase the patch and review the pinned checksums before enabling Frame on a new package. The stock greeter binary, factory configuration symlink and VT handling stay in place.

To return to the stock greeter, remove only Frame's override and reload unit definitions. The same commands work from a text console. Save work and reboot normally. Restarting greetd from a running desktop can terminate the session.

```sh
sudo rm /etc/systemd/system/greetd.service.d/80-astral-frame.conf
sudo systemctl daemon-reload
```

After booting the stock greeter, these optional commands remove Frame's remaining files before a fresh install.

```sh
sudo rm /etc/greetd/astral-frame.toml
sudo rm -r /usr/local/bin/astral-frame
```

Upstream license terms are in `LICENSE.noctalia`. The artwork retains its original ownership.
