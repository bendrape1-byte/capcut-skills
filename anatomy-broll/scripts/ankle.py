"""Ankle sprain: right ankle from the front-outside. The foot rolls in (plantarflexion + inversion) and the three
lateral ligaments (ATFL, CFL, PTFL) stretch, redden and snap one after another, each with a red flash and a shake.
    blender -b --python ankle.py -- still OUTDIR 25 33 41     # half-size test frames
    blender -b --python ankle.py -- anim OUTDIR               # OUTDIR/f0000.png ...
92 frames at 30 fps: roll f4-34, snaps f31 / f39 / f47 (SPEC), eases back a little after f62."""
import bpy, sys, os, math
HERE = os.path.dirname(os.path.abspath(__file__))
for p in (os.path.expanduser("~/.claude/skills/anatomy-broll/scripts"), HERE): sys.path.insert(0, p)
import numpy as np
import bmesh
import look, fibres
from mathutils import Vector, Matrix

ARGS = sys.argv[sys.argv.index("--") + 1:]
OUT = ARGS[1]; os.makedirs(OUT, exist_ok=True)
FRAMES = 92
s = look.reset(1080, 1920, 32, still=ARGS[0] == "still")
s.frame_start, s.frame_end = 0, FRAMES - 1
obs = look.load("za_ankle.blend")
for n in ("Calcaneal tendon.r", "Inferior fibular retinaculum.r", "Superior fibular retinaculum.r", "Anterior tibiofibular ligament.r", "Posterior tibiofibular ligament.r"):
    if n in obs: bpy.data.objects.remove(obs.pop(n))   # in the way of the camera, or flat sheets that read as plastic
B, C, Lg = look.bone_mat(), look.cartilage_mat(), look.ligament_mat()

def verts(n): return np.array([v.co[:] for v in obs[n].data.vertices])
FIB = verts("Fibula.r")
def ends(n, frac=25):
    P = verts(n); c = P.mean(0); ax = np.linalg.svd(P - c)[2][0]; t = (P - c) @ ax
    e1, e2 = P[t < np.percentile(t, frac)], P[t > np.percentile(t, 100 - frac)]
    d = lambda E: np.linalg.norm(FIB - E.mean(0), axis=1).min()
    return (e1, e2) if d(e1) < d(e2) else (e2, e1)        # (fibular end, foot end)

LIGS = {"ATFL": "Anterior talofibular ligament.r", "CFL": "Calcaneofibular ligament.r", "PTFL": "Posterior talofibular ligament.r"}
lig_ends = {k: ends(v) for k, v in LIGS.items()}
for v in LIGS.values(): bpy.data.objects.remove(obs.pop(v))

talus = verts("Talus.r")
PIV = Vector(((talus[:, 0].min() + talus[:, 0].max()) / 2, talus[:, 1].mean(), talus[:, 2].max() - 0.012))
rig = bpy.data.objects.new("FootRig", None); s.collection.objects.link(rig); rig.location = PIV
for n, o in obs.items():
    bm = bmesh.new(); bm.from_mesh(o.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.00005); bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(o.data); bm.free()
    look.assign(o, {"Bone": B, "Cartilage": C, "Ligament": Lg}, Lg if "ligament" in n.lower() else B)
    look.smooth(o, 1)
    if n not in ("Tibia.r", "Fibula.r"):
        o.parent = rig; o.matrix_parent_inverse = Matrix.Translation(-PIV)

F = fibres.fibre_mat()
def into(p, toward, mm=0.6):
    c, a1, a2 = fibres.patch(p); d = toward - c; return (c - d / np.linalg.norm(d) * mm / 1000, a1, a2)
SPEC = {"ATFL": (80, 0.0004, 31), "CFL": (44, 0.00036, 39), "PTFL": (50, 0.00034, 47)}   # fibres, radius, snap frame
bund = {}
for k, (n, r, _) in SPEC.items():
    fe, te = lig_ends[k]
    bund[k] = fibres.Bundle(k, into(fe, te.mean(0)), into(te, fe.mean(0)), n, r, F, twist=0.4, seed={"ATFL": 11, "CFL": 12, "PTFL": 13}[k])

