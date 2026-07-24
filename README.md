# HELIOS-01

HELIOS-01 is an animated fictional pocket orrery: a black-titanium handheld
device containing a miniature mechanical solar system beneath an optical dome.

## Included

- `HELIOS-01.blend` — editable Blender scene with a 144-frame animation
- `create_helios.py` — deterministic scene-generation script
- `output/helios-01-hero.png` — rendered hero frame
- `output/helios-01-final.png` — Cycles/Metal final product render
- `output/helios-01-preview.mp4` — lightweight square animation preview
- `output/helios-01-reference.png` — image-generated industrial-design reference
- `output/preview-contact-sheet.png` — four-frame animation overview

## Generate the scene

```bash
/Applications/Blender.app/Contents/MacOS/Blender \
  --background \
  --python create_helios.py
```

The scene uses Blender 5.2 LTS, Eevee for animation previews, and Cycles on
Apple Metal for the photoreal final.

## Render the video preview

```bash
/Applications/Blender.app/Contents/MacOS/Blender \
  --background HELIOS-01.blend \
  --python render_preview.py
```

## Render the photoreal final

```bash
/Applications/Blender.app/Contents/MacOS/Blender \
  --background HELIOS-01.blend \
  --python render_final.py
```

## Animation concept

1. The optical dome rises from the housing.
2. The solar core ignites.
3. Illuminated orbital rails assemble.
4. Eight planets appear and begin orbiting.
5. The side crown accelerates the mechanism.
6. The camera completes a cinematic product orbit.
