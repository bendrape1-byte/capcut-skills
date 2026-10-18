"""python3 test_inverted_captions.py  (no CapCut needed)"""
import inverted_captions as ic

assert ic.timings([("Hi,", 0.0, 0.2), ("there", 0.2, 0.5), (".", 0.5, 0.5), ("again", 2.0, 2.3)], 2.5) == \
    [("HI", 0, 200000), ("THERE", 200000, 700000), ("AGAIN", 2000000, 2500000)]
assert ic.split([("METACOGNITION", 0, 1300000), ("A", 1300000, 1400000)], {"METACOGNITION": 4}) == \
    [("META-", 0, 400000), ("COGNITION", 400000, 1300000), ("A", 1300000, 1400000)]
assert ic.split([("METACOGNITION", 0, 66667)], {"METACOGNITION": 4})[0][2] == 33333   # never a zero-length half
print("ok")
