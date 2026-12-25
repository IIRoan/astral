#!/usr/bin/env bash
set -euo pipefail
mkdir -p "$1"
cd "$1"
fetch() {
    local file=$1 digest=$2 url=$3
    if [[ ! -e $file && ${verify_only:-no} != yes ]]; then
        curl --fail --location --silent --show-error --retry 2 --max-time 120 \
            --proto '=https' "$url" -o "$file.part"
        mv "$file.part" "$file"
    fi
    printf '%s  %s\n' "$digest" "$file" | sha256sum --check -
}
fetch upstream.tar.gz c62bb5879e9db264d3bc1a9e4b9224e49f2c14da53be44204a0dd2b119c0082a \
    https://codeload.github.com/noctalia-dev/noctalia-greeter/tar.gz/refs/tags/v1.7.3
fetch wallpaper-ruins.jpg 50a7788c5d54feeb2cbc0705eb4468a563e4a95e3dadcab16512cb1272079052 \
    https://raw.githubusercontent.com/IIRoan/solace/a1759cc578427ee7504957ffea8afb8e0ed621ba/apps/web/public/assets/wallpaper-ruins.jpg
