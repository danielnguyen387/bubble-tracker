"""Gas flow from tracked bubbles: volume, counting-line crossings, flow (L/min), leak alarm, quality flags.

Pure functions (no GUI). Lengths: `k` = mm per ANALYSIS pixel (None = uncalibrated: pixels only). Time = frame / fps.

Volume model (one camera!)
  "ellipsoid" (default): rotationally symmetric about the VERTICAL axis, V = pi/6 * D_h^2 * D_v, where D_h / D_v are the
      horizontal / vertical extents of the detected equivalent ellipse (from major, minor, angle). Depth along the line of
      sight is NOT measured: it is assumed equal to D_h. This is an approximation, not the stereo accuracy of lab systems.
  "sphere": V = pi/6 * D^3 with D the area-equivalent diameter.
  Per bubble the MEDIAN of the valid measurements over its track is used.
A bubble (track ID) counts ONCE, when its centre first crosses the horizontal counting line.
Flow(t) = volume that crossed in the trailing `win` s / win, in L/min.
Leak alarm = flow > thr continuously for >= alert_s seconds (one bubble lasts only `win` s, so it cannot trigger it).
Optional depth: volumes are converted to surface (1 atm) with V_s = V * (P_atm + rho*g*h) / P_atm
  (ideal gas, constant temperature).
Uncertainty range: worst-case bounds under the ASSUMPTION of +-px_err px on every bubble dimension and on the calibration
  length. It is NOT a statistical confidence interval; refraction, depth of the bubble relative to the calibration plane,
  overlaps, tracking and segmentation bias are not included.
"""
import numpy as np

MM3_PER_L = 1e6
P_ATM, G = 101325.0, 9.80665
MODELS = ("ellipsoid", "sphere")


def sphere_volume_mm3(d_mm):
    return np.pi / 6.0 * np.asarray(d_mm) ** 3  # == 4/3 pi R^3


def ellipsoid_volume_mm3(dh_mm, dv_mm):
    return np.pi / 6.0 * np.asarray(dh_mm) ** 2 * np.asarray(dv_mm)


def pressure_factor(depth_m, rho=1000.0):
    """V_surface / V_depth = (P_atm + rho*g*h) / P_atm (ideal gas, constant temperature)."""
    return (P_ATM + rho * G * max(depth_m, 0.0)) / P_ATM


def proj_dims_px(major, minor, angle_deg):
    """Horizontal / vertical extent (px) of an ellipse with FULL axes major/minor, major axis at angle_deg from +x."""
    a, b, t = np.asarray(major) / 2.0, np.asarray(minor) / 2.0, np.radians(angle_deg)
    return 2 * np.hypot(a * np.cos(t), b * np.sin(t)), 2 * np.hypot(a * np.sin(t), b * np.cos(t))


def obs_volume_mm3(det, k, model="ellipsoid"):
    """Instantaneous volume (mm^3) of ONE detection (per-frame CSV)."""
    if not k:
        return None
    if model == "sphere":
        return float(sphere_volume_mm3(det["d"] * k))
    dh, dv = proj_dims_px(det.get("major", det["d"]), det.get("minor", det["d"]), det.get("angle", 0.0))
    return float(ellipsoid_volume_mm3(dh * k, dv * k))


def tracks_of(dets, min_hits=3):
    """-> {id: arrays} for tracks seen >= min_hits times, at least one confirmed observation."""
    raw = {}
    for i, ds in enumerate(dets):
        for d in ds:
            raw.setdefault(d["id"], []).append((i, d))
    out = {}
    for tid, obs in raw.items():
        if len(obs) < min_hits or not any(d["confirmed"] for _, d in obs):
            continue
        g = lambda key, alt=None: np.array([d.get(key, d[alt] if alt else 0.0) for _, d in obs], float)
        dh, dv = proj_dims_px(g("major", "d"), g("minor", "d"), g("angle"))
        out[tid] = dict(frames=np.array([i for i, _ in obs]), x=g("x"), y=g("y"), d_px=g("d"), dh_px=dh, dv_px=dv,
                        area=np.array([d.get("area", np.pi / 4 * d["d"] ** 2) for _, d in obs], float),
                        vx=g("vx"), vy=g("vy"), speed_px_s=np.hypot(g("vx"), g("vy")),
                        edge=np.array([d["edge"] for _, d in obs], bool), confirmed=np.array([d["confirmed"] for _, d in obs], bool))
    return out


