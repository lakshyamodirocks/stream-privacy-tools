"""Delayed cover engine: hides one tracked object (cigarette or hand) behind an emoji sticker.

Frames wait in a buffer for `delay` frames. When a frame leaves the buffer we already know
the detections before AND after it, so short misses are filled in. Works the same for a
recording and for live video.
"""
from bisect import bisect_left, bisect_right
from collections import deque

import numpy as np
from PIL import Image, ImageDraw, ImageFont

EMOJI_FONT = "C:/Windows/Fonts/seguiemj.ttf"


def make_sticker(size, emoji="\U0001F36D", bg=(255, 214, 102)):
    """Round, fully opaque sticker: nothing behind the disc can show through."""
    big = 256
    im = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse((0, 0, big - 1, big - 1), fill=bg + (255,))
    f = ImageFont.truetype(EMOJI_FONT, 150)
    d.text((big / 2, big / 2), emoji, font=f, embedded_color=True, anchor="mm")
    im = im.resize((size, size), Image.LANCZOS)
    a = np.asarray(im)
    return a[..., :3].astype(np.uint16), a[..., 3:].astype(np.uint16)


class Cover:
    def __init__(self, fps=30, delay_s=3.0, hold_s=1.0, lead_s=1.0, jump=45, min_size=96, pad=1.35, grow=1.2, panic_s=0.7, emoji="\U0001F36D"):
        self.delay = int(delay_s * fps)
        self.hold = int(hold_s * fps)          # keep covering after the last sighting
        self.lead = int(lead_s * fps)          # start covering before the first sighting
        self.panic = int(panic_s * fps)        # blind for longer than this between sightings: blur everything
        self.jump, self.min_size = jump, min_size   # pixels moved between sightings that count as 'fast'
        self.pad, self.grow, self.fps, self.emoji = pad, grow, fps, emoji
        self.frames = deque()
        self.keys, self.boxes = [], []         # sightings: frame index, (cx, cy, size)
        self.n = 0
        self.cache = {}
        self.look = int(fps * .5)              # blur gaps up to 2x this long are closed
        self.plan, self.last_blur = deque(), -10 ** 9

    def push(self, frame, box=None):
        """box = (x1, y1, x2, y2) or None. Returns the finished frame, or None while filling."""
        if box is not None:
            x1, y1, x2, y2 = box
            self.keys.append(self.n)
            self.boxes.append(((x1 + x2) / 2, (y1 + y2) / 2, float(np.hypot(x2 - x1, y2 - y1))))
        self.frames.append((self.n, frame))
        self.n += 1
        return self._emit() if len(self.frames) > self.delay else None

    def flush(self):
        while self.frames:
            yield self._emit()

    def _fast(self, a, b):
        """True if sightings a and b are too far apart (in space or time) to trust a sticker between them.
        Seen on neighbouring frames = we really follow it, so bigger jumps are fine."""
        A, B, gap = self.boxes[a], self.boxes[b], self.keys[b] - self.keys[a]
        far, size = np.hypot(B[0] - A[0], B[1] - A[1]), max(A[2], B[2]) / max(1, min(A[2], B[2]))
        if gap <= 2:
            return far > 260 or size > 2.6
        return far > self.jump or size > 1.8 or gap > self.panic

    def _where(self, i):
        a, b = bisect_right(self.keys, i) - 1, bisect_left(self.keys, i)
        p = i - self.keys[a] if a >= 0 else 10 ** 9
        q = self.keys[b] - i if b < len(self.keys) else 10 ** 9
        if p + q <= max(self.delay, 1):                       # seen before and after
            if a != b:
                if self._fast(a, b):
                    return "blur", 0
                t = p / (p + q)
                return tuple((1 - t) * m + t * n for m, n in zip(self.boxes[a], self.boxes[b])), min(p, q)
            near = [k for k in (a - 1, a, a + 1, a + 2) if 0 <= k < len(self.keys)]
            if any(self._fast(m, n) for m, n in zip(near, near[1:]) if self.keys[n] - self.keys[m] <= self.delay):
                return "blur", 0
            return self.boxes[a], 0
        if p <= self.hold or q <= self.lead:                  # just left, or about to appear
            return "blur", 0
        return None, 0

    def _emit(self):
        i, f = self.frames.popleft()
        while len(self.keys) > 1 and self.keys[2 if len(self.keys) > 2 else 1] < i - self.delay:
            self.keys.pop(0); self.boxes.pop(0)
        while len(self.plan) <= self.look:
            self.plan.append(self._where(i + len(self.plan)))
        w, unsure = self.plan.popleft()
        if isinstance(w, str):
            self.last_blur = i
        elif w is not None and i - self.last_blur <= 2 * self.look and any(isinstance(v[0], str) for v in self.plan):
            w = "blur"
        if w is None:
            return f
        return self._blur(f) if isinstance(w, str) else self._draw(f, w, unsure)

    @staticmethod
    def _blur(f, k=80):
        h, w = f.shape[:2]
        small = Image.fromarray(f).resize((w // k, h // k), Image.BOX)
        return np.array(small.resize((w, h), Image.BILINEAR))

    def _draw(self, f, w, unsure):
        cx, cy, s = w
        size = s * self.pad * (1 + self.grow * unsure / self.fps)   # bigger when less sure
        size = int(np.clip(np.ceil(size / 8) * 8, self.min_size, min(f.shape[:2])))
        if size not in self.cache:
            self.cache[size] = make_sticker(size, self.emoji)
        rgb, al = self.cache[size]
        x, y = int(round(cx - size / 2)), int(round(cy - size / 2))
        X1, Y1, X2, Y2 = max(x, 0), max(y, 0), min(x + size, f.shape[1]), min(y + size, f.shape[0])
        if X1 >= X2 or Y1 >= Y2:
            return f
        f = f.copy()
        c, m = rgb[Y1 - y:Y2 - y, X1 - x:X2 - x], al[Y1 - y:Y2 - y, X1 - x:X2 - x]
        r = f[Y1:Y2, X1:X2]
        r[:] = ((c * m + r * (255 - m)) // 255).astype(np.uint8)
        return f
