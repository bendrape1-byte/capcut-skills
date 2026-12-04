"""Warm-up: the whole right leg with its muscles. The knee glows red (load on the joint and ligaments) while the
muscles are cold and grey; a warm wave runs up from the calf to the hip, the muscles turn rich red, and the knee glow
fades as the camera pushes in to the knee.
    blender -b --python leg.py -- still OUTDIR 2 50 100      # half-size test frames
    blender -b --python leg.py -- anim OUTDIR                # OUTDIR/f0000.png ...
128 frames at 30 fps: wave f6-58, knee glow fades f50-82, camera reaches the knee ~f118."""
import bpy, sys, os, math
HERE = os.path.dirname(os.path.abspath(__file__))
for p in (os.path.expanduser("~/.claude/skills/anatomy-broll/scripts"), HERE): sys.path.insert(0, p)
import numpy as np
import look
from mathutils import Vector, Matrix

ARGS = sys.argv[sys.argv.index("--") + 1:]
OUT = ARGS[1]; os.makedirs(OUT, exist_ok=True)
FRAMES = 128
s = look.reset(1080, 1920, 28, still=ARGS[0] == "still")
s.frame_start, s.frame_end = 0, FRAMES - 1
obs = look.load("za_leg.blend")
for n in list(obs):
    if n.startswith("Cross Section") or "artery" in n.lower():
        bpy.data.objects.remove(obs.pop(n))

B, C, Lg = look.bone_mat(), look.cartilage_mat(), look.ligament_mat()
WAVE = {"z": -1.0}

def muscle_mat():
    """Cold grey-violet -> warm wet red, by a front that rises in z (value node 'WaveZ'); a bright band rides the front."""
    m = bpy.data.materials.new("Muscle"); m.use_nodes = True
    N, L = m.node_tree.nodes, m.node_tree.links; p = N["Principled BSDF"]
    p.inputs["Roughness"].default_value = 0.38
    p.inputs["Subsurface Weight"].default_value = 0.25
    p.inputs["Subsurface Radius"].default_value = (1.0, 0.25, 0.15); p.inputs["Subsurface Scale"].default_value = 0.004
    p.inputs["Coat Weight"].default_value = 0.35; p.inputs["Coat Roughness"].default_value = 0.15
    tc = N.new("ShaderNodeTexCoord")
    # fibres: noise stretched along z
    mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (420, 420, 22)
    L.new(tc.outputs["Object"], mp.inputs["Vector"])
    nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 1.0; nz.inputs["Detail"].default_value = 4
    L.new(mp.outputs["Vector"], nz.inputs["Vector"])
    bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.25; bp.inputs["Distance"].default_value = 0.0006
    L.new(nz.outputs["Fac"], bp.inputs["Height"]); L.new(bp.outputs["Normal"], p.inputs["Normal"])
    # wave front
    sep = N.new("ShaderNodeSeparateXYZ"); L.new(tc.outputs["Object"], sep.inputs["Vector"])
    wz = N.new("ShaderNodeValue"); wz.name = wz.label = "WaveZ"; wz.outputs[0].default_value = -1.0
    d = N.new("ShaderNodeMath"); d.operation = "SUBTRACT"; L.new(wz.outputs[0], d.inputs[0]); L.new(sep.outputs["Z"], d.inputs[1])
    warm = N.new("ShaderNodeMapRange"); warm.inputs["From Min"].default_value = -0.01; warm.inputs["From Max"].default_value = 0.06
    L.new(d.outputs[0], warm.inputs["Value"])
    edge = N.new("ShaderNodeMapRange"); edge.interpolation_type = "SMOOTHSTEP"
    edge.inputs["From Min"].default_value = 0.0; edge.inputs["From Max"].default_value = 0.035
    edge.inputs["To Min"].default_value = 1.0; edge.inputs["To Max"].default_value = 0.0
    L.new(d.outputs[0], edge.inputs["Value"])
    band = N.new("ShaderNodeMath"); band.operation = "MULTIPLY"
    L.new(edge.outputs["Result"], band.inputs[0]); L.new(warm.outputs["Result"], band.inputs[1])
    stripes = N.new("ShaderNodeMapRange"); stripes.inputs["To Min"].default_value = 0.78
    L.new(nz.outputs["Fac"], stripes.inputs["Value"])
    cold = N.new("ShaderNodeMix"); cold.data_type = "RGBA"
    cold.inputs["A"].default_value = (0.20, 0.15, 0.17, 1); cold.inputs["B"].default_value = (0.40, 0.03, 0.025, 1)
    L.new(warm.outputs["Result"], cold.inputs["Factor"])
    mul = N.new("ShaderNodeMix"); mul.data_type = "RGBA"; mul.blend_type = "MULTIPLY"; mul.inputs["Factor"].default_value = 1.0
    L.new(cold.outputs["Result"], mul.inputs["A"]); L.new(stripes.outputs["Result"], mul.inputs["B"])
    L.new(mul.outputs["Result"], p.inputs["Base Color"])
    p.inputs["Emission Color"].default_value = (1.0, 0.28, 0.06, 1)
    em = N.new("ShaderNodeMath"); em.operation = "MULTIPLY_ADD"
    L.new(band.outputs[0], em.inputs[0]); em.inputs[1].default_value = 2.2
    em2 = N.new("ShaderNodeMath"); em2.operation = "MULTIPLY"; em2.inputs[1].default_value = 0.10
    L.new(warm.outputs["Result"], em2.inputs[0]); L.new(em2.outputs[0], em.inputs[2])
    L.new(em.outputs[0], p.inputs["Emission Strength"])
    return m

