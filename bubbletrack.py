"""Shared bubble detection + tracking + flow-regime core (used by offline and live modes).

Backlit/high-contrast footage assumed: bubbles differ from a static background.
Units: pixels and seconds unless mm_per_px is given.
"""
from collections import deque

import cv2
import numpy as np
from scipy.optimize import linear_sum_assignment


def _blob_stats(ys, xs):
    """Equivalent ellipse of a pixel set -> centre, area, equiv. diameter, full axes, angle(deg)."""
    area = len(xs)
    cx, cy = xs.mean(), ys.mean()
    if area < 3:
        d = float(np.sqrt(4 * area / np.pi))
        return dict(x=cx, y=cy, area=area, d=d, major=d, minor=d, angle=0.0)
    cov = np.cov(np.vstack([xs - cx, ys - cy]))
    w, v = np.linalg.eigh(cov)  # ascending
    major, minor = 4 * np.sqrt(max(w[1], 1e-6)), 4 * np.sqrt(max(w[0], 1e-6))
    angle = float(np.degrees(np.arctan2(v[1, 1], v[0, 1])))
    return dict(x=float(cx), y=float(cy), area=area, d=float(np.sqrt(4 * area / np.pi)),
                major=float(major), minor=float(minor), angle=angle)


class Detector:
    """Background-difference segmentation with distance-transform splitting of touching bubbles."""

    def __init__(self, min_area=20, split=True, bg_alpha=0.01, close=2, lo_ratio=0.5, grow_cap=8, merge=True):
        self.min_area, self.split, self.bg_alpha, self.close, self.lo_ratio, self.grow_cap = min_area, split, bg_alpha, close, lo_ratio, grow_cap
        self.merge = merge
        self.bg = None

    @staticmethod
    def gray(frame):
        g = frame if frame.ndim == 2 else cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        return cv2.GaussianBlur(g, (3, 3), 0).astype(np.float32)

    def fit(self, frames):
        """Median background from frames spread over time (moving bubbles drop out)."""
        self.bg = np.median(np.stack([self.gray(f) for f in frames]), axis=0)

    def _gain(self, g):
        """Global lighting drift: median bg ratio, iteratively ignoring pixels that are bubbles."""
        r = (g[::4, ::4] / np.maximum(self.bg[::4, ::4], 1.0)).ravel()
        gain = np.median(r)
        for _ in range(3):
            near = r[np.abs(r - gain) < 0.15]
            if len(near) < 0.1 * len(r):
                break
            gain = np.median(near)
        return float(np.clip(gain, 0.5, 2.0))

    def detect(self, frame):
        """-> (dets, filled_mask). Detections touching the border carry edge=True (partial)."""
        g = self.gray(frame)
        gain = self._gain(g)
        diff = np.abs(g - self.bg * gain)
        sigma = np.percentile(diff[::4, ::4], 25) / 0.3186  # robust to dense foreground (half-normal p25)
        hi = max(18.0, 6.0 * sigma)
        mask = (diff > hi).astype(np.uint8)
        if self.lo_ratio < 1.0:  # hysteresis: grow bright seeds out to the faint rim of transparent bubbles
            n_, lab_, st_, _ = cv2.connectedComponentsWithStats((diff > max(8.0, self.lo_ratio * hi)).astype(np.uint8))
            seeds = np.bincount(lab_[mask > 0], minlength=n_)
            keep = (seeds > 0) & (st_[:, cv2.CC_STAT_AREA] <= self.grow_cap * np.maximum(seeds, 1))  # cap: no leaking along faint streaks
            keep[0] = False
            mask = (keep[lab_] | (mask > 0)).astype(np.uint8)
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8), iterations=self.close)
        cnts, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        filled = np.zeros_like(mask)
        cv2.drawContours(filled, cnts, -1, 1, -1)
        filled = cv2.morphologyEx(filled, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
        dets, pix = [], []
        n, lab, st, _ = cv2.connectedComponentsWithStats(filled, connectivity=8)
        H, W = filled.shape
        for i in range(1, n):
            x0, y0, w, h, a = st[i]
            if a < self.min_area:
                continue
            sub = (lab[y0:y0 + h, x0:x0 + w] == i)
            for m in self._split(sub):
                ys, xs = np.nonzero(m)
                if len(xs) < self.min_area:
                    continue
                s = _blob_stats(ys + y0, xs + x0)
                s["edge"] = bool(x0 <= 0 or y0 <= 0 or x0 + w >= W or y0 + h >= H)
                dets.append(s)
                pix.append((ys + y0, xs + x0))
        if self.merge and 1 < len(dets) <= 40:  # dense scenes: skip (O(n^2), and per-bubble tracking is moot there)
            dets = self._merge(dets, pix, W)
        # update background only where no bubble, after gain correction
        free = (cv2.dilate(filled, np.ones((7, 7), np.uint8)) == 0)
        self.bg[free] += self.bg_alpha * (g[free] / gain - self.bg[free])
        return dets, filled

    def _merge(self, dets, pix, width):
        """Re-join fragments of ONE transparent bubble (bright top + faint crescent below): near, clearly smaller
        part, and the convex hull of the union stays round and not much bigger than the larger part.
        Only for bubbles small vs the frame (a slug must never swallow neighbouring bubbles)."""
        items = [[d, p, (p[1].min(), p[1].max(), p[0].min(), p[0].max())] for d, p in zip(dets, pix)]
        changed = True
        while changed:
            changed = False
            for i in range(len(items)):
                for j in range(i + 1, len(items)):
                    (da, pa, ba), (db, pb, bb) = items[i], items[j]
                    big, small = (da, db) if da["area"] >= db["area"] else (db, da)
                    if small["area"] > 0.6 * big["area"] or big["d"] > 0.15 * width:
                        continue
                    gap = np.hypot(max(0, ba[0] - bb[1], bb[0] - ba[1]), max(0, ba[2] - bb[3], bb[2] - ba[3]))
                    if gap > 0.25 * big["d"]:
                        continue
                    ys, xs = np.concatenate([pa[0], pb[0]]), np.concatenate([pa[1], pb[1]])
                    hull = cv2.convexHull(np.column_stack([xs, ys]).astype(np.int32))
                    x0, y0 = xs.min(), ys.min()
                    m = np.zeros((ys.max() - y0 + 1, xs.max() - x0 + 1), np.uint8)
                    cv2.fillPoly(m, [hull - [x0, y0]], 1)
                    hy, hx = np.nonzero(m)
                    s = _blob_stats(hy + y0, hx + x0)
                    if s["major"] / max(s["minor"], 1e-6) > 1.7 or s["d"] > 1.7 * big["d"]:
                        continue
                    s["edge"] = da["edge"] or db["edge"]
                    p = (hy + y0, hx + x0)
                    items[i] = [s, p, (p[1].min(), p[1].max(), p[0].min(), p[0].max())]
                    items.pop(j)
                    changed = True
                    break
                if changed:
                    break
        return [it[0] for it in items]
    def _split(self, sub):
        if not self.split:
            return [sub]
        h, w = sub.shape
        pad = np.zeros((h + 2, w + 2), np.uint8)
        pad[1:-1, 1:-1] = sub
        dist = cv2.distanceTransform(pad, cv2.DIST_L2, 3)
        dmax = dist.max()
        ys, xs = np.nonzero(sub)
        st = _blob_stats(ys, xs)
        if dmax < 4 or st["major"] / max(st["minor"], 1e-6) > 2.5:  # tiny or elongated (slug): keep whole
            return [sub]
        k, peaks = cv2.connectedComponents((dist >= 0.75 * dmax).astype(np.uint8))
        if k < 3:
            return [sub]
        markers = np.where(pad > 0, 0, 1).astype(np.int32)
        markers[peaks > 0] = peaks[peaks > 0] + 1
        cv2.watershed(cv2.cvtColor((pad * 255).astype(np.uint8), cv2.COLOR_GRAY2BGR), markers)
        parts = [(markers[1:-1, 1:-1] == j + 1) & sub for j in range(1, k)]
        areas = [p.sum() for p in parts]
        return parts if min(areas) >= 0.2 * sum(areas) else [sub]  # reject sliver splits


class Tracker:
    """Constant-velocity Hungarian tracker; timestamp-aware so dropped frames don't break it."""

    def __init__(self, max_missed=8, min_hits=3, max_dt=1.0):
        self.tracks, self.next_id = [], 1
        self.max_missed, self.min_hits, self.max_dt = max_missed, min_hits, max_dt
        self.t = None

    def update(self, dets, t):
        if self.t is not None and (t - self.t > self.max_dt or t < self.t):  # stream gap -> start over
            self.tracks = []
        dt_all = 0.0 if self.t is None else t - self.t
        self.t = t
        for tr in self.tracks:
            tr["px"], tr["py"] = tr["x"] + tr["vx"] * dt_all, tr["y"] + tr["vy"] * dt_all
        T, D = len(self.tracks), len(dets)
        matched = {}
        if T and D:
            cost = np.full((T, D), 1e9)
            for i, tr in enumerate(self.tracks):
                for j, d in enumerate(dets):
                    dist = np.hypot(tr["px"] - d["x"], tr["py"] - d["y"])
                    gate = 30 + 0.5 * max(tr["d"], d["d"]) + 0.2 * np.hypot(tr["vx"], tr["vy"]) * dt_all
                    if dist <= gate:
                        cost[i, j] = dist + 1.5 * abs(tr["d"] - d["d"])
            for i, j in zip(*linear_sum_assignment(cost)):
                if cost[i, j] < 1e9:
                    matched[j] = i
        used = set(matched.values())
        for j, i in matched.items():
            tr, d = self.tracks[i], dets[j]
            if dt_all > 0:
                vx, vy = (d["x"] - tr["x"]) / dt_all, (d["y"] - tr["y"]) / dt_all
                a = 1.0 if tr["hits"] == 1 else 0.4
                tr["vx"], tr["vy"] = (1 - a) * tr["vx"] + a * vx, (1 - a) * tr["vy"] + a * vy
            tr.update(x=d["x"], y=d["y"], d=0.7 * tr["d"] + 0.3 * d["d"], hits=tr["hits"] + 1, missed=0)
        for i, tr in enumerate(self.tracks):
            if i not in used:  # coast on prediction
                tr.update(x=tr["px"], y=tr["py"], missed=tr["missed"] + 1)
        for j, d in enumerate(dets):
            if j not in matched:
                self.tracks.append(dict(id=self.next_id, x=d["x"], y=d["y"], px=d["x"], py=d["y"],
                                        vx=0.0, vy=0.0, d=d["d"], hits=1, missed=0))
                matched[j] = len(self.tracks) - 1
                self.next_id += 1
        out = []
        for j, d in enumerate(dets):
            tr = self.tracks[matched[j]]
            out.append({**d, "id": tr["id"], "confirmed": tr["hits"] >= self.min_hits,
                        "vx": tr["vx"], "vy": tr["vy"]})
        self.tracks = [tr for tr in self.tracks if tr["missed"] <= self.max_missed]
        return out


class RegimeClassifier:
    """Rule-based bubbly / slug / churn on a sliding window. Thresholds are heuristic:
    calibrate on labelled target footage before trusting (see README)."""

    def __init__(self, window_s=2.0, churn_vf=0.30, slug_len=0.25):
        self.window_s, self.churn_vf, self.slug_len = window_s, churn_vf, slug_len
        self.buf = deque()  # (t, void_fraction, longest_elongated_ratio)

    def update(self, t, vf, dets, width):
        L = max([d["major"] for d in dets if d["major"] / max(d["minor"], 1) > 1.8 and d["minor"] > 0.08 * width] or [0]) / width  # thick + long: not a thin streak
        self.buf.append((t, vf, L))
        while self.buf and t - self.buf[0][0] > self.window_s:
            self.buf.popleft()
        if len(self.buf) < 3:
            return "unknown"
        vfm = np.mean([b[1] for b in self.buf])
        if vfm > self.churn_vf:
            return "churn"
        if np.mean([b[2] > self.slug_len for b in self.buf]) >= 0.4:  # a real slug stays in view; a merged bubble pair does not
            return "slug"
        return "bubbly"


class Pipeline:
    def __init__(self, mm_per_px=None, warmup=60, close=2, lo_ratio=0.5, grow_cap=8):
        self.det, self.trk, self.cls = Detector(close=close, lo_ratio=lo_ratio, grow_cap=grow_cap), Tracker(), RegimeClassifier()
        self.mm, self.warmup, self._buf, self.fitted = mm_per_px, warmup, [], False

    def fit(self, frames):
        self.det.fit(frames)
        self.fitted = True

    def process(self, frame, t):
        if not self.fitted:  # live mode: learn background from first frames
            self._buf.append(frame)
            if len(self._buf) >= self.warmup:
                self.fit(self._buf[::2])
                self._buf = []
            return dict(t=t, dets=[], vf=0.0, regime="unknown", status=f"warming up {len(self._buf)}/{self.warmup}")
        dets, mask = self.det.detect(frame)
        tracked = self.trk.update(dets, t)
        vf = float(mask.mean())
        regime = self.cls.update(t, vf, dets, frame.shape[1])
        if self.mm:
            for d in tracked:
                d["d_mm"], d["speed_mm_s"] = d["d"] * self.mm, np.hypot(d["vx"], d["vy"]) * self.mm
        return dict(t=t, dets=tracked, vf=vf, regime=regime, status="ok")
