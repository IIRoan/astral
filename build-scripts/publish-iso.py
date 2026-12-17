#!/usr/bin/env python3
"""Publish a verified production Astral ISO and a matching sha256sum file to R2."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re


REPOSITORY = "ghcr.io/iiroan/astral"
PART_SIZE = 64 * 1024 * 1024


def verify(directory, latest_digest):
    metadata = json.loads((directory / "astral-amd64-source.json").read_text())
    if (metadata.get("signatures_verified") is not True
            or metadata.get("pinned_source") is not False
            or metadata.get("install_reference") != REPOSITORY + ":latest"
            or not re.fullmatch(r"sha256:[0-9a-f]{64}", latest_digest)
            or metadata.get("requested_image") != REPOSITORY + "@" + latest_digest):
        raise ValueError("Only the current signed production image may be published")

    iso = directory / "astral-amd64.iso"
    checksum = hashlib.sha256()
    # R2 reports the MD5 of the part MD5s and the part count as the multipart ETag.
    parts = hashlib.md5(usedforsecurity=False)
    count = 0
    with iso.open("rb") as stream:
        while chunk := stream.read(PART_SIZE):
            checksum.update(chunk)
            parts.update(hashlib.md5(chunk, usedforsecurity=False).digest())
            count += 1
    digest = checksum.hexdigest()
    if not count or (directory / "astral-amd64.iso-CHECKSUM").read_text() != f"{digest}  {iso.name}\n":
        raise ValueError("ISO checksum mismatch")
    return iso, digest, f"{parts.hexdigest()}-{count}"


def publish(client, transfer, directory, latest_digest, bucket, key):
    if not re.fullmatch(r"[a-z0-9][a-z0-9._-]*\.iso", key):
        raise ValueError("Expected a single ISO filename")
    iso, digest, etag = verify(directory, latest_digest)
    client.upload_file(str(iso), bucket, key, Config=transfer, ExtraArgs={
        "ContentType": "application/vnd.efi.iso", "CacheControl": "no-cache",
        "Metadata": {"sha256": digest, "source": latest_digest},
    })
    result = client.head_object(Bucket=bucket, Key=key)
    if (result["ContentLength"] != iso.stat().st_size
            or result["ETag"].strip('"') != etag
            or result["Metadata"].get("sha256") != digest):
        raise RuntimeError("Uploaded ISO failed R2 verification")
    checksum = f"{digest}  {key}\n".encode()
    client.put_object(Bucket=bucket, Key=key + ".sha256", Body=checksum,
                      ContentType="text/plain", CacheControl="no-cache")
    if client.get_object(Bucket=bucket, Key=key + ".sha256")["Body"].read() != checksum:
        raise RuntimeError("Uploaded SHA256 file failed R2 verification")
    print(f"Published {key} ({result['ContentLength']} bytes) and {key}.sha256")
    print(checksum.decode(), end="")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--latest-digest", required=True)
    args = parser.parse_args()
    account = os.environ["R2_ACCOUNT_ID"]
    if not re.fullmatch(r"[0-9a-f]{32}", account):
        raise ValueError("Invalid R2 account ID")
    if not os.environ.get("AWS_ACCESS_KEY_ID") or not os.environ.get("AWS_SECRET_ACCESS_KEY"):
        raise ValueError("Missing R2 credentials")

    import boto3
    from boto3.s3.transfer import TransferConfig

    client = boto3.client("s3", region_name="auto",
                          endpoint_url=f"https://{account}.r2.cloudflarestorage.com")
    transfer = TransferConfig(multipart_threshold=1, multipart_chunksize=PART_SIZE,
                              max_concurrency=4, preferred_transfer_client="classic")
    publish(client, transfer, args.directory, args.latest_digest, os.environ["R2_BUCKET"], os.environ["R2_KEY"])


if __name__ == "__main__":
    main()
