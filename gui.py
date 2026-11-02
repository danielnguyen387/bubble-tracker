"""Bubble Tracker: wizard 4 bước (Video -> Thước -> Vạch đếm -> Kết quả).   Chạy:  python gui.py [video]
Mọi công cụ chi tiết nằm trong nút "⚙ Nâng cao". Logic đo nằm ở flow.py; thành phần giao diện ở uikit.py."""
import csv
import datetime
import json
import os
import queue
import subprocess
import sys
import threading
import time
import tkinter as tk
from collections import Counter, defaultdict
from tkinter import filedialog, font as tkfont, messagebox, simpledialog, ttk

import cv2
import numpy as np
from PIL import Image, ImageTk

import flow
from bubbletrack import Pipeline
from run import auto_roi_top, box_half, crop_frame, load_video
from uikit import (ACC, ACC_BG, BAD, BAD_BG, BG, CARD, CARD2, F, FG, LINE, MUTED, OK, OK_BG, PANEL, STAGE, WARN, WARN_BG, Btn,
                   HelpWindow, Meter, ScrollFrame, Scrub, StepChip, Tip, load_settings, rrect, save_settings)

try:
    from tkinterdnd2 import DND_FILES, TkinterDnD
    Base = TkinterDnD.Tk
except Exception:  # drag & drop optional
    DND_FILES, Base = None, tk.Tk

HERE = os.path.dirname(os.path.abspath(__file__))
SETTINGS = os.path.join(HERE, "settings.json")
REG = {"bubbly": ("Bubbly · bóng nhỏ rời rạc", OK), "slug": ("Slug · bóng dài", WARN),
       "churn": ("Churn · hỗn loạn / dày đặc", BAD), "unknown": ("Đang khởi động…", MUTED)}
YEL, TRAIL, CYAN, ORANGE = (0, 255, 255), (255, 200, 60), (255, 211, 34), (0, 140, 255)  # BGR
HELP_SEL = "Di chuột / bấm vào bóng để xem số đo.\nKéo chuột trên video để đo bằng thước.\nChuột phải: xóa."
STEPS = [(1, "Video"), (2, "Thước"), (3, "Vạch đếm"), (4, "Kết quả")]
fnum = lambda v: "0" if v == 0 else f"{v:.4g}"


