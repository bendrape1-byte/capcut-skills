"""Shared look for the anatomy shots: Cycles, dark studio, ivory bone, wet cartilage, pearly ligament, rim light in
the client's colour (env RIM, sRGB hex). Meshes come from DATA (extract.py)."""
import bpy, os
from mathutils import Vector

DATA = os.path.expanduser("~/.claude/anatomy")
_hex = os.environ.get("RIM", "#7AAEFF").lstrip("#")
RIM = tuple((int(_hex[i:i + 2], 16) / 255) ** 2.2 for i in (0, 2, 4))      # sRGB -> linear, close enough for a light


def reset(w=1080, h=1920, samples=32, still=False):
    """Empty Cycles scene. still: half size for test frames. DEVICE=CPU: a third of the size, 16 samples, for tests
    while a GPU render runs (two GPU renders at once crash Blender)."""
    if os.environ.get("DEVICE") == "CPU":
        w, h, samples = w // 3, h // 3, 16
    elif still:
        w, h = w // 2, h // 2
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    s.cycles.device = os.environ.get("DEVICE", "GPU")
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "METAL"; prefs.get_devices()
    for d in prefs.devices: d.use = True
    s.cycles.samples = samples; s.cycles.use_denoising = True
    s.cycles.max_bounces = 6; s.cycles.transparent_max_bounces = 8
    s.render.resolution_x, s.render.resolution_y = w, h
    s.render.fps = 30
    s.view_settings.view_transform = "AgX"; s.view_settings.look = "AgX - Medium High Contrast"
    s.render.image_settings.file_format = "PNG"
    world = bpy.data.worlds.new("W"); s.world = world; world.use_nodes = True
    bg = world.node_tree.nodes["Background"]; bg.inputs[0].default_value = (0.004, 0.006, 0.010, 1); bg.inputs[1].default_value = 1.0
    return s

def load(blend, names=None):
    with bpy.data.libraries.load(f"{DATA}/{blend}", link=False) as (src, dst):
        dst.objects = [n for n in src.objects if names is None or n.split("#")[0] in names]
    obs = {}
    for o in dst.objects:
        bpy.context.scene.collection.objects.link(o)
        o.name = o.name.split("#")[0]
        obs[o.name] = o
    return obs

def node_mat(name):
    m = bpy.data.materials.new(name); m.use_nodes = True
    return m, m.node_tree.nodes, m.node_tree.links, m.node_tree.nodes["Principled BSDF"]

def objco(nodes, links, tex):
    """Texture in Object coordinates: Z-Anatomy's UVs stretch noise into wood grain."""
    tc = nodes.get("TexCo") or nodes.new("ShaderNodeTexCoord"); tc.name = "TexCo"
    links.new(tc.outputs["Object"], tex.inputs["Vector"])

def bump(nodes, links, bsdf, scale, strength, detail=6):
    n = nodes.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = scale; n.inputs["Detail"].default_value = detail
    objco(nodes, links, n)
    b = nodes.new("ShaderNodeBump"); b.inputs["Strength"].default_value = strength; b.inputs["Distance"].default_value = 0.0004
    links.new(n.outputs["Fac"], b.inputs["Height"]); links.new(b.outputs["Normal"], bsdf.inputs["Normal"])
    return n

def bone_mat():
    m, nodes, links, p = node_mat("Bone")
    p.inputs["Base Color"].default_value = (0.70, 0.62, 0.48, 1)
    p.inputs["Roughness"].default_value = 0.52
    p.inputs["Subsurface Weight"].default_value = 0.12
    p.inputs["Subsurface Radius"].default_value = (1.0, 0.55, 0.35); p.inputs["Subsurface Scale"].default_value = 0.003
    n = bump(nodes, links, p, 1400, 0.07, detail=4)
    n2 = nodes.new("ShaderNodeTexNoise"); n2.inputs["Scale"].default_value = 220; n2.inputs["Detail"].default_value = 3; objco(nodes, links, n2)
    b2 = nodes.new("ShaderNodeBump"); b2.inputs["Strength"].default_value = 0.06; b2.inputs["Distance"].default_value = 0.0008
    links.new(n2.outputs["Fac"], b2.inputs["Height"])
    b1 = [l.from_node for l in links if l.to_socket == p.inputs["Normal"]][0]
    links.new(b2.outputs["Normal"], b1.inputs["Normal"])
    var = nodes.new("ShaderNodeTexNoise"); var.inputs["Scale"].default_value = 18; var.inputs["Detail"].default_value = 3
    objco(nodes, links, var)
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.66, 0.58, 0.45, 1); ramp.color_ramp.elements[1].color = (0.80, 0.73, 0.60, 1)
    ramp.color_ramp.elements[0].position = 0.35; ramp.color_ramp.elements[1].position = 0.7
    links.new(var.outputs["Fac"], ramp.inputs["Fac"]); links.new(ramp.outputs["Color"], p.inputs["Base Color"])
    return m

