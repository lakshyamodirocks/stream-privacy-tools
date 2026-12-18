import sys, json, time, cv2, numpy as np
cv2.setNumThreads(2)
from multi import MultiCover, FullMany
src, out, conf, strong, emoji = sys.argv[1], sys.argv[2], float(sys.argv[3]), float(sys.argv[4]), sys.argv[5] if len(sys.argv) > 5 else "\U0001F36D"
lim = float(sys.argv[6]) if len(sys.argv) > 6 else 1e9
import os
d, c = FullMany(int(os.environ.get("SZ", 640)), conf, 4, os.environ.get("TAG", "full")), MultiCover(strong=strong, emoji=emoji); cap = cv2.VideoCapture(src); w = cv2.VideoWriter(out, cv2.VideoWriter_fourcc(*"mp4v"), 30, (1280, 720)) if out != "-" else None
K, i, busy = [], 0, 0
def emit(o):
    K.append(c.kind)
    if w: w.write(o[..., ::-1].copy())
while True:
    ok, f = cap.read()
    if not ok or i >= lim * 30: break
    r = f[..., ::-1].copy(); t = time.perf_counter(); o = c.push(r, d.many(r)); busy += time.perf_counter() - t; i += 1
    if o is not None: emit(o)
for o in c.flush(): emit(o)
if w: w.release()
print(src, {k: K.count(k) for k in ("clear", "sticker", "blur")}, f"{1000*busy/i:.1f} ms per frame"); os.makedirs("clips", exist_ok=True); json.dump(K, open("clips/kinds3.json", "w"))