def ease(x): x = min(max(x, 0.0), 1.0); return x * x * (3 - 2 * x)
def pose(f):
    """Roll in f4-34 (overshoot at the snaps), settle back a little after f62."""
    k = ease((f - 4) / 30.0) * (1 - 0.35 * ease((f - 62) / 25.0))
    k += 0.06 * math.sin(min(max(f - 31, 0), 20) / 20 * math.pi) * (f > 31)
    m = Matrix.Translation(PIV) @ Matrix.Rotation(math.radians(24) * k, 4, "X") @ Matrix.Rotation(math.radians(-40) * k, 4, "Y")
    m = m @ Matrix.Rotation(math.radians(12) * k, 4, "Z") @ Matrix.Translation(-PIV)
    return m

def update(scene, *_):
    f = scene.frame_current
    m = pose(f); rig.matrix_world = m @ Matrix.Translation(PIV)
    mb = np.array(m)
    flash_e = 0.0
    for k, b in bund.items():
        t_snap = SPEC[k][2]
        glow = 0.12 + 0.25 * ease((f - 10) / 8) + 0.6 * ease((f - (t_snap - 12)) / 10)
        snapped = np.zeros(b.n, bool); recoil = np.zeros(b.n)
        for rank, i in enumerate(b.order):
            t0 = t_snap + 5 * rank / b.n
            if f >= t0: snapped[i] = True; recoil[i] = ease((f - t0) / 7.0)
        b.update(mb, min(glow, 1.0), snapped, recoil)
        flash_e += ease((f - t_snap) / 2) * (1 - ease((f - t_snap - 3) / 18))
    flash.data.energy = 0.006 * flash_e

TIP = Vector(lig_ends["CFL"][0].mean(0))              # lateral malleolus tip
flash = look.area("Flash", TIP + Vector((-0.012, 0, -0.006)), TIP, 0.0, 0.01, (1.0, 0.1, 0.03))
flash.data.type = "POINT"; flash.data.shadow_soft_size = 0.004
look.area("Key", TIP + Vector((-0.30, -0.34, 0.30)), TIP, 2.2, 0.45, (1.0, 0.9, 0.78))
look.area("Rim", TIP + Vector((0.10, 0.40, 0.18)), TIP, 5.0, 0.3, look.RIM)
look.area("Rim2", TIP + Vector((-0.05, 0.35, -0.10)), TIP, 1.5, 0.3, (0.75, 0.85, 1.0))
look.area("Fill", TIP + Vector((-0.30, 0.10, -0.15)), TIP, 0.5, 0.6, (0.85, 0.9, 1.0))
AIM = TIP + Vector((0.012, -0.03, -0.022))
cam = look.camera(AIM + Vector((-0.27, -0.36, 0.11)), AIM, lens=70, fstop=10)

def cam_at(f):
    p = AIM + Vector((-0.28, -0.38, 0.12)).lerp(Vector((-0.29, -0.20, 0.07)), ease(f / FRAMES * 1.05))
    sh = sum(0.0009 * math.exp(-max(f - t, 0) / 5.0) * (f >= t) for t in (31, 39, 47))
    p += Vector((math.sin(f * 2.7) * sh, 0, math.cos(f * 3.3) * sh))
    cam.location = p; look.look_at(cam, AIM); cam.data.dof.focus_distance = (TIP - p).length

def frame_handler(scene, *_):
    update(scene); cam_at(scene.frame_current)
bpy.app.handlers.frame_change_pre.append(frame_handler)

if ARGS[0] == "still":
    for fr in ARGS[2:]:
        s.frame_set(int(fr)); s.render.filepath = f"{OUT}/still_f{int(fr):03d}.png"
        bpy.ops.render.render(write_still=True)
else:
    s.render.filepath = f"{OUT}/f"
    s.frame_start = int(os.environ.get("START", 0))
    bpy.ops.render.render(animation=True)
