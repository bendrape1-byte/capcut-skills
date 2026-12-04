"""ACL tear: right knee flexed 90 deg, kneecap removed, seen from below the front. The tibia shifts forward and twists
inward, the ACL's fibres stretch, redden and snap while the PCL holds; a red flash and a small camera shake on the snap.
    blender -b --python knee.py -- still OUTDIR 20 34 50     # half-size test frames
    blender -b --python knee.py -- anim OUTDIR               # OUTDIR/f0000.png ...
80 frames at 30 fps: ACL glows from f12, tibia shifts f22-32, fibres snap f31-38, settled by f72. Move the snap onto
the word with FRAMES, SNAP0/SNAP1 and pose()."""
import bpy, sys, os, math
HERE = os.path.dirname(os.path.abspath(__file__))
for p in (os.path.expanduser("~/.claude/skills/anatomy-broll/scripts"), HERE): sys.path.insert(0, p)
import numpy as np
import bmesh
import look, fibres
from mathutils import Vector, Matrix

ARGS = sys.argv[sys.argv.index("--") + 1:]
OUT = ARGS[1]; os.makedirs(OUT, exist_ok=True)
FRAMES = 80
FLEX = math.radians(90)
AX = Vector((-0.0735, 0.0322, 0.4583))           # knee hinge axis point: centre of the femur's posterior condyles

s = look.reset(1080, 1920, 32, still=ARGS[0] == "still")
s.frame_start, s.frame_end = 0, FRAMES - 1
obs = look.load("za_knee.blend")
B, C = look.bone_mat(), look.cartilage_mat()
Men = look.cartilage_mat(); Men.name = "Meniscus"
Men.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.76, 0.72, 0.64, 1)
Men.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.34

def verts(n): return np.array([v.co[:] for v in obs[n].data.vertices])
def ends(n, frac=15):
    P = verts(n); c = P.mean(0); ax = np.linalg.svd(P - c)[2][0]; t = (P - c) @ ax
    lo, hi = P[t < np.percentile(t, frac)], P[t > np.percentile(t, 100 - frac)]
    return (lo, hi) if lo[:, 2].mean() < hi[:, 2].mean() else (hi, lo)    # (low end, high end)

acl_t, acl_f = ends("Anterior cruciate ligament.r")
pcl_t, pcl_f = ends("Posterior cruciate ligament.r")
for n in list(obs):                               # ligaments become fibre bundles; the kneecap would hide the ACL
    if "ligament" in n.lower() or n == "Patella.r":
        bpy.data.objects.remove(obs.pop(n))

for n, o in obs.items():                          # weld seams and fix flipped faces (dark marks on the tibia)
    bm = bmesh.new(); bm.from_mesh(o.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.00005)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(o.data); bm.free()
rig = bpy.data.objects.new("TibiaRig", None); s.collection.objects.link(rig); rig.location = AX
for n, o in obs.items():
    look.assign(o, {"Bone": B, "Cartilage": C}, Men if "meniscus" in n.lower() else B)
    look.smooth(o, 1)
    if n in ("Tibia.r", "Fibula.r") or "meniscus" in n.lower():
        o.parent = rig; o.matrix_parent_inverse = Matrix.Translation(-AX)

F = fibres.fibre_mat()
def into(p, toward, mm=0.8):                      # push a footprint a little into the bone
    c, a1, a2 = fibres.patch(p); d = toward - c; return (c - d / np.linalg.norm(d) * mm / 1000, a1, a2)
acl = fibres.Bundle("ACL", into(acl_f, acl_t.mean(0)), into(acl_t, acl_f.mean(0)), 90, 0.00042, F, twist=1.2, seed=3)
pcl = fibres.Bundle("PCL", into(pcl_f, pcl_t.mean(0)), into(pcl_t, pcl_f.mean(0)), 80, 0.00045, F, twist=-0.8, seed=5)

def ease(x): x = min(max(x, 0.0), 1.0); return x * x * (3 - 2 * x)
def pose(f):
    """Tibia pose at frame f: flexion plus the injury (forward shift, internal rotation, valgus) around f24-34."""
    k = ease((f - 22) / 10.0)
    jolt = k + 0.12 * math.sin(min(max(f - 32, 0), 12) / 12 * math.pi) * (f > 32)
    shift = 0.0065 * jolt
    m = Matrix.Translation(AX) @ Matrix.Rotation(FLEX - math.radians(6) * jolt, 4, "X")
    m = m @ Matrix.Rotation(math.radians(-13) * jolt, 4, "Z") @ Matrix.Rotation(math.radians(5) * jolt, 4, "Y")
    m = m @ Matrix.Translation((0, -shift, 0)) @ Matrix.Translation(-AX)
    return m

SNAP0, SNAP1 = 31, 38
def update(scene, *_):
    f = scene.frame_current
    m = pose(f)
    rig.matrix_world = m @ Matrix.Translation(AX)
    mb = np.array(m)
    glow_acl = 0.12 + 0.28 * ease((f - 12) / 6) + 0.55 * ease((f - 24) / 8)
    snapped = np.zeros(acl.n, bool); recoil = np.zeros(acl.n)
    for rank, i in enumerate(acl.order):
        t0 = SNAP0 + (SNAP1 - SNAP0) * rank / acl.n
        if f >= t0:
            snapped[i] = True; recoil[i] = ease((f - t0) / 7.0)
    acl.update(mb, min(glow_acl, 1.0), snapped, recoil)
    pcl.update(mb, 0.0, np.zeros(pcl.n, bool), np.zeros(pcl.n))
    flash.data.energy = 0.012 * (ease((f - 31) / 2) * (1 - ease((f - 36) / 26))) + 0.002 * ease((f - 24) / 6)

J = Vector((-0.077, 0.036, 0.443))
flash = look.area("Flash", J + Vector((0.0, -0.02, 0.0)), J, 0.0, 0.01, (1.0, 0.1, 0.03))
flash.data.type = "POINT"; flash.data.shadow_soft_size = 0.004
look.area("Key", J + Vector((0.22, -0.38, 0.30)), J, 3.0, 0.45, (1.0, 0.9, 0.78))
look.area("Rim", J + Vector((-0.30, 0.32, 0.16)), J, 5.0, 0.3, look.RIM)
look.area("Rim2", J + Vector((0.30, 0.30, 0.05)), J, 1.6, 0.3, (0.75, 0.85, 1.0))
look.area("Fill", J + Vector((-0.30, -0.32, -0.12)), J, 0.5, 0.6, (0.85, 0.9, 1.0))
AIM = J + Vector((0.004, -0.006, -0.034))
cam = look.camera(AIM + Vector((0.05, -0.30, -0.25)), AIM, lens=85, fstop=9)

def cam_at(f):
    """Slow push-in, a small shake on the snap."""
    p = AIM + Vector((0.062, -0.33, -0.27)).lerp(Vector((0.042, -0.25, -0.215)), ease(f / FRAMES * 1.1))
    sh = 0.0012 * math.exp(-max(f - 31, 0) / 5.0) * (f >= 31)
    p += Vector((math.sin(f * 2.7) * sh, 0, math.cos(f * 3.3) * sh))
    cam.location = p; look.look_at(cam, AIM)
    cam.data.dof.focus_distance = (J - p).length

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
