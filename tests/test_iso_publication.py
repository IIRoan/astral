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
        self.client.list_objects_v2.return_value = {}
        self.client.list_multipart_uploads.return_value = {}
        hashes = b"".join(hashlib.md5(part, usedforsecurity=False).digest() for part in (b"firstpart", b"end"))
        etag = hashlib.md5(hashes, usedforsecurity=False).hexdigest()
        self.head = {"ETag": f'"{etag}-2"', "ContentLength": len(self.data), "Metadata": {"sha256": self.digest, "source": LATEST}}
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

    def existing(self):
        old = b"previous"
        digest = hashlib.sha256(old).hexdigest()
        part = hashlib.md5(old, usedforsecurity=False).digest()
        etag = hashlib.md5(part, usedforsecurity=False).hexdigest()
        self.old = {"ContentLength": len(old), "ETag": f'"{etag}-1"',
                    "Metadata": {"source": "previous", "sha256": digest}}
        self.live = self.old
        self.public = f"{digest}  {self.key}\n".encode()

        def delete(*, Bucket, Key):
            self.assertEqual(Key, self.key)
            self.live = None

        def upload(path, bucket, key, *, Config, ExtraArgs):
            self.assertIsNone(self.live, "old ISO still occupies R2 when upload starts")
            self.live = self.old if Path(path).read_bytes() == old else self.head
            self.assertEqual(ExtraArgs["Metadata"], self.live["Metadata"])

        def put(**kwargs):
            self.public = kwargs["Body"]

        self.client.list_objects_v2.side_effect = lambda **kw: (
            {"Contents": [{"Key": self.key}]} if self.live else {})
        self.client.head_object.side_effect = lambda **kw: self.live
        self.client.download_file.side_effect = lambda b, k, path: Path(path).write_bytes(old)
        self.client.delete_object.side_effect = delete
        self.client.upload_file.side_effect = upload
        self.client.put_object.side_effect = put
        self.client.get_object.side_effect = lambda **kw: {"Body": io.BytesIO(self.public)}

    def test_existing_installer_is_verified_then_removed_before_upload(self):
        self.existing()
        self.publish()
        self.client.delete_object.assert_called_once_with(Bucket="bucket", Key=self.key)
        self.assertEqual(self.live, self.head)
        self.assertEqual(self.public, self.checksum)
        self.assertFalse(Path(self.client.download_file.call_args.args[-1]).exists())

    def test_idempotent_publish_repairs_checksum_without_an_outage(self):
        self.existing()
        self.live = self.head
        self.client.download_file.side_effect = lambda b, k, path: Path(path).write_bytes(self.data)
        self.publish()
        self.assertEqual(self.public, self.checksum)
        self.client.delete_object.assert_not_called()
        self.client.upload_file.assert_not_called()

    def test_corrupt_backup_preserves_public_installer(self):
        self.existing()
        self.client.download_file.side_effect = lambda b, k, path: Path(path).write_bytes(b"bad")
        with self.assertRaises(RuntimeError):
            self.publish()
        self.client.delete_object.assert_not_called()
        self.client.upload_file.assert_not_called()

    def test_failed_multipart_transfer_restores_previous_version(self):
        self.existing()
        upload = self.client.upload_file.side_effect
        original = self.public

        def interrupt(path, *args, **kwargs):
            if Path(path) == self.image:
                raise OSError("transfer interrupted")
            upload(path, *args, **kwargs)

        self.client.upload_file.side_effect = interrupt
        with self.assertRaisesRegex(OSError, "interrupted"):
            self.publish()
        self.assertEqual(self.live, self.old)
        self.assertEqual(self.public, original)
        self.assertEqual(self.client.upload_file.call_count, 2)

    def test_lost_delete_reply_restores_or_keeps_the_previous_version(self):
        for deleted in (True, False):
            with self.subTest(deleted=deleted):
                self.client.upload_file.reset_mock()
                self.existing()
                original = self.public

                def delete(*, Bucket, Key):
                    if deleted:
                        self.live = None
                    raise OSError("reply lost")

                self.client.delete_object.side_effect = delete
                with self.assertRaisesRegex(OSError, "reply lost"):
                    self.publish()
                self.assertEqual(self.live, self.old)
                self.assertEqual(self.public, original)
                self.assertEqual(self.client.upload_file.call_count, int(deleted))

    def test_own_unfinished_upload_does_not_block_recovery(self):
        self.existing()
        upload = self.client.upload_file.side_effect

        def interrupt(path, *args, **kwargs):
            if Path(path) == self.image:
                self.client.list_multipart_uploads.return_value = {"Uploads": [{"Key": self.key}]}
                raise OSError("transfer interrupted")
            upload(path, *args, **kwargs)

        self.client.upload_file.side_effect = interrupt
        with self.assertRaisesRegex(OSError, "interrupted"):
            self.publish()
        self.assertEqual(self.live, self.old)

    def test_bad_checksum_readback_removes_replacement_before_restoring(self):
        self.existing()
        original = self.public
        self.client.get_object.side_effect = [{"Body": io.BytesIO(b"stale")}, {"Body": io.BytesIO(original)}]
        with self.assertRaisesRegex(RuntimeError, "SHA256"):
            self.publish()
        self.assertEqual(self.client.delete_object.call_count, 2)
        self.assertEqual(self.live, self.old)
        self.assertEqual(self.public, original)

    def test_unrelated_objects_and_unfinished_uploads_are_left_alone(self):
        for result in ({"Contents": [{"Key": "unrelated.iso"}]}, {"IsTruncated": True}):
            self.client.list_objects_v2.return_value = result
            with self.assertRaises(RuntimeError):
                self.publish()
        self.client.list_objects_v2.return_value = {}
        self.client.list_multipart_uploads.return_value = {"Uploads": [{"Key": self.key}]}
        with self.assertRaisesRegex(RuntimeError, "Unfinished"):
            self.publish()
        self.client.delete_object.assert_not_called()
        self.client.upload_file.assert_not_called()

    def test_over_budget_never_touches_r2(self):
        with patch.object(ISO, "ISO_LIMIT", len(self.data) - 1), self.assertRaises(ValueError):
            self.publish()
        self.assertEqual(self.client.mock_calls, [])
