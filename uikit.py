"""UI building blocks for gui.py: theme, rounded button, stepper chip, scrubber, meter, tooltip, scroll frame, safe settings.json, help window."""
import json
import math
import os
import tkinter as tk
from tkinter import font as tkfont

# surfaces from darkest (video stage) to lightest (raised controls)
STAGE, BG, PANEL, CARD, CARD2, LINE = "#050810", "#0a1020", "#0f1829", "#16213a", "#1c2a4a", "#2a3a5e"
FG, MUTED, ACC, ACC_HI, OK, WARN, BAD = "#e8eefc", "#8a9bbd", "#22d3ee", "#7ee8fa", "#34d399", "#fbbf24", "#f87171"
OK_BG, BAD_BG, WARN_BG, ACC_BG = "#0e2d27", "#7f1d1d", "#33290d", "#0c2f3b"
F = "Segoe UI"


def rrect(c, x0, y0, x1, y1, r, **kw):
    """Rounded rectangle on a canvas (smoothed polygon)."""
    r = max(0, min(r, (x1 - x0) / 2, (y1 - y0) / 2))
    pts = [x0 + r, y0, x1 - r, y0, x1, y0, x1, y0 + r, x1, y1 - r, x1, y1, x1 - r, y1, x0 + r, y1, x0, y1, x0, y1 - r, x0, y0 + r, x0, y0]
    return c.create_polygon(pts, smooth=True, **kw)


def _bg_of(parent):
    try:
        return parent.cget("bg")
    except tk.TclError:
        return BG


