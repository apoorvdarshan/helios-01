# HELIOS-01

HELIOS-01 is an animated fictional pocket orrery: a black-titanium handheld
device containing a miniature mechanical solar system beneath an optical dome.

## Blender preview

![HELIOS-01 playing inside Blender](output/helios-01-blender-demo.gif)

## Included

- `HELIOS-01.blend` — editable Blender scene with a 144-frame animation
- `create_helios.py` — deterministic scene-generation script
- `output/helios-01-blender-demo.gif` — optimized recording of the project playing inside Blender
- `output/helios-01-hero.png` — rendered hero frame
- `output/helios-01-final.png` — Cycles/Metal final product render
- `output/helios-01-realistic.png` — restrained photoreal material and lighting pass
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

## Inspect and move the solar system

1. Open `HELIOS-01.blend`.
2. The scene opens on frame 108 with `SOLAR SYSTEM — MOVE ME` selected.
3. Press `G` to move, `R` to rotate, or `S` to scale the complete mechanism.
4. Use the middle mouse button to orbit the viewport, Shift + middle mouse to
   pan, and the scroll wheel to zoom.

The optical dome is hidden in the viewport by default because Blender's solid
viewport shading makes its transparent material look opaque. It remains in the
Outliner as `Optical dome` and can be re-enabled when needed.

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
