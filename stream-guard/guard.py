"""Stream guard v0: the screen, delayed, with private things covered. OBS captures the "Stream Screen" window.
Layers: (1) a private window is visible (title blocklist) -> whole picture replaced by the privacy card, from 1 s before it appeared
until 1 s after it is gone (the delay buffer makes 'before' possible); (2) OCR backstop every few seconds on the current screen:
a key-looking string -> solid box over that spot for the next 6 s and a spoken warning. Keys are never written anywhere.
python guard.py --delay 10 --fps 15 --seconds 0 --save out.mp4"""
import argparse, os, time, re, threading, queue, collections, subprocess
import numpy as np, cv2, mss, win32gui, win32ui, ctypes
BLOCK = re.compile(os.environ.get("GUARD_BLOCK") or r"password|secret|\.env|terminal|powershell|cmd\.exe|whatsapp|telegram|bank|broker|gmail|keepass|1password|settings|camera", re.I)
KEY = re.compile(r"(sk-[A-Za-z0-9_-]{8,}|gsk_[A-Za-z0-9]{8,}|AIza[0-9A-Za-z_-]{8,}|KGAT_[A-Za-z0-9]{6,}|ghp_[A-Za-z0-9]{8,}|xox[bp]-[A-Za-z0-9-]{8,}|AKIA[0-9A-Z]{12,}|-----BEGIN)")
def private_now(me):
    found = []
    def cb(h, _):
        if win32gui.IsWindowVisible(h) and not win32gui.IsIconic(h):
            t = win32gui.GetWindowText(h)
            if t and t not in me and BLOCK.search(t): found.append(t)
    win32gui.EnumWindows(cb, None); return found
def find_window(sub):
    out = []
    win32gui.EnumWindows(lambda h, _: out.append(h) if win32gui.IsWindowVisible(h) and sub.lower() in win32gui.GetWindowText(h).lower() else None, None)
    return out[0] if out else None
def grab_window(h):
    """The window's own picture, even when another window covers it (PrintWindow, full content)."""
    l, t, r, b = win32gui.GetWindowRect(h); w, hh = max(1, r - l), max(1, b - t)
    hdc = win32gui.GetWindowDC(h); mdc = win32ui.CreateDCFromHandle(hdc); sdc = mdc.CreateCompatibleDC(); bmp = win32ui.CreateBitmap(); bmp.CreateCompatibleBitmap(mdc, w, hh); sdc.SelectObject(bmp)
    ok = ctypes.windll.user32.PrintWindow(h, sdc.GetSafeHdc(), 2)
    arr = np.frombuffer(bmp.GetBitmapBits(True), np.uint8).reshape(hh, w, 4)[:, :, :3].copy()
    try: win32gui.DeleteObject(bmp.GetHandle()); sdc.DeleteDC(); mdc.DeleteDC(); win32gui.ReleaseDC(h, hdc)
    except Exception: pass
    return arr if ok else None
def say(text):
    subprocess.Popen(["powershell", "-NoProfile", "-Command", f"Add-Type -AssemblyName System.Speech; (New-Object System.Speech.Synthesis.SpeechSynthesizer).Speak('{text}')"], creationflags=0x08000000)
class OCR(threading.Thread):
    """Reads the newest screen every `every` seconds; puts (time, [boxes]) on q."""
    def __init__(self, get, q, every=3.0, scale=.5):
        super().__init__(daemon=True); self.get, self.q, self.every, self.scale = get, q, every, scale
        from rapidocr_onnxruntime import RapidOCR; self.ocr = RapidOCR(); self.last = 0
    def run(self):
        while True:
            img = self.get()
            if img is None: time.sleep(.2); continue
            t0 = time.time(); r, _ = self.ocr(cv2.resize(img, None, fx=self.scale, fy=self.scale)); boxes = []
            for box, text, conf in (r or []):
                if KEY.search(text.replace(" ", "")):
                    xs = [p[0] / self.scale for p in box]; ys = [p[1] / self.scale for p in box]
                    boxes.append((int(min(xs)) - 8, int(min(ys)) - 8, int(max(xs)) + 8, int(max(ys)) + 8))
            self.q.put((t0, boxes, time.time() - t0)); print(f"OCR {time.strftime('%H:%M:%S')} {len(r or [])} lines, key boxes {boxes}, text: {[x[1][:40] for x in (r or [])][:6]}", flush=True); time.sleep(max(0, self.every - (time.time() - t0)))
