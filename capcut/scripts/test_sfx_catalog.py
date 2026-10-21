"""~/claude-code/earshot/.venv/bin/python test_sfx_catalog.py  (no models, no CapCut needed)"""
import os, tempfile

import numpy as np, soundfile as sf

import sfx_catalog

sr = 48000
t = np.arange(sr) / sr
x = np.where((t > 0.30) & (t < 0.60), np.sin(2 * np.pi * 440 * t) * np.minimum(1, (t - 0.30) / 0.15), 0) * 0.5
f = os.path.join(tempfile.mkdtemp(), "ramp.wav")   # silent, then a tone rising from 0.30 s to full at 0.45 s, off at 0.60 s
sf.write(f, x, sr)
onset, peak = sfx_catalog.onset_peak(f)
assert 0.30 <= onset <= 0.33, onset
assert 0.44 <= peak <= 0.60, peak
print("ok")
