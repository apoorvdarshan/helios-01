"""Build the HELIOS-01 pocket orrery as an animated Blender scene.

Run with:
    /Applications/Blender.app/Contents/MacOS/Blender \
      --background --python create_helios.py
"""

from __future__ import annotations

import math
import os
from pathlib import Path

import bpy
from mathutils import Vector


ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "output"
OUTPUT.mkdir(exist_ok=True)

FPS = 24
FRAME_END = 144


def clean_scene() -> None:
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    for datablocks in (
        bpy.data.meshes,
        bpy.data.curves,
        bpy.data.materials,
        bpy.data.cameras,
        bpy.data.lights,
    ):
        for datablock in list(datablocks):
            if datablock.users == 0:
                datablocks.remove(datablock)


def collection(name: str) -> bpy.types.Collection:
    col = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(col)
    return col


def move_to_collection(obj: bpy.types.Object, col: bpy.types.Collection) -> None:
    for source in list(obj.users_collection):
        source.objects.unlink(obj)
    col.objects.link(obj)


def principled_material(
    name: str,
    color: tuple[float, float, float, float],
    *,
    metallic: float = 0.0,
    roughness: float = 0.35,
    emission: tuple[float, float, float, float] | None = None,
    emission_strength: float = 0.0,
    transmission: float = 0.0,
    alpha: float = 1.0,
) -> bpy.types.Material:
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = color
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.25 if metallic else 0.05
    if "Coat Roughness" in bsdf.inputs:
        bsdf.inputs["Coat Roughness"].default_value = min(roughness, 0.2)
    if transmission and "Transmission Weight" in bsdf.inputs:
        bsdf.inputs["Transmission Weight"].default_value = transmission
        bsdf.inputs["IOR"].default_value = 1.46
    if emission and "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = emission
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    bsdf.inputs["Alpha"].default_value = alpha
    mat.diffuse_color = color
    if alpha < 1.0:
        mat.surface_render_method = "DITHERED"
        mat.use_transparency_overlap = False
    return mat


def sun_material() -> bpy.types.Material:
    mat = bpy.data.materials.new("Sun Plasma")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    output = nodes.new("ShaderNodeOutputMaterial")
    emission = nodes.new("ShaderNodeEmission")
    ramp = nodes.new("ShaderNodeValToRGB")
    noise = nodes.new("ShaderNodeTexNoise")
    tex = nodes.new("ShaderNodeTexCoord")

    noise.inputs["Scale"].default_value = 4.2
    noise.inputs["Detail"].default_value = 4.0
    noise.inputs["Roughness"].default_value = 0.72
    ramp.color_ramp.elements[0].position = 0.18
    ramp.color_ramp.elements[0].color = (0.25, 0.04, 0.002, 1.0)
    ramp.color_ramp.elements[1].position = 0.82
    ramp.color_ramp.elements[1].color = (1.0, 0.78, 0.22, 1.0)
    ramp.color_ramp.elements.new(0.54).color = (1.0, 0.38, 0.015, 1.0)
    emission.inputs["Strength"].default_value = 1.25

    links.new(tex.outputs["Generated"], noise.inputs["Vector"])
    links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], emission.inputs["Color"])
    links.new(emission.outputs["Emission"], output.inputs["Surface"])
    return mat


