"""How fast can this PC read screen text? RapidOCR (onnx, CPU, no key). Fake keys only."""
import time, re, numpy as np, cv2, mss
from rapidocr_onnxruntime import RapidOCR
ocr = RapidOCR()
KEY = re.compile(r"(sk-[A-Za-z0-9_-]{8,}|gsk_[A-Za-z0-9]{8,}|AIza[0-9A-Za-z_-]{8,}|KGAT_[A-Za-z0-9]{6,}|ghp_[A-Za-z0-9]{8,}|xox[bp]-[A-Za-z0-9-]{8,})")
def fake(n=20):
    import random, string
    random.seed(7); al = string.ascii_letters + string.digits
    pre = ["sk-", "gsk_", "AIza", "KGAT_", "ghp_", "xoxb-"]
    return [pre[i % len(pre)] + "".join(random.choice(al) for _ in range(28)) for i in range(n)]
def canvas(dark, keys, lines=40):
    W, H = 2560, 1440; img = np.full((H, W, 3), 30 if dark else 250, np.uint8); col = (220, 220, 220) if dark else (20, 20, 20)
    y = 40; import random; random.seed(3)
    for i in range(lines):
        txt = f"[{i:02d}] INFO service started on port {8000+i} user=demo path=C:/work/file{i}.py"
        if i % 2 == 0 and keys: txt = f"export API_KEY={keys[(i//2) % len(keys)]}   # line {i}"
        cv2.putText(img, txt, (30, y), cv2.FONT_HERSHEY_SIMPLEX, 0.7, col, 1, cv2.LINE_AA); y += 34
    return img
def run(img, scale):
    t = time.perf_counter(); r, _ = ocr(cv2.resize(img, None, fx=scale, fy=scale) if scale != 1 else img); dt = time.perf_counter() - t
    text = " ".join(x[1] for x in (r or [])); return dt, text
keys = fake(20)
for dark in (True, False):
    img = canvas(dark, keys)
    for sc in (1.0, 0.75, 0.5):
        dt, text = run(img, sc); found = {k for k in keys if k[:12] in text}; hits = len(KEY.findall(text))
        print(f"{'dark' if dark else 'light'} scale {sc}: {dt*1000:.0f} ms | planted 20, read {len(found)} | regex hits {hits}")
with mss.mss() as s:
    m = s.monitors[1]; t = time.perf_counter(); shot = np.array(s.grab(m))[:, :, :3]; g = time.perf_counter() - t
    print("screenshot", shot.shape, f"{g*1000:.0f} ms")
    for sc in (1.0, 0.5):
        dt, text = run(np.ascontiguousarray(shot), sc); print(f"real screen scale {sc}: {dt*1000:.0f} ms, {len(text)} chars")
