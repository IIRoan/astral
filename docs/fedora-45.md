# Fedora 45 upgrade

Astral builds its standard AMD64 and ARM64 images and the mkosi tools tree on
Fedora 45. Existing installations receive the image through the normal bootc
update path; no reinstall is needed. Complete these checks before staging it.

## Checking an installation in Virtual Machine Manager

For a small test guest, use UEFI, two virtual CPUs, 4 GiB of RAM and a
Virtio display with 3D acceleration. Eject the ISO after Anaconda finishes,
boot the installed disk and choose **Astral**. At 1280 × 800 the bar should
show CPU and memory values clear of the numbered workspaces. A VM may have
no battery, brightness control, CPU temperature sensor or energy counter.
Check the terminal with `Mod+T`, the launcher with `Mod+Space` and Control
Center with `Mod+S`.

If the guest gets a DHCP lease but cannot reach its gateway, check the
return route on the host with `ip route get <guest-ip> from <bridge-ip>`.
A VPN exit node can route replies away from the libvirt bridge. In that
case, select **Usermode networking** for the test VM's NIC to use the
host's connection. Check `nmcli general` and `ntp-ctl status` in the guest
once it is online. Astral uses ntpd-rs for clock synchronization.

Check `systemctl --failed` and `systemctl --user --failed` at least two
minutes after login. On a read-only `/boot`, the GRUB boot-success writer
should be skipped. Writable deployments still use Fedora's normal service.

## Container networking

Fedora 45 uses Podman 6 and Netavark 2, which remove the iptables firewall
backend. Check system and user configuration, including drop-ins, for an
explicit `firewall_driver = "iptables"` setting:

```bash
rg -n 'firewall_driver|slirp4netns|database_backend' \
    /etc/containers ~/.config/containers
podman info --format '{{.Host.DatabaseBackend}} {{.Host.CgroupVersion}} {{.Host.RootlessNetworkCmd}}'
```

Back up any file you edit, remove the explicit iptables override, and let
Netavark choose its supported default. Preserve other container settings.
Stop and restart the affected development containers deliberately, then test
DNS, outgoing connections, published ports, and communication between services.
Netavark 2 also isolates different bridge networks by default; explicitly connect
services that need to communicate to a shared network.

