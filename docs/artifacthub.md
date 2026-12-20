# Publishing to Artifact Hub

After a production image passes signature and provenance verification, the
[build workflow](../.github/workflows/build-standard-bootc.yaml) publishes
its version, creation time and multi-architecture digest to the `artifacthub`
branch. Candidate builds and pull requests skip publication.

Artifact Hub checks signatures for every listed image. To bound that work,
the branch lists the 30 highest versions in numeric order. Each directory
contains metadata, a README and a logo. Removing an older directory leaves
the image in GHCR. The Install instructions use `:latest` so users receive
updates. Each version's image reference pins that specific build.

## One-time setup

Wait for the first successful **Publish Artifact Hub metadata** job.
In the Artifact Hub control panel, edit the existing `astral` repository
and change its branch from `main` to `artifacthub`. Keep the repository
URL and root path unchanged. Check the
[package listing](https://artifacthub.io/packages/bootc/astral/astral)
after the next indexing pass. Only generated versions are listed.

## Recovery

A failed metadata job opens or updates the GitHub issue **Astral Artifact
Hub publication is failing**. The next successful publication closes it.
The alert covers the Git push. Check the Artifact Hub control panel for
indexing errors after a successful push.

If no newer build is running, rerun just the failed metadata job from the
original build. An identical version is a no-op. A conflicting version fails
without overwriting the published entry. A deleted branch can be recreated
by the next build, but it will only contain that new version.
