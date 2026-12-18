"""Cover SEVERAL objects at once (roll and lighter). Each object gets its own track; one painter draws them all."""
import cv2
import numpy as np
from collections import deque
import onnxruntime as ort
from cover_soft import SoftCover, Spot
from full import Full


class FullMany(Full):
    """Like Full, but returns up to `most` boxes: [(box, score), ...], best first, overlaps removed."""
    def many(self, f, most=3):
        H, W = f.shape[:2]; k = min(self.w / W, self.h / H); nw, nh = round(W * k), round(H * k); ox, oy = (self.w - nw) // 2, (self.h - nh) // 2
        pad = np.full((self.h, self.w, 3), 114, np.uint8); pad[oy:oy + nh, ox:ox + nw] = cv2.resize(f, (nw, nh), interpolation=cv2.INTER_AREA)
        p = self.s.run(None, {self.name: pad.transpose(2, 0, 1)[None].astype(np.float32) / 255})[0][0]
        idx = np.nonzero(p[4] >= self.conf)[0]; idx = idx[np.argsort(-p[4, idx])][:200]; out = []
        for j in idx:
            cx, cy, w, h = p[:4, j]; b = ((cx - w / 2 - ox) / k, (cy - h / 2 - oy) / k, (cx + w / 2 - ox) / k, (cy + h / 2 - oy) / k)
            if all(self._iou(b, o) < .35 for o, _ in out):
                out.append((tuple(float(v) for v in b), float(p[4, j])))
                if len(out) == most: break
        return out

    @staticmethod
    def _iou(a, b):
        w, h = min(a[2], b[2]) - max(a[0], b[0]), min(a[3], b[3]) - max(a[1], b[1])
        if w <= 0 or h <= 0: return 0
        i = w * h; small = min((a[2] - a[0]) * (a[3] - a[1]), (b[2] - b[0]) * (b[3] - b[1]))
        return i / max(1, small)                                       # a box inside another counts as the same thing


class Track(SoftCover):
    """Decides, but does not draw: returns what to do with a frame."""
    def push(self, f, box=None, score=1.0):
        if not hasattr(self, "sc"): self.sc = {}
        if box is not None: self.sc[self.n] = score
        self.sc.pop(self.n - 4 * self.delay, None)
        return super().push(f, box, score)

    def _fast(self, a, b):
        """Live test 4 leak: the roll dropped and the sticker hopped to a faint look-alike on the jacket.
        A hop onto (or from) a faint sighting is not trusted: blur."""
        if super()._fast(a, b): return True
        A, B, sc = self.boxes[a], self.boxes[b], getattr(self, "sc", {})
        gap = self.keys[b] - self.keys[a]                              # live5 leak: a 75 px hop between neighbouring frames was trusted (base rule allows 260)
        if gap <= 2 and np.hypot(B[0] - A[0], B[1] - A[1]) > HOP * gap: return True
        return min(sc.get(self.keys[a], 1), sc.get(self.keys[b], 1)) < .25 and np.hypot(B[0] - A[0], B[1] - A[1]) > 90

    def _draw(self, f, w, unsure): return ("blur", w) if isinstance(w, Spot) else ("sticker", w, unsure)
    def _local_blur(self, f, spot): return ("blur", spot)


import os
HOP = float(os.environ.get("HOP", "60"))
GATE = tuple(float(v) for v in os.environ.get("GATE", "100,160").split(","))   # live5 leak: 100,160 let a sighting 75 px away steal the roll's track


class MultiCover:
    def __init__(self, fps=30, delay_s=3.0, tracks=3, strong=.6, emoji="\U0001F36D", **k):
        self.tr = [Track(fps, delay_s, **k) for _ in range(tracks)]
        for t in self.tr: t.STRONG = strong
        self.paint, self.frames, self.n, self.fps, self.kind = SoftCover(fps, delay_s, emoji=emoji), deque(), 0, fps, "clear"

    def push(self, f, dets):
        give, free = {}, list(range(len(self.tr)))
        for b, s in dets:                                              # best first: nearest live track, else the one idle longest
            c = ((b[0] + b[2]) / 2, (b[1] + b[3]) / 2); best = None
            for t in free:
                r = getattr(self.tr[t], "raw", None)
                if r and self.n - r[0] <= self.fps:
                    d = np.hypot(c[0] - r[1][0], c[1] - r[1][1])
                    if d < GATE[0] + GATE[1] * (self.n - r[0]) and (best is None or d < best[0]): best = (d, t)   # live5 leak: 100+160/gap let a sighting 75 px away steal the roll's track
            if best is None and free:
                idle = [t for t in free if not getattr(self.tr[t], "raw", None) or self.n - self.tr[t].raw[0] > 4] or free
                best = (0, min(idle, key=lambda t: (getattr(self.tr[t], "raw", None) or (-1,))[0]))
            if best: give[best[1]] = (b, s); free.remove(best[1])
        acts = [t.push(0, *give.get(i, (None, 0))) for i, t in enumerate(self.tr)]
        self.frames.append(f); self.n += 1
        return None if acts[0] is None else self._paint(acts)

    def _paint(self, acts):
        f = self.frames.popleft(); todo = [a for a in acts if isinstance(a, tuple)]
        self.kind = "blur" if any(a[0] == "blur" for a in todo) else "sticker" if todo else "clear"
        for a in sorted(todo, key=lambda a: a[0] != "sticker"):        # stickers first, blur on top
            f = self.paint._draw(f, a[1], a[2]) if a[0] == "sticker" else self.paint._local_blur(f, a[1])
        return f

    def flush(self):
        g = [t.flush() for t in self.tr]
        while self.frames: yield self._paint([next(x) for x in g])
