"""Self-check for flow.py: python test_flow.py"""
import numpy as np

import flow

FPS, K = 10.0, 0.1  # 10 fps, 0.1 mm per analysis px


def det(y, d=10.0, x=50.0, vy=-100.0, tid=1, major=None, minor=None, angle=0.0, area=None):
    major, minor = major or d, minor or d
    return dict(id=tid, x=x, y=y, d=d, vx=0.0, vy=vy, edge=False, confirmed=True, major=major, minor=minor, angle=angle,
                area=area if area is not None else np.pi / 4 * major * minor)


def one_bubble(y0=100, step=-10, n=12, **kw):
    return [[det(y0 + step * i, **kw)] for i in range(n)]


def close(a, b, tol=1e-9):
    assert abs(a - b) <= tol * max(1.0, abs(b)), (a, b)


# 1) sphere / round ellipsoid D=1 mm: V = pi/6 * D^3 = 4/3*pi*0.5^3, counted once
want = 4 / 3 * np.pi * 0.5 ** 3
for model in ("sphere", "ellipsoid"):
    r = flow.compute(one_bubble(), FPS, K, line_y=75.0, model=model, direction="any")
    assert r["n_cross"] == 1 and r["physical"]
    close(r["total_mm3"], want)
    assert 0.2 < r["events"][0][0] < 0.3
    b = r["bubbles"][0]
    close(b["d_mm"], 1.0), close(b["speed_mm_s"], 10.0)

# 2) a lone bubble keeps flow>0 only `win` s: NOT a leak; flow value = V/1e6 L per s *60
r = flow.compute(one_bubble(), FPS, K, line_y=75.0, direction="any")
assert r["flow"].max() > 0 and not r["alert"].any()
close(r["flow"].max(), want / 1e6 * 60, 1e-12)

# 3) ellipsoid: projected 4x2 mm (major along x) vs the 4 mm sphere; and rotated 90 degrees
big = lambda **kw: one_bubble(d=np.sqrt(40 * 20), major=40, minor=20, **kw)  # px; area-equivalent d
e_h = flow.compute(big(angle=0.0), FPS, K, line_y=75.0, direction="any")        # Dh=4, Dv=2 mm
e_v = flow.compute(big(angle=90.0), FPS, K, line_y=75.0, direction="any")       # Dh=2, Dv=4 mm
sph = flow.compute(big(angle=0.0), FPS, K, line_y=75.0, direction="any", model="sphere")
close(e_h["total_mm3"], np.pi / 6 * 4 ** 2 * 2, 1e-9)    # 16.755 mm3
close(e_v["total_mm3"], np.pi / 6 * 2 ** 2 * 4, 1e-9)    # 8.378 mm3
assert e_h["total_mm3"] > e_v["total_mm3"]
close(sph["total_mm3"], np.pi / 6 * (np.sqrt(800) * 0.1) ** 3, 1e-9)   # equivalent-diameter sphere
four_mm_sphere = float(flow.sphere_volume_mm3(4.0))
assert e_h["total_mm3"] < four_mm_sphere and e_v["total_mm3"] < four_mm_sphere
assert abs(flow.obs_volume_mm3(big(angle=0.0)[0][0], K) - e_h["total_mm3"]) < 1e-9

# 4) oscillating around the line still counts once
wob = [[det(75 + (5 if i % 2 else -5))] for i in range(10)]
assert flow.compute(wob, FPS, K, line_y=75.0, direction="any")["n_cross"] == 1

# 5) a bubble every 0.5 s for 6 s -> continuous flow -> alarm only after >= 2 s; direction auto = up
dets = [[] for _ in range(80)]
for b in range(12):
    for i in range(12):
        f = 5 * b + i
        if f < 80:
            dets[f].append(det(100 - 10 * i, tid=b + 1))
r = flow.compute(dets, FPS, K, line_y=75.0)
assert r["quality"]["direction"] == "up", r["quality"]
assert r["n_cross"] >= 10 and r["alert"].any() and r["intervals"]
assert r["t"][np.argmax(r["alert"])] >= 2.0, "alarm must wait >= 2 s of continuous flow"

# 6) pixel-only (no calibration): crossings ARE counted, but no volume / flow / alarm
r = flow.compute(one_bubble(), FPS, None, line_y=75.0, direction="any")
assert r["n_cross"] == 1 and not r["physical"]
assert r["bubbles"][0]["vol_mm3"] is None and r["total_mm3"] == 0 and not r["flow"].any() and not r["alert"].any()
assert r["bubbles"][0]["crossed"] and r["bubbles"][0]["d_px"] > 0
r = flow.compute(one_bubble(), FPS, K, line_y=None)
assert r["n_cross"] == 0 and not r["alert"].any()

# 7) direction: up / down / auto / not enough evidence
up_ = lambda tid, y0=100, step=-10: [(y0 + step * i, tid) for i in range(8)]


def many(spec):
    ds = [[] for _ in range(8)]
    for tid, step in spec:
        for i in range(8):
            ds[i].append(det(100 + step * i, vy=step * FPS, tid=tid, x=20.0 * tid))
    return ds