Podman 6 also removes BoltDB, cgroups v1 and slirp4netns support. An existing
installation should already use SQLite, cgroups v2 and pasta. Follow
[Podman's migration guidance](https://fedoraproject.org/wiki/Changes/Podman6)
if it still uses a removed component; do not reset container storage to work
around a migration error.

## Checking first-boot updates

Run `ajust status` to see the next system image and Flatpak checks. A
timer can be enabled and waiting for its first scheduled run. A skipped
run means systemd actually evaluated a condition and it did not match.
For example, the per-user Flatpak timer skips accounts without a user
installation. Use `ajust check-update` to query the signed image without
staging an upgrade.

On a new installation, check `flatpak list --system --app` for Text Editor,
Bazaar and Virtual Machine Manager. If the machine was offline at first
boot, check `journalctl -b -u flatpak-preinstall.service` after reconnecting.
Setup retries incomplete installs every five minutes. It respects Flatpak's
record of previously managed apps and local preinstall policies.

If an older image already marked setup complete with no applications, the
marker is preserved. To restore a missing app, select its ID from
`/usr/share/flatpak/preinstall.d/astral.preinstall` and install just that
app with `flatpak install --system flathub APP_ID`.

## Login and VPN configuration

Greetd's vendor PAM stack now lives at `/usr/lib/pam.d/greetd`. Astral enables
its GNOME Keyring hooks there and keeps the `greetd-spawn` wrapper. The image
does not ship a competing `/etc/pam.d/greetd`. A locally modified file at that
path takes precedence: compare it with the new vendor stack before deciding
whether to keep it. Preserve any deliberate authentication changes.

KMSCON is included on Fedora 45. Greetd continues to reserve tty1 and conflicts
with `kmsconvt@tty1.service`; other virtual terminals remain available.

Xwayland Satellite must be at least 0.8.3 to include the Steam/Wine popup-focus
fix. Fedora 45's stable repositories have carried 0.8.3 since November 7, 2026,
and the image build rejects anything older.

The retired NetworkManager-vpnc plugin is removed. Migrate any saved Cisco
IPsec VPN profiles to a supported alternative before upgrading; the separate
`vpnc` command-line package remains available. See
[Fedora's release announcement and VPN migration notice](https://www.redhat.com/en/blog/announcing-fedora-45).

## Image signature policy

The vendor signature policy and registry configuration now live in
`/usr/share/containers`. Local `/etc/containers` overrides still take precedence.
Compatibility links under `/usr/share/factory/etc/containers` keep Fedora 44's
existing `/etc` factory links working. `ajust verify-image` checks the `/etc`
policy when present and otherwise uses the vendor location.

## Persistent service state

Fedora 45 enforces TuneD's power-profile translation daemon with SELinux.
Astral migrates its previous `/etc/tuned/ppd.conf` factory symlink to a regular
configuration file and restores the policy labels on persistent TuneD logs.
It also creates and labels the log directory before the power-profile service
starts, preventing a fresh-boot race with TuneD's own directory creation.
Administrator configuration files are preserved. SELinux remains enforcing.

Firewalld starts after PolicyKit is ready. Slow authorization startup can
otherwise cause firewall D-Bus requests to fail during boot.

The legacy rechunker group repair remains enabled. Its final ownership repair
only processes writable `/etc`, `/var`, `/run` and `/tmp` paths, avoiding a
Fedora 45 tmpfiles rule that attempts to change the immutable root directory.

Fresh installations also create and label GSSproxy's private state directories
before its service starts. CUPS spool directories are initialized with Fedora's
package-defined ownership and permissions, including when Anaconda runs tmpfiles
only for `/var/spool`. Each architecture image carries the same nonempty
OCI version and creation time as the published index. This gives bootc and
bootupd a usable installation version, including on a fresh installation.

## Upstream comparison

The implementation was compared with Zirconium's
[Fedora 45 upgrade](https://github.com/zirconium-dev/zirconium/pull/408)
and upstream main at `9412ad63c44b60132fab1d0c270fc6bdea64a8c1`.

| Upstream change | Astral behavior |
| --- | --- |
| Fedora 45 image and explicit Fedora 45 tools tree | Both architectures use these releases. |
| KMSCON packages, vendor greetd PAM, vendor container policy | Included, with Astral's login wrapper, keyring hooks and Fedora 44 policy compatibility. |
| Obsolete chunkah creation label | Removed; mkosi supplies matching version and creation labels on the native images. |
| Official Cisco OpenH264 repository | Included; image tests encode and decode an actual test video. |
| Gutenprint CUPS drivers, PRs [443](https://github.com/zirconium-dev/zirconium/pull/443) and [445](https://github.com/zirconium-dev/zirconium/pull/445) | `gutenprint-cups` is included. |
| Official Tailscale stable repository | Included with package and repository metadata GPG checks and upstream's repository priority. |
| Terra repository cleanup and metadata signatures | Obsolete multimedia repository removed; Terra metadata and packages require GPG verification. |
| DMS package and repository changes | Astral keeps its Noctalia desktop. |
| Newly listed packages previously removed from Astral | Removed entries, including Valent, Orca, IBus and mobile broadband tools, are not reintroduced as direct dependencies. |
| Development mkosi revision | Astral retains pinned stable mkosi 27.1, tested against both Fedora 45 architectures. |
| Jackrabbit bootstrap `--noverify` workaround | Astral retains signature verification; the gaming profile is outside the standard image. |

Astral also adopts upstream's ten parallel package downloads and Fastfetch's
EROFS filtering. Astral names releases after the moon's phases; Fedora 45 is `Waxing Crescent`.
The optional Jackrabbit profile selects the OGC kernel from mkosi's target
release, with Rawhide resolved through the image's Fedora RPM macro. Kernel
verification and extraction continue to use the same immutable digest.

## Candidate installer

Build the ISO from an explicitly selected signed candidate digest:

```bash
gh workflow run build-disk.yml --ref feat/fedora-45 \
    -f source-digest=sha256:REVIEWED_CANDIDATE_INDEX_OR_AMD64_DIGEST
```

The workflow verifies Astral's signatures on the requested index and its AMD64
image before extracting keys or building the ISO. All those operations use the
same immutable AMD64 digest. The candidate installer retains that digest as its
signed update reference, so it cannot silently switch back to Fedora 44's
`latest` channel. Failure to set the signed update reference aborts the installer.
Without `source-digest`, the production channel is resolved
once for building and the installed system follows `latest` as usual.

The builder and Fedora branding images are pinned in
[`build-scripts/iso-tools.json`](../build-scripts/iso-tools.json). Updating them
requires reviewing new official image digests and repeating an installer boot
test. The artifact contains the ISO, its checksum, and source metadata recording
the source and tool digests. Building this artifact does not promote the image
or install it on the build machine.

Fedora 45's RPM keys live in `/usr/share/pki/rpm-gpg`. The ISO workflow extracts
them from the verified source image and makes them available at both the vendor
path and the older `/etc/pki/rpm-gpg` path used by builder components.

The legacy ISO builder also uses DNF 4, which cannot discover Fedora 45's
`/usr/share/dnf5/repos.d` directory. A separate build container exposes copies
of those signed repository definitions at the older path. It is derived
offline from the verified source. The installer payload remains the original
digest. Artifact metadata records the build recipe hash and local build image
ID, and the artifact also includes the build manifest.

## Production installer

Run `gh workflow run build-disk.yml --ref main` to build the installer for the
current signed release. The ISO boots into the graphical Anaconda installer.
Each successful production ISO build automatically
publishes to Cloudflare R2 when configured. The nightly container build does
not trigger an ISO build. Branch builds and builds with an explicit digest
only produce the seven-day GitHub artifact.

For the first publication, create an `iso-production` GitHub environment
restricted to the `main` branch. Set environment variables `R2_ACCOUNT_ID`
and `R2_KEY` (the public ISO filename). Store the bucket's object read/write
credentials as environment secrets `R2_ACCESS_KEY_ID` and
`R2_SECRET_ACCESS_KEY`. Each publication replaces the same ISO and checksum
without archiving older copies. Set the repository variable `ISO_R2_BUCKET` to the
bucket name to enable publication.
Removing this variable pauses publication while keeping ISO builds available.

The dedicated bucket holds one installer and its checksum. Allow a short
download gap during replacement. The 6 GB installer limit leaves 4 GB of the
10 GB account budget for other buckets. Check their usage separately before
publishing if it has grown. Unrelated objects and unfinished multipart uploads
stop the job without cleanup.

Before the gap the job checks the current production digest, verifies the
new ISO, downloads the previous installer to the runner and checks its size,
SHA-256 metadata and multipart ETag. It then deletes the old object before
starting the upload, verifies the new object and publishes the checksum. On
a transfer or verification error it attempts to restore the previous installer
and checksum and fails the run. Runner loss or an R2 outage can interrupt
recovery. Retain the previous verified ISO locally until the new download
passes verification. Re-run a failed publication while the source still matches
`latest` or build a fresh installer.

### Test an ISO before replacing the public download

Keep the default inputs for automatic publication. To test first, build on
main with publication disabled, download the artifact and check the ISO.

```sh
gh workflow run build-disk.yml --ref main -f publish=false
# Set RUN_ID to the completed ISO build's numeric run ID.
gh run download "$RUN_ID" -n astral-amd64 -D installer
(cd installer && sha256sum --check astral-amd64.iso-CHECKSUM)
```

Install that ISO in a disposable VM. After validation, publish those exact
bytes within the artifact retention period. The source run must be a successful
dispatch of the same ISO workflow at the same main commit. The installer
must still target the signed production image.

```sh
digest=$(sha256sum installer/astral-amd64.iso | cut -d' ' -f1)
gh workflow run build-disk.yml --ref main -f publish=true \
  -f validated-run="$RUN_ID" -f validated-sha256="$digest"
```

## Validation and rollback

Check `df -h /boot` before staging and leave room for the new image's kernel
and initramfs alongside the pinned Fedora 44 deployment. Small boot partitions,
including bootc's generic 510 MiB TPM layout, can run out of space at shutdown
even after staging succeeds. Provision at least a 1 GiB boot partition for a
new installation and check available space on existing installations.

After reboot, confirm the expected image is actually booted. If Fedora 44
remains active, inspect `journalctl -b -1 -u ostree-finalize-staged.service`;
a successful staging command does not prove boot finalization succeeded.
Keep the working rollback deployment and repair capacity before retrying;
do not delete kernel files by hand.

On `main`, a build first publishes only its commit's tag, such as
`latest-COMMIT_SHA`, and the intermediate `latest-amd64` and `latest-arm64`. Do
not install from those. `Verify published image` checks the signatures and
provenance of that exact digest. `Release verified image` then points the public
tags at it, with `latest` last, so computers never update to an image that
failed verification. It refuses to replace a newer `latest`, so re-running an
old failed release cannot move computers back. Start a new build instead.

PR runs build and test both images without publishing. Those two jobs are
therefore skipped there. The other skipped jobs are housekeeping:
`keepalive` maintains scheduled workflows, `report` tracks production build
failures, and Dependabot's `enable` only handles dependency PRs.

To test the publishing path before merging, explicitly dispatch a candidate
run on the reviewed branch:

```bash
gh workflow run build-standard-bootc.yaml --ref feat/fedora-45 -f candidate=true
```

This publishes only `candidate-RUN_ID-RUN_ATTEMPT` tags and their commit/architecture
variants, in the same order. It does not change `latest`, Fedora-version or date tags. Publishing
guards reject PR events and candidate tags that do not belong to that run. The
candidate run verifies signatures on the index and both architectures, and
binds the index provenance to the exact source commit, branch and reusable
workflow. Match the run's head SHA to the reviewed PR head before using it.

Use the candidate's immutable digest for an isolated Fedora 44 → 45 VM upgrade,
reboot and rollback rehearsal before promoting the change. A container test
does not replace this boot test or validation on the target hardware.

Before deployment, require the PR's maintenance tests, software-TPM recovery
tests, both native image builds, bootc lint, Flatpak static-delta update checks,
and Fedora 45 image compatibility checks to pass. The compatibility check runs
inside disposable image containers and exercises real Podman policy lookup for
fresh installations, existing factory links, and administrator overrides. It
also checks the packaged greeter stack and Niri configuration; it does not
exercise a graphical login or hardware boot.

Both native image jobs also run a real popup-focus regression check in an
isolated Niri session nested inside software-rendered, headless Weston. Regular
new X11 windows must receive focus, while an override-redirect popup with
`InputHint` set must preserve its parent's focus. Weston and the private D-Bus
session tools are installed only in disposable test containers.

The image checks also exercise TuneD configuration migration and administrator
overrides, and reproduce the group-repair failure in an isolated mount namespace
with a read-only root and writable state directories.

Both architecture builds also run the disposable LUKS/vTPM recovery test with
the image's own systemd and cryptsetup. Software-TPM test tools are installed
only in the disposable containers and are not added to the published image.

Keep the known-good Fedora 44 deployment pinned and retain recovery credentials
and backups before staging the signed Fedora 45 image. After a normal reboot,
verify the intended digest is booted, login and keyring unlocking work, displays
and Wi-Fi work, containers pass the networking checks above, and system/user
services are healthy. Run a disposable TPM/recovery check and a Flatpak update
check against the installed image. Image updates do not re-enroll the real
disk's TPM token; follow [the TPM guide](tpm-unlock.md) separately for enrollment.
