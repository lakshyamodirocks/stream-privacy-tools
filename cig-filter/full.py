"""Detector that looks at the WHOLE picture (wide input, not square)."""
import os, numpy as np, cv2, onnxruntime as ort
HERE = os.path.dirname(os.path.abspath(__file__))
HW = {512: (288, 512), 640: (384, 640)}
class Full:
    def __init__(self, size=512, conf=.2, threads=4, tag="full"):
        o = ort.SessionOptions(); o.intra_op_num_threads = threads
        self.s = ort.InferenceSession(os.path.join(HERE, "model", f"{tag}-{size}.onnx"), o, providers=["CPUExecutionProvider"])
        self.name, self.conf, (self.h, self.w) = self.s.get_inputs()[0].name, conf, HW[size]
    def __call__(self, f):
        """f = RGB frame. Returns ((x1, y1, x2, y2) or None, best score)."""
        H, W = f.shape[:2]; k = min(self.w / W, self.h / H); nw, nh = round(W * k), round(H * k); ox, oy = (self.w - nw) // 2, (self.h - nh) // 2
        pad = np.full((self.h, self.w, 3), 114, np.uint8); pad[oy:oy + nh, ox:ox + nw] = cv2.resize(f, (nw, nh), interpolation=cv2.INTER_AREA)
        p = self.s.run(None, {self.name: pad.transpose(2, 0, 1)[None].astype(np.float32) / 255})[0][0]
        j = int(p[4].argmax()); s = float(p[4, j])
        if s < self.conf: return None, s
        cx, cy, bw, bh = p[:4, j]
        return tuple(float(v) for v in ((cx - bw / 2 - ox) / k, (cy - bh / 2 - oy) / k, (cx + bw / 2 - ox) / k, (cy + bh / 2 - oy) / k)), s
