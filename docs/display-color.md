# Per-monitor SDR RGB range correction

The Acer XB253Q with EDID vendor `ACR` and serial `TH5EE0088525` loses detail
at both ends of the SDR range on this machine: near-white `#f4f4f8` blends
into white, while dark browns such as `#191715` appear nearly black.

A neutral ramp encoded into the standard 16–235 RGB range restored both
the browns and the light-gray separation in a native comparison against the
MSI display, at the original 1920×1080 / 239.760 Hz mode. This supports a
full-range/limited-range mismatch in the display path; it does not identify
whether the monitor, dock, or driver causes that mismatch. This is a visually
verified range correction, not a measured ICC calibration.

The earlier `0.90` gain-only profile recovered highlights but left shadows
too dark. The replacement sets both endpoints:

```text
output = 16/255 + input × 219/255
black endpoint = 16/255  = 0.06274509803921569
white endpoint = 235/255 = 0.9215686274509803
```

## Implementation

`astral-display-color.service` runs an unprivileged Wayland client. It matches
the vendor, model, and serial in the kernel's EDID against the profile in
`/usr/share/astral/display-color/acer-xb253q.env`. Connector names may change
after reconnecting. A second XB253Q with a different serial stays untouched,
as do the laptop panel and other monitors. Ambiguous connector names across
DRM devices are skipped.

Only the matched output receives a `wlr-gamma-control` object. All three
channels use the same linear ramp between the configured black and white
endpoints. `--gain` retains its existing meaning as the white endpoint;
`--black-level` defaults to zero for compatibility with existing invocations.
The shipped 16-bit ramp begins at RGB `(4112, 4112, 4112)` and ends at
`(60395, 60395, 60395)`.

The client does not change the monitor's mode, layout,
hardware picture settings, or browser preferences. Hotplug events reapply the
profile, a changed EDID releases it within five seconds, and the user service
restarts if the compositor connection fails. Until a monitor matches, the
client sleeps until the compositor reports a change. Stopping the service releases gamma control and
restores the compositor's original gamma state.

Fresh installations use the user-unit preset. Existing accounts receive a
separate, one-time migration through the deferred `update-user-setup` helper;
their existing update-timer marker does not skip this migration. The image
enables the service for all users, so a disable does not last. Mask it to turn
it off for good.

The protocol permits one gamma-control owner per output. Other gamma clients,
including Noctalia Night Light, cannot independently adjust the Predator
while this profile owns it. Other outputs are not claimed. If another client
already owns the Predator, the service reports that and retries every ten
seconds. Disable this service before using a different gamma client for this
monitor.

## Inspect, override, or disable

Check the match without changing color:

```bash
/usr/libexec/astral/display-color --vendor ACR --model XB253Q \
    --serial TH5EE0088525 --gain 0.9215686274509803 \
    --black-level 0.06274509803921569
systemctl --user status astral-display-color.service
journalctl --user -u astral-display-color.service
```

To adjust the profile, put overrides in `/etc/astral/display-color.env` or
`~/.config/astral/display-color.env`, then restart the service:

```ini
ASTRAL_DISPLAY_GAIN=0.9215686274509803
ASTRAL_DISPLAY_BLACK_LEVEL=0.06274509803921569
```

The accepted white endpoint range is 0.5–1.0; the black endpoint range is
0.0–0.2. The neutral combination of white 1.0 and black 0.0 leaves the output
unclaimed. White 1.0 with a raised black endpoint still applies a ramp.
To disable correction and restore the original gamma state:

```bash
systemctl --user mask --now astral-display-color.service
```

Re-enable it with `systemctl --user unmask astral-display-color.service` and
`systemctl --user enable --now astral-display-color.service`.

## Older installed image

Until this machine boots an image whose client accepts `--black-level`, its
user service uses `~/.local/libexec/astral/display-color-launch` through
`~/.config/systemd/user/astral-display-color.service.d/30-range-client.conf`.
That launcher selects the image client when it supports the option and
otherwise runs the local `display-color-range` binary. The same image service
and user override file control the correction; no extra gamma owner is added.

Once the updated image is installed, the local launcher and drop-in can be
removed to use the vendor unit directly. Remove the user endpoint overrides
as well to follow future image profile defaults. The older November preview
unit remains skipped when the image provides the client.

## Validation

`tests/test_display_color.py` compiles the actual image client and runs it
against a private Wayland compositor with synthetic EDIDs. It verifies ramp
contents, the shipped profile against fixed 16-bit studio-range endpoints,
exact-device isolation, reconnects under a new connector name, release on exit
or identity changes, competing-client rejection/retry, invalid endpoints,
and check-only behavior. It never connects to the real desktop. The client is
built by `mkosi.build.chroot` using build-only compiler/header packages. The
post-installation hook requires its `--black-level` interface on both image
architectures, so an older client cannot silently ship with the new service.