rise = many([(1, -10), (2, -10), (3, -10), (4, -10)])
assert flow.compute(rise, FPS, K, 85.0, direction="up")["n_cross"] == 4
assert flow.compute(rise, FPS, K, 85.0, direction="down")["n_cross"] == 0
assert flow.compute(rise, FPS, K, 85.0, direction="auto")["quality"]["direction"] == "up"
fall = many([(1, 10), (2, 10), (3, 10)])
assert flow.compute(fall, FPS, K, 115.0)["quality"]["direction"] == "down"
mixed = many([(1, -10), (2, -10), (3, 10), (4, 10)])
q = flow.compute(mixed, FPS, K, 100.0)["quality"]
assert q["direction"] == "any" and "chiều" in q["direction_note"]
few = flow.compute(many([(1, -10)]), FPS, K, 85.0)["quality"]
assert few["direction"] == "any" and "Không đủ" in few["direction_note"]

# 8) minimum size: 0.4 mm bubble is listed but not counted in the flow; 0.6 mm is
small = flow.compute(one_bubble(d=4.0), FPS, K, line_y=75.0, direction="any")
assert small["n_cross"] == 0 and small["total_mm3"] == 0 and small["n_filtered_small"] == 1 and len(small["bubbles"]) == 1
assert flow.compute(one_bubble(d=6.0), FPS, K, line_y=75.0, direction="any")["n_cross"] == 1
assert flow.compute(one_bubble(d=4.0), FPS, K, line_y=75.0, direction="any", min_d_mm=0.3)["n_cross"] == 1

# 9) suspicious track: area jumps 3x between consecutive observations -> flagged, volume kept and reported
sus = one_bubble()
for row in sus[6:]:
    row[0]["area"] *= 3
r = flow.compute(sus, FPS, K, line_y=75.0, direction="any")
assert r["bubbles"][0]["suspicious"] and r["quality"]["n_suspicious"] == 1
assert r["total_mm3"] > 0 and abs(r["quality"]["suspicious_volume_frac"] - 1.0) < 1e-9
assert not flow.compute(one_bubble(), FPS, K, line_y=75.0, direction="any")["bubbles"][0]["suspicious"]

# 10) fast motion: moving 30 px/frame with a 10 px bubble (> one diameter per frame) is flagged, using the true frame gap
fastb = [[det(300 - 30 * i)] for i in range(6)]
assert flow.compute(fastb, FPS, K, line_y=200.0, direction="any")["bubbles"][0]["fast"]
gap = [[det(300 - 30 * i)] if i % 2 == 0 else [] for i in range(12)]   # 30 px per frame, observed every 2nd frame
assert flow.compute(gap, FPS, K, line_y=200.0, direction="any", max_gap=5)["bubbles"][0]["fast"]
slow = [[det(300 - 5 * i)] for i in range(6)]
assert not flow.compute(slow, FPS, K, line_y=200.0, direction="any")["bubbles"][0]["fast"]

# 11) uncertainty range (assumption-based): +-1 px on dimensions, +-1 px on a 200 px calibration line
r = flow.compute(one_bubble(), FPS, K, line_y=75.0, direction="any", model="sphere", cal_len_px=200.0)
lo = np.pi / 6 * (1.0 - 0.1) ** 3 * (1 - 1 / 200) ** 3
hi = np.pi / 6 * (1.0 + 0.1) ** 3 * (1 + 1 / 200) ** 3
b = r["bubbles"][0]
close(b["vol_lo_mm3"], lo), close(b["vol_hi_mm3"], hi)
assert b["vol_lo_mm3"] < b["vol_mm3"] < b["vol_hi_mm3"]
assert r["total_mL_lo"] < r["total_mL"] < r["total_mL_hi"] and r["mean_flow_lo"] < r["mean_flow"] < r["mean_flow_hi"]
re = flow.compute(big(angle=0.0), FPS, K, line_y=75.0, direction="any", cal_len_px=200.0)["bubbles"][0]
close(re["vol_lo_mm3"], np.pi / 6 * 3.9 ** 2 * 1.9 * (1 - 1 / 200) ** 3)   # propagated through BOTH dimensions and the scale
close(re["vol_hi_mm3"], np.pi / 6 * 4.1 ** 2 * 2.1 * (1 + 1 / 200) ** 3)

# 12) depth: 10 m of fresh water -> pressure factor ~1.97, volumes (and flow) scale with it
assert 1.96 < flow.pressure_factor(10.0) < 1.98 and flow.pressure_factor(0.0) == 1.0
d0 = flow.compute(one_bubble(), FPS, K, line_y=75.0, direction="any")
d10 = flow.compute(one_bubble(), FPS, K, line_y=75.0, direction="any", depth_m=10.0)
close(d10["total_mm3"] / d0["total_mm3"], flow.pressure_factor(10.0))
close(d10["total_measured_mL"], d0["total_mL"])
assert d10["params"]["depth_m"] == 10.0

# 13) hourly / daily projections come from the clip's mean flow
r = flow.compute(one_bubble(), FPS, K, line_y=75.0, direction="any")
close(r["per_hour_L"], r["mean_flow"] * 60), close(r["per_day_L"], r["mean_flow"] * 1440)
close(r["mean_flow"], r["total_mm3"] / 1e6 / (12 / FPS) * 60)

# 14) short tracks (<3 observations) ignored; downward-only filter on a rising bubble
assert flow.compute([[det(90)], [det(60)]], FPS, K, line_y=75.0, direction="any")["n_cross"] == 0
print("test_flow: all OK")
