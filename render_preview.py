"""Render a lightweight square H.264 preview from HELIOS-01.blend."""

import subprocess
from pathlib import Path

import bpy


root = Path(__file__).resolve().parent
frames = root / "output" / "frames"
frames.mkdir(parents=True, exist_ok=True)
for old_frame in frames.glob("helios-*.png"):
    old_frame.unlink()

scene = bpy.context.scene

scene.render.resolution_x = 600
scene.render.resolution_y = 600
scene.render.resolution_percentage = 100
scene.render.fps = 12
scene.frame_step = 2
scene.eevee.taa_render_samples = 32
scene.render.image_settings.file_format = "PNG"
scene.render.filepath = str(frames / "helios-####.png")

bpy.ops.render.render(animation=True)

subprocess.run(
    [
        "/opt/homebrew/bin/ffmpeg",
        "-y",
        "-framerate",
        "12",
        "-pattern_type",
        "glob",
        "-i",
        str(frames / "helios-*.png"),
        "-c:v",
        "libx264",
        "-preset",
        "slow",
        "-crf",
        "19",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        str(root / "output" / "helios-01-preview.mp4"),
    ],
    check=True,
)