def main():
    a = argparse.ArgumentParser(); a.add_argument("--delay", type=float, default=10); a.add_argument("--fps", type=int, default=15)
    a.add_argument("--seconds", type=float, default=0); a.add_argument("--save"); a.add_argument("--ocr-every", type=float, default=3); a.add_argument("--no-window", action="store_true"); a.add_argument("--window", help="capture only this window (title substring), not the screen"); a.add_argument("--crop-top", type=int, default=0, help="pixels to cut from the top of the captured window (tab strip)"); a = a.parse_args()
    OUT = (1920, 1080); card = np.full((OUT[1], OUT[0], 3), (40, 30, 24), np.uint8); cv2.putText(card, "Back soon", (760, 560), cv2.FONT_HERSHEY_SIMPLEX, 2.2, (235, 235, 235), 4, cv2.LINE_AA)
    buf = collections.deque(); latest = [None]; q = queue.Queue(); OCR(lambda: latest[0], q, a.ocr_every).start()
    priv_until, boxes_until, sticky, me = 0, [], [], {"Stream Screen"}; w = cv2.VideoWriter(a.save, cv2.VideoWriter_fourcc(*"mp4v"), a.fps, OUT) if a.save else None
    n, t_start, ocr_times, spoken = 0, time.time(), [], 0; period = 1 / a.fps
    with mss.mss() as s:
        mon = s.monitors[1]
        while True:
            t = time.time()
            if a.window:
                h = find_window(a.window); shot = grab_window(h) if h else None
                if shot is None: shot = np.zeros((mon["height"], mon["width"], 3), np.uint8)   # window gone: black
                elif a.crop_top: shot = shot[a.crop_top:]
                title = win32gui.GetWindowText(h) if h else ""; priv = bool(BLOCK.search(title))      # the shared window itself turned private (e.g. a Gmail tab)
            else:
                shot = np.ascontiguousarray(np.array(s.grab(mon))[:, :, :3]); priv = bool(private_now(me))
            latest[0] = shot; src_w, src_h = shot.shape[1], shot.shape[0]
            small = cv2.resize(shot, OUT, interpolation=cv2.INTER_AREA); ok, jpg = cv2.imencode(".jpg", small, [cv2.IMWRITE_JPEG_QUALITY, 80])
            if priv: priv_until = t + 1.0
            buf.append([t, jpg, priv_until > t, (src_w, src_h), []])
            if priv_until > t:                                        # mark the second before too
                for fr in buf:
                    if fr[0] >= t - 1.0: fr[2] = True
            while not q.empty():
                t0, bx, dt = q.get(); ocr_times.append(dt)
                if bx:
                    for b in bx:                                      # sticky: a box stays while the pixels under it stay the same
                        x1, y1, x2, y2 = [max(0, v) for v in b]; ref = shot[y1:y2, x1:x2].copy()
                        sticky.append([b, ref, t0 + 6.0])
                    for fr in buf:
                        if fr[0] >= t0 - 3.0: fr[4] = fr[4] + bx
                    if time.time() - spoken > 8: say("Key on your screen"); spoken = time.time()
            keep = []
            for b, ref, until in sticky:
                x1, y1, x2, y2 = [max(0, v) for v in b]; cur = shot[y1:y2, x1:x2]
                same = cur.shape == ref.shape and cur.size and float(np.abs(cur.astype(np.int16) - ref.astype(np.int16)).mean()) < 6
                if same: until = max(until, t + 2.0)                 # still showing the same thing: keep covering
                if until > t: keep.append([b, ref, until])
            sticky = keep; buf[-1][4] = buf[-1][4] + [b for b, _, _ in sticky]   # boxes travel with the frame they were seen on
            if n % 15 == 0 and os.environ.get("GUARD_DEBUG"): print(f"t={t-t_start:.0f} sticky={[(b, round(u-t,1)) for b,_,u in sticky]} priv={priv}", flush=True)
            while buf and buf[0][0] <= t - a.delay:
                fr = buf.popleft(); img = cv2.imdecode(fr[1], cv2.IMREAD_COLOR)
                if fr[2]: img = card.copy()
                else:
                    fw, fh = fr[3]
                    for b in fr[4]:
                        x1, y1, x2, y2 = [int(v * OUT[0] / fw) if i % 2 == 0 else int(v * OUT[1] / fh) for i, v in enumerate(b)]
                        cv2.rectangle(img, (max(0, x1), max(0, y1)), (min(OUT[0], x2), min(OUT[1], y2)), (0, 0, 0), -1)
                if w: w.write(img)
                if not a.no_window: cv2.imshow("Stream Screen", img)
            n += 1
            if not a.no_window and cv2.waitKey(1) & 0xFF == ord("q"): break
            if a.seconds and t - t_start > a.seconds: break
            time.sleep(max(0, period - (time.time() - t)))
    if w: w.release()
    print(f"{n} frames in {time.time()-t_start:.0f} s | ocr runs {len(ocr_times)}, median {np.median(ocr_times)*1000:.0f} ms" if ocr_times else f"{n} frames, no ocr run")
if __name__ == "__main__": main()
