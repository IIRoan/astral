image := env("IMAGE_FULL", "localhost/astral:latest")
image_name := "astral"
filesystem := env("BUILD_FILESYSTEM", "btrfs")

iterate-sysupdate $IMAGE_NAME=image_name:
    #!/usr/bin/env bash
    set -xeuo pipefail
    just build-sysupdate
    LATEST_IMAGE="$(find mkosi.output -iname "${IMAGE_NAME^}_*_$(uname -m | tr '_' '-').raw" | tail -n-1)"
    qemu-img resize "${LATEST_IMAGE}" +40G
    vmbuddy -f "${LATEST_IMAGE}"

iterate-bootc:
    #!/usr/bin/env bash
    set -xeuo pipefail
    just build
    sudo just load
    sudo just lint
    sudo just rechunk
    sudo env BUILD_BASE_DIR=/tmp just disk-image
    vmbuddy -f /tmp/bootable.img

build: build-ostree

build-ostree:
    #!/usr/bin/env bash
    set -euo pipefail
    created="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
    version="devel.$(date -u +%Y%m%d).$(git rev-parse --short=12 HEAD)"
    mkosi -B --debug-shell --profile=base,base-desktop,bootc-ostree,brew,astral-bootc-ostree \
        --image-version="$version" \
        --oci-labels="org.opencontainers.image.version=$version org.opencontainers.image.created=$created"

build-sysupdate:
    mkosi -B --debug-shell --profile=base,base-desktop,sysupdate,brew,base

lint:
    podman run --rm -it --entrypoint=bootc {{ image }} container lint

load:
    #!/usr/bin/env bash
    set -xeuo pipefail
    newest="$(find mkosi.output -mindepth 1 -maxdepth 1 -type d -printf '%T@ %p\n' | sort -n | tail -n1 | cut -d' ' -f2-)"
    loaded="$(podman load -q -i "${newest:?No built image in mkosi.output}")"
    podman tag "${loaded##*:}" {{ image }}

bootc *ARGS:
    podman run \
        --rm --privileged --pid=host \
        -it \
        -v /sys/fs/selinux:/sys/fs/selinux \
        -v /etc/containers:/etc/containers:Z \
        -v /var/lib/containers:/var/lib/containers:Z \
        -v /dev:/dev \
        -v "${BUILD_BASE_DIR:-.}:/data" \
        --security-opt label=type:unconfined_t \
        "{{ image }}" bootc {{ ARGS }}

disk-image $filesystem=filesystem:
    #!/usr/bin/env bash
    if [ ! -e "${BUILD_BASE_DIR:-.}/bootable.img" ] ; then
        fallocate -l 20G "${BUILD_BASE_DIR:-.}/bootable.img"
    fi
    just bootc install to-disk --generic-image --bootloader grub --via-loopback /data/bootable.img --filesystem "${filesystem}" --wipe

rechunk $image_name=image:
    #!/usr/bin/env bash
    set -xeuo pipefail

    CHUNKAH_OUTPUT_DIR="$(mktemp -d)"
    CHUNKAH_CONFIG_FILE="$(mktemp)"

    trap 'rm -f "${CHUNKAH_CONFIG_FILE}"; rm -rf "${CHUNKAH_OUTPUT_DIR}"' EXIT
    podman inspect "${image_name}" > "${CHUNKAH_CONFIG_FILE}"

    podman run --rm "--mount=type=image,src=${image_name},target=/chunkah" \
        -v "${CHUNKAH_CONFIG_FILE}:/chunkah-config.json:ro,Z" \
        -v "${CHUNKAH_OUTPUT_DIR}:/run/out:Z" \
        quay.io/coreos/chunkah:v0.7.1@sha256:71e593421c5de7dcc7c8c5c50e98d3bac572055a76f399f61a491d123c20a523 build \
        --verbose \
        --compressed \
        --max-layers 256 \
        --config /chunkah-config.json \
        --output oci:/run/out/chunked

    CHUNKED_IMAGE="$(podman pull "oci:${CHUNKAH_OUTPUT_DIR}/chunked")"
    podman tag "${CHUNKED_IMAGE}" "${image_name}"

clean:
    mkosi clean
    sudo rm -r mkosi.tools/ mkosi.cache/
