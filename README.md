# Astral

<img src="assets/logos/logo-astral-badge.svg" width="180" alt="Astral logo" />

[![Artifact Hub](https://img.shields.io/endpoint?url=https://artifacthub.io/badge/repository/astral)](https://artifacthub.io/packages/search?repo=astral)

Astral is an opinionated Fedora bootc desktop built around Niri and Noctalia, on
top of Zirconium's container-focused image foundation.

## Included

- Niri with the Astral Focus bar, Solace theme and Frame login screen.
- Rootless Podman with Docker CLI compatibility.
- `docker compose` backed by `podman-compose`, with the Podman user socket
  enabled for Docker API-compatible tools.
- Virtual Machine Manager with a system QEMU/KVM backend and default NAT
  networking.
- Tailscale, running in the background and signed out until you connect it from
  the bar.
- Integrated wallpapers, [logos](docs/branding.md), and default dotfiles.
- A stable Fedora 45 bootc image for AMD64 and ARM64.

## Install

**[Download the Astral ISO (AMD64)](https://s3.roan.dev/install-latest.iso)** ·
[SHA-256 checksum](https://s3.roan.dev/install-latest.iso.sha256) ·
[Latest release](https://github.com/IIRoan/astral/releases/latest)

For a fresh installation on an Intel or AMD PC, boot from the ISO and choose
**Install Astral** to open the graphical Anaconda installer.

The standard image ships **Astral** and **Niri**. An OS image switch changes
which desktops are installed. GNOME and KDE Plasma are available at login
only when installed in the target system. Their settings alone cannot provide
a working session.

To switch an existing Fedora Atomic installation to Astral, run

```bash
sudo bootc switch ghcr.io/iiroan/astral:latest
```

For existing Fedora 44 installations, follow the [Fedora 45 upgrade guide](docs/fedora-45.md)
to check container networking and local login overrides before updating.

## Desktop Defaults

The [Frame greeter](desktop/noctalia/frame) defaults to **Astral**. Use the
session selector below the password field to choose **Niri** or another
installed session. Log out to switch back. The factory greetd command sets
the initial selection to Astral. A local greetd override can change it.

Astral starts Niri with a separate profile on the first login for each user.
It enables the [Focus bar](desktop/noctalia/astral), numbered workspaces,
performance meters, [Solace](desktop/noctalia/solace), Ruins wallpaper and
Frame lock screen. CPU watts appear on supported Intel systems.

### Laptop lid

In Astral and the default Niri session, closing the lid locks your session
and turns off the built-in display. Apps keep running on battery and AC
power. External monitors stay available. Opening the lid wakes the display
and leaves the session locked.

Choose **Suspend** before putting the laptop in a bag. To restore the
system lid policy for your account, run `systemctl --user mask --now
astral-lid.service`. To switch back, run `systemctl --user unmask
astral-lid.service` and log in again.

### Shortcuts

| Shortcut | Action |
| --- | --- |
| `Mod+Space` | Noctalia launcher |
| `Mod+S` | Control center |
| `Mod+Ctrl+Comma` | Noctalia settings |
| `Mod+L` | Lock session |
| `Alt+Tab` | Noctalia window switcher |
| `Mod+T` | Terminal |
| `Mod+E` | File manager |

### Profile locations

The Astral session keeps its settings separate even for users who already
have a Niri or Noctalia configuration. These paths follow the XDG base directories.

| Setting | Default path |
| --- | --- |
| Astral Niri overrides | `~/.config/astral/desktop/niri/local.kdl` |
| Astral Noctalia configuration | `~/.config/astral/desktop/noctalia/` |
| Astral Noctalia GUI settings | `~/.local/state/astral/desktop/noctalia/settings.toml` |
| Astral plugins and lock artwork | `~/.local/share/astral/desktop/noctalia/` |
| Ordinary Niri and Noctalia | `~/.config/niri/` and `~/.config/noctalia/` |

Astral links its defaults from `/usr/share/astral/noctalia`. Use Noctalia
Settings or `local.kdl` for personal changes. Login leaves shared app settings
alone. App templates and automatic chezmoi updates are opt-in and can affect
other sessions. See the [launcher guide](docs/launcher.md) for older images.

For **ordinary Niri**, an existing `~/.config/niri/config.kdl` stays in
control. On a clean account Niri uses `/etc/niri/config.kdl`, which reads
`/etc/niri/local.kdl` for system overrides. To keep the system defaults
and add personal overrides, create `~/.config/niri/config.kdl` with these
lines if it does not already exist. Then edit `~/.config/niri/local.kdl`.

```kdl
include "/etc/niri/config.kdl"
include optional=true "local.kdl"
```

### If Astral cannot start

Press Enter on the recovery screen and choose **Niri** at login.
Run `journalctl --user -b -u astral-niri.service` to find the failing path.
Astral needs writable directories under `astral/desktop` in your configuration,
data and state locations. Setup refuses symlinks for these directories to
protect redirected files. Individual configuration files may be symlinks.
Check the link target and back up your settings before changing any paths.

The [Predator display profile](docs/display-color.md) corrects the SDR RGB
range for the verified XB253Q unit, preserving shadow and highlight detail.
It includes per-user override and disable instructions.

## Containers

Both command styles use Podman:

```bash
podman compose up
docker compose up
```

Astral installs `podman-docker` and `podman-compose`, selects
`/usr/bin/podman-compose` as Podman's Compose provider, enables
`podman.socket` for each user, and exports the rootless socket through
`DOCKER_HOST`.

## System commands

On a running system, `ajust` is the user-facing command menu:

```bash
ajust
ajust status
ajust verify-image
ajust update
ajust --help
```

To remove a separately installed NymVPN Flatpak and daemon, follow the
[NymVPN cleanup guide](docs/remove-nymvpn.md).

## Updates

The system image and Flatpaks update daily. A new image is staged until your
next normal reboot; automatic updates never restart your session. `ajust status`
shows update health, and a desktop notification repeats daily while an update
failure or pending reboot is unresolved. Firmware is checked daily and applied
with `ajust update-firmware`.

Homebrew's Brewfile dump and cleanup leave out Cargo, Flatpak, Go, Krew, npm,
uv, and VS Code packages; see `/etc/homebrew/brew.env`.

## Disk Space

Every 15 minutes Astral checks the home disk and sends a desktop notification
when free space drops below 10% (critical below 5%), or when btrfs has less than
4 GiB left for metadata (critical below 1 GiB). Without metadata room, writes
stall or fail even while `df` still shows free space. `ajust status` shows the
same numbers. Btrfs also returns mostly empty data chunks to unallocated space
on its own, so metadata can keep growing after the disk was nearly full.

## Build

Install `mkosi`, `just`, and Podman, then build the image:

```bash
just build
```

The build runs in a Fedora 45 tools tree, independent of the host distribution.
Downloaded tools are checked against the SHA-256 hashes in
`build-scripts/tools.lock`, and Homebrew's bootstrap image is verified with its
[upstream signing key](https://github.com/ublue-os/brew/blob/main/cosign.pub).

GitHub Actions publishes the image to GHCR on every push to `main` and daily, so
Fedora security updates land without a manual commit. A manual workflow builds
an AMD64 installer ISO.

[Artifact Hub](https://artifacthub.io/packages/bootc/astral/astral) lists
verified production images by version. See the [publishing guide](docs/artifacthub.md)
for setup and recovery.

## Update Security

Every published image is signed with Astral's Sigstore key. The installed
container policy requires signatures matching `astral.pub` for images under
`ghcr.io/iiroan`, so `bootc` refuses updates that Astral did not sign. Each
image also carries GitHub SLSA build provenance, and CI verifies the signature
and provenance before a release counts as published. `ajust verify-image`
checks the local signature policy.

TPM disk auto-unlock is configured explicitly with `ajust toggle-tpm2`.
The setup helper requires Secure Boot/shim measurements and a verified recovery
credential before enrolling PCRs 7+14. See the [TPM recovery and validation guide](docs/tpm-unlock.md)
before replacing an existing enrollment.

## Upstream And Licensing

Astral is derived from
[Zirconium](https://github.com/zirconium-dev/zirconium). The main project
remains under the AGPL-3.0-or-later license. Vendored assets and dotfiles retain their
Apache-2.0 license files and upstream history attribution.