def cartilage_mat():
    m, nodes, links, p = node_mat("Cartilage")
    p.inputs["Base Color"].default_value = (0.78, 0.77, 0.74, 1)
    p.inputs["Roughness"].default_value = 0.24
    p.inputs["Subsurface Weight"].default_value = 0.5
    p.inputs["Subsurface Radius"].default_value = (0.9, 0.82, 0.75); p.inputs["Subsurface Scale"].default_value = 0.003
    p.inputs["Coat Weight"].default_value = 0.3; p.inputs["Coat Roughness"].default_value = 0.12
    bump(nodes, links, p, 300, 0.05)
    return m

def ligament_mat(name="Ligament"):
    """Pearly ligament; the 'Injury' value node (0..1) blends it to inflamed red with a glow."""
    m, nodes, links, p = node_mat(name)
    p.inputs["Roughness"].default_value = 0.28
    p.inputs["Subsurface Weight"].default_value = 0.3
    p.inputs["Subsurface Radius"].default_value = (1.0, 0.45, 0.3); p.inputs["Subsurface Scale"].default_value = 0.002
    p.inputs["Sheen Weight"].default_value = 0.4; p.inputs["Coat Weight"].default_value = 0.3; p.inputs["Coat Roughness"].default_value = 0.1
    inj = nodes.new("ShaderNodeValue"); inj.name = inj.label = "Injury"; inj.outputs[0].default_value = 0.0
    mix = nodes.new("ShaderNodeMix"); mix.data_type = "RGBA"
    mix.inputs["A"].default_value = (0.86, 0.80, 0.72, 1); mix.inputs["B"].default_value = (0.62, 0.035, 0.02, 1)
    links.new(inj.outputs[0], mix.inputs["Factor"]); links.new(mix.outputs["Result"], p.inputs["Base Color"])
    p.inputs["Emission Color"].default_value = (1.0, 0.06, 0.02, 1)
    em = nodes.new("ShaderNodeMath"); em.operation = "MULTIPLY"; em.inputs[1].default_value = 6.0
    links.new(inj.outputs[0], em.inputs[0]); links.new(em.outputs[0], p.inputs["Emission Strength"])
    return m

def assign(o, mats_by_slotname, default):
    """Replace each material slot by ours, chosen by the slot's old material name."""
    if not o.data.materials:
        o.data.materials.append(default); return
    for i, sm in enumerate(o.data.materials):
        key = (sm.name if sm else "").split(".")[0].split("-")[0]
        o.data.materials[i] = mats_by_slotname.get(key, default)

def smooth(o, levels=1):
    for f in o.data.polygons: f.use_smooth = True
    if levels:
        sd = o.modifiers.new("Sub", "SUBSURF"); sd.levels = levels; sd.render_levels = levels

def area(name, loc, target, energy, size, color=(1, 1, 1)):
    d = bpy.data.lights.new(name, "AREA"); d.energy = energy; d.size = size; d.color = color
    o = bpy.data.objects.new(name, d); bpy.context.scene.collection.objects.link(o)
    o.location = loc; look_at(o, target)
    return o

def look_at(o, target):
    v = Vector(target) - Vector(o.location)
    o.rotation_euler = v.to_track_quat("-Z", "Y").to_euler()

def camera(loc, target, lens=60, fstop=2.8, focus=None):
    c = bpy.data.cameras.new("Cam"); c.lens = lens; c.sensor_width = 24
    c.dof.use_dof = True; c.dof.aperture_fstop = fstop
    o = bpy.data.objects.new("Cam", c); bpy.context.scene.collection.objects.link(o)
    o.location = loc; look_at(o, target); bpy.context.scene.camera = o
    c.dof.focus_distance = focus or (Vector(target) - Vector(loc)).length
    return o