def dominant_direction(tr, min_tracks=3, min_share=0.7):
    """Rise direction from the median vertical velocity (image +y is DOWN) of eligible tracks.
    -> (direction in {up, down, any}, human note)."""
    meds = [float(np.median(T["vy"][T["confirmed"]])) for T in tr.values() if T["confirmed"].sum() >= 5]
    meds = [m for m in meds if abs(m) > 1e-9]
    if len(meds) < min_tracks:
        return "any", f"Không đủ bọt (có {len(meds)}, cần {min_tracks}) để xác định hướng nổi: đếm cả hai chiều."
    up = sum(m < 0 for m in meds) / len(meds)
    if up >= min_share:
        return "up", f"Hướng nổi chủ đạo: lên ({up:.0%} track đi lên)."
    if 1 - up >= min_share:
        return "down", f"Hướng chủ đạo: xuống ({1 - up:.0%} track đi xuống)."
    return "any", f"Không có hướng chủ đạo rõ ràng ({up:.0%} đi lên): đếm cả hai chiều."


def _bounds(dh_mm, dv_mm, k, model, px_err, rel_k):
    """Worst-case volume (mm^3) bounds: every dimension +-px_err px, calibration scale +-rel_k."""
    e = px_err * k
    lo_s, hi_s = (1 - rel_k) ** 3, (1 + rel_k) ** 3
    if model == "sphere":
        return (float(sphere_volume_mm3(max(dh_mm - e, 0)) * lo_s), float(sphere_volume_mm3(dh_mm + e) * hi_s))
    return (float(ellipsoid_volume_mm3(max(dh_mm - e, 0), max(dv_mm - e, 0)) * lo_s),
            float(ellipsoid_volume_mm3(dh_mm + e, dv_mm + e) * hi_s))