class App(Base):
    def __init__(self, video=None, settings_path=SETTINGS, show_help=True):
        super().__init__()
        self.title("Bubble Tracker")
        self.geometry("1400x940")
        self.minsize(1180, 780)
        self.configure(bg=BG)
        self.settings_path = settings_path
        self.settings = load_settings(settings_path)
        self.q, self.stop, self.worker = queue.Queue(maxsize=3), threading.Event(), None
        self.video, self.opts, self.sc = None, {"scale": 0.0, "close": 2, "mm": None}, 1.0
        self.ready, self.busy, self.playing, self.cur, self.n, self.speed, self.tick_id = False, False, False, 0, 0, 1.0, None
        self.frames, self.dets, self.vf, self.reg, self.trk, self.fps = [], [], [], [], {}, 30.0
        self.raw, self.raw_key, self.roi, self.roi_user, self.roi_mode = None, None, (0, 0, 1, 1), None, False
        self.sel, self.hover, self.ruler, self.geom, self._press, self._drag, self._moved = None, None, None, (0, 0, 1.0), None, None, False
        self.label_mode, self.hist, self.reghist = "compact", [], []
        self.line_frac, self.flow, self.mode, self._cal, self.cross_f = None, None, None, None, {}
        self.step, self.step_max, self._resume = 1, 1, 2
        self.calib_state, self.cal_len_orig, self.adv_on = "none", None, False
        self.model, self.dir_mode = "ellipsoid", "auto"
        self._style()
        self._build()
        if DND_FILES:
            for w in (self, self.canvas):
                w.drop_target_register(DND_FILES)
                w.dnd_bind("<<Drop>>", lambda e: self.set_video(self.tk.splitlist(e.data)[0]))
        self.after(30, self.poll)
        self.bind("<Configure>", self.on_resize)
        self.bind_all("<space>", lambda e: self.key(self.toggle))
        self.bind_all("<Left>", lambda e: self.key(lambda: self.step_frame(-1)))
        self.bind_all("<Right>", lambda e: self.key(lambda: self.step_frame(1)))
        self.go_step(1)
        if show_help and not self.settings["help_dismissed"]:
            self.after(500, self.open_help)
        if video:
            self.after(300, lambda: self.set_video(video))

    # ================================================================ layout
    def _style(self):
        s = ttk.Style(self)
        s.theme_use("clam")
        s.configure("Treeview", background=CARD, fieldbackground=CARD, foreground=FG, rowheight=28, borderwidth=0, font=(F, 10),
                    bordercolor=CARD, lightcolor=CARD, darkcolor=CARD)
        s.configure("Treeview.Heading", background=CARD2, foreground=MUTED, borderwidth=0, font=(F, 9, "bold"), relief="flat")
        s.map("Treeview", background=[("selected", LINE)])
        s.configure("TEntry", fieldbackground=CARD, foreground=FG, insertcolor=FG, bordercolor=LINE, lightcolor=LINE, darkcolor=LINE,
                    padding=4)

    def card(self, parent, label, big=14, tip=None, accent=ACC, wrap=295):
        """Bordered card with a coloured accent strip: small caption, big value, muted detail line."""
        c = tk.Frame(parent, bg=CARD, highlightthickness=1, highlightbackground=LINE)
        tk.Frame(c, bg=accent, width=4).pack(side="left", fill="y")
        body = tk.Frame(c, bg=CARD)
        body.pack(side="left", fill="both", expand=True)
        tk.Label(body, text=label, bg=CARD, fg=MUTED, font=(F, 8, "bold")).pack(anchor="w", padx=12, pady=(8, 0))
        v = tk.Label(body, text="—", bg=CARD, fg=FG, font=(F, big, "bold"), justify="left", anchor="w")
        v.pack(anchor="w", padx=12, pady=(0, 2))
        sub = tk.Label(body, text="", bg=CARD, fg=MUTED, font=(F, 9), justify="left", anchor="w", wraplength=wrap)
        sub.pack(anchor="w", padx=12, pady=(0, 8))
        if tip:
            for w in (c, body):
                Tip(w, tip)
        return c, v, sub

    def _build(self):
        # ---------- header: title, step bar, global buttons
        head = tk.Frame(self, bg=BG)
        head.pack(fill="x", padx=22, pady=(14, 10))
        logo = tk.Canvas(head, bg=BG, width=40, height=40, highlightthickness=0)  # three rising bubbles
        logo.pack(side="left")
        rrect(logo, 1, 1, 39, 39, 12, fill=ACC_BG, outline=LINE)
        for cx, cy, r in ((15, 27, 6), (26, 18, 5), (17, 11, 3)):
            logo.create_oval(cx - r, cy - r, cx + r, cy + r, outline=ACC, width=2)
        titles = tk.Frame(head, bg=BG)
        titles.pack(side="left", padx=(10, 22))
        tk.Label(titles, text="Bubble Tracker", bg=BG, fg=FG, font=(F, 15, "bold")).pack(anchor="w")
        tk.Label(titles, text="Đo lưu lượng khí rò rỉ từ video", bg=BG, fg=MUTED, font=(F, 9)).pack(anchor="w")
        self.step_btns = {}
        for n, name in STEPS:
            if n > 1:
                tk.Frame(head, bg=LINE, width=18, height=2).pack(side="left")
            b = StepChip(head, n, name, lambda n=n: self.go_step(n))
            b.pack(side="left")
            self.step_btns[n] = b
        self.btn_add = Btn(head, "＋  Thêm video", self.pick, primary=True)
        self.btn_add.pack(side="right")
        self.btn_help = Btn(head, "?  Hướng dẫn", self.open_help)
        self.btn_help.pack(side="right", padx=(0, 8))
        self.btn_adv = Btn(head, "⚙  Nâng cao", self.toggle_adv)
        self.btn_adv.pack(side="right", padx=(0, 8))
        self.fname = tk.Label(self, text="")  # filename lives in the video HUD / window title; kept as an attribute for compatibility
        Tip(self.btn_adv, "Hiện thêm các công cụ chi tiết: nhãn, vùng đo, mô hình thể tích, độ sâu, bảng bóng…")
        tk.Frame(self, bg=LINE, height=1).pack(fill="x")

        body = tk.Frame(self, bg=BG)
        body.pack(fill="both", expand=True, padx=22, pady=(14, 0))
        self.sidebar = ScrollFrame(body, width=400, bg=BG)
        self.sidebar.pack(side="right", fill="y", padx=(18, 0))
        self.sidebar.pack_propagate(False)
        side = self.sidebar.inner
        left = tk.Frame(body, bg=BG)
        left.pack(side="left", fill="both", expand=True)

        # ---------- left: video stage, playback, chart
        stage = tk.Frame(left, bg=STAGE, highlightthickness=1, highlightbackground=LINE)
        stage.pack(fill="both", expand=True)
        self.canvas = tk.Canvas(stage, bg=STAGE, highlightthickness=0, cursor="crosshair")
        self.canvas.pack(fill="both", expand=True)
        for ev, fn in (("<ButtonPress-1>", self.m_press), ("<B1-Motion>", self.m_move), ("<ButtonRelease-1>", self.m_release),
                       ("<Motion>", self.m_hover)):
            self.canvas.bind(ev, fn)
        self.canvas.bind("<Leave>", lambda e: self.set_hover(None))
        self.canvas.bind("<Button-3>", lambda e: self.clear_marks())

        ctl = tk.Frame(left, bg=PANEL, highlightthickness=1, highlightbackground=LINE)
        ctl.pack(fill="x", pady=(10, 0))
        self.b_play = Btn(ctl, "▶  Phát", self.toggle, small=True, primary=True)
        self.b_play.pack(side="left", padx=(10, 0), pady=8)
        Tip(self.b_play, "Phát / dừng video (phím Space). Kéo thanh trượt để chọn khung hình.")
        self.slider = Scrub(ctl, command=self.on_slide)
        self.slider.pack(side="left", fill="x", expand=True, padx=10)
        self.pos_lbl = tk.Label(ctl, text="0 / 0", bg=PANEL, fg=MUTED, font=("Consolas", 10), width=11)
        self.pos_lbl.pack(side="left", padx=(0, 10))
        self.adv_left = tk.Frame(left, bg=BG)  # advanced rows under the video (hidden by default)
        self.ctl_adv = tk.Frame(self.adv_left, bg=PANEL)  # advanced playback controls, first advanced row
        self.ctl_adv.pack(fill="x", pady=(6, 0))
        tk.Label(self.ctl_adv, text="Phát lại", bg=PANEL, fg=MUTED, font=(F, 9, "bold")).pack(side="left", padx=(10, 6), pady=6)
        self.b_first = Btn(self.ctl_adv, "⏮", lambda: self.seek(0), small=True)
        self.b_prev = Btn(self.ctl_adv, "◀", lambda: self.step_frame(-1), small=True)
        self.b_next = Btn(self.ctl_adv, "▶", lambda: self.step_frame(1), small=True)
        for b in (self.b_first, self.b_prev, self.b_next):
            b.pack(side="left", padx=2)
        self.sp_btns = {}
        for v, t in [(0.25, "0.25×"), (0.5, "0.5×"), (1.0, "1×"), (2.0, "2×")]:
            b = Btn(self.ctl_adv, t, lambda v=v: self.set_speed(v), small=True)
            b.pack(side="left", padx=2)
            self.sp_btns[v] = b
        self.loop = tk.BooleanVar(value=True)
        tk.Checkbutton(self.ctl_adv, text="Lặp", variable=self.loop, bg=PANEL, fg=FG, selectcolor=CARD, activebackground=PANEL,
                       activeforeground=FG, highlightthickness=0, font=(F, 10)).pack(side="left", padx=(8, 4))
        self.set_speed(1.0)

        ctl2 = tk.Frame(self.adv_left, bg=PANEL)
        ctl2.pack(fill="x", pady=(6, 0))
        tk.Label(ctl2, text="Nhãn", bg=PANEL, fg=MUTED, font=(F, 9, "bold")).pack(side="left", padx=(10, 6), pady=6)
        self.lm_btns = {}
        for m, t in [("compact", "Gọn"), ("full", "Đầy đủ"), ("hidden", "Ẩn")]:
            b = Btn(ctl2, t, lambda m=m: self.set_label_mode(m), small=True)
            b.pack(side="left", padx=2)
            self.lm_btns[m] = b
        self.set_label_mode("compact")
        tk.Label(ctl2, text="   Vùng đo", bg=PANEL, fg=MUTED, font=(F, 9, "bold")).pack(side="left", padx=(14, 6))
        self.b_roi = Btn(ctl2, "▭ Chọn vùng", self.toggle_roi, small=True)
        self.b_roi.pack(side="left", padx=2)
        self.b_auto = Btn(ctl2, "↺ Tự động", self.auto_roi, small=True)
        self.b_auto.pack(side="left", padx=2)
        self.roi_lbl = tk.Label(ctl2, text="", bg=PANEL, fg=MUTED, font=(F, 9))
        self.roi_lbl.pack(side="left", padx=10)
        ctl3 = tk.Frame(self.adv_left, bg=PANEL)
        ctl3.pack(fill="x", pady=(6, 0))
        tk.Label(ctl3, text="Lưu lượng", bg=PANEL, fg=MUTED, font=(F, 9, "bold")).pack(side="left", padx=(10, 6), pady=6)
        self.b_cal = Btn(ctl3, "📏 Calib mm/px", lambda: self.activate_mode("calib"), small=True)
        self.b_cal.pack(side="left", padx=2)
        self.b_line = Btn(ctl3, "━ Vạch đếm", lambda: self.activate_mode("line"), small=True)
        self.b_line.pack(side="left", padx=2)
        self.b_noline = Btn(ctl3, "✕ Xóa vạch", self.clear_line, small=True)
        self.b_noline.pack(side="left", padx=2)
        self.cal_lbl = tk.Label(ctl3, text="chưa calib", bg=PANEL, fg=MUTED, font=(F, 9))
        self.cal_lbl.pack(side="left", padx=10)

        self.tl = tk.Canvas(left, bg=PANEL, height=96, highlightthickness=1, highlightbackground=LINE)
        self.tl.pack(fill="x", pady=(10, 0))
        self.tl.bind("<Button-1>", lambda e: self.ready and self.seek(int((e.x - 10) / max(self.tl.winfo_width() - 20, 1) * (self.n - 1))))

        # ---------- right: wizard panel, results, advanced
        self.step_box = tk.Frame(side, bg=CARD, highlightthickness=1, highlightbackground=LINE)
        self.step_box.pack(fill="x", padx=2, pady=(0, 10))
        tk.Frame(self.step_box, bg=ACC, height=3).pack(fill="x")
        self.step_kicker = tk.Label(self.step_box, text="", bg=CARD, fg=ACC, font=(F, 8, "bold"), anchor="w")
        self.step_kicker.pack(fill="x", padx=16, pady=(12, 0))
        self.step_title = tk.Label(self.step_box, text="", bg=CARD, fg=FG, font=(F, 15, "bold"), anchor="w")
        self.step_title.pack(fill="x", padx=16, pady=(0, 4))
        self.step_text = tk.Label(self.step_box, text="", bg=CARD, fg="#c3cee6", font=(F, 10), anchor="w", justify="left", wraplength=330)
        self.step_text.pack(fill="x", padx=16)
        self.step_info = tk.Label(self.step_box, text="", bg=CARD2, fg=FG, font=(F, 9), anchor="w", justify="left", wraplength=316,
                                  padx=10, pady=7)
        self.step_actions = tk.Frame(self.step_box, bg=CARD)
        self.step_actions.pack(fill="x", padx=16, pady=(10, 14))

        self.note = tk.Label(side, text="", bg=BG, fg=WARN, font=(F, 9), wraplength=340, justify="left", anchor="w")
        self.note.pack(fill="x", padx=4, pady=2)

        self.res_holder = tk.Frame(side, bg=BG)
        self.res_holder.pack(fill="x")
        self.res_box = tk.Frame(self.res_holder, bg=BG)
        self.alert = tk.Label(self.res_box, text="", bg=CARD, fg=MUTED, font=(F, 15, "bold"), pady=14, highlightthickness=1,
                              highlightbackground=LINE)
        self.alert.pack(fill="x", padx=2, pady=(0, 8))
        Tip(self.alert, "Cảnh báo rò rỉ: lưu lượng khí > 0 liên tục từ 2 giây trở lên.")
        c, self.r_flow, self.r_flow_sub = self.card(self.res_box, "LƯU LƯỢNG KHÍ (L/min)", 28,
                                                    "Thể tích bọt vừa vượt vạch trong 1 giây gần nhất, đổi ra L/min.", wrap=330)
        c.pack(fill="x", padx=2, pady=4)
        pair = tk.Frame(self.res_box, bg=BG)
        pair.pack(fill="x", padx=2)
        pair.columnconfigure((0, 1), weight=1, uniform="k")
        c, self.r_vol, self.r_vol_sub = self.card(pair, "KHÍ ĐÃ THOÁT", 17, "Tổng thể tích các bọt đã vượt vạch tính đến khung hình đang xem.",
                                                  accent=OK, wrap=140)
        c.grid(row=0, column=0, sticky="nsew", padx=(0, 4), pady=4)
        c, self.r_cnt, self.r_cnt_sub = self.card(pair, "BỌT QUA VẠCH", 17, accent=WARN, wrap=140)
        c.grid(row=0, column=1, sticky="nsew", padx=(4, 0), pady=4)
        self.r_proj = tk.Label(self.res_box, text="", bg=CARD, fg=FG, font=(F, 10), justify="left", anchor="w", wraplength=320,
                               padx=14, pady=10, highlightthickness=1, highlightbackground=LINE)
        self.r_proj.pack(fill="x", padx=2, pady=4)
        Tip(self.r_proj, "Ngoại suy từ lưu lượng trung bình của clip. Chỉ đúng nếu rò rỉ giữ nguyên tốc độ.")
        self.r_quality = tk.Label(self.res_box, text="", bg=BG, fg=MUTED, font=(F, 9), justify="left", anchor="w", wraplength=340)
        self.r_quality.pack(fill="x", padx=4, pady=(4, 2))
        self.btn_export = None

        self.adv_holder = tk.Frame(side, bg=BG)
        self.adv_holder.pack(fill="x", padx=2, pady=(8, 0))
        self.adv_box = tk.Frame(self.adv_holder, bg=PANEL, highlightthickness=1, highlightbackground=LINE)
        tk.Label(self.adv_box, text="⚙  NÂNG CAO", bg=PANEL, fg=ACC, font=(F, 10, "bold")).pack(anchor="w", padx=16, pady=(10, 2))
        self.badge = tk.Label(self.adv_box, text="—", bg=PANEL, fg=MUTED, font=(F, 10, "bold"))
        self.badge.pack(fill="x", padx=14)
        grid = tk.Frame(self.adv_box, bg=PANEL)
        grid.pack(fill="x", padx=10)
        self.cards = {}
        for i, (k, lab) in enumerate([("n", "BÓNG TRONG KHUNG"), ("vf", "TỈ LỆ KHÍ")]):
            c, v, _ = self.card(grid, lab, 14)
            c.grid(row=0, column=i, sticky="nsew", padx=3, pady=3)
            self.cards[k] = v
        self.cards["fr"], self.cards["fps"] = tk.Label(self), tk.Label(self)
        grid.columnconfigure((0, 1), weight=1)
        tk.Label(self.adv_box, text="BÓNG TRONG KHUNG NÀY", bg=PANEL, fg=MUTED, font=(F, 8, "bold")).pack(anchor="w", padx=16, pady=(6, 4))
        self.tree = ttk.Treeview(self.adv_box, columns=("id", "d", "v"), show="headings", height=4)
        for c, t, w in [("id", "ID", 60), ("d", "Đường kính", 120), ("v", "Tốc độ", 120)]:
            self.tree.heading(c, text=t)
            self.tree.column(c, width=w, anchor="center")
        self.tree.pack(fill="x", padx=14)
        self.tree.bind("<<TreeviewSelect>>", self.on_tree)
        self.sel_lbl = tk.Label(self.adv_box, text=HELP_SEL, bg=CARD, fg=MUTED, font=(F, 9), justify="left", anchor="w", padx=12,
                                pady=8, wraplength=295)
        self.sel_lbl.pack(fill="x", padx=14, pady=6)

        tk.Label(self.adv_box, text="MÔ HÌNH THỂ TÍCH / HƯỚNG ĐẾM", bg=PANEL, fg=MUTED, font=(F, 8, "bold")).pack(anchor="w", padx=16, pady=(4, 2))
        row = tk.Frame(self.adv_box, bg=PANEL)
        row.pack(fill="x", padx=14)
        self.model_btns = {}
        for m, t in [("ellipsoid", "Ellipsoid"), ("sphere", "Cầu")]:
            b = Btn(row, t, lambda m=m: self.set_model(m), small=True)
            b.pack(side="left", padx=2)
            self.model_btns[m] = b
        Tip(self.model_btns["ellipsoid"], "V = π/6 × D_ngang² × D_dọc (một camera: giả định bọt đối xứng quanh trục đứng).")
        Tip(self.model_btns["sphere"], "V = π/6 × D³ với D là đường kính tương đương.")
        row = tk.Frame(self.adv_box, bg=PANEL)
        row.pack(fill="x", padx=14, pady=(4, 0))
        self.dir_btns = {}
        for m, t in [("auto", "Tự động"), ("up", "Lên"), ("down", "Xuống"), ("any", "Cả hai")]:
            b = Btn(row, t, lambda m=m: self.set_dir(m), small=True)
            b.pack(side="left", padx=2)
            self.dir_btns[m] = b
        Tip(self.dir_btns["auto"], "Tự nhận hướng nổi chủ đạo từ vận tốc dọc trung vị của các bọt.")
        self.set_model("ellipsoid", recompute=False)
        self.set_dir("auto", recompute=False)
        self.v = {k: tk.StringVar(value=d) for k, d in [("scale", "auto"), ("close", "2"), ("mm", ""), ("depth", "0"), ("minmm", "0.5")]}
        opt = tk.Frame(self.adv_box, bg=PANEL)
        opt.pack(fill="x", padx=14, pady=(8, 0))
        for i, (lab, k, tip) in enumerate([("Thu nhỏ", "scale", "auto hoặc hệ số, vd 0.25 (cần Phân tích lại)"),
                                           ("Nối mảnh", "close", "Số lần nối mảnh bọt (cần Phân tích lại)"),
                                           ("mm / px gốc", "mm", "Nhập tay mm trên mỗi pixel của video gốc (cần Phân tích lại)"),
                                           ("Độ sâu (m)", "depth", "Độ sâu nước tại điểm bọt thoát; quy đổi thể tích về 1 atm"),
                                           ("Bọt nhỏ nhất (mm)", "minmm", "Bọt nhỏ hơn bị loại khỏi lưu lượng (vẫn thấy trên video)")]):
            r_, c_ = divmod(i, 3)
            tk.Label(opt, text=lab, bg=PANEL, fg=MUTED, font=(F, 9)).grid(row=r_ * 2, column=c_, sticky="w", padx=4)
            e = ttk.Entry(opt, textvariable=self.v[k], width=10)
            e.grid(row=r_ * 2 + 1, column=c_, sticky="w", padx=4, pady=(0, 6))
            Tip(e, tip)
        self.sea = tk.BooleanVar(value=False)
        tk.Checkbutton(self.adv_box, text="Nước biển (ρ = 1025; mặc định nước ngọt 1000)", variable=self.sea, bg=PANEL, fg=FG,
                       selectcolor=CARD, activebackground=PANEL, activeforeground=FG, highlightthickness=0, font=(F, 9)).pack(anchor="w", padx=14)
        self.btn_apply = Btn(self.adv_box, "Áp dụng độ sâu / cỡ bọt tối thiểu", lambda: self.recompute_flow(), small=True)
        self.btn_apply.pack(fill="x", padx=14, pady=(6, 3))
        self.btn_redo = Btn(self.adv_box, "Phân tích lại (sau khi đổi ô phía trên)", lambda: self.start(), small=True)
        self.btn_redo.pack(fill="x", padx=14, pady=3)
        self.btn_video = Btn(self.adv_box, "Lưu video đã đánh dấu", self.save, small=True)
        self.btn_video.pack(fill="x", padx=14, pady=(3, 14))

        foot = tk.Frame(self, bg=BG)
        foot.pack(fill="x", padx=22, pady=(10, 12))
        self.bar = Meter(foot)
        self.bar.pack(fill="x")
        row = tk.Frame(foot, bg=BG)
        row.pack(fill="x", pady=(8, 0))
        self.btn_stop = Btn(row, "■  Dừng", self.stop.set, small=True)
        self.btn_stop.pack(side="right")
        Tip(self.btn_stop, "Dừng phân tích đang chạy.")
        self.status = tk.Label(row, text="Sẵn sàng", bg=BG, fg=MUTED, font=(F, 10), anchor="w")
        self.status.pack(side="left", fill="x", expand=True)
        self.adv_btns = (self.b_first, self.b_prev, self.b_next, self.b_roi, self.b_auto, self.b_cal, self.b_line, self.b_noline,
                         self.btn_apply, self.btn_redo, self.btn_video)
        self.update_idletasks()
        self.draw_empty()

    # ================================================================ wizard
    def set_enabled(self):
        on = self.ready and not self.busy
        for b in self.adv_btns + (self.b_play,) + ((self.btn_export,) if self.btn_export else ()):
            b.enable(on)
        self.btn_stop.enable(self.busy)
        for n, b in self.step_btns.items():
            ok = n == 1 or (self.video is not None and not self.busy and n <= self.step_max)
            b.enable(ok)
            b.set_done(n < self.step and n <= self.step_max and n > 1 or (n == 1 and self.ready))
            b.mark(n == self.step)

    def go_step(self, n):
        if n != 1 and (self.video is None or self.busy or n > self.step_max):
            return
        self.pause() if n < 4 else None
        self.step = n
        self.roi_mode = False
        self.b_roi.mark(False)
        self.mode = None
        self._cal = None
        if n == 2 and self.ready and self.calib_state == "none":
            self.activate_mode("calib", quiet=True)
        elif n == 3 and self.ready:
            self.ensure_line()
            self.activate_mode("line", quiet=True)
        self.render_step()
        if self.ready:
            self.show_idx(self.cur if self.cur >= 0 else 0)
        if n == 4 and self.ready:
            self.cur = -1
            if not self.playing:
                self.toggle()

    def render_step(self):
        for w in self.step_actions.winfo_children():
            w.destroy()
        n, act = self.step, self.step_actions
        add = lambda text, cmd, primary=False, enabled=True: (lambda b: (b.pack(fill="x", pady=2), b.enable(enabled), b)[2])(
            Btn(act, text, cmd, primary=primary, small=True))
        self.res_box.pack_forget()
        self.btn_export = None
        info = ""
        if n == 1:
            if self.busy:
                title, text = "BƯỚC 1 · Đang phân tích…", "Máy đang đọc video và tìm bọt. Xin chờ, xong sẽ tự sang bước 2."
            elif not self.video:
                title, text = "BƯỚC 1 · Chọn video", ("Bấm “＋ Thêm video” (hoặc kéo thả file vào cửa sổ). Chọn video quay bọt khí với "
                                                       "camera đứng yên.")
                add("＋  Thêm video", self.pick, primary=True)
            else:
                title, text = "BƯỚC 1 · Video đã phân tích", "Sang bước 2 để đo thước, hoặc chọn video khác."
                add("Tiếp  →", lambda: self.go_step(2), primary=True, enabled=self.ready)
                add("＋  Chọn video khác", self.pick)
        elif n == 2:
            title = "BƯỚC 2 · Đo thước (calib)"
            text = ("Pixel chưa có đơn vị thật. Hãy KÉO CHUỘT một đường thẳng trên video, đặt lên vật có độ dài đã biết (ví dụ "
                    "đường kính ống), rồi nhập độ dài thật bằng mm. Vật phải cùng mặt phẳng với dòng bọt. Kéo thanh trượt để "
                    "chọn khung hình nhìn rõ vật đó.")
            if self.calib_state == "done":
                mm = self.opts["mm"]
                info = f"✓ Đã calib: 1 pixel (video gốc) = {mm:.4g} mm"
            elif self.calib_state == "skipped":
                info = "Đã bỏ qua: chỉ đo pixel, KHÔNG tính được thể tích và lưu lượng."
            add("📏  Kéo đường calib trên video", lambda: self.activate_mode("calib"))
            c = self.settings["calibration"]
            if c:
                add(f"Dùng lại calib lần trước ({c['mm_per_px']:.4g} mm/px)…", self.use_saved_calibration)
            add("Bỏ qua (chỉ đo pixel)", self.skip_calibration)
            add("Tiếp  →", lambda: self.go_step(3), primary=True, enabled=self.calib_state != "none")
        elif n == 3:
            title = "BƯỚC 3 · Vạch đếm"
            text = ("Vạch ngang màu cam là “cổng đếm”: mỗi bọt chỉ được tính MỘT lần khi tâm bọt đi qua vạch. Máy đã đặt sẵn một "
                    "vạch; BẤM VÀO VIDEO để dời nó tới nơi mọi bọt rò rỉ đều đi qua (nhìn rõ, không sát mép hay mặt nước).")
            info = self.line_info_text()
            add("Đồng ý vạch này  →", self.confirm_line, primary=True, enabled=self.ready)
            add("←  Quay lại bước 2", lambda: self.go_step(2))
        else:
            title = "BƯỚC 4 · Kết quả"
            text = "Video phát lặp. Kết quả ở bên dưới. Muốn chỉnh calib hoặc vạch, bấm bước 2 hoặc 3 ở thanh trên."
            self.btn_export = add("Xuất báo cáo", self.export, primary=True)
            add("←  Chỉnh vạch đếm", lambda: self.go_step(3))
            self.res_box.pack(fill="x")
        if self.ready and not self.busy:
            self.status.config(fg=MUTED, text={1: "Chọn video để bắt đầu.", 2: "Kéo một đường thẳng trên vật có độ dài đã biết (kéo thanh trượt để chọn khung hình rõ).",
                                               3: "Bấm vào video để dời vạch đếm tới nơi mọi bọt đi qua.",
                                               4: "Video phát lặp · bấm “Xuất báo cáo” để lưu file."}[n])
        kicker, _, ttl = title.partition(" · ")
        self.step_kicker.config(text=f"{kicker.upper()}  /  4")
        self.step_title.config(text=ttl)
        self.step_text.config(text=text)
        self.show_info(info)
        self.set_enabled()
        self.update_flow_panel(max(self.cur, 0))

    def show_info(self, text):
        """Tinted callout under the step text: green for ✓, amber for warnings, neutral otherwise; hidden when empty."""
        if not text:
            self.step_info.pack_forget()
            return
        bg, fg = (OK_BG, OK) if text.startswith("✓") else (WARN_BG, WARN) if ("⚠" in text or "KHÔNG" in text) else (CARD2, FG)
        self.step_info.config(text=text, bg=bg, fg=fg)
        self.step_info.pack(fill="x", padx=16, pady=(10, 0), before=self.step_actions)

    def line_info_text(self):
        r = self.flow
        if self.line_frac is None or not r:
            return ""
        s = f"Bọt đã đi qua vạch trong clip: {r['n_cross']}"
        if r["n_cross"] == 0:
            s += "\n⚠ Chưa có bọt nào qua vạch. Hãy dời vạch lên đường bọt đi."
        return s

    def ensure_line(self):
        if self.line_frac is not None or not self.raw:
            return
        saved = self.settings["lines"].get(os.path.abspath(self.video))
        if saved is not None:
            self.line_frac = saved
            self.status.config(text="Đã dùng lại vạch đếm bạn lưu cho video này.", fg=MUTED)
        else:  # propose: 60% of the measurement ROI height
            H = self.raw[0].shape[0]
            roi_h = self.frames[0].shape[0] if self.frames else H
            self.line_frac = (0.6 * roi_h + int(H * self.roi[1])) / H
        self.recompute_flow()

    def confirm_line(self):
        if self.line_frac is not None and self.video:
            self.settings["lines"][os.path.abspath(self.video)] = float(self.line_frac)
            save_settings(self.settings_path, self.settings)
        self.step_max = max(self.step_max, 4)
        self.go_step(4)

    def toggle_adv(self):
        self.adv_on = not self.adv_on
        self.btn_adv.mark(self.adv_on)
        if self.adv_on:
            self.adv_box.pack(fill="x")
            self.adv_left.pack(fill="x", before=self.tl)
            self.after(80, lambda: self.sidebar.cv.yview_moveto(0.55))
        else:
            self.adv_box.pack_forget()
            self.adv_left.pack_forget()
        self.set_enabled()

    def open_help(self):
        def dismiss(v):
            self.settings["help_dismissed"] = bool(v)
            save_settings(self.settings_path, self.settings)
        self.help_win = HelpWindow(self, dismiss, self.settings["help_dismissed"])

    # ---------- calibration
    def activate_mode(self, m, quiet=False):
        if not self.ready:
            return
        self.mode = m
        self.roi_mode = False
        self.b_roi.mark(False)
        self.b_cal.mark(m == "calib")
        self.b_line.mark(m == "line")
        self._cal = None
        if not quiet:
            self.pause()
            self.show_idx(self.cur)
        self.status.config(fg=WARN, text={"calib": "Kéo một đường thẳng trên vật có độ dài đã biết, rồi nhập độ dài thật (mm).",
                                          "line": "Bấm vào video tại vị trí đặt vạch ngang đếm bọt.", None: ""}[m])

    def apply_calibration(self, p0, p1):
        L = float(np.hypot(p1[0] - p0[0], p1[1] - p0[1]))  # analysis px
        if L < 8:
            return
        mm = simpledialog.askfloat("Calib mm/pixel", f"Đường vừa vẽ dài {L / self.sc:.0f} px (video gốc).\nĐộ dài thật của nó (mm):",
                                   parent=self, minvalue=0.001)
        if not mm:
            return
        per_orig = mm * self.sc / L  # mm per ORIGINAL pixel
        if not self.sane_scale(per_orig):
            return
        self.set_calibration(per_orig, L / self.sc, save=True)

    def sane_scale(self, per_orig):
        if 0.0005 <= per_orig <= 5:
            return True
        return messagebox.askyesno("Giá trị bất thường", f"Calib cho 1 pixel = {per_orig:.4g} mm, ngoài khoảng thường gặp "
                                   "(0.0005 – 5 mm/pixel).\nHãy kiểm tra lại độ dài đã nhập. Vẫn dùng giá trị này?", parent=self)

    def set_calibration(self, per_orig, len_orig, save=False):
        self.v["mm"].set(f"{per_orig:.6g}")
        self.opts["mm"], self.cal_len_orig, self.calib_state = per_orig, len_orig, "done"
        self.step_max = max(self.step_max, 3)
        self.mode = None
        self.b_cal.mark(False)
        if save:
            self.settings["calibration"] = dict(mm_per_px=per_orig, len_px=float(len_orig), video=os.path.basename(self.video or ""),
                                                date=datetime.date.today().isoformat())
            save_settings(self.settings_path, self.settings)
        self.recompute_flow()
        self.render_step()
        self.status.config(fg=OK, text=f"Đã calib: 1 pixel (video gốc) = {per_orig:.4g} mm.")

    def use_saved_calibration(self):
        c = self.settings["calibration"]
        if not c or not messagebox.askyesno(
                "Dùng calib lần trước?", f"Calib lần trước: 1 pixel = {c['mm_per_px']:.4g} mm\n(video “{c['video']}”, {c['date']}).\n\n"
                "Chỉ dùng nếu camera, zoom và vị trí vật cùng mặt phẳng với dòng bọt KHÔNG thay đổi so với lần đó. Dùng calib này?",
                parent=self):
            return
        if self.sane_scale(c["mm_per_px"]):
            self.set_calibration(c["mm_per_px"], c["len_px"] or None)

    def skip_calibration(self):
        self.calib_state, self.opts["mm"], self.cal_len_orig = "skipped", None, None
        self.v["mm"].set("")
        self.step_max = max(self.step_max, 3)
        self.mode = None
        self.recompute_flow()
        self.go_step(3)

    def clear_line(self):
        self.line_frac = None
        self.recompute_flow()

    # ---------- advanced flow options
    def set_model(self, m, recompute=True):
        self.model = m
        for k, b in self.model_btns.items():
            b.mark(k == m)
        if recompute and self.ready:
            self.recompute_flow()

    def set_dir(self, m, recompute=True):
        self.dir_mode = m
        for k, b in self.dir_btns.items():
            b.mark(k == m)
        if recompute and self.ready:
            self.recompute_flow()

    def flow_params(self):
        def num(key, default, lo=0.0):
            try:
                v = float(self.v[key].get().replace(",", "."))
                return v if np.isfinite(v) and v >= lo else default
            except ValueError:
                return default
        return dict(model=self.model, direction=self.dir_mode, depth_m=num("depth", 0.0), rho=1025.0 if self.sea.get() else 1000.0,
                    min_d_mm=num("minmm", 0.5))

    def line_y(self):
        """Counting line in current analysis-frame px (stored as a fraction of the raw frame height)."""
        if self.line_frac is None or not self.raw:
            return None
        H = self.raw[0].shape[0]
        return self.line_frac * H - int(H * self.roi[1])

    def recompute_flow(self):
        mm = self.opts["mm"]
        self.cal_lbl.config(text=f"1 px = {mm:.4g} mm" if mm else "chưa calib", fg=OK if mm else MUTED)
        if not self.ready:
            return
        cal_px = self.cal_len_orig * self.sc if (mm and self.cal_len_orig) else None
        self.flow = flow.compute(self.dets, self.fps, mm / self.sc if mm else None, self.line_y(), cal_len_px=cal_px,
                                 **self.flow_params())
        r = self.flow
        self.cross_f = {b["id"]: b["f_cross"] for b in r["bubbles"] if b["crossed"] and b["counted"]}
        if r["intervals"]:
            txt = "  ·  ".join(f"{a:.1f}–{b:.1f}s" for a, b in r["intervals"][:4])
            self.note.config(text=f"⚠ Phát hiện rò rỉ ở: {txt}", fg=BAD)
        elif self.note.cget("fg") == BAD:
            self.note.config(text="")
        if self.step == 3:
            self.show_info(self.line_info_text())
        self.show_idx(self.cur if self.cur >= 0 else 0)

    def update_flow_panel(self, i):
        r, mm = self.flow, self.opts["mm"]
        self.alert.config(highlightbackground=LINE)
        if not self.ready or not r:
            self.alert.config(text="Chưa có kết quả", bg=CARD, fg=MUTED)
            for w in (self.r_flow, self.r_vol, self.r_cnt):
                w.config(text="—")
            for w in (self.r_flow_sub, self.r_vol_sub, self.r_cnt_sub, self.r_quality):
                w.config(text="")
            self.r_proj.config(text="")
            return
        i = min(max(i, 0), len(r["t"]) - 1)
        q, p = r["quality"], r["params"]
        n_now = sum(1 for tc, _ in r["crossings"] if tc <= r["t"][i])
        if self.line_frac is None:
            self.alert.config(text="Cần đặt vạch đếm", bg=CARD, fg=MUTED)
            for w in (self.r_flow, self.r_vol, self.r_cnt):
                w.config(text="—")
            return
        self.r_cnt.config(text=str(n_now))
        self.r_cnt_sub.config(text=f"Cả clip: {r['n_cross']} bọt" + (f" · bỏ {r['n_filtered_small']} track < {p['min_d_mm']:g} mm"
                                                                       if r["n_filtered_small"] else ""))
        lines = [q["direction_note"]]
        if not r["physical"]:
            self.alert.config(text="Chưa đo thể tích (đã bỏ qua calib)", bg=CARD, fg=WARN)
            self.r_flow.config(text="—")
            self.r_flow_sub.config(text="Cần calib mm/px để tính lưu lượng.")
            self.r_vol.config(text="—")
            self.r_vol_sub.config(text="Chỉ đếm được số bọt qua vạch.")
            self.r_proj.config(text="Không có ước tính L/giờ, L/ngày khi chưa calib.")
            self.r_quality.config(text="\n".join(lines))
            return
        if r["alert"][i]:
            self.alert.config(text="⚠ CẢNH BÁO RÒ RỈ", bg=BAD_BG, fg="#fecaca", highlightbackground=BAD)
        else:
            self.alert.config(text="● Bình thường", bg=OK_BG, fg=OK, highlightbackground=OK)
        self.r_flow.config(text=fnum(r["flow"][i]))
        self.r_flow_sub.config(text=f"Trung bình clip: {fnum(r['mean_flow'])} L/min (khoảng {fnum(r['mean_flow_lo'])}–"
                                    f"{fnum(r['mean_flow_hi'])}, giả định sai số ±1 px)")
        self.r_vol.config(text=f"{fnum(r['cum_mL'][i])} mL")
        self.r_vol_sub.config(text=f"Cả clip: {fnum(r['total_mL'])} mL (khoảng {fnum(r['total_mL_lo'])}–{fnum(r['total_mL_hi'])})")
        self.r_proj.config(text=f"Nếu giữ nguyên tốc độ trung bình của clip (ngoại suy):\n≈ {fnum(r['per_hour_L'])} L/giờ   ≈ "
                                f"{fnum(r['per_day_L'])} L/ngày")
        lines.append(f"Mô hình thể tích: {'ellipsoid (xấp xỉ 1 camera, giả định đối xứng quanh trục đứng)' if p['model'] == 'ellipsoid' else 'cầu'}.")
        if p["depth_m"] > 0:
            lines.append(f"Đã quy đổi về 1 atm từ độ sâu {p['depth_m']:g} m (hệ số {p['pressure_factor']:.2f}; khí lý tưởng, nhiệt độ không đổi).")
        if q["suspicious_volume_frac"] > 0:
            lines.append(f"⚠ {q['suspicious_volume_frac']:.0%} thể tích đến từ track nghi ngờ (diện tích nhảy > 2 lần: bọt dính/tách).")
        if q["fast_frac"] > 0.2:
            lines.append(f"⚠ {q['n_fast']} track di chuyển > 1 đường kính mỗi khung: video quá chậm, theo dõi kém tin cậy.")
        if not q["cal_len_known"]:
            lines.append("ⓘ Chưa biết độ dài đường calib: giả định sai số thước 1%.")
        lines.append("Khoảng giá trị chỉ theo giả định ±1 px (calib và biên bọt), không phải khoảng tin cậy thống kê.")
        self.r_quality.config(text="\n".join(lines))

    # ================================================================ drawing helpers
    def draw_empty(self):
        c = self.canvas
        c.delete("all")
        w, h = max(c.winfo_width(), 300), max(c.winfo_height(), 300)
        rrect(c, 24, 24, w - 24, h - 24, 22, fill="", outline=LINE, dash=(6, 6), width=2)
        samples = self.sample_videos()
        cy = h // 2 - (60 if samples else 20)
        for r, col in ((46, CARD2), (30, LINE), (14, ACC)):  # bubble emblem
            c.create_oval(w // 2 - r, cy - r, w // 2 + r, cy + r, outline=col, width=2)
        c.create_oval(w // 2 + 20, cy - 52, w // 2 + 32, cy - 40, outline=ACC, width=2)
        c.create_text(w // 2, cy + 74, text="Kéo thả video vào đây", fill=FG, font=(F, 20, "bold"))
        c.create_text(w // 2, cy + 108, text="hoặc bấm “＋ Thêm video”  ·  mp4, avi, mov, mkv, webm", fill=MUTED, font=(F, 11))
        if not samples:
            return
        c.create_text(w // 2, cy + 160, text="HOẶC THỬ NGAY VỚI VIDEO MẪU", fill=MUTED, font=(F, 8, "bold"))
        font = tkfont.Font(family=F, size=10, weight="bold")
        widths = [font.measure(n) + 34 for _, n in samples]
        rows, row = [], []
        for item, wd in zip(samples, widths):  # wrap chips into rows that fit
            if row and sum(x[1] for x in row) + 10 * len(row) + wd > w - 120:
                rows.append(row)
                row = []
            row.append((item, wd))
        rows.append(row)
        y = cy + 184
        for row in rows[:3]:
            x = w // 2 - (sum(x[1] for x in row) + 10 * (len(row) - 1)) // 2
            for (path, name), wd in row:
                tag = f"sample{abs(hash(path))}"
                rrect(c, x, y, x + wd, y + 32, 16, fill=CARD2, outline=LINE, tags=(tag,))
                c.create_text(x + wd // 2, y + 16, text=name, fill=FG, font=font, tags=(tag,))
                c.tag_bind(tag, "<Button-1>", lambda e, p=path: self.set_video(p))
                c.tag_bind(tag, "<Enter>", lambda e: c.config(cursor="hand2"))
                c.tag_bind(tag, "<Leave>", lambda e: c.config(cursor="crosshair"))
                x += wd + 10
            y += 42

    def sample_videos(self):
        """Videos in examples/ (and examples/real/) offered as one-click samples on the empty screen."""
        out = []
        for sub in ("examples/real", "examples"):
            d = os.path.join(HERE, *sub.split("/"))
            if os.path.isdir(d):
                for f in sorted(os.listdir(d)):
                    if f.lower().endswith((".mp4", ".mov", ".avi", ".mkv", ".webm")) and "Copy" not in f:
                        out.append((os.path.join(d, f), os.path.splitext(f)[0][:34]))
        return out[:9]

    def chip(self, x, y, text, fg=FG, bg=STAGE, anchor="nw"):
        """Small rounded label drawn over the video."""
        font = tkfont.Font(family=F, size=9, weight="bold")
        wd = font.measure(text) + 20
        x0 = x if anchor == "nw" else x - wd
        rrect(self.canvas, x0, y, x0 + wd, y + 26, 13, fill=bg, outline=LINE)
        self.canvas.create_text(x0 + wd / 2, y + 13, text=text, fill=fg, font=font)

    def hud(self, i):
        """Overlay on the paused/playing frame: timecode, file name, and a red frame while a leak is flagged."""
        if not self.ready or self.roi_mode or not getattr(self, "_img", None):
            return
        ox, oy, _ = self.geom
        w, h = self._img.width(), self._img.height()
        r, t = self.flow, i / max(self.fps, 1e-6)
        if r and r["physical"] and len(r["alert"]) and r["alert"][min(i, len(r["alert"]) - 1)]:
            self.canvas.create_rectangle(ox + 2, oy + 2, ox + w - 2, oy + h - 2, outline=BAD, width=4)
            self.chip(ox + w - 12, oy + 12, "⚠  RÒ RỈ", fg="#fecaca", bg=BAD_BG, anchor="ne")
        self.chip(ox + 12, oy + 12, f"{int(t // 60)}:{t % 60:04.1f}   ·   khung {i + 1}/{self.n}")
        self.chip(ox + 12, oy + h - 38, os.path.basename(self.video or ""), fg=MUTED)

    def on_resize(self, e):
        if e.widget is not self:
            return
        if self.ready:
            self.refresh()
        elif not self.video:
            self.draw_empty()

    def refresh(self):
        self.render_raw() if self.roi_mode else self.show_idx(self.cur if self.cur >= 0 else 0)

    def unit(self):
        mm = self.opts["mm"]
        return (mm / self.sc, "mm") if mm else (1.0 / self.sc, "px")  # length per analysis px (original px unless mm)

    # ================================================================ video actions
    def pick(self):
        f = filedialog.askopenfilename(title="Chọn video", filetypes=[("Video", "*.mp4 *.avi *.mov *.mkv *.webm *.wmv"), ("Tất cả", "*.*")])
        if f:
            self.set_video(f)

    def set_video(self, f):
        if not os.path.isfile(f):
            return messagebox.showerror("Lỗi", f"Không tìm thấy file:\n{f}")
        # a new video never inherits calibration or line (they depend on camera, zoom, ROI)
        self.video, self.roi_user, self.raw, self.raw_key = f, None, None, None
        self.line_frac, self.flow, self.calib_state, self.cal_len_orig = None, None, "none", None
        self.opts["mm"] = None
        self.v["mm"].set("")
        self.step, self.step_max, self._resume = 1, 1, 2
        self.fname.config(text=os.path.basename(f)[:40], fg=MUTED)
        self.start()

    def start(self):
        if self.worker and self.worker.is_alive():
            self.stop.set()
            self.worker.join()
        try:
            close = int(self.v["close"].get() or 2)
            mm = float(self.v["mm"].get()) if self.v["mm"].get().strip() else None
            sc = self.v["scale"].get().strip().lower()
            scale = 0.0 if sc in ("", "auto") else float(sc)
        except ValueError:
            return messagebox.showerror("Lỗi", "Giá trị tùy chọn không hợp lệ")
        self.pause()
        if self.step >= 2:
            self._resume = self.step
        if mm and self.calib_state == "none":
            self.calib_state, self.step_max = "done", max(self.step_max, 3)
        self.opts = dict(scale=scale, close=close, mm=mm if mm else self.opts["mm"] if self.calib_state == "done" else None)
        self.roi_mode, self.mode = False, None
        self.b_roi.mark(False)
        self.ready, self.busy, self.sel, self.hover, self.ruler = False, True, None, None, None
        self.stop.clear()
        self.hist, self.reghist = [], []
        self.note.config(text="")
        self.step = 1
        self.render_step()
        reuse = self.raw if self.raw_key == (self.video, scale) else None  # same video + scale: skip decoding
        self.worker = threading.Thread(target=self.work, args=(self.video, self.opts, reuse, self.roi_user), daemon=True)
        self.worker.start()

    def put(self, m, block=False):
        try:
            self.q.put(m, timeout=2) if block else self.q.put_nowait(m)
        except queue.Full:
            pass

    def work(self, video, o, raw, roi_user):
        try:
            fps, sc = self.fps, self.sc
            if raw is None:
                t0 = time.perf_counter()
                raw, fps, sc, _ = load_video(video, o["scale"], None, stop=self.stop,
                                             progress=lambda i, n, f: self.put(("load", i, n, f, time.perf_counter() - t0)))
                if not raw:
                    return self.put(("error", "Không đọc được khung hình nào từ video"), True)
                fps = fps if 1 < fps < 1000 else 30.0
                self.put(("raw", raw, (video, o["scale"]), fps, sc), True)
            roi = roi_user or (0.0, auto_roi_top(raw), 1.0, 1.0)
            self.put(("roi", roi, bool(roi_user)), True)
            frames = [crop_frame(f, roi) for f in raw]
            self.put(("sc", sc), True)
            self.put(("msg", f"Học nền… (thu nhỏ x{sc:.2f})"), True)
            p = Pipeline(close=o["close"])
            p.fit(frames[:: max(len(frames) // 40, 1)])
            n, t1 = len(frames), time.perf_counter()
            dets, vf, reg = [], [], []
            for idx, frame in enumerate(frames):
                if self.stop.is_set():
                    break
                res = p.process(frame, idx / fps)
                dets.append(res["dets"]); vf.append(res["vf"]); reg.append(res["regime"])
                self.put(("frame", idx, n, frame, res, (idx + 1) / max(time.perf_counter() - t1, 1e-6)))
            self.put(("done", dict(frames=frames[:len(dets)], dets=dets, vf=vf, reg=reg, fps=fps, sc=sc,
                                   stopped=self.stop.is_set())), True)
        except Exception as e:
            self.put(("error", repr(e)), True)

    def poll(self):
        last, others = None, []
        try:
            while True:
                m = self.q.get_nowait()
                if m[0] == "sc":
                    self.sc = m[1]
                elif m[0] == "raw":
                    self.raw, self.raw_key, self.fps, self.sc = m[1], m[2], m[3], m[4]
                elif m[0] == "roi":
                    self.roi = m[1]
                    top = round(self.roi[1] * 100)
                    full = self.roi == (0, 0, 1, 1) or ((self.roi[0], self.roi[2], self.roi[3]) == (0.0, 1.0, 1.0) and top == 0)
                    self.roi_lbl.config(text=("toàn khung" if full else f"{'tự chọn' if m[2] else 'tự động'}: "
                                                                       f"{round(self.roi[0] * 100)}–{round(self.roi[2] * 100)}% ngang, "
                                                                       f"{top}–{round(self.roi[3] * 100)}% dọc"))
                elif m[0] in ("frame", "load"):
                    last = m
                else:
                    others.append(m)
        except queue.Empty:
            pass
        if last:
            self.show_load(*last[1:]) if last[0] == "load" else self.show_live(*last[1:])
        for m in others:
            self.handle(m)
        self.after(25, self.poll)

    # ================================================================ rendering
    def fit(self, frame):
        cw, ch = max(self.canvas.winfo_width(), 50), max(self.canvas.winfo_height(), 50)
        H, W = frame.shape[:2]
        s = min(cw / W, ch / H)
        dw, dh = max(int(W * s), 1), max(int(H * s), 1)
        im = cv2.resize(frame, (dw, dh), interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_LINEAR)
        ox, oy = (cw - dw) // 2, (ch - dh) // 2
        self.geom = (ox, oy, s)
        return im, ox, oy, s, dw

    def put_img(self, im, ox, oy):
        self._img = ImageTk.PhotoImage(Image.fromarray(cv2.cvtColor(im, cv2.COLOR_BGR2RGB)))
        self.canvas.delete("all")
        self.canvas.create_image(ox, oy, image=self._img, anchor="nw")

    @staticmethod
    def outlined(im, txt, org, col, scale=0.5):
        cv2.putText(im, txt, org, cv2.FONT_HERSHEY_SIMPLEX, scale, (0, 0, 0), 3, cv2.LINE_AA)
        cv2.putText(im, txt, org, cv2.FONT_HERSHEY_SIMPLEX, scale, col, 1, cv2.LINE_AA)

    def render(self, frame, dets, idx):
        im, ox, oy, s, dw = self.fit(frame)
        k, u = self.unit()
        placed = []

        def label(p0, p1, txt, col, scale):
            (tw, th), _ = cv2.getTextSize(txt, cv2.FONT_HERSHEY_SIMPLEX, scale, 1)
            x = min(p0[0], max(dw - tw - 2, 0))
            y = p0[1] - 5 if p0[1] > 22 else p1[1] + th + 6
            for _ in range(6):  # nudge until it no longer overlaps an earlier label
                r = (x, y - th, x + tw, y + 3)
                if not any(r[0] < q[2] and r[2] > q[0] and r[1] < q[3] and r[3] > q[1] for q in placed):
                    break
                y += -th - 4 if p0[1] > 22 else th + 4
            placed.append((x, y - th, x + tw, y + 3))
            self.outlined(im, txt, (x, y), col, scale)

        full_txt = lambda d: f"#{d['id']}  D {d['d'] * k:.1f}{u}  {np.hypot(d['vx'], d['vy']) * k:.0f}{u}/s"
        focus = [d for d in dets if d["confirmed"] and d["id"] in (self.sel, self.hover)]
        for d in dets:
            hw, hh = box_half(d)
            p0, p1 = (int((d["x"] - hw) * s), int((d["y"] - hh) * s)), (int((d["x"] + hw) * s), int((d["y"] + hh) * s))
            if not d["confirmed"]:
                cv2.rectangle(im, p0, p1, (120, 120, 120), 1)
                continue
            if self.ready:  # short trail = visual check of speed
                pts = [self.trk[d["id"]][j] for j in range(idx - 12, idx + 1) if j in self.trk.get(d["id"], {})]
                if len(pts) > 1:
                    cv2.polylines(im, [np.array([(int(x * s), int(y * s)) for x, y in pts])], False, TRAIL, 1, cv2.LINE_AA)
            sel, hov = d["id"] == self.sel, d["id"] == self.hover
            crossed = self.flow and idx >= self.cross_f.get(d["id"], 1 << 30)
            cv2.rectangle(im, p0, p1, (255, 255, 255) if (sel or hov) else ORANGE if crossed else YEL, 3 if sel else 1 if not hov else 2)
            if (sel or hov) and focus:
                continue  # drawn last, on top
            if self.label_mode == "full":
                label(p0, p1, full_txt(d), YEL, 0.5)
            elif self.label_mode == "compact":
                label(p0, p1, f"#{d['id']}", YEL, 0.42)
        for d in focus:  # hovered / selected bubble always gets the full readout
            hw, hh = box_half(d)
            p0, p1 = (int((d["x"] - hw) * s), int((d["y"] - hh) * s)), (int((d["x"] + hw) * s), int((d["y"] + hh) * s))
            placed.clear()
            label(p0, p1, full_txt(d), (255, 255, 255), 0.55)
        ly = self.line_y()
        if ly is not None and 0 <= ly < frame.shape[0]:
            yy = int(ly * s)
            cv2.line(im, (0, yy), (dw, yy), ORANGE, 2, cv2.LINE_AA)
            self.outlined(im, "VACH DEM", (6, max(yy - 6, 12)), (0, 160, 255), 0.5)
        if self._cal:
            a, b = (int(self._cal[0][0] * s), int(self._cal[0][1] * s)), (int(self._cal[1][0] * s), int(self._cal[1][1] * s))
            cv2.line(im, a, b, (0, 0, 0), 4, cv2.LINE_AA)
            cv2.line(im, a, b, (255, 0, 255), 2, cv2.LINE_AA)
            for p in (a, b):
                cv2.circle(im, p, 4, (255, 0, 255), -1)
        if self.ruler:
            (ax, ay), (bx, by) = self.ruler
            a, b = (int(ax * s), int(ay * s)), (int(bx * s), int(by * s))
            cv2.line(im, a, b, (0, 0, 0), 4, cv2.LINE_AA)
            cv2.line(im, a, b, (80, 80, 255), 2, cv2.LINE_AA)
            for p in (a, b):
                cv2.circle(im, p, 4, (80, 80, 255), -1)
            self.outlined(im, f"{np.hypot(bx - ax, by - ay) * k:.1f} {u}", (b[0] + 8, b[1] - 8), (120, 120, 255), 0.6)
        self.put_img(im, ox, oy)

    def render_raw(self):
        """ROI selection view: the whole (uncropped) frame with the current region outlined."""
        if self.raw is None:
            return
        frame = self.raw[min(max(self.cur, 0), len(self.raw) - 1)]
        im, ox, oy, s, dw = self.fit(frame)
        H, W = frame.shape[:2]
        dark = (im * 0.45).astype(np.uint8)
        x0, y0, x1, y1 = self._drag or (self.roi[0] * W * s, self.roi[1] * H * s, self.roi[2] * W * s, self.roi[3] * H * s)
        x0, x1, y0, y1 = int(min(x0, x1)), int(max(x0, x1)), int(min(y0, y1)), int(max(y0, y1))
        dark[y0:y1, x0:x1] = im[y0:y1, x0:x1]
        cv2.rectangle(dark, (x0, y0), (x1, y1), CYAN, 2)
        self.put_img(dark, ox, oy)
        self.canvas.create_rectangle(ox, oy, ox + dark.shape[1], oy + 34, fill="#000000", stipple="gray50", outline="")
        self.canvas.create_text(ox + 12, oy + 17, anchor="w", fill="#ffffff", font=(F, 11, "bold"),
                                text="Kéo chuột để chọn vùng cần đo · phần tối sẽ bị bỏ qua")

    def fill_side(self, dets, nd, vf, reg, idx, n):
        txt, col = REG[reg]
        self.badge.config(text=txt, fg=col)
        self.cards["n"].config(text=str(nd))
        self.cards["vf"].config(text=f"{vf * 100:.1f}%")
        k, u = self.unit()
        self.tree.unbind("<<TreeviewSelect>>")
        self.tree.delete(*self.tree.get_children())
        for d in sorted((d for d in dets if d["confirmed"]), key=lambda d: d["id"])[:80]:
            iid = self.tree.insert("", "end", iid=str(d["id"]), values=(d["id"], f"{d['d'] * k:.1f} {u}",
                                                                          f"{np.hypot(d['vx'], d['vy']) * k:.0f} {u}/s"))
            if d["id"] == self.sel:
                self.tree.selection_set(iid)
        self.tree.bind("<<TreeviewSelect>>", self.on_tree)
        self.update_sel(dets)

    def update_sel(self, dets):
        if self.sel is None:
            self.sel_lbl.config(text=HELP_SEL, fg=MUTED)
            return
        k, u = self.unit()
        d = next((d for d in dets if d["id"] == self.sel), None)
        life = len(self.trk.get(self.sel, ()))
        if d:
            self.sel_lbl.config(fg=FG, text=f"Bóng #{d['id']}: đường kính {d['d'] * k:.1f} {u}\n"
                                            f"tốc độ {np.hypot(d['vx'], d['vy']) * k:.0f} {u}/s · theo dõi {life} khung")
        else:
            self.sel_lbl.config(fg=MUTED, text=f"Bóng #{self.sel} không có trong khung này (theo dõi {life} khung).")

    def show_load(self, i, n, frame, el):
        self.render(frame, [], 0)
        pct = 100 * i / max(n, 1)
        self.bar["value"] = pct
        self.status.config(text=f"Bước 1 · Đọc video {i}/{n} khung ({pct:.0f}%) · còn khoảng {el / max(i, 1) * (n - i):.0f}s", fg=MUTED)

    def show_live(self, idx, n, frame, res, fp):
        self.render(frame, res["dets"], idx)
        self.fill_side(res["dets"], len(res["dets"]), res["vf"], res["regime"], idx, n)
        if len(self.hist) != n:
            self.hist, self.reghist = [None] * n, [None] * n
        self.hist[idx], self.reghist[idx] = len(res["dets"]), REG[res["regime"]][1]
        self.draw_timeline(n, idx)
        self.bar["value"] = 100 * (idx + 1) / max(n, 1)
        self.status.config(text=f"Bước 1 · Phân tích khung {idx + 1}/{n} ({fp:.0f} khung/giây)", fg=MUTED)

    def show_idx(self, i):
        if not self.ready:
            return
        self.cur = i = max(0, min(self.n - 1, i))
        if self.roi_mode:
            return self.render_raw()
        d = self.dets[i]
        self.render(self.frames[i], d, i)
        self.hud(i)
        self.fill_side(d, len(d), self.vf[i], self.reg[i], i, self.n)
        self.slider.set(i)
        self.pos_lbl.config(text=f"{i + 1} / {self.n}")
        self.update_flow_panel(i)
        self.draw_timeline(self.n, i)

    def draw_timeline(self, n, idx):
        c = self.tl
        c.delete("all")
        w, h = max(c.winfo_width(), 50), 96
        r, top, bot = self.flow, 30, h - 14
        phys = self.ready and r and r["physical"] and r["params"]["line_y"] is not None
        if phys:
            series, N = list(r["flow"]), len(r["flow"])
            title = "LƯU LƯỢNG THEO THỜI GIAN  (L/min)"
        else:
            got = [(i, v) for i, v in enumerate(self.hist) if v is not None]
            series, N = [v for _, v in got], len(got)
            title = "SỐ BÓNG THEO THỜI GIAN"
        c.create_text(12, 13, text=title + "   ·   bấm để nhảy tới", fill=MUTED, font=(F, 8, "bold"), anchor="w")
        for k in range(3):  # faint grid
            y = top + (bot - top) * k / 2
            c.create_line(10, y, w - 10, y, fill="#17233d")
        if not N:
            return
        mx = max(max(series), 1e-12) if phys else max(max(series), 1)
        step = (w - 20) / max((N if phys else n) - 1, 1)
        if phys:
            c.create_text(w - 12, 13, text=f"max {mx:.2e}", fill=MUTED, font=(F, 8), anchor="e")
            for a, b in r["intervals"]:
                c.create_rectangle(10 + a * self.fps * step, top - 6, 10 + b * self.fps * step, bot + 4, fill="#4b1d1d", outline="")
            xs = [10 + i * step for i in range(N)]
        else:
            for i, col in enumerate(self.reghist):
                if col:
                    c.create_rectangle(10 + i * step, bot + 3, 10 + i * step + max(step * 3, 3), bot + 8, fill=col, outline="")
            xs = [10 + i * step for i, _ in got]
        ys = [bot - v / mx * (bot - top) for v in series]
        if len(xs) > 1:
            c.create_polygon(xs[0], bot, *[q for p in zip(xs, ys) for q in p], xs[-1], bot, fill="#0c3340", outline="")
            c.create_line(*[q for p in zip(xs, ys) for q in p], fill=ACC, width=2)
        x = 10 + min(idx, max(n, 1) - 1) * step
        c.create_line(x, top - 8, x, bot + 4, fill=FG)
        if len(xs) > 1:
            k = min(range(len(xs)), key=lambda j: abs(xs[j] - x))
            c.create_oval(xs[k] - 4, ys[k] - 4, xs[k] + 4, ys[k] + 4, fill="#ffffff", outline=ACC, width=2)

    # ================================================================ export
    def build_report(self):
        r, p, q = self.flow, self.flow["params"], self.flow["quality"]
        mm = self.opts["mm"]
        W = lambda s="": lines.append(s)
        lines = []
        W("BÁO CÁO ĐO LƯU LƯỢNG KHÍ TỪ VIDEO BỌT")
        W("=" * 60)
        W(f"Video            : {os.path.basename(self.video)}")
        W(f"Ngày xuất        : {datetime.datetime.now():%d/%m/%Y %H:%M}")
        W(f"Thời lượng clip  : {r['duration']:.2f} giây ({self.n} khung, {self.fps:.1f} khung/giây)")
        W(f"Calib            : " + (f"1 pixel (video gốc) = {mm:.5g} mm" if mm else "CHƯA calib (chỉ có số đo pixel)"))
        W(f"Vạch đếm         : ở {self.line_frac:.0%} chiều cao khung gốc" if self.line_frac is not None else "Vạch đếm         : chưa đặt")
        W(f"Mô hình thể tích : {'ellipsoid: V = π/6 × D_ngang² × D_dọc (1 camera, giả định đối xứng quanh trục đứng)' if p['model'] == 'ellipsoid' else 'cầu: V = π/6 × D³ (D = đường kính tương đương)'}")
        W(f"Hướng đếm        : {q['direction']}  ({q['direction_note']})")
        W(f"Bọt nhỏ nhất     : {p['min_d_mm']:g} mm (nhỏ hơn bị loại khỏi lưu lượng; đã loại {r['n_filtered_small']} track)")
        W("Độ sâu           : " + (f"{p['depth_m']:g} m; thể tích đã quy đổi về áp suất 1 atm với hệ số {p['pressure_factor']:.3f} "
                                  f"(khí lý tưởng, nhiệt độ không đổi, ρ = {p['rho']:g} kg/m³)" if p["depth_m"] > 0
                                  else "0 m (không quy đổi áp suất)"))
        W()
        W("KẾT QUẢ")
        W("-" * 60)
        W(f"Số bọt qua vạch  : {r['n_cross']}")
        if r["physical"]:
            W(f"Tổng thể tích    : {fnum(r['total_mL'])} mL   (khoảng {fnum(r['total_mL_lo'])} – {fnum(r['total_mL_hi'])} mL)")
            W(f"Lưu lượng TB     : {fnum(r['mean_flow'])} L/min (khoảng {fnum(r['mean_flow_lo'])} – {fnum(r['mean_flow_hi'])})")
            W(f"Ước tính theo giờ: ≈ {fnum(r['per_hour_L'])} L/giờ   (ngoại suy từ lưu lượng trung bình của clip)")
            W(f"Ước tính theo ngày: ≈ {fnum(r['per_day_L'])} L/ngày  (ngoại suy; chỉ đúng nếu rò rỉ giữ nguyên tốc độ như trong clip)")
            W("Khoảng giá trị  : theo GIẢ ĐỊNH sai số ±1 pixel ở mọi kích thước bọt và độ dài đường calib; không phải khoảng tin cậy thống kê.")
            W("Rò rỉ           : " + ("; ".join(f"{a:.1f}s – {b:.1f}s" for a, b in r["intervals"]) if r["intervals"]
                                       else "không có đoạn nào có lưu lượng > 0 liên tục từ 2 giây"))
        else:
            W("Thể tích/lưu lượng: KHÔNG tính được (chưa calib mm/pixel).")
        W()
        W("CẢNH BÁO CHẤT LƯỢNG")
        W("-" * 60)
        qw = []
        if q["suspicious_volume_frac"] > 0:
            qw.append(f"{q['suspicious_volume_frac']:.0%} thể tích đến từ track nghi ngờ (diện tích nhảy > 2 lần: bọt dính/tách).")
        if q["fast_frac"] > 0.2:
            qw.append(f"{q['n_fast']} track di chuyển > 1 đường kính mỗi khung: video quá chậm, theo dõi kém tin cậy.")
        if r["physical"] and not q["cal_len_known"]:
            qw.append("Không rõ độ dài đường calib: sai số thước giả định 1%.")
        if q["direction"] == "any":
            qw.append("Không xác định được hướng nổi chủ đạo: đếm cả hai chiều.")
        for s in qw or ["Không có cảnh báo tự động."]:
            W("• " + s)
        W()
        W("GIỚI HẠN")
        W("-" * 60)
        for s in ["Chỉ dùng một camera nên không đo được chiều sâu bọt; thể tích dựa vào giả định đối xứng, độ chính xác không thể so với hệ thống hai camera.",
                  "Phần mềm chưa được kiểm chứng trên video thật có số đo đối chứng (lưu lượng kế, đo thể tích).",
                  "Bọt chồng nhau, bọt trong suốt, khúc xạ qua thành ống, bọt lệch mặt phẳng calib gây sai số không nằm trong khoảng giá trị ở trên.",
                  "Ước tính theo giờ/ngày chỉ là ngoại suy từ một đoạn video ngắn.",
                  "Công cụ chỉ quan sát và cảnh báo; không điều khiển thiết bị nào."]:
            W("• " + s)
        return "\n".join(lines) + "\n"

    def export(self):
        if not (self.ready and self.flow):
            return
        if self.line_frac is None:
            return messagebox.showinfo("Chưa đặt vạch đếm", "Hãy đặt vạch đếm (bước 3) trước khi xuất báo cáo.")
        r, mm, sc, p, q = self.flow, self.opts["mm"], self.sc, self.flow["params"], self.flow["quality"]
        out = os.path.join(HERE, "out", os.path.splitext(os.path.basename(self.video))[0])
        os.makedirs(out, exist_ok=True)
        inv = 1.0 / sc  # analysis px -> original px
        km = (mm / sc) if mm else None
        model, fac = p["model"], p["pressure_factor"]
        f6 = lambda v: "" if v is None else f"{v:.6g}"
        with open(os.path.join(out, "bubbles.csv"), "w", newline="", encoding="utf-8-sig") as fh:
            w = csv.writer(fh)
            w.writerow(["id", "t_start_s", "t_end_s", "frames", "diameter_eq_mm", "diameter_horizontal_mm", "diameter_vertical_mm",
                        "speed_mm_s", "volume_mm3_measured", "volume_mm3_at_1atm", "volume_mL_at_1atm", "volume_lo_mm3", "volume_hi_mm3",
                        "volume_model", "counted_in_flow", "too_small", "suspicious_area_jump", "fast_motion", "crossed_line", "t_cross_s",
                        "diameter_eq_px", "speed_px_s"])
            for b in r["bubbles"]:
                w.writerow([b["id"], f6(b["f0"] / self.fps), f6(b["f1"] / self.fps), b["frames"], f6(b["d_mm"]), f6(b["dh_mm"]),
                            f6(b["dv_mm"]), f6(b["speed_mm_s"]), f6(None if b["vol_mm3"] is None else b["vol_mm3"]),
                            f6(b["vol_surface_mm3"]), f6(None if b["vol_surface_mm3"] is None else b["vol_surface_mm3"] / 1000),
                            f6(b["vol_lo_mm3"]), f6(b["vol_hi_mm3"]), model if mm else "", int(b["counted"]), int(b["too_small"]),
                            int(b["suspicious"]), int(b["fast"]), int(b["crossed"]), f6(b["t_cross"]), f6(b["d_px"] * inv),
                            f6(b["speed_px_s"] * inv)])
        with open(os.path.join(out, "detail_per_frame.csv"), "w", newline="", encoding="utf-8-sig") as fh:
            w = csv.writer(fh)
            w.writerow(["frame", "t_s", "id", "x_px", "y_px", "diameter_eq_mm", "speed_mm_s", "volume_mm3_measured_per_frame",
                        "volume_model", "diameter_eq_px", "speed_px_s"])
            for i, ds in enumerate(self.dets):
                for d in ds:
                    if not d["confirmed"]:
                        continue
                    sp = float(np.hypot(d["vx"], d["vy"]))
                    w.writerow([i, f6(i / self.fps), d["id"], f6(d["x"] * inv), f6(d["y"] * inv), f6(d["d"] * km if km else None),
                                f6(sp * km if km else None), f6(flow.obs_volume_mm3(d, km, model)), model if km else "",
                                f6(d["d"] * inv), f6(sp * inv)])
        files = ["bubbles.csv", "detail_per_frame.csv"]
        if r["physical"]:
            with open(os.path.join(out, "flow_over_time.csv"), "w", newline="", encoding="utf-8-sig") as fh:
                w = csv.writer(fh)
                w.writerow(["t_s", "flow_L_min", "cumulative_volume_mL_at_1atm", "leak_alert", "volume_model"])
                for t, fl, c, a in zip(r["t"], r["flow"], r["cum_mL"], r["alert"]):
                    w.writerow([f6(t), f6(fl), f6(c), int(a), model])
            import matplotlib
            matplotlib.use("Agg")
            import matplotlib.pyplot as plt
            fig, ax = plt.subplots(figsize=(10, 4.4), dpi=110)
            ax.plot(r["t"], r["flow"], color="#0891b2", lw=1.6, label="Lưu lượng (cửa sổ 1 s)")
            for a, b in r["intervals"]:
                ax.axvspan(a, b, color="#ef4444", alpha=0.25)
            ax.axhline(r["mean_flow"], color="#6b7280", ls="--", lw=1, label=f"Trung bình clip {fnum(r['mean_flow'])} L/min")
            ax.axhspan(r["mean_flow_lo"], r["mean_flow_hi"], color="#9ca3af", alpha=0.15, label="Khoảng theo giả định ±1 px")
            ax.set(xlabel="Thời gian (s)", ylabel="Lưu lượng khí (L/min)")
            ax.set_title(f"Lưu lượng khí theo thời gian · mô hình {model}"
                         + (f" · quy đổi 1 atm từ {p['depth_m']:g} m" if p["depth_m"] > 0 else "")
                         + "\n(vùng đỏ = cảnh báo rò rỉ; L/giờ, L/ngày chỉ là ngoại suy từ clip)", fontsize=10)
            ax.grid(alpha=0.3)
            ax.legend(loc="upper right", fontsize=8)
            fig.tight_layout()
            fig.savefig(os.path.join(out, "flow_chart.png"))
            plt.close(fig)
            files += ["flow_over_time.csv", "flow_chart.png"]
        summary = dict(
            video=self.video, exported=datetime.datetime.now().isoformat(timespec="seconds"), duration_s=r["duration"],
            calibration=dict(mm_per_original_px=mm, calibrated=bool(mm), calibration_line_original_px=self.cal_len_orig),
            counting_line_fraction_of_frame_height=self.line_frac, roi=self.roi, analysis_scale=sc,
            volume_model=dict(name=model, formula=("pi/6*D_h^2*D_v (one camera, rotational symmetry about the vertical axis assumed)"
                                                   if model == "ellipsoid" else "pi/6*D^3 with D = area-equivalent diameter"),
                              depth_m=p["depth_m"], pressure_factor=fac, rho=p["rho"],
                              pressure_note="volumes converted to 1 atm surface pressure; ideal gas, constant temperature"),
            direction=dict(used=q["direction"], note=q["direction_note"]), min_bubble_mm=p["min_d_mm"],
            bubbles_crossed=r["n_cross"], tracks_filtered_too_small=r["n_filtered_small"],
            total_volume_mL=r["total_mL"] if r["physical"] else None,
            total_volume_mL_range=[r["total_mL_lo"], r["total_mL_hi"]] if r["physical"] else None,
            mean_flow_L_min=r["mean_flow"] if r["physical"] else None,
            mean_flow_L_min_range=[r["mean_flow_lo"], r["mean_flow_hi"]] if r["physical"] else None,
            projection=dict(per_hour_L=r["per_hour_L"] if r["physical"] else None, per_day_L=r["per_day_L"] if r["physical"] else None,
                            basis="extrapolation of this clip's mean flow, not a forecast"),
            range_note="assumption-based bounds (+-1 px on every bubble dimension and on the calibration length); not a statistical confidence interval",
            leak_intervals_s=r["intervals"], leak_rule=f"flow > {p['thr']} L/min continuously for >= {p['alert_s']} s",
            quality=dict(suspicious_tracks=q["n_suspicious"], suspicious_volume_fraction=q["suspicious_volume_frac"],
                         fast_tracks=q["n_fast"], fast_fraction=q["fast_frac"], assumed_relative_scale_error=q["rel_scale_err"],
                         calibration_length_known=q["cal_len_known"]),
            params=p, files=files + ["summary.json", "BAO_CAO.txt"],
            limitations="single camera; not validated against real reference measurements")
        with open(os.path.join(out, "summary.json"), "w", encoding="utf-8") as fh:
            json.dump(summary, fh, indent=1, ensure_ascii=False, default=float)
        with open(os.path.join(out, "BAO_CAO.txt"), "w", encoding="utf-8-sig") as fh:
            fh.write(self.build_report())
        self.export_dir = out
        self.status.config(text=f"Đã xuất báo cáo vào {out}", fg=OK)
        if getattr(self, "open_after_export", True):
            os.startfile(out)

    # ================================================================ display options
    def set_label_mode(self, m):
        self.label_mode = m
        for k, b in self.lm_btns.items():
            b.mark(k == m)
        if self.ready and not self.roi_mode:
            self.show_idx(self.cur)

    def toggle_roi(self):
        if not self.ready:
            return
        self.roi_mode = not self.roi_mode
        self.mode = None
        self.b_cal.mark(False)
        self.b_line.mark(False)
        self.b_roi.mark(self.roi_mode)
        self._drag = None
        if self.roi_mode:
            self.pause()
            self.render_raw()
            self.status.config(text="Kéo chuột trên video để chọn vùng cần đo, thả chuột để phân tích lại.", fg=WARN)
        else:
            self.show_idx(self.cur)

    def auto_roi(self):
        if self.ready:
            self.roi_user = None
            self.start()

    # ================================================================ playback
    def key(self, fn):
        if self.ready and not isinstance(self.focus_get(), (ttk.Entry, tk.Entry)):
            fn()

    def toggle(self):
        if not self.ready or self.roi_mode:
            return
        if self.playing:
            self.pause()
        else:
            if self.cur >= self.n - 1:
                self.cur = -1
            self.playing = True
            self.b_play.config(text="⏸  Dừng")
            self.tick()

    def pause(self):
        self.playing = False
        if self.tick_id:
            self.after_cancel(self.tick_id)
            self.tick_id = None
        self.b_play.config(text="▶  Phát")

    def tick(self):
        self.tick_id = None
        if not (self.playing and self.ready):
            return
        i = self.cur + 1
        if i >= self.n:
            if not self.loop.get():
                return self.pause()
            i = 0
        t = time.perf_counter()
        self.show_idx(i)
        delay = max(int(1000 / (self.fps * self.speed) - (time.perf_counter() - t) * 1000), 1)
        self.tick_id = self.after(delay, self.tick)

    def step_frame(self, d):
        self.pause()
        self.show_idx(self.cur + d)

    def seek(self, i):
        self.pause()
        self.show_idx(i)

    def on_slide(self, v):
        i = int(float(v))
        if self.ready and i != self.cur:  # Tk calls this late after slider.set(); only react to real user moves
            self.pause()
            self.show_idx(i)

    def set_speed(self, v):
        self.speed = v
        for s, b in self.sp_btns.items():
            b.mark(s == v)

    # ================================================================ mouse: hover / select / ruler / calib / line / ROI
    def to_frame(self, ex, ey):
        ox, oy, s = self.geom
        return (ex - ox) / s, (ey - oy) / s

    def bubble_at(self, ex, ey):
        fx, fy = self.to_frame(ex, ey)
        hit = None
        for d in self.dets[self.cur]:
            hw, hh = box_half(d)
            if d["confirmed"] and abs(fx - d["x"]) <= hw + 3 and abs(fy - d["y"]) <= hh + 3:
                hit = d["id"]
        return hit

    def set_hover(self, i):
        if i != self.hover:
            self.hover = i
            if self.ready and not self.playing and not self.roi_mode:
                self.show_idx(self.cur)

    def m_hover(self, e):
        if self.ready and not self.roi_mode and not self._press:
            self.set_hover(self.bubble_at(e.x, e.y))

    def m_press(self, e):
        self._press, self._moved = (e.x, e.y), False

    def m_move(self, e):
        if not (self.ready and self._press):
            return
        if np.hypot(e.x - self._press[0], e.y - self._press[1]) > 5:
            self._moved = True
            if self.roi_mode:
                self._drag = (self._press[0] - self.geom[0], self._press[1] - self.geom[1], e.x - self.geom[0], e.y - self.geom[1])
                self.render_raw()
            elif self.mode == "calib":
                self._cal = (self.to_frame(*self._press), self.to_frame(e.x, e.y))
                self.show_idx(self.cur)
            else:
                self.ruler = (self.to_frame(*self._press), self.to_frame(e.x, e.y))
                self.show_idx(self.cur)

    def m_release(self, e):
        press, self._press = self._press, None
        if not self.ready or not press:
            return
        if self.roi_mode:
            if self._moved and self._drag:
                H, W = self.raw[0].shape[:2]
                s = self.geom[2]
                x0, y0, x1, y1 = self._drag
                fr = (max(min(x0, x1) / (W * s), 0.0), max(min(y0, y1) / (H * s), 0.0),
                      min(max(x0, x1) / (W * s), 1.0), min(max(y0, y1) / (H * s), 1.0))
                if fr[2] - fr[0] > 0.05 and fr[3] - fr[1] > 0.05:
                    self.roi_user = fr
                    return self.start()
            self._drag = None
            return self.render_raw()
        if self.mode == "calib" and self._moved and self._cal:
            cal, self._cal = self._cal, None
            self.show_idx(self.cur)
            return self.apply_calibration(*cal)
        if self.mode == "line" and not self._moved:
            H = self.raw[0].shape[0]
            self.line_frac = float(np.clip((self.to_frame(e.x, e.y)[1] + int(H * self.roi[1])) / H, 0.0, 1.0))
            return self.recompute_flow()
        if self._moved:
            return
        self.sel = self.bubble_at(e.x, e.y)
        self.show_idx(self.cur)

    def on_tree(self, e):
        s = self.tree.selection()
        if s and self.ready and int(s[0]) != self.sel:  # Tk delivers this late; ignore our own selection_set
            self.sel = int(s[0])
            self.show_idx(self.cur)

    def clear_marks(self):
        self.sel, self.ruler = None, None
        if self.ready and not self.roi_mode:
            self.show_idx(self.cur)

    # ================================================================ messages
    def handle(self, m):
        if m[0] == "msg":
            self.status.config(text=m[1], fg=MUTED)
        elif m[0] == "error":
            self.busy = False
            self.status.config(text="Lỗi", fg=BAD)
            self.render_step()
            messagebox.showerror("Lỗi", m[1])
        elif m[0] == "saved":
            self.status.config(text=f"Đã lưu vào {m[1]}", fg=OK)
            self.btn_video.enable(True)
            os.startfile(m[1])
        elif m[0] == "done":
            r = m[1]
            self.frames, self.dets, self.vf, self.reg, self.fps, self.sc = r["frames"], r["dets"], r["vf"], r["reg"], r["fps"], r["sc"]
            self.n = len(self.dets)
            self.trk = defaultdict(dict)
            for i, ds in enumerate(self.dets):
                for d in ds:
                    self.trk[d["id"]][i] = (d["x"], d["y"])
            self.hist = [len(ds) for ds in self.dets]
            self.reghist = [REG[x][1] for x in self.reg]
            life = [len(v) for v in self.trk.values() if len(v) >= 3]
            regimes = Counter(self.reg)
            top = regimes.most_common(1)[0][0] if regimes else "unknown"
            self.status.config(text=f"{'Đã dừng' if r['stopped'] else 'Xong'} · {self.n} khung · {len(life)} bóng theo dõi được · "
                                    f"chế độ chủ yếu: {REG[top][0]}", fg=OK)
            warn = []
            if (float(np.mean(self.hist)) if self.n else 0) > 80 or (len(life) > 20 and float(np.median(life)) < 6):
                warn.append("⚠ Ảnh quá dày đặc hoặc nhiễu: không theo dõi được từng bóng, kết quả KHÔNG đáng tin.")
            self.note.config(text="\n".join(warn), fg=WARN)
            self.bar["value"] = 0
            self.slider.config(to=max(self.n - 1, 1))
            self.busy, self.ready = False, True
            self.step_max = max(self.step_max, 2)
            self.cur = 0
            self.flow = None
            self.recompute_flow()
            goto = self._resume if self._resume <= self.step_max else 2
            self.go_step(goto)  # NOT auto-play: playback starts at step 4

    def save(self):
        o = self.opts
        out = os.path.join(HERE, "out", os.path.splitext(os.path.basename(self.video))[0])
        cmd = [sys.executable, os.path.join(HERE, "run.py"), self.video, "--out", out, "--close", str(o["close"]),
               "--roi", ",".join(f"{v:.5f}" for v in self.roi), "--scale", f"{self.sc:.4f}"]
        if o["mm"]:
            cmd += ["--mm-per-px", str(o["mm"])]
        self.status.config(text="Đang lưu video đã đánh dấu…", fg=MUTED)
        self.btn_video.enable(False)
        threading.Thread(target=lambda: (subprocess.run(cmd, cwd=HERE), self.put(("saved", out), True)), daemon=True).start()


if __name__ == "__main__":
    App(sys.argv[1] if len(sys.argv) > 1 else None).mainloop()
