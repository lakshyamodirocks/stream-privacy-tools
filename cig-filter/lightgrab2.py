"""Light modes test: N modes x 20 s each, one frame every 2 s. Saves a contact sheet and prints per-mode face/wall brightness and tint."""
import cv2, time, numpy as np, sys
modes, per, out = int(sys.argv[1]), 20, sys.argv[2]
cap = cv2.VideoCapture(0, cv2.CAP_DSHOW); cap.set(3, 1280); cap.set(4, 720)
for _ in range(15): cap.read()                                   # warm-up
t0 = time.time(); tiles = []; last = -9; stats = {}
while time.time() - t0 < modes * per:
    ok, f = cap.read(); t = time.time() - t0
    if ok and t - last >= 2:
        m = int(t // per) + 1; last = t; z = cv2.resize(f, (320, 180)); cv2.putText(z, f"{int(t)}s mode{m}", (6, 20), cv2.FONT_HERSHEY_SIMPLEX, .6, (0, 255, 255), 2); tiles.append(z)
        if t % per >= 6:                                          # skip the first 6 s of each mode (switching time)
            face = f[160:480, 280:680]; wall = f[80:320, 800:1200]
            stats.setdefault(m, []).append((face.mean(), wall.mean(), float(face[..., 2].mean() - face[..., 0].mean())))
    time.sleep(.03)
cap.release(); cols = 10
rows = [np.hstack(tiles[k:k+cols] + [np.zeros((180, 320, 3), np.uint8)] * (cols - len(tiles[k:k+cols]))) for k in range(0, len(tiles), cols)]
cv2.imwrite(out, np.vstack(rows))
for m in sorted(stats): v = np.array(stats[m]); print(f"mode{m}: face {v[:,0].mean():.0f}  wall {v[:,1].mean():.0f}  face red-minus-blue {v[:,2].mean():+.0f}  (n={len(v)})")
print(len(tiles), "frames ->", out)
