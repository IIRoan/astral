"""Publish real metadata to a disposable Git remote without registry writes."""

import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
PUBLISH = ROOT / "build-scripts/publish-artifacthub"
VERSION = "45.50667941665.1"
CREATED = "2026-12-20T19:13:39Z"
DIGEST = "sha256:" + "a" * 64
LOGO = "assets/logos/logo-astral-badge.svg"


class ArtifactHubTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.source = Path(tmp.name) / "source"
        self.remote = Path(tmp.name) / "remote.git"
        self.source.mkdir()
        self.git("init", "-b", "main")
        self.git("init", "--bare", self.remote)
        self.git("remote", "add", "origin", self.remote)
        for file in ("artifacthub-repo.yml", "build-scripts/artifacthub-pkg.yml.in", "README.md", LOGO):
            (self.source / file).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / file, self.source / file)
        self.git("add", ".")
        self.git("-c", "user.name=Test", "-c", "user.email=test@example.org",
                 "commit", "--no-gpg-sign", "-m", "Source")
        self.git("push", "origin", "main")

    def git(self, *args, remote=False):
        return subprocess.check_output(["git", *args], cwd=self.remote if remote else self.source,
                                       text=True, stderr=subprocess.PIPE).strip()

    def publish(self, version=VERSION, created=CREATED, digest=DIGEST, success=True):
        env = dict(os.environ, IMAGE_VERSION=version, IMAGE_CREATED=created, IMAGE_DIGEST=digest)
        result = subprocess.run([PUBLISH], cwd=self.source, env=env, text=True, capture_output=True)
        self.assertEqual(result.returncode == 0, success, result.stdout + result.stderr)

    def read(self, file):
        return self.git("show", "artifacthub:" + file, remote=True)

    def test_bootstrap_and_append_preserve_metadata_and_source(self):
        main = self.git("rev-parse", "HEAD")
        self.publish()
        self.assertEqual(self.git("rev-list", "--count", "artifacthub", remote=True), "1")
        self.assertEqual(self.read("artifacthub-repo.yml"), (ROOT / "artifacthub-repo.yml").read_text().strip())
        self.assertEqual(set(self.git("ls-tree", "--name-only", "artifacthub", remote=True).splitlines()),
                         {"artifacthub-repo.yml", VERSION})
        metadata = self.read(f"{VERSION}/artifacthub-pkg.yml")
        self.assertIn(f"version: {VERSION}\n", metadata)
        self.assertIn(f"createdAt: {CREATED}\n", metadata)
        self.assertIn(f"image: ghcr.io/iiroan/astral@{DIGEST}\n", metadata)
        self.assertIn("install: |", metadata)
        self.assertIn("sudo bootc switch ghcr.io/iiroan/astral:latest", metadata)
        self.assertNotIn(":latest", metadata.split("containersImages:")[1])
        for file in ("README.md", LOGO):
            self.assertEqual(self.read(f"{VERSION}/{file}"), (ROOT / file).read_text().strip())

        second = "45.50667941665.2"
        self.publish(version=second, digest="sha256:" + "b" * 64)
        self.assertIn(f"version: {second}\n", self.read(f"{second}/artifacthub-pkg.yml"))
        self.assertEqual(self.read(f"{VERSION}/artifacthub-pkg.yml"), metadata)
        self.assertEqual(self.git("rev-list", "--count", "artifacthub", remote=True), "2")
        self.assertEqual(self.git("rev-parse", "main", remote=True), main)
        self.assertEqual(self.git("status", "--porcelain"), "")

    def test_only_highest_30_versions_survive_out_of_order_publications(self):
        for run in [99, *range(101, 131), 100]:
            self.publish(version=f"45.{run}.1")
        entries = self.git("ls-tree", "--name-only", "artifacthub", remote=True).splitlines()
        self.assertEqual(set(entries), {"artifacthub-repo.yml"} | {f"45.{i}.1" for i in range(101, 131)})
        self.assertEqual(self.git("rev-list", "--count", "artifacthub", remote=True), "31")
        self.assertEqual(self.git("status", "--porcelain"), "")

    def test_retry_is_idempotent_and_cannot_reassign_version(self):
        self.publish()
        first = self.git("rev-parse", "artifacthub", remote=True)
        self.publish()
        self.publish(digest="sha256:" + "c" * 64, success=False)
        self.assertEqual(self.git("rev-parse", "artifacthub", remote=True), first)

    def test_malformed_outputs_cannot_create_branch(self):
        for args in ({"version": "../45"}, {"version": "45.0.0"}, {"created": "today"},
                     {"digest": ""}, {"digest": "latest"}, {"digest": "sha256:abc"}):
            with self.subTest(args=args):
                self.publish(**args, success=False)
        self.assertEqual(self.git("branch", "--list", "artifacthub", remote=True), "")
