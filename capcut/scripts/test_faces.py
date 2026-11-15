"""python3 test_faces.py  (no CapCut, no Vision needed)"""
import faces

W, H = 1080, 1920
s, tx, ty = faces.frame((0.45, 0.27, 0.1, 0.125), W, H, W, H, 0.125, 0.27)    # already where it should be
assert abs(s - 1) < 1e-9 and abs(tx) < 1e-9 and abs(ty) < 1e-9, (s, tx, ty)
s, tx, ty = faces.frame((0.0, 0.3, 0.1, 0.1), W, H, W, H, 0.125, 0.27)       # face at the left edge: stops at the edge
assert abs(s - 1.25) < 1e-9 and abs(tx - 0.25) < 1e-9, (s, tx)
s, tx, ty = faces.frame((0.45, 0.4, 0.1, 0.2), 1920, 1080, W, H, 0.125, 0.27)  # 16:9 clip on 9:16: lands where asked
ph = 1080 * (W / 1920) / H
assert abs(0.2 * ph * s - 0.125) < 1e-9 and abs(0.5 + s * (0.4 - 0.5) * ph - ty / 2 - 0.27) < 1e-9, (s, ty)
print("ok")
