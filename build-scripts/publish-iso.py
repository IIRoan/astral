#!/usr/bin/env python3
"""Publish a verified production Astral ISO and a matching sha256sum file to R2."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile


REPOSITORY = "ghcr.io/iiroan/astral"
PART_SIZE = 64 * 1024 * 1024
# Reserve 4 GB of the 10 GB account budget for the other buckets.
ISO_LIMIT = 6_000_000_000


def verify(directory, latest_digest):
    metadata = json.loads((directory / "astral-amd64-source.json").read_text())
    if (metadata.get("signatures_verified") is not True
            or metadata.get("pinned_source") is not False
            or metadata.get("install_reference") != REPOSITORY + ":latest"
            or not re.fullmatch(r"sha256:[0-9a-f]{64}", latest_digest)
            or metadata.get("requested_image") != REPOSITORY + "@" + latest_digest):
        raise ValueError("Only the current signed production image may be published")

    iso = directory / "astral-amd64.iso"
    if iso.stat().st_size > ISO_LIMIT:
        raise ValueError("Installer exceeds the R2 space reserved for Astral")
    digest, etag = fingerprint(iso)
    if (directory / "astral-amd64.iso-CHECKSUM").read_text() != f"{digest}  {iso.name}\n":
        raise ValueError("ISO checksum mismatch")
    return iso, digest, etag


def fingerprint(iso):
    checksum = hashlib.sha256()
    # R2 reports the MD5 of the part MD5s and the part count as the multipart ETag.
    parts = hashlib.md5(usedforsecurity=False)
    count = 0
    with iso.open("rb") as stream:
        while chunk := stream.read(PART_SIZE):
            checksum.update(chunk)
            parts.update(hashlib.md5(chunk, usedforsecurity=False).digest())
            count += 1
    if not count:
        raise ValueError("Empty ISO")
    return checksum.hexdigest(), f"{parts.hexdigest()}-{count}"


def current(client, bucket, key, recovering=False):
    # Never clean up unknown objects or another run's incomplete uploads. The
    # upload that just failed can be listed too and must not block recovery.
    if not recovering and client.list_multipart_uploads(Bucket=bucket, MaxUploads=1).get("Uploads"):
        raise RuntimeError("Unfinished R2 upload in the installer bucket")
    result = client.list_objects_v2(Bucket=bucket, MaxKeys=3)
    keys = {item["Key"] for item in result.get("Contents", [])}
    if result.get("IsTruncated") or keys - {key, key + ".sha256"}:
        raise RuntimeError("Unexpected objects in the dedicated installer bucket")
    if key in keys:
        return client.head_object(Bucket=bucket, Key=key)
    return None


def upload(client, transfer, bucket, key, iso, digest, etag, metadata):
    client.upload_file(str(iso), bucket, key, Config=transfer, ExtraArgs={
        "ContentType": "application/vnd.efi.iso", "CacheControl": "no-cache",
        "Metadata": metadata,
    })
    result = client.head_object(Bucket=bucket, Key=key)
    if (result["ContentLength"] != iso.stat().st_size
            or result["ETag"].strip('"') != etag
            or result["Metadata"] != metadata):
        raise RuntimeError("Uploaded ISO failed R2 verification")
    write_checksum(client, bucket, key, digest)


def write_checksum(client, bucket, key, digest):
    checksum = f"{digest}  {key}\n".encode()
    client.put_object(Bucket=bucket, Key=key + ".sha256", Body=checksum,
                      ContentType="text/plain", CacheControl="no-cache")
    if client.get_object(Bucket=bucket, Key=key + ".sha256")["Body"].read() != checksum:
        raise RuntimeError("Uploaded SHA256 file failed R2 verification")


def publish(client, transfer, directory, latest_digest, bucket, key):
    if not re.fullmatch(r"[a-z0-9][a-z0-9._-]*\.iso", key):
        raise ValueError("Expected a single ISO filename")
    iso, digest, etag = verify(directory, latest_digest)
    metadata = {"sha256": digest, "source": latest_digest}
    previous = current(client, bucket, key)
    if previous is None:
        upload(client, transfer, bucket, key, iso, digest, etag, metadata)
        return
    with tempfile.TemporaryDirectory(dir=directory) as work:
        backup = Path(work) / "previous.iso"
        client.download_file(bucket, key, str(backup))
        old_digest, old_etag = fingerprint(backup)
        if (previous["ContentLength"] != backup.stat().st_size
                or previous["Metadata"].get("sha256") != old_digest
                or previous["ETag"].strip('"') != old_etag
                or current(client, bucket, key)["ETag"] != previous["ETag"]):
            raise RuntimeError("Cannot verify recovery copy of the public installer")
        if old_digest == digest:
            write_checksum(client, bucket, key, digest)
            return

        # Uploading over an existing key temporarily bills both multipart bodies.
        try:
            # A delete can succeed even if its reply never arrives.
            client.delete_object(Bucket=bucket, Key=key)
            if current(client, bucket, key) is not None:
                raise RuntimeError("Previous installer still present")
            upload(client, transfer, bucket, key, iso, digest, etag, metadata)
        except Exception:
            failed = current(client, bucket, key, recovering=True)
            if failed is not None and failed["ETag"] == previous["ETag"]:
                raise  # The previous installer is still public.
            if failed is not None:
                if failed["Metadata"].get("sha256") != digest:
                    raise RuntimeError("Installer changed during replacement, refusing to delete it")
                client.delete_object(Bucket=bucket, Key=key)
            upload(client, transfer, bucket, key, backup, old_digest, old_etag, previous["Metadata"])
            print("Restored previous installer and checksum")
            raise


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
    print("Verified public installer and checksum")
    print((args.directory / "astral-amd64.iso-CHECKSUM").read_text(), end="")


if __name__ == "__main__":
    main()
