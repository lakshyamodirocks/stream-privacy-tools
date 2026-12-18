"""Run a recording through the real detector + cover engine.

python process.py IN.mp4 OUT.mp4 [--size 640] [--every 3] [--conf 0.25] [--delay 3]
Also writes OUT.mp4.json (what the detector saw) for checking misses.
"""
import argparse
import json
import subprocess
import time

import numpy as np
import os
import onnxruntime as ort
HERE = os.path.dirname(os.path.abspath(__file__))

from PIL import Image

from cover import Cover

W, H, FPS = 1280, 720, 30


class Detector:
    def __init__(self, size=640, conf=0.25, threads=4):
        o = ort.SessionOptions()
        o.intra_op_num_threads = threads
        self.s = ort.InferenceSession(os.path.join(HERE, "model", f"best-{size}.onnx"), o, providers=["CPUExecutionProvider"])
        self.name, self.size, self.conf = self.s.get_inputs()[0].name, size, conf

    def __call__(self, f):
        """Best box in frame pixels plus its score, or (None, best score)."""
        h, w = f.shape[:2]
        k = self.size / max(h, w)
        nw, nh = round(w * k), round(h * k)
        pad = np.full((self.size, self.size, 3), 114, np.uint8)
        ox, oy = (self.size - nw) // 2, (self.size - nh) // 2
        pad[oy:oy + nh, ox:ox + nw] = np.asarray(Image.fromarray(f).resize((nw, nh), Image.BILINEAR))
        x = pad.transpose(2, 0, 1)[None].astype(np.float32) / 255
        p = self.s.run(None, {self.name: x})[0][0]          # (5, N): cx, cy, w, h, score
        j = int(p[4].argmax()); score = float(p[4, j])
        if score < self.conf:
            return None, score
        cx, cy, bw, bh = p[:4, j]
        return tuple(float(v) for v in ((cx - bw / 2 - ox) / k, (cy - bh / 2 - oy) / k, (cx + bw / 2 - ox) / k, (cy + bh / 2 - oy) / k)), score


def main():
    a = argparse.ArgumentParser()
    a.add_argument("src"); a.add_argument("out")
    a.add_argument("--size", type=int, default=640); a.add_argument("--every", type=int, default=3)
    a.add_argument("--conf", type=float, default=0.25); a.add_argument("--delay", type=float, default=3)
    a = a.parse_args()
    det, cov, log = Detector(a.size, a.conf), Cover(FPS, a.delay), []
    vf = f"fps={FPS},scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2"
    dec = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-i", a.src, "-vf", vf, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    enc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                            "-i", a.src, "-map", "0:v", "-map", "1:a?", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
                            "-c:a", "aac", "-shortest", a.out], stdin=subprocess.PIPE)
    i, t0 = 0, time.time()
    while len(raw := dec.stdout.read(W * H * 3)) == W * H * 3:
        f = np.frombuffer(raw, np.uint8).reshape(H, W, 3)
        box = None
        if i % a.every == 0:
            box, score = det(f)
            log.append([i, round(score, 3), box and [round(v) for v in box]])
        o = cov.push(f, box)
        if o is not None:
            enc.stdin.write(o.tobytes())
        i += 1
    for o in cov.flush():
        enc.stdin.write(o.tobytes())
    enc.stdin.close(); enc.wait(); dec.wait()
    dt = time.time() - t0
    json.dump({"fps": FPS, "every": a.every, "size": a.size, "conf": a.conf, "checks": log}, open(a.out + ".json", "w"))
    seen = sum(1 for c in log if c[2])
    print(f"{i} frames ({i/FPS:.0f} s of video) in {dt:.0f} s = {i/FPS/max(dt, .01):.2f}x real time; cigarette found in {seen} of {len(log)} checks")


if __name__ == "__main__":
    main()
