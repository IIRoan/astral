# Publishing to Artifact Hub

After a production image passes signature and provenance verification, the
[build workflow](../.github/workflows/build-standard-bootc.yaml) appends its
version, creation time and multi-architecture digest to the `artifacthub`
branch. Candidate builds and pull requests skip this step. Each version
has its own directory with the package metadata, README and logo. The
original `45.0.0` listing retains its rolling `:latest` reference.

## One-time setup

Wait for the first successful **Publish Artifact Hub
metadata** job. In the Artifact Hub control panel, edit the existing
`astral` repository and change its branch from `main` to `artifacthub`.
Keep the repository URL and root path unchanged. Check the
[package listing](https://artifacthub.io/packages/bootc/astral/astral)
after the next indexing pass.

## Recovery

If only the metadata job fails, rerun that job from the original build.
An identical version is a no-op. A conflicting version fails without
overwriting the published entry.