def add_micro_surface(
    mat: bpy.types.Material,
    *,
    scale: float = 180.0,
    strength: float = 0.08,
) -> None:
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    bsdf = nodes.get("Principled BSDF")
    tex = nodes.new("ShaderNodeTexNoise")
    tex.inputs["Scale"].default_value = scale
    tex.inputs["Detail"].default_value = 2.2
    tex.inputs["Roughness"].default_value = 0.56
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = strength
    bump.inputs["Distance"].default_value = 0.018
    coord = nodes.new("ShaderNodeTexCoord")
    links.new(coord.outputs["Generated"], tex.inputs["Vector"])
    links.new(tex.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    if "Anisotropic IOR Level" in bsdf.inputs:
        bsdf.inputs["Anisotropic IOR Level"].default_value = 0.32


def celestial_material(
    name: str,
    color: tuple[float, float, float, float],
    *,
    banded: bool = False,
) -> bpy.types.Material:
    palettes = {
        "Mercury": (
            (0.025, 0.022, 0.019, 1.0),
            (0.14, 0.12, 0.105, 1.0),
            (0.34, 0.31, 0.27, 1.0),
        ),
        "Venus": (
            (0.12, 0.045, 0.008, 1.0),
            (0.48, 0.19, 0.028, 1.0),
            (0.78, 0.48, 0.15, 1.0),
        ),
        "Earth": (
            (0.002, 0.012, 0.055, 1.0),
            (0.018, 0.18, 0.055, 1.0),
            (0.42, 0.31, 0.11, 1.0),
        ),
        "Mars": (
            (0.08, 0.012, 0.004, 1.0),
            (0.38, 0.055, 0.012, 1.0),
            (0.68, 0.22, 0.065, 1.0),
        ),
        "Jupiter": (
            (0.09, 0.032, 0.012, 1.0),
            (0.44, 0.22, 0.09, 1.0),
            (0.82, 0.67, 0.42, 1.0),
        ),
        "Saturn": (
            (0.14, 0.075, 0.02, 1.0),
            (0.52, 0.34, 0.13, 1.0),
            (0.86, 0.72, 0.44, 1.0),
        ),
        "Uranus": (
            (0.015, 0.11, 0.13, 1.0),
            (0.08, 0.42, 0.48, 1.0),
            (0.38, 0.72, 0.75, 1.0),
        ),
        "Neptune": (
            (0.002, 0.012, 0.075, 1.0),
            (0.012, 0.075, 0.36, 1.0),
            (0.055, 0.22, 0.72, 1.0),
        ),
    }
    fallback = (
        tuple(max(0.001, channel * 0.22) for channel in color[:3]) + (1.0,),
        color,
        tuple(min(1.0, channel * 1.35 + 0.025) for channel in color[:3])
        + (1.0,),
    )
    dark, middle, light = palettes.get(name, fallback)
    mat = principled_material(
        f"{name} surface",
        middle,
        metallic=0.015,
        roughness=0.48 if not banded else 0.4,
    )
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    bsdf = nodes.get("Principled BSDF")
    coord = nodes.new("ShaderNodeTexCoord")
    mapping = nodes.new("ShaderNodeMapping")
    noise = nodes.new("ShaderNodeTexNoise")
    ramp = nodes.new("ShaderNodeValToRGB")

    mapping.inputs["Scale"].default_value = (3.0, 3.0, 8.0 if banded else 3.0)
    noise.inputs["Scale"].default_value = 2.6 if banded else 4.2
    noise.inputs["Detail"].default_value = 6.0
    noise.inputs["Roughness"].default_value = 0.68
    noise.inputs["Distortion"].default_value = 0.22
    ramp.color_ramp.elements[0].position = 0.28 if name != "Earth" else 0.43
    ramp.color_ramp.elements[0].color = dark
    middle_stop = ramp.color_ramp.elements.new(0.54 if name != "Earth" else 0.56)
    middle_stop.color = middle
    ramp.color_ramp.elements[1].position = 0.79 if name != "Earth" else 0.7
    ramp.color_ramp.elements[1].color = light
    links.new(coord.outputs["Generated"], mapping.inputs["Vector"])
    links.new(mapping.outputs["Vector"], noise.inputs["Vector"])

    texture_output = noise.outputs["Fac"]
    if banded:
        wave = nodes.new("ShaderNodeTexWave")
        wave.wave_type = "BANDS"
        wave.bands_direction = "Z"
        wave.inputs["Scale"].default_value = 3.4
        wave.inputs["Distortion"].default_value = 5.0
        wave.inputs["Detail"].default_value = 4.0
        wave.inputs["Detail Scale"].default_value = 1.3
        mix = nodes.new("ShaderNodeMixRGB")
        mix.blend_type = "MULTIPLY"
        mix.inputs["Fac"].default_value = 0.7
        links.new(mapping.outputs["Vector"], wave.inputs["Vector"])
        links.new(wave.outputs["Color"], mix.inputs[1])
        links.new(noise.outputs["Fac"], mix.inputs[2])
        texture_output = mix.outputs["Color"]

    links.new(texture_output, ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.07 if banded else 0.2
    bump.inputs["Distance"].default_value = 0.018
    links.new(noise.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def assign(obj: bpy.types.Object, mat: bpy.types.Material) -> bpy.types.Object:
    obj.data.materials.append(mat)
    return obj


def smooth(obj: bpy.types.Object) -> bpy.types.Object:
    if not hasattr(obj.data, "polygons"):
        return obj
    for poly in obj.data.polygons:
        poly.use_smooth = True
    return obj


def bevel(obj: bpy.types.Object, width: float, segments: int = 3) -> bpy.types.Object:
    mod = obj.modifiers.new("Precision bevel", "BEVEL")
    mod.width = width
    mod.segments = segments
    return obj


def cylinder(
    name: str,
    radius: float,
    depth: float,
    location: tuple[float, float, float],
    mat: bpy.types.Material,
    *,
    vertices: int = 128,
    rotation: tuple[float, float, float] = (0.0, 0.0, 0.0),
    col: bpy.types.Collection | None = None,
    bevel_width: float = 0.0,
) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=vertices,
        radius=radius,
        depth=depth,
        location=location,
        rotation=rotation,
    )
    obj = bpy.context.object
    obj.name = name
    assign(obj, mat)
    smooth(obj)
    if bevel_width:
        bevel(obj, bevel_width, 4)
    if col:
        move_to_collection(obj, col)
    return obj


def sphere(
    name: str,
    radius: float,
    location: tuple[float, float, float],
    mat: bpy.types.Material,
    *,
    segments: int = 64,
    rings: int = 32,
    scale: tuple[float, float, float] = (1.0, 1.0, 1.0),
    col: bpy.types.Collection | None = None,
) -> bpy.types.Object:
    bpy.ops.mesh.primitive_uv_sphere_add(
        segments=segments,
        ring_count=rings,
        radius=radius,
        location=location,
    )
    obj = bpy.context.object
    obj.name = name
    obj.scale = scale
    assign(obj, mat)
    smooth(obj)
    if col:
        move_to_collection(obj, col)
    return obj


def torus(
    name: str,
    major_radius: float,
    minor_radius: float,
    location: tuple[float, float, float],
    mat: bpy.types.Material,
    *,
    rotation: tuple[float, float, float] = (0.0, 0.0, 0.0),
    col: bpy.types.Collection | None = None,
) -> bpy.types.Object:
    bpy.ops.mesh.primitive_torus_add(
        align="WORLD",
        major_radius=major_radius,
        minor_radius=minor_radius,
        major_segments=128,
        minor_segments=12,
        location=location,
        rotation=rotation,
    )
    obj = bpy.context.object
    obj.name = name
    assign(obj, mat)
    smooth(obj)
    if col:
        move_to_collection(obj, col)
    return obj


def annulus(
    name: str,
    outer_radius: float,
    inner_radius: float,
    depth: float,
    location: tuple[float, float, float],
    mat: bpy.types.Material,
    *,
    vertices: int = 160,
    col: bpy.types.Collection | None = None,
    bevel_width: float = 0.0,
) -> bpy.types.Object:
    z0 = -depth / 2.0
    z1 = depth / 2.0
    verts: list[tuple[float, float, float]] = []
    for z, radius in (
        (z0, outer_radius),
        (z0, inner_radius),
        (z1, outer_radius),
        (z1, inner_radius),
    ):
        for index in range(vertices):
            angle = 2.0 * math.pi * index / vertices
            verts.append((math.cos(angle) * radius, math.sin(angle) * radius, z))

    faces: list[tuple[int, int, int, int]] = []
    ob, ib, ot, it = 0, vertices, vertices * 2, vertices * 3
    for index in range(vertices):
        nxt = (index + 1) % vertices
        faces.extend(
            [
                (ot + index, ot + nxt, it + nxt, it + index),
                (ob + index, ib + index, ib + nxt, ob + nxt),
                (ob + index, ob + nxt, ot + nxt, ot + index),
                (ib + index, it + index, it + nxt, ib + nxt),
            ]
        )

    mesh = bpy.data.meshes.new(f"{name} mesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = location
    (col or bpy.context.scene.collection).objects.link(obj)
    assign(obj, mat)
    if bevel_width:
        bevel(obj, bevel_width, 3)
    return obj


def cube(
    name: str,
    location: tuple[float, float, float],
    scale: tuple[float, float, float],
    mat: bpy.types.Material,
    *,
    rotation: tuple[float, float, float] = (0.0, 0.0, 0.0),
    col: bpy.types.Collection | None = None,
    bevel_width: float = 0.0,
) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cube_add(location=location, rotation=rotation)
    obj = bpy.context.object
    obj.name = name
    obj.scale = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    assign(obj, mat)
    if bevel_width:
        bevel(obj, bevel_width, 3)
    if col:
        move_to_collection(obj, col)
    return obj


def empty(
    name: str,
    location: tuple[float, float, float],
    *,
    rotation: tuple[float, float, float] = (0.0, 0.0, 0.0),
    col: bpy.types.Collection | None = None,
) -> bpy.types.Object:
    obj = bpy.data.objects.new(name, None)
    obj.location = location
    obj.rotation_euler = rotation
    (col or bpy.context.scene.collection).objects.link(obj)
    return obj


def text_object(
    name: str,
    text: str,
    location: tuple[float, float, float],
    size: float,
    mat: bpy.types.Material,
    *,
    extrude: float = 0.015,
    align: str = "CENTER",
    rotation: tuple[float, float, float] = (0.0, 0.0, 0.0),
    col: bpy.types.Collection | None = None,
) -> bpy.types.Object:
    curve = bpy.data.curves.new(name, "FONT")
    curve.body = text
    curve.align_x = align
    curve.align_y = "CENTER"
    curve.size = size
    curve.extrude = extrude
    curve.bevel_depth = 0.004
    obj = bpy.data.objects.new(name, curve)
    obj.location = location
    obj.rotation_euler = rotation
    obj.data.materials.append(mat)
    (col or bpy.context.scene.collection).objects.link(obj)
    return obj


def track_to(obj: bpy.types.Object, target: bpy.types.Object) -> None:
    con = obj.constraints.new(type="TRACK_TO")
    con.target = target
    con.track_axis = "TRACK_NEGATIVE_Z"
    con.up_axis = "UP_Y"


def set_linear_animation(obj: bpy.types.Object) -> None:
    if not obj.animation_data or not obj.animation_data.action:
        return
    action = obj.animation_data.action
    if not hasattr(action, "fcurves"):
        return
    for fcurve in action.fcurves:
        for key in fcurve.keyframe_points:
            key.interpolation = "LINEAR"


def animate_scale(
    obj: bpy.types.Object,
    start: int,
    end: int,
    final_scale: tuple[float, float, float] | None = None,
) -> None:
    target = Vector(final_scale or tuple(obj.scale))
    obj.scale = target * 0.001
    obj.keyframe_insert("scale", frame=start)
    obj.scale = target * 1.08
    obj.keyframe_insert("scale", frame=max(start + 1, end - 4))
    obj.scale = target
    obj.keyframe_insert("scale", frame=end)


def add_area_light(
    name: str,
    location: tuple[float, float, float],
    energy: float,
    color: tuple[float, float, float],
    size: float,
    target: bpy.types.Object,
) -> bpy.types.Object:
    data = bpy.data.lights.new(name, "AREA")
    data.energy = energy
    data.color = color
    data.shape = "DISK"
    data.size = size
    data.specular_factor = 0.24
    obj = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = location
    track_to(obj, target)
    return obj


def add_planet(
    *,
    name: str,
    radius: float,
    size: float,
    angle_deg: float,
    tilt_deg: float,
    color: tuple[float, float, float, float],
    orbit_mat: bpy.types.Material,
    planet_mat: bpy.types.Material,
    speed_turns: float,
    start_frame: int,
    planets_col: bpy.types.Collection,
    orbit_col: bpy.types.Collection,
) -> bpy.types.Object:
    plane = empty(
        f"{name} orbit plane",
        (0.0, 0.0, 1.56),
        rotation=(math.radians(tilt_deg), math.radians(tilt_deg * 0.35), 0.0),
        col=orbit_col,
    )
    orbit = torus(
        f"{name} orbital rail",
        radius,
        0.012 if radius < 2.0 else 0.016,
        (0.0, 0.0, 0.0),
        orbit_mat,
        col=orbit_col,
    )
    orbit.parent = plane
    animate_scale(orbit, 42 + int(radius * 4), 64 + int(radius * 4))

    pivot = empty(
        f"{name} orbital drive",
        (0.0, 0.0, 0.0),
        rotation=(0.0, 0.0, math.radians(angle_deg)),
        col=orbit_col,
    )
    pivot.parent = plane
    planet = sphere(
        name,
        size,
        (radius, 0.0, 0.0),
        planet_mat,
        segments=48,
        rings=24,
        col=planets_col,
    )
    planet.parent = pivot
    planet.rotation_euler = (
        math.radians(8.0),
        math.radians(-12.0),
        math.radians(angle_deg * 0.5),
    )
    animate_scale(planet, start_frame, start_frame + 12)

    support = cylinder(
        f"{name} mechanical support",
        0.018 if size < 0.2 else 0.025,
        0.46,
        (radius, 0.0, -0.23),
        orbit_mat,
        vertices=32,
        col=orbit_col,
        bevel_width=0.006,
    )
    support.parent = pivot
    cradle = torus(
        f"{name} support cradle",
        size * 1.17,
        0.012,
        (radius, 0.0, -size * 0.12),
        orbit_mat,
        col=orbit_col,
    )
    cradle.parent = pivot
    animate_scale(support, start_frame - 8, start_frame + 3)
    animate_scale(cradle, start_frame - 5, start_frame + 5)

    pivot.rotation_euler.z = math.radians(angle_deg)
    pivot.keyframe_insert("rotation_euler", frame=1, index=2)
    pivot.rotation_euler.z = math.radians(angle_deg + speed_turns * 360.0)
    pivot.keyframe_insert("rotation_euler", frame=FRAME_END, index=2)
    set_linear_animation(pivot)

    planet.rotation_euler.z = 0.0
    planet.keyframe_insert("rotation_euler", frame=1, index=2)
    planet.rotation_euler.z = math.radians(520.0)
    planet.keyframe_insert("rotation_euler", frame=FRAME_END, index=2)
    set_linear_animation(planet)
    return planet


def build_scene() -> None:
    clean_scene()
    scene = bpy.context.scene
    bpy.context.preferences.edit.keyframe_new_interpolation_type = "LINEAR"
    scene.frame_start = 1
    scene.frame_end = FRAME_END
    scene.render.fps = FPS
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 900
    scene.render.resolution_y = 900
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.film_transparent = False
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.filepath = str(OUTPUT / "helios-01-hero.png")
    scene.render.image_settings.color_depth = "8"

    scene.world.color = (0.004, 0.004, 0.004)
    scene.world.use_nodes = True
    world_bg = scene.world.node_tree.nodes.get("Background")
    world_bg.inputs["Color"].default_value = (0.006, 0.006, 0.007, 1.0)
    world_bg.inputs["Strength"].default_value = 0.24

    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = 0.45

    housing_col = collection("01 — Device housing")
    controls_col = collection("02 — Controls and markings")
    orbit_col = collection("03 — Orbital mechanism")
    planets_col = collection("04 — Celestial bodies")
    glass_col = collection("05 — Glass")

    titanium = principled_material(
        "Bead-blasted black titanium",
        (0.022, 0.026, 0.03, 1.0),
        metallic=0.94,
        roughness=0.31,
    )
    titanium_soft = principled_material(
        "Satin graphite titanium",
        (0.052, 0.057, 0.062, 1.0),
        metallic=0.9,
        roughness=0.36,
    )
    gold = principled_material(
        "Satin champagne brass",
        (0.38, 0.2, 0.065, 1.0),
        metallic=0.97,
        roughness=0.3,
    )
    gold_bright = principled_material(
        "Polished champagne brass",
        (0.58, 0.34, 0.115, 1.0),
        metallic=0.96,
        roughness=0.22,
    )
    add_micro_surface(titanium, scale=220.0, strength=0.05)
    add_micro_surface(titanium_soft, scale=165.0, strength=0.045)
    add_micro_surface(gold, scale=260.0, strength=0.035)
    add_micro_surface(gold_bright, scale=300.0, strength=0.025)
    cyan = principled_material(
        "Ivory calibration enamel",
        (0.42, 0.45, 0.46, 1.0),
        metallic=0.02,
        roughness=0.42,
    )
    warm_light = principled_material(
        "Restrained amber indicator",
        (0.12, 0.03, 0.004, 1.0),
        metallic=0.02,
        roughness=0.32,
        emission=(0.8, 0.11, 0.006, 1.0),
        emission_strength=1.15,
    )
    dark_glass = principled_material(
        "Smoked optical glass",
        (0.012, 0.045, 0.065, 1.0),
        metallic=0.04,
        roughness=0.28,
        transmission=0.0,
        alpha=0.055,
    )
    top_glass = principled_material(
        "Black enamel instrument dial",
        (0.012, 0.014, 0.016, 1.0),
        metallic=0.18,
        roughness=0.3,
        transmission=0.0,
        alpha=1.0,
    )
    top_glass_bsdf = top_glass.node_tree.nodes.get("Principled BSDF")
    if "IOR Level" in top_glass_bsdf.inputs:
        top_glass_bsdf.inputs["IOR Level"].default_value = 0.22

    # Device body: layered construction with a recessed illuminated instrument bed.
    base = cylinder(
        "Main monocoque",
        4.62,
        0.72,
        (0.0, 0.0, 0.38),
        titanium,
        col=housing_col,
        bevel_width=0.14,
    )
    cylinder(
        "Lower shadow band",
        4.52,
        0.22,
        (0.0, 0.0, 0.03),
        titanium_soft,
        col=housing_col,
        bevel_width=0.07,
    )
    cylinder(
        "Precision top plate",
        4.34,
        0.18,
        (0.0, 0.0, 0.79),
        titanium_soft,
        col=housing_col,
        bevel_width=0.06,
    )
    cylinder(
        "Optical instrument bed",
        3.78,
        0.105,
        (0.0, 0.0, 0.92),
        top_glass,
        col=housing_col,
        bevel_width=0.035,
    )
    torus(
        "Outer brass bezel",
        4.37,
        0.115,
        (0.0, 0.0, 0.88),
        gold,
        col=housing_col,
    )
    annulus(
        "Broad machined bezel",
        4.57,
        4.12,
        0.16,
        (0.0, 0.0, 0.9),
        gold,
        col=housing_col,
        bevel_width=0.045,
    )
    torus(
        "Inner enamel chapter ring",
        3.83,
        0.018,
        (0.0, 0.0, 0.995),
        cyan,
        col=housing_col,
    )
    torus(
        "Lower inset seam",
        4.43,
        0.014,
        (0.0, 0.0, 0.2),
        titanium_soft,
        col=housing_col,
    )

    # Fine radial markings sell the scale and product-design intent.
    for index in range(48):
        angle = math.radians(index * 7.5)
        radius = 4.04
        major = index % 6 == 0
        tick = cube(
            f"Calibration tick {index:02d}",
            (
                math.cos(angle) * radius,
                math.sin(angle) * radius,
                1.005,
            ),
            (0.018 if not major else 0.028, 0.11 if not major else 0.19, 0.012),
            gold_bright if major else cyan,
            rotation=(0.0, 0.0, angle - math.pi / 2.0),
            col=controls_col,
            bevel_width=0.008,
        )
        tick.rotation_euler.z = angle - math.pi / 2.0

    # Six visible fasteners around the housing.
    for index in range(6):
        angle = math.radians(index * 60 + 30)
        x, y = math.cos(angle) * 4.18, math.sin(angle) * 4.18
        cylinder(
            f"Bezel fastener {index + 1}",
            0.07,
            0.035,
            (x, y, 1.015),
            gold,
            vertices=48,
            col=controls_col,
            bevel_width=0.012,
        )
        cube(
            f"Fastener slot {index + 1}",
            (x, y, 1.038),
            (0.045, 0.009, 0.009),
            titanium,
            rotation=(0.0, 0.0, angle),
            col=controls_col,
            bevel_width=0.004,
        )

    # Side crown and paired command buttons.
    crown = cylinder(
        "Chronometric crown",
        0.47,
        0.58,
        (4.75, 0.0, 0.46),
        gold,
        vertices=96,
        rotation=(0.0, math.pi / 2.0, 0.0),
        col=controls_col,
        bevel_width=0.06,
    )
    for index in range(18):
        angle = math.radians(index * 20)
        y = math.cos(angle) * 0.43
        z = 0.46 + math.sin(angle) * 0.43
        cube(
            f"Crown grip {index:02d}",
            (5.045, y, z),
            (0.045, 0.018, 0.075),
            gold_bright,
            rotation=(angle, 0.0, 0.0),
            col=controls_col,
            bevel_width=0.01,
        )
    crown.rotation_euler.x = 0.0
    crown.keyframe_insert("rotation_euler", frame=92, index=0)
    crown.rotation_euler.x = math.radians(240)
    crown.keyframe_insert("rotation_euler", frame=122, index=0)
    set_linear_animation(crown)

    for index, y in enumerate((-1.35, 1.35), start=1):
        button = cylinder(
            f"Side command button {index}",
            0.22,
            0.32,
            (4.63, y, 0.42),
            titanium_soft,
            vertices=72,
            rotation=(0.0, math.pi / 2.0, 0.0),
            col=controls_col,
            bevel_width=0.045,
        )
        torus(
            f"Button light ring {index}",
            0.225,
            0.024,
            (4.8, y, 0.42),
            cyan if index == 1 else warm_light,
            rotation=(0.0, math.pi / 2.0, 0.0),
            col=controls_col,
        )

    cube(
        "Front maker plaque",
        (0.0, -3.78, 1.045),
        (1.34, 0.33, 0.035),
        titanium,
        col=controls_col,
        bevel_width=0.075,
    )
    text_object(
        "HELIOS label",
        "HELIOS  01",
        (0.0, -3.87, 1.09),
        0.29,
        gold_bright,
        extrude=0.008,
        col=controls_col,
    )
    text_object(
        "ORRERY label",
        "POCKET  ORRERY",
        (0.0, -3.58, 1.09),
        0.11,
        cyan,
        extrude=0.004,
        col=controls_col,
    )

    # The core and its nested energy halos.
    sun = sphere(
        "Solar core",
        0.39,
        (0.0, 0.0, 1.57),
        sun_material(),
        segments=96,
        rings=48,
        col=planets_col,
    )
    animate_scale(sun, 28, 48)
    sun.rotation_euler.z = 0.0
    sun.keyframe_insert("rotation_euler", frame=1, index=2)
    sun.rotation_euler.z = math.radians(170)
    sun.keyframe_insert("rotation_euler", frame=FRAME_END, index=2)
    set_linear_animation(sun)

    for radius, minor, material in (
        (0.51, 0.012, gold_bright),
        (0.57, 0.008, warm_light),
    ):
        halo = torus(
            f"Solar containment halo {radius}",
            radius,
            minor,
            (0.0, 0.0, 1.57),
            material,
            rotation=(math.radians(72), math.radians(14), 0.0),
            col=orbit_col,
        )
        animate_scale(halo, 30, 50)

    sun_light_data = bpy.data.lights.new("Solar light", "POINT")
    sun_light_data.energy = 100
    sun_light_data.color = (1.0, 0.38, 0.08)
    sun_light_data.shadow_soft_size = 0.7
    sun_light = bpy.data.objects.new("Solar light", sun_light_data)
    planets_col.objects.link(sun_light)
    sun_light.location = (0.0, 0.0, 1.57)
    sun_light.data.energy = 0
    sun_light.data.keyframe_insert("energy", frame=28)
    sun_light.data.energy = 100
    sun_light.data.keyframe_insert("energy", frame=48)

    orbit_gold = principled_material(
        "Precision champagne-brass rail",
        (0.34, 0.18, 0.055, 1.0),
        metallic=0.97,
        roughness=0.27,
    )
    orbit_blue = principled_material(
        "Heat-blued steel orbital rail",
        (0.016, 0.026, 0.036, 1.0),
        metallic=0.94,
        roughness=0.29,
    )

    planet_specs = [
        ("Mercury", 0.76, 0.09, 345.8, 3, (0.2, 0.16, 0.12, 1), 2.8),
        ("Venus", 1.08, 0.13, 192.4, -5, (0.7, 0.27, 0.055, 1), 2.2),
        ("Earth", 1.42, 0.15, 331.7, 7, (0.015, 0.17, 0.65, 1), 1.85),
        ("Mars", 1.76, 0.11, 105.6, -9, (0.55, 0.055, 0.018, 1), 1.52),
        ("Jupiter", 2.2, 0.27, 263.3, 4, (0.55, 0.23, 0.08, 1), 1.12),
        ("Saturn", 2.63, 0.23, 13.0, -7, (0.68, 0.43, 0.16, 1), 0.88),
        ("Uranus", 3.02, 0.18, 111.8, 8, (0.12, 0.62, 0.78, 1), 0.68),
        ("Neptune", 3.38, 0.17, 194.9, -5, (0.025, 0.12, 0.7, 1), 0.52),
    ]
    created: dict[str, bpy.types.Object] = {}
    for idx, (name, radius, size, angle, tilt, color, turns) in enumerate(planet_specs):
        mat = celestial_material(
            name,
            color,
            banded=name in {"Jupiter", "Saturn", "Uranus", "Neptune"},
        )
        created[name] = add_planet(
            name=name,
            radius=radius,
            size=size,
            angle_deg=angle,
            tilt_deg=tilt,
            color=color,
            orbit_mat=orbit_gold,
            planet_mat=mat,
            speed_turns=turns,
            start_frame=57 + idx * 2,
            planets_col=planets_col,
            orbit_col=orbit_col,
        )

    # Recognizable details on the two hero planets.
    earth = created["Earth"]
    earth_cloud = sphere(
        "Earth atmosphere",
        0.158,
        (0.0, 0.0, 0.0),
        principled_material(
            "Earth atmospheric shell",
            (0.025, 0.11, 0.24, 1.0),
            roughness=0.2,
            transmission=0.16,
            alpha=0.13,
        ),
        segments=48,
        rings=24,
        col=planets_col,
    )
    earth_cloud.parent = earth
    earth_cloud.location = (0.0, 0.0, 0.0)

    saturn = created["Saturn"]
    saturn_dust = principled_material(
        "Saturn ring dust",
        (0.12, 0.07, 0.025, 1.0),
        metallic=0.0,
        roughness=0.66,
        alpha=0.72,
    )
    saturn_ring = annulus(
        "Saturn rings",
        0.335,
        0.285,
        0.008,
        (0.0, 0.0, 0.0),
        saturn_dust,
        vertices=96,
        col=planets_col,
        bevel_width=0.002,
    )
    saturn_ring.parent = saturn
    saturn_ring.location = (0.0, 0.0, 0.0)
    saturn_ring.rotation_euler = (
        math.radians(18),
        0.0,
        math.radians(12),
    )

    jupiter = created["Jupiter"]
    jupiter_band = torus(
        "Jupiter equatorial band",
        0.272,
        0.018,
        (0.0, 0.0, 0.0),
        gold_bright,
        col=planets_col,
    )
    jupiter_band.parent = jupiter
    jupiter_band.location = (0.0, 0.0, 0.0)
    jupiter_band.scale.z = 0.28
    jupiter_band.hide_render = True
    jupiter_band.hide_viewport = True

    # Glass canopy rises from the body during the reveal.
    dome = sphere(
        "Optical dome",
        3.76,
        (0.0, 0.0, 1.02),
        dark_glass,
        segments=128,
        rings=64,
        scale=(1.0, 1.0, 0.58),
        col=glass_col,
    )
    dome.scale = (1.0, 1.0, 0.018)
    dome.keyframe_insert("scale", frame=1)
    dome.keyframe_insert("scale", frame=16)
    dome.scale = (1.0, 1.0, 0.61)
    dome.keyframe_insert("scale", frame=42)
    # Keep the canopy modeled and animated for editability, but leave it out of
    # the hero render so the miniature mechanism reads like an open instrument.
    dome.hide_render = True
    dome.hide_viewport = True

    # Hero floor with a gentle reflection.
    floor_mat = principled_material(
        "Neutral studio floor",
        (0.012, 0.013, 0.014, 1.0),
        metallic=0.08,
        roughness=0.3,
    )
    floor = cylinder(
        "Studio plinth",
        8.6,
        0.18,
        (0.0, 0.0, -0.43),
        floor_mat,
        vertices=160,
        bevel_width=0.12,
    )
    plinth_halo = torus(
        "Plinth halo",
        6.7,
        0.018,
        (0.0, 0.0, -0.325),
        cyan,
    )
    plinth_halo.hide_render = True
    plinth_halo.hide_viewport = True

    target = empty("Camera target", (0.0, 0.0, 0.48))
    add_area_light(
        "Key softbox",
        (4.8, -6.8, 10.5),
        1350,
        (1.0, 0.92, 0.82),
        6.5,
        target,
    )
    add_area_light(
        "Neutral fill",
        (-6.5, -1.2, 5.0),
        380,
        (0.52, 0.62, 0.72),
        5.0,
        target,
    )
    warm_rim = add_area_light(
        "Subtle brass rim",
        (4.2, 6.0, 6.5),
        460,
        (1.0, 0.5, 0.22),
        4.5,
        target,
    )
    warm_rim.data.specular_factor = 0.12
    add_area_light(
        "Front label light",
        (0.0, -6.0, 2.8),
        260,
        (0.82, 0.88, 1.0),
        3.0,
        target,
    )

    camera_data = bpy.data.cameras.new("Hero Camera")
    camera = bpy.data.objects.new("Hero Camera", camera_data)
    scene.collection.objects.link(camera)
    scene.camera = camera
    camera.data.lens = 52
    camera.data.dof.use_dof = True
    camera.data.dof.focus_object = target
    camera.data.dof.aperture_fstop = 5.6
    track_to(camera, target)

    camera.location = (9.6, -12.8, 7.5)
    camera.data.lens = 51
    camera.keyframe_insert("location", frame=1)
    camera.data.keyframe_insert("lens", frame=1)
    camera.location = (8.2, -11.8, 6.8)
    camera.data.lens = 50
    camera.keyframe_insert("location", frame=72)
    camera.data.keyframe_insert("lens", frame=72)
    camera.location = (-8.2, -11.8, 6.8)
    camera.data.lens = 50
    camera.keyframe_insert("location", frame=FRAME_END)
    camera.data.keyframe_insert("lens", frame=FRAME_END)

    # Give the user one obvious transform for the complete celestial mechanism.
    solar_root = empty("SOLAR SYSTEM — MOVE ME", (0.0, 0.0, 0.0))
    solar_root.empty_display_type = "ARROWS"
    solar_root.empty_display_size = 0.85
    solar_root.show_in_front = True
    solar_root["How to move"] = "Select this object, then press G, R, or S."
    for col in (orbit_col, planets_col):
        for obj in list(col.objects):
            if obj.parent is None:
                obj.parent = solar_root

    # A slight floating motion keeps the complete device alive.
    base_root = empty("Device motion root", (0.0, 0.0, 0.0))
    solar_root.parent = base_root
    for col in (housing_col, controls_col, glass_col):
        for obj in list(col.objects):
            if obj.parent is None:
                obj.parent = base_root
    base_root.location.z = -0.14
    base_root.keyframe_insert("location", frame=1)
    base_root.location.z = 0.05
    base_root.keyframe_insert("location", frame=72)
    base_root.location.z = 0.0
    base_root.keyframe_insert("location", frame=FRAME_END)

    scene.frame_set(108)
    bpy.ops.object.select_all(action="DESELECT")
    solar_root.select_set(True)
    bpy.context.view_layer.objects.active = solar_root
    bpy.ops.wm.save_as_mainfile(filepath=str(ROOT / "HELIOS-01.blend"))
    if os.environ.get("HELIOS_SKIP_RENDER") != "1":
        scene.render.filepath = str(OUTPUT / "helios-01-hero.png")
        bpy.ops.render.render(write_still=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(ROOT / "HELIOS-01.blend"))


if __name__ == "__main__":
    build_scene()
