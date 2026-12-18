"""Leak audit: big detector on the OUTPUT video. Any roll it still sees in the output = leak candidate. audit5.py OUT.mp4 step"""
import sys, json, cv2
cv2.setNumThreads(4)
from process import Detector
B = Detector(640, .2, 6); c = cv2.VideoCapture(sys.argv[1]); step = int(sys.argv[2]); lo, hi = (int(sys.argv[3]), int(sys.argv[4])) if len(sys.argv) > 4 else (0, 10**9); i, hits = 0, []
c.set(cv2.CAP_PROP_POS_FRAMES, lo); i = lo
while True:
    ok, f = c.read()
    if not ok or i > hi: break
    if i % step == 0:
        b, s = B(f[..., ::-1].copy())
        if b:                                                         # the candy sticker itself looks like a roll to the big detector: skip red/yellow boxes
            x1, y1, x2, y2 = [max(0, int(v)) for v in b]; hsv = cv2.cvtColor(f[y1:y2, x1:x2], cv2.COLOR_BGR2HSV)
            if hsv.size:
                H, S = hsv[..., 0], hsv[..., 1]; cand = ((H < 10) | (H > 170) | ((H > 18) & (H < 35))) & (S > 140)
                if cand.mean() > .2: b = None
        if b: hits.append([i, [round(v) for v in b], round(s, 2)])
    i += 1
json.dump(hits, open(sys.argv[1] + ".audit.json", "w")); print(i, "frames checked every", step, "| candidates:", len(hits)); print(hits[:60])