def tendon_mat():
    m, nodes, links, p = look.node_mat("Tendon")
    p.inputs["Base Color"].default_value = (0.80, 0.76, 0.70, 1); p.inputs["Roughness"].default_value = 0.25
    p.inputs["Sheen Weight"].default_value = 0.4; p.inputs["Coat Weight"].default_value = 0.4
    p.inputs["Subsurface Weight"].default_value = 0.2; p.inputs["Subsurface Scale"].default_value = 0.002
    return m

def knee_stress(m):
    """Red emission on surfaces within ~8 cm of the knee, scaled by value node 'Stress'."""
    N, L = m.node_tree.nodes, m.node_tree.links; p = N["Principled BSDF"]
    tc = N.new("ShaderNodeTexCoord"); dist = N.new("ShaderNodeVectorMath"); dist.operation = "DISTANCE"
    dist.inputs[1].default_value = (-0.078, 0.02, 0.44)
    L.new(tc.outputs["Object"], dist.inputs[0])
    fall = N.new("ShaderNodeMapRange"); fall.interpolation_type = "SMOOTHSTEP"
    fall.inputs["From Min"].default_value = 0.025; fall.inputs["From Max"].default_value = 0.085
    fall.inputs["To Min"].default_value = 1.0; fall.inputs["To Max"].default_value = 0.0
    L.new(dist.outputs["Value"], fall.inputs["Value"])
    st = N.new("ShaderNodeValue"); st.name = st.label = "Stress"; st.outputs[0].default_value = 0.0
    mul = N.new("ShaderNodeMath"); mul.operation = "MULTIPLY"; L.new(fall.outputs["Result"], mul.inputs[0]); L.new(st.outputs[0], mul.inputs[1])
    mul2 = N.new("ShaderNodeMath"); mul2.operation = "MULTIPLY"; mul2.inputs[1].default_value = 1.6; L.new(mul.outputs[0], mul2.inputs[0])
    p.inputs["Emission Color"].default_value = (1.0, 0.05, 0.02, 1)
    L.new(mul2.outputs[0], p.inputs["Emission Strength"])

M, T = muscle_mat(), tendon_mat()
knee_stress(T); knee_stress(B)
for n, o in obs.items():
    if any(k in n.lower() for k in ("ligament", "meniscus")):
        look.assign(o, {"Ligament": Lg, "Cartilage": C}, Lg); look.smooth(o, 1); continue
    is_muscle = any(sm and sm.name.split(".")[0] not in ("Bone", "Cartilage") and not sm.name.startswith("Bone") for sm in o.data.materials)
    if is_muscle:
        for i, sm in enumerate(o.data.materials):
            o.data.materials[i] = T if (sm and sm.name.startswith("Tendon")) else M
        look.smooth(o, 0)
    else:
        look.assign(o, {"Bone": B, "Cartilage": C}, B); look.smooth(o, 1)

def ease(x): x = min(max(x, 0.0), 1.0); return x * x * (3 - 2 * x)
KNEE = Vector((-0.078, 0.02, 0.44))
glow = look.area("KneeGlow", KNEE + Vector((0.0, -0.035, 0.0)), KNEE, 0.0, 0.02, (1.0, 0.08, 0.03))
glow.data.type = "POINT"; glow.data.shadow_soft_size = 0.02
look.area("Key", KNEE + Vector((0.9, -1.4, 1.2)), KNEE + Vector((0, 0, 0.1)), 85, 1.5, (1.0, 0.9, 0.8))
look.area("Rim", KNEE + Vector((-1.1, 1.3, 0.8)), KNEE + Vector((0, 0, 0.1)), 170, 1.2, look.RIM)
look.area("Rim2", KNEE + Vector((1.2, 1.1, 0.2)), KNEE, 70, 1.2, (0.75, 0.85, 1.0))
look.area("Fill", KNEE + Vector((-1.2, -1.2, -0.3)), KNEE, 25, 2.0, (0.85, 0.9, 1.0))
cam = look.camera(Vector((0.35, -2.2, 0.55)), Vector((-0.07, 0.02, 0.52)), lens=50, fstop=11)

def update(scene, *_):
    f = scene.frame_current
    WAVE["z"] = 0.02 + 1.05 * ease((f - 6) / 52.0)
    M.node_tree.nodes["WaveZ"].outputs[0].default_value = WAVE["z"]
    inj = (0.75 + 0.15 * math.sin(f * 0.45)) * (1 - ease((f - 50) / 32.0))
    Lg.node_tree.nodes["Injury"].outputs[0].default_value = inj
    glow.data.energy = 0.7 * inj
    T.node_tree.nodes["Stress"].outputs[0].default_value = inj
    B.node_tree.nodes["Stress"].outputs[0].default_value = inj
    # camera: whole leg -> knee
    k = ease(f / (FRAMES - 10))
    p0, p1 = Vector((0.26, -2.3, 0.58)), Vector((0.12, -0.80, 0.47))
    t0, t1 = Vector((-0.045, 0.02, 0.53)), KNEE + Vector((0.004, 0.0, -0.05))
    cam.location = p0.lerp(p1, k); look.look_at(cam, t0.lerp(t1, k))
    cam.data.dof.focus_distance = (KNEE - cam.location).length
bpy.app.handlers.frame_change_pre.append(update)

if ARGS[0] == "still":
    for fr in ARGS[2:]:
        s.frame_set(int(fr)); s.render.filepath = f"{OUT}/still_f{int(fr):03d}.png"
        bpy.ops.render.render(write_still=True)
else:
    s.render.filepath = f"{OUT}/f"
    s.frame_start = int(os.environ.get("START", 0))
    bpy.ops.render.render(animation=True)
