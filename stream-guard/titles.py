"""Window-title watcher: which windows are open and which is in front, every 200 ms. Blocklist match = PRIVATE."""
import time, re, sys, win32gui, win32process, psutil
BLOCK = re.compile(r"password|secret|\.env|terminal|powershell|cmd\.exe|whatsapp|telegram|bank|broker|gmail|keepass|1password|settings", re.I)
def windows():
    out = []
    def cb(h, _):
        if win32gui.IsWindowVisible(h):
            t = win32gui.GetWindowText(h)
            if t:
                try: pid = win32process.GetWindowThreadProcessId(h)[1]; exe = psutil.Process(pid).name()
                except Exception: exe = "?"
                out.append((h, t, exe))
    win32gui.EnumWindows(cb, None); return out
if __name__ == "__main__":
    last = None
    for _ in range(int(sys.argv[1]) if len(sys.argv) > 1 else 25):
        t0 = time.perf_counter(); fg = win32gui.GetForegroundWindow(); ws = windows(); dt = (time.perf_counter() - t0) * 1000
        fgt = win32gui.GetWindowText(fg); state = "PRIVATE" if BLOCK.search(fgt or "") else "ok"
        if (fgt, state) != last: print(f"{dt:.1f} ms | front: {fgt[:60]!r} -> {state} | open+blocked: {sum(1 for _, t, _ in ws if BLOCK.search(t))}/{len(ws)}"); last = (fgt, state)
        time.sleep(.2)
