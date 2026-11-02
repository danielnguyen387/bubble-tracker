"""Synthetic backlit horizontal-pipe footage with ground truth, for pipeline validation."""
import cv2
import numpy as np

H, W = 240, 640


def _render(bubbles, rng, noise, gain):
    yy, xx = np.mgrid[0:H, 0:W]
    img = 200 - 25 * ((yy - H / 2) / (H / 2)) ** 2 + 0 * xx  # pipe-ish vertical shading
    img = img.astype(np.float32)
    for b in bubbles:
        c, ax, ang = (int(b["x"]), int(b["y"])), (max(int(b["sa"]), 1), max(int(b["sb"]), 1)), b["ang"]
        cv2.ellipse(img, c, ax, ang, 0, 360, 60, -1)  # dark rim = full radius
        cv2.ellipse(img, c, (max(ax[0] - 2, 1), max(ax[1] - 2, 1)), ang, 0, 360, 145, -1)
    img = cv2.GaussianBlur(img, (0, 0), 0.8) * gain + rng.normal(0, noise, img.shape)
    return cv2.cvtColor(np.clip(img, 0, 255).astype(np.uint8), cv2.COLOR_GRAY2BGR)


def generate(regime="bubbly", n=200, seed=0, noise=3.0, gain_end=1.0, drop_every=0):
    """-> frames, idx (frame numbers; gaps if drop_every), gt rows (frame,id,x,y,d,full_visible)."""
    rng = np.random.default_rng(seed)
    bubbles, nid = [], [1]

    def new(x, y, r, vx, vy, sa=None, sb=None, kind="b"):
        bubbles.append(dict(id=nid[0], x=x, y=y, vx=vx, vy=vy, sa=sa or r, sb=sb or r, ang=0, kind=kind, ph=rng.uniform(0, 6)))
        nid[0] += 1

    if regime == "churn":
        for _ in range(90):
            r = rng.uniform(6, 22)
            new(rng.uniform(0, W), rng.uniform(0, H), r, rng.normal(0, 6), rng.normal(0, 6))
    frames, idx, gt = [], [], []
    for f in range(-60 if regime != "churn" else 0, n):
        if regime == "bubbly" and f % 8 == 0:
            r = rng.uniform(7, 16)
            new(-r, rng.uniform(30, 210), r, rng.uniform(3, 7), 0)
        if regime == "slug":
            if f % 70 == 0:
                new(-110, H / 2, 0, 8, 0, 110, 50, kind="slug")
            if f % 12 == 0:
                r = rng.uniform(4, 7)
                new(-r, rng.uniform(20, 220), r, rng.uniform(4, 6), 0)
        for b in bubbles:
            if regime == "churn":
                b["vx"] += rng.normal(0, 2); b["vy"] += rng.normal(0, 2)
                b["x"], b["y"] = (b["x"] + b["vx"]) % W, (b["y"] + b["vy"]) % H
            else:
                b["x"] += b["vx"]; b["y"] += b["vy"] + 0.8 * np.sin(0.2 * f + b["ph"]) * (b["kind"] == "b")
        slugs = [b for b in bubbles if b["kind"] == "slug"]  # small bubbles swallowed by a slug vanish
        bubbles[:] = [b for b in bubbles if b["x"] < W + 120 and not (b["kind"] == "b" and any(
            ((b["x"] - s["x"]) / s["sa"]) ** 2 + ((b["y"] - s["y"]) / s["sb"]) ** 2 < 1.3 for s in slugs))]
        if f < 0:
            continue
        if drop_every and f % drop_every == 0:
            continue
        gain = 1.0 + (gain_end - 1.0) * f / n
        frames.append(_render(bubbles, rng, noise, gain))
        idx.append(f)
        for b in bubbles:
            full = b["x"] - b["sa"] >= 1 and b["x"] + b["sa"] <= W - 1 and b["y"] - b["sb"] >= 1 and b["y"] + b["sb"] <= H - 1
            gt.append((f, b["id"], b["x"], b["y"], 2 * np.sqrt(b["sa"] * b["sb"]), full, b["vx"]))
    return frames, idx, gt
