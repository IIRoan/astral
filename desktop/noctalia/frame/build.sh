#!/usr/bin/bash
# Build the Frame UI with the same Noctalia release as the Astral image.
set -euo pipefail
umask 077
here=$(cd -- "$(dirname -- "$0")" && pwd)
cache=${XDG_CACHE_HOME:-$HOME/.cache}/astral
mkdir -p "$cache"
work=$(mktemp -d "$cache/frame-1.7.2-XXXXXXXX")
echo "Working directory: $work"
cd "$work"
test "$(/usr/bin/noctalia-greeter --version)" = "noctalia-greeter 1.7.2"
bash "$here/sources.sh" "$work" 1.7.2

mkdir tree
tar --no-same-owner -xzf upstream.tar.gz --strip-components=1 -C tree
(cd tree && git apply --whitespace=error "$here/frame.patch")
image=${FRAME_IMAGE:-localhost/astral-frame-build:1.7.2}
if ! podman image exists "$image"; then
    mkdir deps
    cp "$here/Containerfile" deps/
    podman build --jobs 2 -t "$image" deps
fi
podman run --rm --pull=never --network=none --cpus=3 --memory=3600m \
    -v "$work/tree:/src:Z" -w /src "$image" bash -ec '
    meson setup build --buildtype=release --prefix=/usr -Doptimization=2 -Db_lto=false
    ninja -C build -j3 noctalia-greeter
    meson test -C build -j3 --print-errorlogs greeter-frame-loop greeter-user-switch \
        wallpaper-span-geometry wallpaper-program-pixels output-render output-identity \
        output-layout-move greeter-sessions-lookup session-discovery time-format time-locale
'
mkdir -p pkg/assets
install -m 755 tree/build/noctalia-greeter pkg/noctalia-greeter
install -m 644 wallpaper-ruins.jpg pkg/assets/
ln -s /usr/share/noctalia-greeter/assets/{fonts,noctalia.svg} pkg/assets/
pkg/noctalia-greeter sessions | grep -Fxi Niri
echo "Frame build: $work/pkg"
sha256sum pkg/noctalia-greeter
