"""Ligaments as bundles of fibres that can stretch, redden and snap. One mesh per bundle, rebuilt each frame with
constant topology (every fibre is two half-tubes that meet at its break point until it snaps)."""
import bpy, math
import numpy as np
from mathutils import Matrix, Vector

S = 7          # sides per tube ring
K = 10         # rings per half fibre


def patch(points, centre_frac=1.0):
    """Footprint of a ligament end: centre, two in-plane axes scaled to the spread of the points."""
    P = np.asarray(points); c = P.mean(0)
    u, s, vt = np.linalg.svd(P - c)
    a = (P - c) @ vt[0]; b = (P - c) @ vt[1]
    return c, vt[0] * np.std(a) * 1.6 * centre_frac, vt[1] * np.std(b) * 1.6 * centre_frac


class Bundle:
    def __init__(self, name, end_a, end_b, n, radius, mat, twist=0.6, bow=None, seed=1, taper=0.75):
        """end_a/end_b: (centre, axis1, axis2) footprints from patch(); a stays put, b moves with the rig's matrix."""
        self.name, self.a, self.b, self.n, self.r = name, end_a, end_b, n, radius
        rng = np.random.default_rng(seed)
        ang = rng.uniform(0, 2 * np.pi, n); rad = np.sqrt(rng.uniform(0, 1, n))
        self.uv = np.c_[rad * np.cos(ang), rad * np.sin(ang)]
        self.twist, self.bow, self.taper = twist, bow, taper
        self.rr = radius * rng.uniform(0.75, 1.2, n)
        self.brk_at = rng.uniform(0.3, 0.7, n)          # where along the fibre it snaps
        self.order = rng.permutation(n)                  # snap order
        self.wob = rng.uniform(0, 2 * np.pi, (n, 3))
        self.rest = None
        me = bpy.data.meshes.new(name)
        self.obj = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(self.obj)
        me.materials.append(mat)
        self._build_topology()

    def _build_topology(self):
        n, me = self.n, self.obj.data
        nv = n * 2 * K * S
        faces = []
        for f in range(n * 2):
            base = f * K * S
            for k in range(K - 1):
                for j in range(S):
                    a = base + k * S + j; b = base + k * S + (j + 1) % S
                    faces.append((a, b, b + S, a + S))
        me.vertices.add(nv); me.loops.add(len(faces) * 4); me.polygons.add(len(faces))
        me.loops.foreach_set("vertex_index", np.array(faces, dtype=np.int32).ravel())
        me.polygons.foreach_set("loop_start", np.arange(0, len(faces) * 4, 4, dtype=np.int32))
        me.polygons.foreach_set("loop_total", np.full(len(faces), 4, dtype=np.int32))
        me.update(); me.validate()
        me.polygons.foreach_set("use_smooth", np.ones(len(faces), dtype=bool))
        me.attributes.new("inj", "FLOAT", "POINT")
        uvl = me.uv_layers.new(name="UVMap")
        # u along the fibre (0..1 per half, scaled later by the shader), v around
        loops = np.array(faces).ravel()
        k_of = (loops % (K * S)) // S; j_of = loops % S
        uv = np.c_[k_of / (K - 1), j_of / S]
        uvl.data.foreach_set("uv", uv.astype(np.float32).ravel())

    def update(self, mb, strain_glow, snapped, recoil, extra_inj=0.0):
        """mb: 4x4 matrix moving end b; strain_glow 0..1 colour; snapped[i] bool; recoil[i] 0..1 after the snap."""
        ca, a1, a2 = self.a; cb, b1, b2 = self.b
        mb = np.asarray(mb)
        def tb(p): return (mb[:3, :3] @ p.T).T + mb[:3, 3]
        rot = lambda u, t: np.c_[u[:, 0] * np.cos(t) - u[:, 1] * np.sin(t), u[:, 0] * np.sin(t) + u[:, 1] * np.cos(t)]
        uvb = rot(self.uv, self.twist)
        PA = ca + np.outer(self.uv[:, 0], a1) + np.outer(self.uv[:, 1], a2)
        PB = tb(cb + np.outer(uvb[:, 0], b1) + np.outer(uvb[:, 1], b2))
        verts = np.zeros((self.n, 2, K, S, 3)); inj = np.zeros((self.n, 2, K, S))
        L = np.linalg.norm(PB - PA, axis=1)
        if self.rest is None: self.rest = L.copy()
        for i in range(self.n):
            A, B = PA[i], PB[i]
            d = B - A; ln = np.linalg.norm(d); t = d / ln
            ref = np.array([0.0, 0.0, 1.0]) if abs(t[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
            nrm = np.cross(t, ref); nrm /= np.linalg.norm(nrm); bnm = np.cross(t, nrm)
            s_brk = self.brk_at[i]
            for h in range(2):
                s = np.linspace(0, s_brk, K) if h == 0 else np.linspace(1, s_brk, K)   # anchor -> break point
                pts = A[None] + np.outer(s, d)
                # gentle bow and crimp while intact
                if self.bow is not None:
                    pts += np.outer(np.sin(np.pi * s) * ln * 0.06, self.bow)
                cr = 0.00012 * np.sin(s * ln / 0.0018 * 2 * np.pi + self.wob[i, 0])
                pts += np.outer(cr, nrm)
                if snapped[i]:
                    rc = recoil[i]
                    anchor = A if h == 0 else B
                    frac = (s - (0 if h == 0 else 1)) / ((s_brk - (0 if h == 0 else 1)) or 1)  # 0 at anchor, 1 at free end
                    # free end pulls back toward the anchor and curls away
                    shrink = 1 - 0.55 * rc * frac ** 1.2
                    pts = anchor[None] + (pts - anchor[None]) * shrink[:, None]
                    curl = 0.005 * rc * frac ** 2
                    pts += np.outer(curl * np.cos(self.wob[i, 1]), nrm) + np.outer(curl * np.sin(self.wob[i, 1]), bnm)
                    pts += np.outer(0.0015 * rc * frac ** 2 * np.sin(self.wob[i, 2] + frac * 6), t)
                rr = self.rr[i] * np.ones(K)
                if snapped[i]:
                    frac = np.linspace(0, 1, K)
                    rr *= 1 - (1 - self.taper) * frac ** 2 * recoil[i] - 0.35 * frac ** 6 * recoil[i]
                for k in range(K):
                    ang = np.linspace(0, 2 * np.pi, S, endpoint=False)
                    verts[i, h, k] = pts[k] + rr[k] * (np.outer(np.cos(ang), nrm) + np.outer(np.sin(ang), bnm))
                g = strain_glow if not snapped[i] else max(strain_glow, 0.9)
                inj[i, h] = min(1.0, g + extra_inj)
        me = self.obj.data
        me.vertices.foreach_set("co", verts.astype(np.float32).ravel())
        me.attributes["inj"].data.foreach_set("value", inj.astype(np.float32).ravel())
        me.update()
        return L / self.rest


def fibre_mat(name="Fibre"):
    """Pearly ligament fibre with crimp banding; attribute 'inj' (0..1) turns it inflamed red with a glow."""
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; N, Lk = nt.nodes, nt.links; p = N["Principled BSDF"]
    p.inputs["Roughness"].default_value = 0.3
    p.inputs["Subsurface Weight"].default_value = 0.35
    p.inputs["Subsurface Radius"].default_value = (1.0, 0.8, 0.7); p.inputs["Subsurface Scale"].default_value = 0.0005
    p.inputs["Sheen Weight"].default_value = 0.5; p.inputs["Coat Weight"].default_value = 0.35; p.inputs["Coat Roughness"].default_value = 0.12
    at = N.new("ShaderNodeAttribute"); at.attribute_name = "inj"; at.attribute_type = "GEOMETRY"
    uv = N.new("ShaderNodeUVMap")
    wave = N.new("ShaderNodeTexWave"); wave.wave_type = "BANDS"; wave.bands_direction = "X"
    wave.inputs["Scale"].default_value = 9.0; wave.inputs["Distortion"].default_value = 2.0; wave.inputs["Detail"].default_value = 3
    Lk.new(uv.outputs["UV"], wave.inputs["Vector"])
    band = N.new("ShaderNodeMapRange"); band.inputs["To Min"].default_value = 0.82; band.inputs["To Max"].default_value = 1.0
    Lk.new(wave.outputs["Fac"], band.inputs["Value"])
    mix = N.new("ShaderNodeMix"); mix.data_type = "RGBA"
    mix.inputs["A"].default_value = (0.84, 0.78, 0.70, 1); mix.inputs["B"].default_value = (0.55, 0.03, 0.02, 1)
    Lk.new(at.outputs["Fac"], mix.inputs["Factor"])
    mul = N.new("ShaderNodeMix"); mul.data_type = "RGBA"; mul.blend_type = "MULTIPLY"; mul.inputs["Factor"].default_value = 1.0
    Lk.new(mix.outputs["Result"], mul.inputs["A"]); Lk.new(band.outputs["Result"], mul.inputs["B"])
    Lk.new(mul.outputs["Result"], p.inputs["Base Color"])
    p.inputs["Emission Color"].default_value = (1.0, 0.07, 0.02, 1)
    em = N.new("ShaderNodeMath"); em.operation = "POWER"; em.inputs[1].default_value = 2.0
    Lk.new(at.outputs["Fac"], em.inputs[0])
    em2 = N.new("ShaderNodeMath"); em2.operation = "MULTIPLY"; em2.inputs[1].default_value = 0.9
    Lk.new(em.outputs[0], em2.inputs[0]); Lk.new(em2.outputs[0], p.inputs["Emission Strength"])
    return m
