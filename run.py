"""Bubble tracking CLI.  Offline:  python run.py video.mp4 --out out
                        Live:     python run.py 0 --live   (camera index, rtsp:// or http:// URL)
Outputs in --out: annotated.mp4, tracks.csv (per frame/track), summary.json (per track + regime).
Read-only vision tool: it never touches process controls."""
import argparse
import csv
import json
import os
import sys
import time
from collections import Counter, defaultdict
from types import SimpleNamespace

import cv2
import numpy as np

from bubbletrack import Pipeline

COLORS = {"bubbly": (0, 200, 0), "slug": (0, 165, 255), "churn": (0, 0, 255), "unknown": (200, 200, 200)}


def open_source(src):
    cap = cv2.VideoCapture(int(src) if src.isdigit() else src)
    return cap if cap.isOpened() else None


def rs(f, s):
    return f if s == 1.0 else cv2.resize(f, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)


def crop_frame(f, roi):
    """roi = (x0, y0, x1, y1) as fractions of the frame; None = whole frame."""
    if not roi or tuple(roi) == (0, 0, 1, 1):
        return f
    H, W = f.shape[:2]
    y0, x0 = int(H * roi[1]), int(W * roi[0])
    return f[y0:max(int(H * roi[3]), y0 + 1), x0:max(int(W * roi[2]), x0 + 1)]


def prep(f, a):
    return crop_frame(rs(f, a.scale), a.roi)


