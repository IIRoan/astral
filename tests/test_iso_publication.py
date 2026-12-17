"""Cloudflare publication must never promote a candidate or a broken ISO."""

import hashlib
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("publish_iso", ROOT / "build-scripts/publish-iso.py")
ISO = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(ISO)
LATEST = "sha256:" + "a" * 64


class IsoPublicationTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.data = b"firstpartend"
        self.digest = hashlib.sha256(self.data).hexdigest()
        self.source = self.root / "astral-amd64-source.json"
        self.metadata = {
            "requested_image": ISO.REPOSITORY + "@" + LATEST,
            "install_reference": ISO.REPOSITORY + ":latest",
            "signatures_verified": True,
            "pinned_source": False,
        }
        self.source.write_text(json.dumps(self.metadata))
        self.image = self.root / "astral-amd64.iso"
        self.image.write_bytes(self.data)
        (self.root / "astral-amd64.iso-CHECKSUM").write_text(f"{self.digest}  {self.image.name}\n")
        self.key = "install-latest.iso"
        self.checksum = f"{self.digest}  {self.key}\n".encode()
        self.client = Mock()
        hashes = b"".join(hashlib.md5(part, usedforsecurity=False).digest() for part in (b"firstpart", b"end"))
        etag = hashlib.md5(hashes, usedforsecurity=False).hexdigest()
        self.head = {"ETag": f'"{etag}-2"', "ContentLength": len(self.data), "Metadata": {"sha256": self.digest}}
        self.client.head_object.return_value = self.head
        self.client.get_object.return_value = {"Body": io.BytesIO(self.checksum)}

    def publish(self):
        with patch.object(ISO, "PART_SIZE", 9), patch("sys.stdout", new_callable=io.StringIO):
            ISO.publish(self.client, None, self.root, LATEST, "bucket", self.key)

    def test_publishes_verified_multipart_iso_and_checksum_for_the_public_filename(self):
        self.publish()
        self.assertEqual(self.client.upload_file.call_args.args, (str(self.image), "bucket", self.key))
        self.client.head_object.assert_called_once_with(Bucket="bucket", Key=self.key)
        self.client.put_object.assert_called_once_with(
            Bucket="bucket", Key=self.key + ".sha256", Body=self.checksum,
            ContentType="text/plain", CacheControl="no-cache")
        self.client.get_object.assert_called_once_with(Bucket="bucket", Key=self.key + ".sha256")

    def test_ineligible_source_never_writes(self):
        for change in ({"pinned_source": True}, {"signatures_verified": False}, {"pinned_source": None},
                       {"install_reference": "dev"}, {"requested_image": ISO.REPOSITORY + "@sha256:" + "b" * 64}):
            with self.subTest(change=change):
                self.source.write_text(json.dumps(self.metadata | change))
                with self.assertRaises(ValueError):
                    self.publish()
                self.assertEqual(self.client.mock_calls, [])

    def test_corrupt_image_never_writes(self):
        self.image.write_bytes(b"bad")
        with self.assertRaises(ValueError):
            self.publish()
        self.assertEqual(self.client.mock_calls, [])

    def test_failed_or_corrupted_upload_never_replaces_checksum(self):
        for change in ({"ContentLength": 0}, {"ETag": "wrong"}, {"Metadata": {}}):
            with self.subTest(change=change):
                self.client.head_object.return_value = self.head | change
                with self.assertRaises(RuntimeError):
                    self.publish()
                self.client.put_object.assert_not_called()
        self.client.upload_file.side_effect = OSError("upload failed")
        with self.assertRaises(OSError):
            self.publish()
        self.client.put_object.assert_not_called()

    def test_wrong_public_checksum_fails(self):
        self.client.get_object.return_value = {"Body": io.BytesIO(b"stale")}
        with self.assertRaises(RuntimeError):
            self.publish()