class Btn(tk.Canvas):
    """Rounded button. API kept from the old Label-based one: enable(), mark(), config(text=/bg=/fg=), cget("text"), .on, .cmd."""

    def __init__(self, parent, text, cmd, primary=False, small=False, **kw):
        self.primary, self.cmd, self.on, self.active = primary, cmd, True, False
        self.base0 = self.base = ACC if primary else CARD2
        self.hover = ACC_HI if primary else LINE
        self.fg0 = "#04202a" if primary else FG
        self._text, self._fg, self._hot = text, self.fg0, False
        self.px, self.py = (12, 5) if small else (18, 9)
        self.font = tkfont.Font(family=F, size=10, weight="bold")
        super().__init__(parent, bg=_bg_of(parent), highlightthickness=0, bd=0, cursor="hand2")
        self._fit()
        self.bind("<Configure>", lambda e: self._draw())
        self.bind("<Button-1>", lambda e: self.on and self.cmd())
        self.bind("<Enter>", lambda e: self._set_hot(True))
        self.bind("<Leave>", lambda e: self._set_hot(False))

    def _set_hot(self, v):
        self._hot = v and self.on
        self._draw()

    def _fit(self):
        w = self.font.measure(self._text) + 2 * self.px
        h = self.font.metrics("linespace") + 2 * self.py
        tk.Canvas.configure(self, width=w, height=h)
        self._draw()

    def _draw(self):
        self.delete("all")
        w, h = max(self.winfo_width(), int(self.cget("width"))), max(self.winfo_height(), int(self.cget("height")))
        rrect(self, 1, 1, w - 1, h - 1, 11, fill=self.hover if self._hot else self.base, outline="" if self.primary or not self.on else LINE)
        self.create_text(w // 2, h // 2, text=self._text, fill=self._fg, font=self.font)

    def enable(self, on):
        self.on = on
        self.base = (self.base0 if self.primary else (LINE if self.active else CARD2)) if on else CARD
        self._fg = (ACC if self.active and not self.primary else self.fg0) if on else MUTED
        tk.Canvas.configure(self, cursor="hand2" if on else "arrow")
        self._draw()

    def mark(self, active):
        self.active = active
        self.enable(self.on)

    def configure(self, cnf=None, **kw):
        kw.update(cnf or {})
        text, refit = kw.pop("text", None), False
        if text is not None and text != self._text:
            self._text, refit = text, True
        for k in ("bg", "fg"):
            if k in kw:
                v = kw.pop(k)
                if k == "bg":
                    self.base = v
                else:
                    self._fg = v
        if kw:
            tk.Canvas.configure(self, **kw)
        self._fit() if refit else self._draw()

    config = configure

    def cget(self, key):
        return self._text if key == "text" else tk.Canvas.cget(self, key)


class StepChip(tk.Canvas):
    """One step of the wizard bar: numbered circle (✓ when done) + label. Clickable when enabled."""

    def __init__(self, parent, n, label, cmd):
        self.n, self.label, self.cmd, self.on, self.active, self.done, self._hot = n, label, cmd, False, False, False, False
        self.font = tkfont.Font(family=F, size=10, weight="bold")
        super().__init__(parent, bg=_bg_of(parent), highlightthickness=0, bd=0, width=self.font.measure(label) + 62, height=40)
        self.bind("<Button-1>", lambda e: self.on and self.cmd())
        self.bind("<Enter>", lambda e: self._set_hot(True))
        self.bind("<Leave>", lambda e: self._set_hot(False))
        self._draw()

    def _set_hot(self, v):
        self._hot = v and self.on
        self._draw()

    def _draw(self):
        self.delete("all")
        w, h = int(self.cget("width")), int(self.cget("height"))
        if self.active:
            rrect(self, 1, 3, w - 1, h - 3, 12, fill=CARD2, outline="")
        elif self._hot:
            rrect(self, 1, 3, w - 1, h - 3, 12, fill=CARD, outline="")
        cx, cy, r = 24, h // 2, 11
        if self.done:
            self.create_oval(cx - r, cy - r, cx + r, cy + r, fill=OK, outline="")
            self.create_text(cx, cy - 1, text="✓", fill="#04251a", font=(F, 10, "bold"))
        elif self.active:
            self.create_oval(cx - r, cy - r, cx + r, cy + r, fill=ACC, outline="")
            self.create_text(cx, cy - 1, text=str(self.n), fill="#04202a", font=(F, 10, "bold"))
        else:
            self.create_oval(cx - r, cy - r, cx + r, cy + r, fill="", outline=LINE if not self.on else MUTED, width=2)
            self.create_text(cx, cy - 1, text=str(self.n), fill=MUTED if self.on else LINE, font=(F, 10, "bold"))
        col = FG if (self.active or self.done) else (MUTED if self.on else LINE)
        self.create_text(42, cy, text=self.label, anchor="w", fill=col, font=self.font)

    def enable(self, on):
        self.on = on
        tk.Canvas.configure(self, cursor="hand2" if on else "arrow")
        self._draw()

    def mark(self, active):
        self.active = active
        self._draw()

    def set_done(self, done):
        self.done = done
        self._draw()


class Scrub(tk.Canvas):
    """Video scrubber: rounded track, filled progress, round knob. set(i) never fires `command`; only user drags do."""

    def __init__(self, parent, command=None, bg=PANEL):
        super().__init__(parent, bg=bg, highlightthickness=0, bd=0, height=26, cursor="hand2")
        self.command, self.to, self.val = command, 1, 0
        self.bind("<Configure>", lambda e: self._draw())
        self.bind("<Button-1>", self._user)
        self.bind("<B1-Motion>", self._user)

    def set(self, v):
        self.val = v
        self._draw()

    def configure(self, cnf=None, **kw):
        kw.update(cnf or {})
        if "to" in kw:
            self.to = max(1, kw.pop("to"))
        if kw:
            tk.Canvas.configure(self, **kw)
        self._draw()

    config = configure

    def _user(self, e):
        w = max(self.winfo_width() - 24, 1)
        v = int(round(min(max((e.x - 12) / w, 0), 1) * self.to))
        self.set(v)
        if self.command:
            self.command(v)

    def _draw(self):
        self.delete("all")
        w, h = self.winfo_width(), self.winfo_height()
        if w < 30:
            return
        y, x0, x1 = h // 2, 12, w - 12
        x = x0 + (x1 - x0) * min(self.val / self.to, 1)
        self.create_line(x0, y, x1, y, width=6, capstyle="round", fill=CARD2)
        self.create_line(x0, y, max(x, x0 + 0.1), y, width=6, capstyle="round", fill=ACC)
        self.create_oval(x - 8, y - 8, x + 8, y + 8, fill="#ffffff", outline=ACC, width=3)


class Meter(tk.Canvas):
    """Thin progress bar. Usage: meter["value"] = 0..100."""

    def __init__(self, parent, bg=BG, height=6):
        super().__init__(parent, bg=bg, highlightthickness=0, bd=0, height=height)
        self.v = 0.0
        self.bind("<Configure>", lambda e: self._draw())

    def __setitem__(self, k, v):
        if k == "value":
            self.v = min(max(float(v), 0.0), 100.0)
            self._draw()
        else:
            super().__setitem__(k, v)

    def _draw(self):
        self.delete("all")
        w, h = self.winfo_width(), int(self.cget("height"))
        rrect(self, 0, 0, w, h, h / 2, fill=CARD, outline="")
        if self.v > 0.5:
            rrect(self, 0, 0, max(w * self.v / 100, h), h, h / 2, fill=ACC, outline="")


class Tip:
    """Short tooltip shown after the pointer rests on a widget."""

    def __init__(self, widget, text):
        self.w, self.text, self.tw, self.job = widget, text, None, None
        widget.bind("<Enter>", self.schedule, add="+")
        widget.bind("<Leave>", self.hide, add="+")
        widget.bind("<ButtonPress>", self.hide, add="+")

    def schedule(self, _e=None):
        self.hide()
        self.job = self.w.after(600, self.show)

    def show(self):
        if self.tw or not self.w.winfo_exists():
            return
        self.tw = tk.Toplevel(self.w)
        self.tw.overrideredirect(True)
        self.tw.attributes("-topmost", True)
        tk.Label(self.tw, text=self.text, bg="#0f172a", fg=FG, font=(F, 9), justify="left", wraplength=300, padx=8, pady=5,
                 highlightbackground=LINE, highlightthickness=1).pack()
        self.tw.geometry(f"+{self.w.winfo_rootx() + 12}+{self.w.winfo_rooty() + self.w.winfo_height() + 6}")

    def hide(self, _e=None):
        if self.job:
            self.w.after_cancel(self.job)
            self.job = None
        if self.tw:
            self.tw.destroy()
            self.tw = None


class ScrollFrame(tk.Frame):
    """Vertically scrollable frame (mouse wheel works while the pointer is over it). Put children in `.inner`."""

    def __init__(self, parent, bg=PANEL, **kw):
        super().__init__(parent, bg=bg, **kw)
        self.sb = tk.Scrollbar(self, orient="vertical", width=8, troughcolor=bg, bg=LINE, activebackground=ACC, relief="flat", bd=0)
        self.sb.pack(side="right", fill="y")
        self.cv = tk.Canvas(self, bg=bg, highlightthickness=0, yscrollcommand=self.sb.set)
        self.cv.pack(side="left", fill="both", expand=True)
        self.sb.config(command=self.cv.yview)
        self.inner = tk.Frame(self.cv, bg=bg)
        self.win = self.cv.create_window(0, 0, window=self.inner, anchor="nw")
        self.inner.bind("<Configure>", lambda e: self.cv.configure(scrollregion=self.cv.bbox("all")))
        self.cv.bind("<Configure>", lambda e: self.cv.itemconfigure(self.win, width=e.width))
        self.bind("<Enter>", lambda e: self.bind_all("<MouseWheel>", self._wheel))
        self.bind("<Leave>", lambda e: self.unbind_all("<MouseWheel>"))

    def _wheel(self, e):
        if self.inner.winfo_reqheight() > self.cv.winfo_height():
            self.cv.yview_scroll(-1 if e.delta > 0 else 1, "units")


# ---------------------------------------------------------------- settings.json (safe load / atomic save)
def default_settings():
    return {"help_dismissed": False, "calibration": None, "lines": {}}


def clean_settings(s):
    out = default_settings()
    if not isinstance(s, dict):
        return out
    out["help_dismissed"] = s.get("help_dismissed") is True
    c = s.get("calibration")
    if isinstance(c, dict):
        try:
            mm, L = float(c["mm_per_px"]), float(c.get("len_px", 0) or 0)
            if math.isfinite(mm) and mm > 0 and math.isfinite(L):
                out["calibration"] = dict(mm_per_px=mm, len_px=max(L, 0.0), video=str(c.get("video", "")), date=str(c.get("date", "")))
        except (KeyError, TypeError, ValueError):
            pass
    lines = s.get("lines")
    if isinstance(lines, dict):
        for k, v in lines.items():
            try:
                f = float(v)
            except (TypeError, ValueError):
                continue
            if isinstance(k, str) and math.isfinite(f) and 0.0 <= f <= 1.0:
                out["lines"][k] = f
    return out


def load_settings(path):
    try:
        with open(path, "r", encoding="utf-8") as fh:
            return clean_settings(json.load(fh))
    except (OSError, ValueError):
        return default_settings()


def save_settings(path, s):
    try:
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(s, fh, indent=1, ensure_ascii=False)
        os.replace(tmp, path)
        return True
    except OSError:
        return False


# ---------------------------------------------------------------- help
HELP = [
    ("Cách dùng (4 bước)",
     "① VIDEO: bấm “＋ Thêm video” (hoặc kéo-thả file vào). Máy đọc và phân tích, mất vài giây đến vài chục giây.\n\n"
     "② THƯỚC: kéo chuột một đường thẳng trên video, đặt lên một vật mà bạn biết độ dài thật (ví dụ đường kính ống), rồi nhập "
     "độ dài đó bằng mm. Dùng thanh trượt để chọn khung hình nhìn rõ vật đó. Nếu chưa có thước, bấm “Bỏ qua”: máy vẫn đếm bọt "
     "nhưng KHÔNG tính được thể tích và lưu lượng.\n\n"
     "③ VẠCH ĐẾM: máy đề xuất sẵn một vạch ngang. Hãy đặt vạch ở chỗ mọi bọt rò rỉ đều đi qua (bấm vào video để dời). "
     "Mỗi bọt chỉ được tính một lần, lúc tâm bọt vượt vạch.\n\n"
     "④ KẾT QUẢ: video tự phát. Xem trạng thái, lưu lượng, tổng khí đã thoát; bấm “Xuất báo cáo” để lưu file."),
    ("Các con số nghĩa là gì",
     "• Đường kính tương đương D: đường kính hình tròn có cùng diện tích với bọt trong ảnh.\n"
     "• Thể tích: mặc định coi bọt là ellipsoid đối xứng quanh trục đứng, V = π/6 × D_ngang² × D_dọc. Có thể chọn “Cầu” "
     "(V = π/6 × D³) trong mục Nâng cao.\n"
     "• Lưu lượng (L/min): tổng thể tích các bọt vừa vượt vạch trong 1 giây gần nhất, đổi ra lít và nhân 60. Số này nhảy lên xuống "
     "vì bọt đến từng đợt; số trung bình của cả clip ổn định hơn.\n"
     "• Ước tính L/giờ và L/ngày: lấy lưu lượng trung bình của clip nhân lên. Đây là NGOẠI SUY, chỉ đúng nếu rò rỉ giữ nguyên "
     "tốc độ như trong clip.\n"
     "• Khoảng giá trị (a–b): cận dưới và cận trên nếu sai số mỗi kích thước và độ dài thước đều là ±1 pixel. Đây là ước lượng "
     "theo giả định, KHÔNG phải khoảng tin cậy thống kê."),
    ("Cảnh báo rò rỉ",
     "Khi lưu lượng lớn hơn 0 liên tục từ 2 giây trở lên thì trạng thái đổi sang “CẢNH BÁO RÒ RỈ” (màu đỏ). Một bọt đơn lẻ chỉ "
     "giữ lưu lượng lớn hơn 0 trong 1 giây nên không gây cảnh báo. Biểu đồ phía dưới video tô đỏ các đoạn cảnh báo."),
    ("Mẹo để có số liệu tốt",
     "• Camera đứng yên, không zoom thay đổi giữa lúc calib và lúc quay.\n"
     "• Vật dùng làm thước phải nằm CÙNG MẶT PHẲNG với dòng bọt (cùng khoảng cách tới camera).\n"
     "• Nền sáng đều (đèn nền), bọt tách rời nhau, ít bọt chồng lên nhau.\n"
     "• Video đủ nhanh: bọt không dịch chuyển quá một đường kính giữa hai khung.\n"
     "• Nếu có độ sâu nước, nhập ở mục Nâng cao để quy đổi thể tích về áp suất khí quyển."),
    ("Giả định và hạn chế (đọc kỹ)",
     "• Chỉ dùng MỘT camera: không đo được chiều sâu của bọt. Thể tích dựa vào giả định bọt đối xứng; độ chính xác không thể so "
     "với hệ thống hai camera trong phòng thí nghiệm.\n"
     "• Phần mềm CHƯA được kiểm chứng trên video thật có số đo đối chứng.\n"
     "• Bọt chồng nhau, bọt trong suốt, khúc xạ qua thành ống, và bọt nằm lệch mặt phẳng calib đều gây sai số, nhưng khoảng giá "
     "trị hiển thị KHÔNG bao gồm các sai số này.\n"
     "• Quy đổi độ sâu giả định khí lý tưởng và nhiệt độ không đổi.\n"
     "• Công cụ chỉ quan sát và cảnh báo, không nối với bất kỳ thiết bị điều khiển nào."),
]


class HelpWindow(tk.Toplevel):
    def __init__(self, parent, on_dismiss_change=None, dismissed=False):
        super().__init__(parent)
        self.title("Hướng dẫn sử dụng")
        self.configure(bg=BG)
        self.geometry("760x640")
        self.transient(parent)
        top = tk.Frame(self, bg=BG)
        top.pack(fill="both", expand=True, padx=16, pady=14)
        tk.Label(top, text="Hướng dẫn sử dụng Bubble Tracker", bg=BG, fg=FG, font=(F, 16, "bold")).pack(anchor="w", pady=(0, 8))
        sb = tk.Scrollbar(top)
        sb.pack(side="right", fill="y")
        t = tk.Text(top, bg=PANEL, fg=FG, wrap="word", relief="flat", padx=14, pady=10, font=(F, 11), yscrollcommand=sb.set,
                    spacing1=2, spacing3=4)
        t.pack(fill="both", expand=True)
        sb.config(command=t.yview)
        t.tag_configure("h", font=(F, 13, "bold"), foreground=ACC, spacing1=14, spacing3=4)
        for title, body in HELP:
            t.insert("end", title + "\n", "h")
            t.insert("end", body + "\n")
        t.config(state="disabled")
        bottom = tk.Frame(self, bg=BG)
        bottom.pack(fill="x", padx=16, pady=(0, 14))
        self.var = tk.BooleanVar(value=dismissed)
        tk.Checkbutton(bottom, text="Không tự hiện hướng dẫn khi mở app", variable=self.var, bg=BG, fg=FG, selectcolor=CARD,
                       activebackground=BG, activeforeground=FG, highlightthickness=0, font=(F, 10),
                       command=lambda: on_dismiss_change and on_dismiss_change(self.var.get())).pack(side="left")
        Btn(bottom, "Đóng", self.destroy, primary=True).pack(side="right")