def compute(dets, fps, k, line_y=None, model="ellipsoid", direction="auto", depth_m=0.0, rho=1000.0, min_d_mm=0.5,
            win=1.0, alert_s=2.0, thr=0.0, max_gap=5, px_err=1.0, cal_len_px=None, area_jump=2.0):
    """dets: list (per frame) of detections. k: mm per analysis px or None. line_y: counting line in analysis px.
    direction: auto | up | down | any. cal_len_px: length (analysis px) of the calibration line, for the scale error."""
    assert model in MODELS
    n = len(dets)
    t = np.arange(n) / fps
    tr = tracks_of(dets)
    dir_note = ""
    if direction == "auto":
        direction, dir_note = dominant_direction(tr)
    else:
        dir_note = f"Hướng đếm do người dùng chọn: {direction}."
    fac = pressure_factor(depth_m, rho)
    rel_k = (px_err / cal_len_px) if cal_len_px else 0.01  # unknown calibration length -> assume 1%
    bubbles, crossings = [], []
    for tid, T in sorted(tr.items()):
        ok = T["confirmed"] & ~T["edge"]
        sel = ok if ok.any() else T["confirmed"]
        d_px, dh_px, dv_px = (float(np.median(T[key][sel])) for key in ("d_px", "dh_px", "dv_px"))
        spd = float(np.median(T["speed_px_s"][T["confirmed"]]))
        fr = T["frames"]
        ratio = T["area"][1:] / np.maximum(T["area"][:-1], 1e-9)
        suspicious = bool(len(ratio) and ((ratio > area_jump) | (ratio < 1 / area_jump)).any())
        step = np.hypot(np.diff(T["x"]), np.diff(T["y"])) / np.maximum(np.diff(fr), 1)  # px per frame, true frame gap
        fast = bool(len(step) and np.median(step) > d_px)
        b = dict(id=tid, f0=int(fr[0]), f1=int(fr[-1]), frames=len(fr), d_px=d_px, dh_px=dh_px, dv_px=dv_px, speed_px_s=spd,
                 d_mm=None, dh_mm=None, dv_mm=None, speed_mm_s=None, vol_mm3=None, vol_surface_mm3=None, vol_lo_mm3=None,
                 vol_hi_mm3=None, too_small=False, suspicious=suspicious, fast=fast, counted=False, crossed=False,
                 t_cross=None, f_cross=None)
        if k:
            b["d_mm"], b["dh_mm"], b["dv_mm"], b["speed_mm_s"] = d_px * k, dh_px * k, dv_px * k, spd * k
            v = (sphere_volume_mm3(b["d_mm"]) if model == "sphere" else ellipsoid_volume_mm3(b["dh_mm"], b["dv_mm"]))
            b["vol_mm3"], b["vol_surface_mm3"] = float(v), float(v) * fac
            lo, hi = _bounds(b["d_mm"] if model == "sphere" else b["dh_mm"], b["dv_mm"], k, model, px_err, rel_k)
            b["vol_lo_mm3"], b["vol_hi_mm3"] = lo * fac, hi * fac
            b["too_small"] = b["d_mm"] < min_d_mm  # filters the flow only; the detection stays visible
        b["counted"] = not b["too_small"]
        if line_y is not None:
            y = T["y"]
            for j in range(len(fr) - 1):
                if fr[j + 1] - fr[j] > max_gap:
                    continue
                ya, yb = y[j] - line_y, y[j + 1] - line_y
                if ya == yb or ya * yb > 0:
                    continue
                if (direction == "up" and not yb < ya) or (direction == "down" and not yb > ya):
                    continue
                frac = ya / (ya - yb)
                b["crossed"], b["f_cross"] = True, int(fr[j + 1])
                b["t_cross"] = float((fr[j] + frac * (fr[j + 1] - fr[j])) / fps)
                if b["counted"]:
                    crossings.append((b["t_cross"], tid))
                break
        bubbles.append(b)
    crossings.sort()
    by_id = {b["id"]: b for b in bubbles}
    events = sorted((tc, by_id[tid]["vol_surface_mm3"], tid) for tc, tid in crossings if by_id[tid]["vol_surface_mm3"] is not None)
    flow = np.zeros(n)
    cum_mL = np.zeros(n)
    alert = np.zeros(n, bool)
    intervals = []
    if k and line_y is not None and n:
        et = np.array([e[0] for e in events]) if events else np.zeros(0)
        ev = np.array([e[1] for e in events]) if events else np.zeros(0)
        for i in range(n):
            sel = (et > t[i] - win) & (et <= t[i])
            flow[i] = ev[sel].sum() / MM3_PER_L / win * 60.0
            cum_mL[i] = ev[et <= t[i]].sum() / 1000.0
        run0 = None
        for i in range(n):
            if flow[i] > thr:
                run0 = t[i] if run0 is None else run0
                alert[i] = t[i] - run0 >= alert_s
            else:
                run0 = None
        i = 0
        while i < n:
            if alert[i]:
                j = i
                while j + 1 < n and alert[j + 1]:
                    j += 1
                intervals.append((float(t[i]), float(t[j])))
                i = j + 1
            else:
                i += 1
    cross_b = [by_id[tid] for _, tid in crossings]
    tot = float(sum(e[1] for e in events))
    tot_lo = float(sum(b["vol_lo_mm3"] for b in cross_b if b["vol_lo_mm3"] is not None))
    tot_hi = float(sum(b["vol_hi_mm3"] for b in cross_b if b["vol_hi_mm3"] is not None))
    flagged = float(sum(b["vol_surface_mm3"] for b in cross_b if b["suspicious"] and b["vol_surface_mm3"] is not None))
    dur = n / fps if n else 0.0
    to_flow = lambda mm3: (mm3 / MM3_PER_L / dur * 60.0) if dur else 0.0
    mean_flow = to_flow(tot)
    n_fast = sum(b["fast"] for b in bubbles)
    return dict(t=t, flow=flow, cum_mL=cum_mL, alert=alert, intervals=intervals, bubbles=bubbles, crossings=crossings,
                events=events, n_cross=len(crossings), physical=bool(k), n_filtered_small=sum(b["too_small"] for b in bubbles),
                total_mm3=tot, total_mL=tot / 1000.0, total_mL_lo=tot_lo / 1000.0, total_mL_hi=tot_hi / 1000.0,
                total_measured_mL=tot / fac / 1000.0, mean_flow=mean_flow, mean_flow_lo=to_flow(tot_lo), mean_flow_hi=to_flow(tot_hi),
                per_hour_L=mean_flow * 60.0, per_day_L=mean_flow * 1440.0, duration=dur,
                quality=dict(direction=direction, direction_note=dir_note, n_tracks=len(bubbles), n_suspicious=sum(b["suspicious"] for b in bubbles),
                             suspicious_volume_frac=(flagged / tot) if tot else 0.0, n_fast=n_fast,
                             fast_frac=(n_fast / len(bubbles)) if bubbles else 0.0, rel_scale_err=rel_k,
                             cal_len_known=bool(cal_len_px)),
                params=dict(model=model, direction=direction, depth_m=depth_m, rho=rho, pressure_factor=fac, min_d_mm=min_d_mm,
                            win=win, alert_s=alert_s, thr=thr, px_err=px_err, k_mm_per_px=k, line_y=line_y))