def auto_roi_top(frames):
    """Fraction of the frame height to drop at the top when it is a water surface / rippling region: rows whose
    temporal std is >2x the lower half's. Conservative: only a clear band between 5% and 50% of the height counts."""
    g = np.stack([cv2.cvtColor(f, cv2.COLOR_BGR2GRAY).astype(np.float32) for f in frames[:: max(len(frames) // 40, 1)]])
    row = g.std(axis=0).mean(axis=1)
    H = len(row)
    k = max(H // 30, 1)
    row = np.convolve(row, np.ones(k) / k, mode="same")
    base = np.median(row[H // 2:])
    if row[: max(H // 20, 1)].mean() < 2.5 * base:
        return 0.0
    r = 0
    while r < H and row[r] > 2.0 * base:
        r += 1
    f = r / H
    return min(f + 0.02, 0.5) if 0.05 <= f <= 0.5 else 0.0


MAX_DIM, MAX_BYTES = 800, 1.2e9  # auto-downscale target, RAM cap for the frame cache


def load_video(path, scale=0.0, roi=None, max_frames=None, progress=None, stop=None):
    """One sequential decode (never seek: seeking 4K H.264 costs ~1.5 s per call) into a downscaled RAM cache.
    scale=0 -> auto. roi: fractions tuple, None, or "auto" (see auto_roi_top). -> (frames, fps, scale_used, roi_used)"""
    cap = cv2.VideoCapture(path)
    if not cap.isOpened():
        raise IOError(f"cannot open {path!r}")
    w, h, n = cap.get(3), cap.get(4), int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    n = min(n, max_frames) if max_frames else n
    scale = scale or min(1.0, MAX_DIM / max(w, h, 1))
    fb = w * h * 3 * scale * scale
    if n * fb > MAX_BYTES:  # long video: shrink further so the cache fits
        scale *= (MAX_BYTES / (n * fb)) ** 0.5
    a = SimpleNamespace(scale=scale, roi=None if roi == "auto" else roi)
    fps, frames = cap.get(cv2.CAP_PROP_FPS), []
    while (not stop or not stop.is_set()) and (not max_frames or len(frames) < max_frames):
        ok, f = cap.read()
        if not ok:
            break
        frames.append(prep(f, a))
        if progress and len(frames) % 8 == 0:
            progress(len(frames), n, frames[-1])
    cap.release()
    if roi == "auto" and frames:
        roi = (0.0, auto_roi_top(frames), 1.0, 1.0)
        frames = [crop_frame(f, roi) for f in frames]
    return frames, fps, scale, roi

def box_half(d):
    """Half-extents of the axis-aligned box around a detection's equivalent ellipse."""
    a, b, t = d["major"] / 2, d["minor"] / 2, np.radians(d["angle"])
    return max(np.hypot(a * np.cos(t), b * np.sin(t)), 2), max(np.hypot(a * np.sin(t), b * np.cos(t)), 2)


def annotate(frame, res, fps_now, k, unit):
    """k = length per analysis pixel (mm, or original-video px). Yellow box = confirmed bubble."""
    im = frame.copy()
    for d in res["dets"]:
        hw, hh = box_half(d)
        p0, p1 = (int(d["x"] - hw), int(d["y"] - hh)), (int(d["x"] + hw), int(d["y"] + hh))
        if not d["confirmed"]:
            cv2.rectangle(im, p0, p1, (140, 140, 140), 1)
            continue
        cv2.rectangle(im, p0, p1, (0, 255, 255), 1)
        txt = f"#{d['id']} D{d['d'] * k:.1f}{unit} {np.hypot(d['vx'], d['vy']) * k:.0f}{unit}/s"
        y = p0[1] - 4 if p0[1] > 30 else p1[1] + 12
        cv2.putText(im, txt, (p0[0], y), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 0, 0), 3, cv2.LINE_AA)
        cv2.putText(im, txt, (p0[0], y), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 255, 255), 1, cv2.LINE_AA)
    bar = f"{res['regime'].upper()}  void={res['vf']:.2f}  n={len(res['dets'])}  {fps_now:.0f} fps  [{res['status']}]"
    cv2.rectangle(im, (0, 0), (im.shape[1], 20), (0, 0, 0), -1)
    cv2.putText(im, bar, (6, 14), cv2.FONT_HERSHEY_SIMPLEX, 0.5, COLORS[res["regime"]], 1, cv2.LINE_AA)
    return im

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("source", help="video file, camera index, or stream URL")
    ap.add_argument("--live", action="store_true", help="live camera mode: wall-clock timestamps, display, auto-reconnect")
    ap.add_argument("--out", default="out")
    ap.add_argument("--mm-per-px", type=float, help="scale at the measurement plane; omit to stay in pixels")
    ap.add_argument("--fps", type=float, help="override file fps if metadata is wrong")
    ap.add_argument("--scale", type=float, default=0.0, help="resize factor; 0 = auto (offline: longest side 800px, live: no resize)")
    ap.add_argument("--crop-top", type=float, default=0.0, help="ignore this top fraction of the frame (e.g. water surface)")
    ap.add_argument("--roi", help="measurement region: 'auto' (drops a rippling water surface at the top) or x0,y0,x1,y1 as fractions")
    ap.add_argument("--close", type=int, default=2, help="morphological close iterations; raise to merge fragmented transparent bubbles")
    ap.add_argument("--no-display", action="store_true")
    ap.add_argument("--max-frames", type=int)
    ap.add_argument("--retries", type=int, default=10, help="live reconnect attempts before giving up")
    a = ap.parse_args()

    a.roi = ("auto" if a.roi == "auto" else tuple(float(v) for v in a.roi.split(","))) if a.roi else (0.0, a.crop_top, 1.0, 1.0)
    os.makedirs(a.out, exist_ok=True)
    cap = open_source(a.source)
    if cap is None:
        sys.exit(f"ERROR: cannot open source {a.source!r}")
    fps = a.fps or cap.get(cv2.CAP_PROP_FPS) or 30.0
    if not a.live and not a.fps and not (1 < fps < 1000):
        sys.exit(f"ERROR: file reports fps={fps}; pass --fps")

    frames = None
    if not a.live:  # offline: one sequential decode, background from frames spread across the whole video
        cap.release()
        frames, _, sc, a.roi = load_video(a.source, a.scale, a.roi, a.max_frames)
        if not frames:
            sys.exit("ERROR: no readable frames")
        print(f"decoded {len(frames)} frames at scale x{sc:.2f}, roi={tuple(round(v, 3) for v in a.roi)}", file=sys.stderr)
    else:
        a.scale = a.scale or 1.0
        a.roi = None if a.roi == "auto" else a.roi
        sc = a.scale
    inv = 1.0 / sc                       # analysis px -> original video px
    if a.mm_per_px:
        a.mm_per_px /= sc                # user gives mm per ORIGINAL pixel; frames are analysed downscaled
    k, unit = (a.mm_per_px, "mm") if a.mm_per_px else (inv, "px")
    p = Pipeline(mm_per_px=a.mm_per_px, close=a.close)
    if frames:
        p.fit(frames[:: max(len(frames) // 40, 1)])

    writer, csvf = None, open(os.path.join(a.out, "tracks.csv"), "w", newline="")
    cols = ["frame", "t_s", "track_id", "confirmed", "edge", "x_px", "y_px", "d_px", "major_px", "minor_px",
            "vx_px_s", "vy_px_s", "regime"] + (["d_mm", "speed_mm_s"] if a.mm_per_px else [])
    w = csv.writer(csvf)
    w.writerow(cols)
    tracks, regimes = defaultdict(list), Counter()
    idx, t0, lost, ft, fps_now = 0, time.perf_counter(), 0, time.perf_counter(), 0.0
    try:
        while a.max_frames is None or idx < a.max_frames:
            ok, frame = (cap.read() if a.live else (idx < len(frames), frames[idx] if idx < len(frames) else None))
            if not ok:
                if not a.live:
                    break
                lost += 1
                cap.release()
                if lost > a.retries:
                    print(f"[live] connection lost, giving up after {a.retries} retries", file=sys.stderr)
                    sys.exit(2)
                print(f"[live] connection lost, retry {lost}/{a.retries}...", file=sys.stderr)
                time.sleep(1.0)
                cap = open_source(a.source) or cap
                continue
            lost = 0
            frame = prep(frame, a) if a.live else frame
            t =time.perf_counter() - t0 if a.live else idx / fps
            res = p.process(frame, t)
            now = time.perf_counter()
            fps_now = 0.9 * fps_now + 0.1 / max(now - ft, 1e-6) if idx else fps_now
            ft = now
            regimes[res["regime"]] += 1
            for d in res["dets"]:
                row = [idx, f"{t:.4f}", d["id"], int(d["confirmed"]), int(d["edge"]), f"{d['x'] * inv:.1f}", f"{d['y'] * inv:.1f}",
                       f"{d['d'] * inv:.1f}", f"{d['major'] * inv:.1f}", f"{d['minor'] * inv:.1f}", f"{d['vx'] * inv:.1f}", f"{d['vy'] * inv:.1f}", res["regime"]]
                if a.mm_per_px:
                    row += [f"{d['d_mm']:.2f}", f"{d['speed_mm_s']:.1f}"]
                w.writerow(row)
                tracks[d["id"]].append(d)
            im = annotate(frame, res, fps_now, k, unit)
            if writer is None:
                writer = cv2.VideoWriter(os.path.join(a.out, "annotated.mp4"), cv2.VideoWriter_fourcc(*"mp4v"),
                                         fps if not a.live else 25, (im.shape[1], im.shape[0]))
            writer.write(im)
            if a.live and not a.no_display:
                cv2.imshow("bubbles (q to quit)", im)
                if cv2.waitKey(1) & 0xFF == ord("q"):
                    break
            idx += 1
    except KeyboardInterrupt:
        pass
    finally:
        cap.release()
        csvf.close()
        if writer:
            writer.release()
        cv2.destroyAllWindows()

    summ = []
    for tid, ds in tracks.items():
        if len(ds) < 3:
            continue
        full = [d["d"] for d in ds if not d["edge"]] or [d["d"] for d in ds]
        sp = [np.hypot(d["vx"], d["vy"]) for d in ds[2:]] or [0.0]
        summ.append(dict(track_id=tid, frames=len(ds), mean_diameter=round(float(np.mean(full)) * k, 2),
                         median_speed=round(float(np.median(sp)) * k, 2)))
    out = dict(frames=idx, source=str(a.source), units=dict(length=unit, speed=f"{unit}/s", px="original video pixels"), analysis_scale=round(sc, 4),
               calibrated=bool(a.mm_per_px), regime_frames=dict(regimes), tracks=summ,
               note="Pixel units unless calibrated. Regime is heuristic; validate on target footage.")
    with open(os.path.join(a.out, "summary.json"), "w") as f:
        json.dump(out, f, indent=1)
    print(f"{idx} frames, {len(summ)} tracks, regime frames {dict(regimes)} -> {a.out}/")


if __name__ == "__main__":
    main()
