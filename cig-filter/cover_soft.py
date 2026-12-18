"""Softer look: no disc. Paint the cigarette out with nearby skin, add a small see-through emoji.
Emergency blur is local and feathered, and keeps the eyes clear."""
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from cover import Cover, EMOJI_FONT


def emoji_rgba(size, ch):
    im = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((128, 128), ch, font=ImageFont.truetype(EMOJI_FONT, 190), embedded_color=True, anchor="mm")
    im = im.crop(im.getbbox()); k = size / max(im.size)
    return np.asarray(im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS)).astype(np.float32)


def mix(roi, new, mask):
    m = mask[..., None]
    roi[:] = (roi * (1 - m) + new * m).astype(np.uint8)


class SoftCover(Cover):
    def __init__(self, *a, emoji="\U0001F36D", **k):
        super().__init__(*a, emoji=emoji, **k)
        self.at = None

    STRONG = .6

    def push(self, frame, box=None, score=1.0):
        """Two checks before a sighting counts (the delay gives time for both):
        another one close by within 4 frames, and a strong one (score >= STRONG) within a second."""
        i, prev = self.n, getattr(self, "raw", None)
        if not hasattr(self, "wait"):
            self.wait, self.strong = [], -10 ** 9
        r = super().push(frame, None)                                  # frame in; sightings are added below
        if box is not None:
            c = ((box[0] + box[2]) / 2, (box[1] + box[3]) / 2, float(np.hypot(box[2] - box[0], box[3] - box[1])), box[2] - box[0], box[3] - box[1])
            if prev and i - prev[0] <= 4 and np.hypot(c[0] - prev[1][0], c[1] - prev[1][1]) < 160 * (i - prev[0]) + 100:
                last = self.wait[-1][0] if self.wait else self.keys[-1] if self.keys else -1
                if last < prev[0]:
                    self.wait.append(prev[:2])
                self.wait.append((i, c))
                if max(score, prev[2]) >= self.STRONG:
                    self.strong = i if score >= self.STRONG else prev[0]
            self.raw = (i, c, score)
        if self.wait and i - self.strong <= self.fps:
            for k, c in self.wait:
                if abs(k - self.strong) <= self.fps:
                    self.keys.append(k); self.boxes.append(c)
            self.wait = []
        self.wait = [w for w in self.wait if i - w[0] <= self.fps]
        return r

    def _spot(self, i):
        """Every sighting within a second of frame i: the blur must cover all of them."""
        near = [self.boxes[n] for n in range(len(self.keys)) if abs(self.keys[n] - i) <= self.hold]
        j = min(range(len(self.keys)), key=lambda n: abs(self.keys[n] - i))
        return Spot(near or [self.boxes[j]])

    def _where(self, i):
        r = super()._where(i)
        return (self._spot(i), 0) if isinstance(r[0], str) and self.keys else r

    def _draw(self, f, w, unsure):
        if isinstance(w, Spot):
            return self._local_blur(f, w)
        self.at = w
        cx, cy, s, bw, bh = w
        f = f.copy(); H, W = f.shape[:2]
        m = 14 + .07 * s + 30 * unsure / self.fps                     # margin around the whole length
        hx, hy = bw / 2 + m, bh / 2 + m
        x1, y1, x2, y2 = max(0, int(cx - hx - 26)), max(0, int(cy - hy - 26)), min(W, int(cx + hx + 26)), min(H, int(cy + hy + 26))
        if x2 - x1 < 8 or y2 - y1 < 8:
            return f
        roi = f[y1:y2, x1:x2]
        hole = np.zeros(roi.shape[:2], np.uint8)
        cv2.rectangle(hole, (int(cx - hx) - x1, int(cy - hy) - y1), (int(cx + hx) - x1, int(cy + hy) - y1), 255, -1)
        k = 3                                                          # small copy: fast and smooth
        sm = cv2.inpaint(cv2.resize(roi, None, fx=1 / k, fy=1 / k, interpolation=cv2.INTER_AREA),
                         cv2.resize(hole, None, fx=1 / k, fy=1 / k, interpolation=cv2.INTER_NEAREST), 4, cv2.INPAINT_TELEA)
        new = cv2.GaussianBlur(cv2.resize(sm, (roi.shape[1], roi.shape[0]), interpolation=cv2.INTER_CUBIC), (0, 0), 3)
        mask = np.clip(cv2.GaussianBlur(cv2.dilate(hole, np.ones((9, 9), np.uint8)), (0, 0), 5).astype(np.float32) / 255 * 1.15, 0, 1)
        mix(roi, new, mask)
        size = int(np.clip(s * 1.1, 56, 230)) // 4 * 4
        if size not in self.cache:
            self.cache[size] = emoji_rgba(size, self.emoji)
        e = self.cache[size]; h, w2 = e.shape[:2]
        x, y = int(cx - w2 / 2), int(cy - h / 2)
        a1, b1, a2, b2 = max(0, x), max(0, y), min(W, x + w2), min(H, y + h)
        if a2 > a1 and b2 > b1:
            p = e[b1 - y:b2 - y, a1 - x:a2 - x]
            mix(f[b1:b2, a1:a2], p[..., :3], p[..., 3] / 255)
        return f

    def _blur(self, f):
        return self._local_blur(f, self._spot(self.n - 1 - len(self.frames)))

    def _local_blur(self, f, spot):
        H, W = f.shape[:2]
        xs, ys = [b[0] for b in spot.b], [b[1] for b in spot.b]; s = max(b[2] for b in spot.b)
        top = int(max(0, min(b[1] - max(85, b[2] + 35) for b in spot.b)))
        x1, x2 = int(max(0, min(xs) - 330)), int(min(W, max(xs) + 330))
        e = 72                                                         # feather width
        X1, X2, Y1 = max(0, x1 - e) // 8 * 8, min(W, x2 + e) // 8 * 8, max(0, top - e) // 8 * 8
        roi = f[Y1:, X1:X2]; h, w = roi.shape[:2]
        sm = cv2.resize(roi, (max(1, w // 8), max(1, h // 8)), interpolation=cv2.INTER_AREA)
        blur = cv2.resize(cv2.GaussianBlur(sm, (0, 0), 5), (w, h), interpolation=cv2.INTER_LINEAR)
        m = np.zeros(sm.shape[:2], np.float32)
        m[(top - Y1) // 8:, (x1 - X1) // 8:max(1, (x2 - X1) // 8)] = 1
        m = np.clip(cv2.GaussianBlur(m, (0, 0), 3), 0, 1)
        m = cv2.resize(m, (w, h), interpolation=cv2.INTER_LINEAR)
        f = f.copy(); f[Y1:, X1:X2] = cv2.blendLinear(blur, roi, m, 1 - m)
        return f


class Spot(str):
    """Acts as the string 'blur' for the base class but carries the sightings to blur around."""
    def __new__(cls, boxes):
        o = super().__new__(cls, "blur"); o.b = boxes; return o
