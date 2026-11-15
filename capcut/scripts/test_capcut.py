"""python3 test_capcut.py  (macOS system fonts, no CapCut needed)"""
import capcut

# expected values read with fontTools: Arial 1491 / -431 / 2048, Helvetica.ttc font 0 1536 / -348 / 2048
assert abs(capcut.typo_height("/System/Library/Fonts/Supplemental/Arial.ttf") - 1922 / 2048) < 1e-12
assert abs(capcut.typo_height("/System/Library/Fonts/Helvetica.ttc") - 1884 / 2048) < 1e-12
print("ok")
