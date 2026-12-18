"""Save every detection of a clip once, so cover rules can be tried quickly. dets.py CLIP OUT.json"""
import sys, json, cv2
from multi import FullMany
cv2.setNumThreads(2); d = FullMany(512, .08, 6, sys.argv[3] if len(sys.argv) > 3 else "v4"); c = cv2.VideoCapture(sys.argv[1]); o = []
while True:
    ok, f = c.read()
    if not ok: break
    o.append(d.many(f[..., ::-1].copy()))
json.dump(o, open(sys.argv[2], "w")); print(len(o))
