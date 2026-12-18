# stream-privacy-tools

Two small Windows tools I built for my own live streams, shared as they are. Both run on the CPU, nothing leaves the PC.

| Folder | What it does |
|---|---|
| `cig-filter/` | Webcam filter for OBS. A small personal YOLO detector finds a cigarette in the camera picture and hides it with a sticker and a feathered blur, after a 3 s delay buffer so nothing leaks on the first frame. |
| `stream-guard/` | Screen guard for OBS. Captures one chosen window (works even when another window covers it), delays it 10 s, swaps the whole picture for a privacy card while a private window is open, and runs OCR every few seconds to black out anything that looks like an API key, with a spoken warning. |

Both tools expose a plain window that OBS captures with a normal Window Capture source, so OBS itself stays untouched. Sync the mic and desktop audio by the same delay (3 s for the camera filter, 10 s for the screen guard).

## Status

Working for me, built in a few days, not polished. The detector in `cig-filter/model/` was trained on my own camera, my own hand and my own room. It will probably need re-training for a different face, lighting or cigarette brand; the training notebook is not included because it contains my frames. Treat the weights as a starting point, not a product.

## cig-filter

Requirements: Windows 10/11, Python 3.12, a webcam, the Segoe UI Emoji font (ships with Windows).

```powershell
cd cig-filter
python -m venv venv
venv\Scripts\pip install -r requirements.txt
venv\Scripts\python live.py
```

Two windows open: `Stream Camera` (correct way round, this is what OBS captures) and `My Preview` (mirrored, for you). `start_filter.bat` does the same and also records the output to `clips\`.

Files:

- `live.py` camera loop, 3 s delay buffer, output windows
- `multi.py` multi-object tracks, the hop rule (a box that jumps more than `HOP` pixels between neighbouring sightings is blurred, not trusted), the gate (`GATE`)
- `full.py`, `process.py` ONNX detectors (wide-input personal model, and the optional big audit model)
- `cover.py`, `cover_soft.py` sticker and feathered blur
- `replay3.py` run the filter on a recorded raw clip instead of the camera
- `audit5.py` leak audit: runs the big detector on the OUTPUT video and lists frames where a roll is still visible; skips red/yellow boxes because the candy sticker itself looks like a roll to it
- `dets.py` dump detections of one clip to JSON
- `lightgrab2.py`, `lighttimer.py` helpers I used to measure lighting (on-screen countdown)
- `obs/CigFilter.json` an OBS scene collection with the window capture and the +3000 ms audio sync already set
- `OBS-SETUP.md` the OBS steps

Environment variables: `HOP` (default 60 px), `GATE` (default `100,160`), `SZ` and `TAG` for `replay3.py` (I use `SZ=512 TAG=v5`).

The big audit model (`best-640.onnx`, 80 MB) is not in the repo; it is attached to the GitHub release. Put it in `cig-filter/model/` before running `audit5.py`.

Raw `.avi` files written by `live.py` store RGB order and look blue in players; `replay3.py` and `dets.py` flip them back.

## stream-guard

Requirements: Windows 10/11, Python 3.12.

```powershell
cd stream-guard
python -m venv venv
venv\Scripts\pip install -r requirements.txt
venv\Scripts\python guard.py --window "Chrome" --delay 10 --fps 15
```

A window called `Stream Screen` opens; OBS captures that. `--window` is a case-insensitive substring of the window title to capture. `--crop-top` cuts off the title bar.

- Private windows: the default title blocklist is in `guard.py` (password managers, terminals, chat apps, banking and mail). Extend or replace it with the `GUARD_BLOCK` environment variable (a regular expression).
- Keys: `KEY` in `guard.py` matches common API key shapes (OpenAI, Groq, Google, GitHub, Slack, AWS, PEM headers). Matches are boxed on every buffered frame that contains them and never written to disk.
- `titles.py` shows which windows would count as private right now.
- `bench.py`, `plant.py`, `plant2.py` are the test helpers I used (OCR speed, a fake private window, a fake key on screen).

`GUARD_DEBUG=1` prints what the OCR found (the text itself is masked).

## Licence

MIT, see `LICENSE`.
