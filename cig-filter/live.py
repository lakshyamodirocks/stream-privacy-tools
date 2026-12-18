"""Live cigarette filter. Shows two windows with the finished, delayed picture:
"Stream Camera" (correct way round, OBS captures this one) and "My Preview" (mirrored, only for the streamer).
  venv/Scripts/python live.py                 webcam
  venv/Scripts/python live.py --src clip.mkv  pretend webcam (a recording played in real time)
Keys in the window: Q = quit, P = privacy (hide the picture at once, again to return).

Safety rule: if anything fails or falls behind, viewers get the "Back soon" card, never the raw picture.
"""
import argparse
import os
import queue
import threading
import time

os.environ.setdefault("OPENCV_VIDEOIO_MSMF_ENABLE_HW_TRANSFORMS", "0")
import cv2
cv2.setNumThreads(2)
import numpy as np
import onnxruntime as ort
HERE = os.path.dirname(os.path.abspath(__file__))


from multi import FullMany, MultiCover
from process import Detector, H, W

X0, X1, NAME, MINE = 280, 1000, "Stream Camera", "My Preview"


def personal_detector(conf, threads):
    d = Detector.__new__(Detector)
    o = ort.SessionOptions()
    o.intra_op_num_threads = threads
    d.s = ort.InferenceSession(os.path.join(HERE, "model", "mine-320.onnx"), o, providers=["CPUExecutionProvider"])
    d.name, d.size, d.conf = d.s.get_inputs()[0].name, 320, conf
    return d


def put(show):
    """Stream Camera = correct way round, for OBS. My Preview = mirrored and small, only for the streamer."""
    cv2.imshow(NAME, show)
    cv2.imshow(MINE, cv2.flip(cv2.resize(show, (480, 270), interpolation=cv2.INTER_AREA), 1))


def card(text):
    im = np.full((H, W, 3), (46, 30, 24), np.uint8)
    (w, h), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, 2, 3)
    cv2.putText(im, text, ((W - w) // 2, (H + h) // 2), cv2.FONT_HERSHEY_SIMPLEX, 2, (235, 235, 235), 3, cv2.LINE_AA)
    return im


class Camera(threading.Thread):
    """Puts (time, frame) in a queue at a steady rate. Drops nothing silently: counts what it drops."""
    def __init__(self, src, fps, q, raw=None):
        super().__init__(daemon=True)
        self.raw = raw
        self.src, self.fps, self.q, self.dropped, self.on = src, fps, q, 0, True

    def run(self):
        if self.src is None:
            c = cv2.VideoCapture(0, cv2.CAP_MSMF)
            c.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
            c.set(cv2.CAP_PROP_FRAME_WIDTH, W); c.set(cv2.CAP_PROP_FRAME_HEIGHT, H); c.set(cv2.CAP_PROP_FPS, self.fps)
        else:
            c = cv2.VideoCapture(self.src, cv2.CAP_FFMPEG)
        keep = cv2.VideoWriter(self.raw, cv2.VideoWriter_fourcc(*"MJPG"), self.fps, (W, H)) if self.raw else None
        t0, n = time.perf_counter(), 0
        while self.on:
            ok, f = c.read()
            if not ok:
                break
            n += 1
            if keep:
                keep.write(f)
            if self.src is not None:
                time.sleep(max(0, t0 + n / self.fps - time.perf_counter()))
            try:
                self.q.put_nowait((time.perf_counter(), f))
            except queue.Full:
                self.dropped += 1
        c.release()
        if keep:
            keep.release()
        self.q.put((None, None))


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--src"); a.add_argument("--fps", type=int, default=30); a.add_argument("--delay", type=float, default=3)
    a.add_argument("--conf", type=float, default=.08); a.add_argument("--strong", type=float, default=.25); a.add_argument("--sticker", default="\U0001F36C"); a.add_argument("--threads", type=int, default=4)
    a.add_argument("--seconds", type=float, default=0); a.add_argument("--no-window", action="store_true"); a.add_argument("--save"); a.add_argument("--raw", help="also keep the uncovered video on this PC, for checking only")
    a = a.parse_args()
    new = lambda: MultiCover(a.fps, a.delay, strong=a.strong, emoji=a.sticker)
    det, cov, q = FullMany(512, a.conf, a.threads, "v5"), new(), queue.Queue(maxsize=a.fps)
    cam = Camera(a.src, a.fps, q, a.raw); cam.start()
    soon, private, born, work, lag, last = card("Back soon"), False, {}, [], [], None
    start = time.perf_counter(); n = out = errors = 0
    rec = cv2.VideoWriter(a.save, cv2.VideoWriter_fourcc(*"mp4v"), a.fps, (W, H)) if a.save else None
    if not a.no_window:
        cv2.namedWindow(NAME, cv2.WINDOW_NORMAL); cv2.resizeWindow(NAME, 480, 270); cv2.moveWindow(NAME, 20, 20)
        cv2.namedWindow(MINE, cv2.WINDOW_AUTOSIZE); cv2.moveWindow(MINE, 520, 20); cv2.setWindowProperty(MINE, cv2.WND_PROP_TOPMOST, 1)
        put(soon); cv2.waitKey(1)
    while True:
        try:
            t, f = q.get(timeout=2)
        except queue.Empty:                                   # camera froze: card, not the last picture
            if not a.no_window:
                put(soon); cv2.waitKey(1)
            continue
        if f is None or (a.seconds and time.perf_counter() - start > a.seconds):
            break
        w0 = time.perf_counter(); show = soon
        try:
            if f.shape[:2] != (H, W):
                f = cv2.resize(f, (W, H))
            rgb = cv2.cvtColor(f, cv2.COLOR_BGR2RGB)
            born[n] = t
            r = cov.push(rgb, det.many(rgb))
            n += 1
            if r is not None:
                lag.append(time.perf_counter() - born.pop(out)); out += 1
                show = cv2.cvtColor(r, cv2.COLOR_RGB2BGR)
        except Exception as e:
            errors += 1
            if errors < 4:
                print("filter error, showing card:", repr(e))
            cov, born, n, out = new(), {}, 0, 0     # start the buffer again; card until it is full
        work.append(time.perf_counter() - w0)
        if private:
            show = soon
        if rec:
            rec.write(show)
        if not a.no_window:
            put(show); k = cv2.waitKey(1) & 255
            if k in (ord("q"), ord("Q")):
                break
            if k in (ord("p"), ord("P")):
                private = not private
    cam.on = False; cam.join(5)
    if rec:
        rec.release()
    cv2.destroyAllWindows() if not a.no_window else None
    el = time.perf_counter() - start; m = np.array(work) * 1000
    if len(m):
        print(f"{len(m)} frames in {el:.0f} s = {len(m)/el:.1f} fps | work per frame: middle {np.median(m):.1f} ms, worst 1% {np.percentile(m, 99):.1f} ms | "
              f"delay shown {np.median(lag) if lag else 0:.2f} s | dropped {cam.dropped} | errors {errors}")


if __name__ == "__main__":
    main()
