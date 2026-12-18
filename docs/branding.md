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

## Anaconda installer

The sidebar and top bar use two crops of the Ruins wallpaper shared by Frame
and the Astral desktop. The ISO workflow packs the checked-in PNGs under
`assets/iso/product/usr/share/anaconda/pixmaps/` into `images/product.img`.
The installer loads `astral.css` through `95-astral-branding.conf`. It imports
Fedora's stylesheet and scales the artwork to fit the available space.

To regenerate the backgrounds with ImageMagick 7, run

```bash
build-scripts/update-installer-art
```

The script uses Frame's verified sources. You can pass an existing Frame
cache directory as the first argument. The sidebar logo stays separate.
