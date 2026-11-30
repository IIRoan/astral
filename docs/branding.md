# Astral branding

The white star and four corner arcs in `assets/logos/logo-astral.svg` are the
source for Astral's logo variants. After editing that SVG, regenerate them with:

```bash
python3 build-scripts/update-logos.py
```

This requires `rsvg-convert` (librsvg) and Python's Pillow package. It updates
the rounded badge, boot watermark, installer sidebar icon, and monochrome
terminal artwork. The installer wordmark is preserved.

The image's branding mappings in
`mkosi.conf.d/fedora/mkosi.conf.d/astral.conf` install these assets for the
desktop icons, OS logo, Noctalia greeter, and Plymouth boot splash. The README,
Artifact Hub metadata, and published image logo use the same badge SVG.

`afetch` loads `/usr/share/astral/fastfetch.jsonc`, which selects
`/usr/share/astral/astral.txt`. The `neofetch`, `neowofetch`, and `fastfetch`
shell aliases all call `afetch`, so they share the same terminal logo. Explicit
fastfetch options are forwarded unchanged.
