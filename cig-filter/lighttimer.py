"""Light modes test with an on-screen timer. python lighttimer.py FIRSTMODE NMODES OUT.jpg
10 s get-ready, then NMODES x 20 s. Big timer window on his screen (always on top): mode number, seconds left, and
in the last 3 s of each mode '3 2 1 waiting for next mode'. Webcam frames every 2 s; numbers skip the first 6 s of each mode."""
import cv2, time, numpy as np, sys, win32gui, win32con
first, n, out = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]; per, lead = 20, 10
cap = cv2.VideoCapture(0, cv2.CAP_DSHOW); cap.set(3, 1280); cap.set(4, 720)
for _ in range(15): cap.read()
cv2.namedWindow("Light timer", cv2.WINDOW_NORMAL); cv2.resizeWindow("Light timer", 900, 420); cv2.moveWindow("Light timer", 300, 200)
def board(lines, color):
    img = np.full((420, 900, 3), (30, 30, 30), np.uint8)
    for i, (txt, sc) in enumerate(lines): cv2.putText(img, txt, (30, 110 + i * 120), cv2.FONT_HERSHEY_SIMPLEX, sc, color, 6, cv2.LINE_AA)
    return img
t0 = time.time(); tiles = []; last = -9; stats = {}; topped = False
while True:
    t = time.time() - t0; total = lead + n * per
    if t >= total: break
    ok, f = cap.read()
    if t < lead:
        img = board([(f"GET READY: mode {first}", 1.6), (f"{int(lead - t) + 1}", 4.0)], (0, 200, 255)); m = None
    else:
        k = int((t - lead) // per); m = first + k; left = per - ((t - lead) % per)
        if left <= 3 and k < n - 1: img = board([(f"{int(left) + 1}", 5.0), (f"waiting for mode {m + 1}", 1.6)], (0, 80, 255))
        else: img = board([(f"MODE {m}", 2.4), (f"{int(left)} s", 3.0)], (80, 255, 80))
        if ok and ((t - lead) % per) >= 6 and ((t - lead) % per) <= per - 3:
            face = f[160:480, 280:680]; wall = f[80:320, 800:1200]
            stats.setdefault(m, []).append((face.mean(), wall.mean(), float(face[..., 2].mean() - face[..., 0].mean())))
    if ok and t - last >= 2 and m is not None:
        last = t; z = cv2.resize(f, (320, 180)); cv2.putText(z, f"{int(t)}s mode{m}", (6, 20), cv2.FONT_HERSHEY_SIMPLEX, .6, (0, 255, 255), 2); tiles.append(z)
    cv2.imshow("Light timer", img); cv2.waitKey(1)
    if not topped:
        h = win32gui.FindWindow(None, "Light timer")
        if h: win32gui.SetWindowPos(h, win32con.HWND_TOPMOST, 0, 0, 0, 0, win32con.SWP_NOMOVE | win32con.SWP_NOSIZE); topped = True
    time.sleep(.03)
cv2.imshow("Light timer", board([("DONE, thanks", 2.4)], (255, 255, 255))); cv2.waitKey(1500); cap.release(); cv2.destroyAllWindows()
cols = 10; rows = [np.hstack(tiles[k:k+cols] + [np.zeros((180, 320, 3), np.uint8)] * (cols - len(tiles[k:k+cols]))) for k in range(0, len(tiles), cols)]
cv2.imwrite(out, np.vstack(rows))
for m in sorted(stats): v = np.array(stats[m]); print(f"mode{m}: face {v[:,0].mean():.0f}  wall {v[:,1].mean():.0f}  face red-minus-blue {v[:,2].mean():+.0f}  (n={len(v)})")
print(len(tiles), "frames ->", out)
