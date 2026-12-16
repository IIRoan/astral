"""Publish the CPU package's average watts from a read-only systemd descriptor."""

import os
import time


PACKAGE = "/sys/class/powercap/intel-rapl:0"
INTERVAL = 2


def average_watts(previous, current, elapsed, modulus):
    # Discard samples spanning suspend or a long scheduling pause.
    if not 0 < elapsed <= INTERVAL * 2 or modulus <= 0:
        return None
    change = current - previous
    if change < 0:
        change += modulus
    watts = change / (elapsed * 1_000_000)
    # A reset of the energy counter can look like a huge wraparound.
    return watts if 0 <= watts < 1000 else None


def sample():
    energy = int(os.pread(3, 64, 0))
    return energy, time.clock_gettime(time.CLOCK_BOOTTIME)


def main():
    if os.environ.get("LISTEN_FDNAMES") != "package" or os.environ.get("LISTEN_FDS") != "1":
        raise RuntimeError("Expected one package energy counter from systemd")
    with open(PACKAGE + "/name") as f:
        if f.read().strip() != "package-0":
            raise RuntimeError("Expected the first CPU package")
    with open(PACKAGE + "/max_energy_range_uj") as f:
        modulus = int(f.read())
    directory = os.environ["RUNTIME_DIRECTORY"]
    path = directory + "/watts"
    previous, start = sample()
    while True:
        time.sleep(INTERVAL)
        current, now = sample()
        watts = average_watts(previous, current, now - start, modulus)
        previous, start = current, now
        if watts is None:
            continue
        with open(path + ".tmp", "w") as f:
            f.write(f"{watts:.1f}\n")
        os.replace(path + ".tmp", path)


if __name__ == "__main__":
    main()
