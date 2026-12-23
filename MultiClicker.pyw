"""MultiClicker for Windows - نقر متزامن على عدة نوافذ.
F6 = إضافة النقطة تحت المؤشر   |   F8 = ابدأ / أوقف
"""
import ctypes
import ctypes.wintypes as wt
import os
import sys
import threading
import time
import tkinter as tk
from tkinter import ttk

ctypes.windll.shcore.SetProcessDpiAwareness(2) if hasattr(ctypes.windll, "shcore") else None
u32 = ctypes.windll.user32
u32.WindowFromPoint.argtypes = [wt.POINT]
u32.WindowFromPoint.restype = wt.HWND
u32.PostMessageW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
u32.IsWindow.argtypes = [wt.HWND]
u32.GetAncestor.argtypes = [wt.HWND, wt.UINT]
u32.GetAncestor.restype = wt.HWND
u32.GetWindowTextW.argtypes = [wt.HWND, wt.LPWSTR, ctypes.c_int]
u32.ScreenToClient.argtypes = [wt.HWND, ctypes.POINTER(wt.POINT)]
u32.ClientToScreen.argtypes = [wt.HWND, ctypes.POINTER(wt.POINT)]

WM_MOUSEMOVE, WM_LBUTTONDOWN, WM_LBUTTONUP = 0x0200, 0x0201, 0x0202
MK_LBUTTON = 1
GA_ROOT = 2
MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP = 0x0002, 0x0004


def title_of(hwnd):
    buf = ctypes.create_unicode_buffer(256)
    u32.GetWindowTextW(hwnd, buf, 256)
    return buf.value


GWL_EXSTYLE = -20
WS_EX_LAYERED, WS_EX_TRANSPARENT, WS_EX_TOOLWINDOW, WS_EX_NOACTIVATE = 0x80000, 0x20, 0x80, 0x08000000
u32.GetWindowLongW.argtypes = [wt.HWND, ctypes.c_int]
u32.SetWindowLongW.argtypes = [wt.HWND, ctypes.c_int, ctypes.c_long]
u32.IsWindowVisible.argtypes = [wt.HWND]
u32.IsIconic.argtypes = [wt.HWND]
u32.GetWindow.argtypes = [wt.HWND, wt.UINT]
u32.GetWindow.restype = wt.HWND
u32.GetWindowRect.argtypes = [wt.HWND, ctypes.POINTER(wt.RECT)]
SIZE = 34
TRANSP = "#010203"


class Marker:
    """دائرة مرقّمة شفافة للنقر فوق النقطة المحددة على الشاشة."""
    def __init__(self, root, num):
        self.win = tk.Toplevel(root)
        w = self.win
        w.overrideredirect(True)
        w.attributes("-topmost", True)
        w.attributes("-transparentcolor", TRANSP)
        w.config(bg=TRANSP)
        w.geometry(f"{SIZE}x{SIZE}+-100+-100")
        self.cv = tk.Canvas(w, width=SIZE, height=SIZE, bg=TRANSP, highlightthickness=0)
        self.cv.pack()
        self.num = num
        self.sel = False
        self.shown = True
        self.draw()
        w.update_idletasks()
        h = u32.GetAncestor(w.winfo_id(), GA_ROOT) or w.winfo_id()
        st = u32.GetWindowLongW(h, GWL_EXSTYLE)
        u32.SetWindowLongW(h, GWL_EXSTYLE, st | WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE)

    def draw(self):
        c = self.cv
        c.delete("all")
        col = "#ffd600" if self.sel else "#e53935"
        m = SIZE // 2
        c.create_oval(2, 2, SIZE - 2, SIZE - 2, outline=col, width=3, fill="#220000" if not self.sel else "#332b00", stipple="gray50")
        c.create_line(m, 0, m, SIZE, fill=col)
        c.create_line(0, m, SIZE, m, fill=col)
        c.create_text(m + 9, m - 9, text=str(self.num), fill="white", font=("Tahoma", 10, "bold"))

    def move(self, x, y, show):
        if show != self.shown:
            (self.win.deiconify if show else self.win.withdraw)()
            self.shown = show
        if show:
            self.win.geometry(f"{SIZE}x{SIZE}+{x - SIZE // 2}+{y - SIZE // 2}")
            self.win.attributes("-topmost", True)

    def set_sel(self, sel):
        if sel != self.sel:
            self.sel = sel
            self.draw()

    def destroy(self):
        self.win.destroy()


class Point:
    def __init__(self, hwnd, cx, cy, sx, sy):
        self.hwnd, self.cx, self.cy, self.sx, self.sy = hwnd, cx, cy, sx, sy
        root = u32.GetAncestor(hwnd, GA_ROOT)
        self.title = title_of(root) or title_of(hwnd) or "(بدون عنوان)"


def post_click(p):
    if not u32.IsWindow(p.hwnd):
        return False
    lp = (p.cy << 16) | (p.cx & 0xFFFF)
    u32.PostMessageW(p.hwnd, WM_MOUSEMOVE, 0, lp)
    u32.PostMessageW(p.hwnd, WM_LBUTTONDOWN, MK_LBUTTON, lp)
    u32.PostMessageW(p.hwnd, WM_LBUTTONUP, 0, lp)
    return True


def real_click(p):
    if not u32.IsWindow(p.hwnd):
        return False
    pt = wt.POINT(p.cx, p.cy)
    u32.ClientToScreen(p.hwnd, ctypes.byref(pt))  # يتبع النافذة لو تحركت
    u32.SetCursorPos(pt.x, pt.y)
    u32.mouse_event(MOUSEEVENTF_LEFTDOWN, 0, 0, 0, 0)
    u32.mouse_event(MOUSEEVENTF_LEFTUP, 0, 0, 0, 0)
    return True


class App:
    def __init__(self, root):
        self.root = root
        root.title("MultiClicker")
        try:
            root.iconbitmap(default=os.path.join(getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__))), "icon.ico"))
        except tk.TclError:
            pass
        root.attributes("-topmost", True)
        root.geometry("480x680")
        root.minsize(480, 680)
        self.points = []
        self.markers = []
        self.show_markers = tk.BooleanVar(value=True)
        self.running = False
        self.stop_evt = threading.Event()
        self.ok = self.fail = self.round = 0
        self.lock = threading.Lock()

        f = ttk.Frame(root, padding=10)
        f.pack(fill="both", expand=True)
        ttk.Label(f, text="اضغط «أضف نقطة» فتُعتَّم الشاشة، ثم انقر بالأيسر على المكان المطلوب.\nالنقرة تحدّد المكان فقط ولا تصل للنافذة. (F6 = التقاط فوري للمؤشر)").pack(anchor="w")
        bar = ttk.Frame(f); bar.pack(fill="x", pady=6)
        ttk.Button(bar, text="＋ أضف نقطة", command=self.add_delayed).pack(side="left")
        ttk.Button(bar, text="حذف المحدد", command=self.del_sel).pack(side="left", padx=6)
        ttk.Button(bar, text="مسح الكل", command=self.clear).pack(side="left")

        ttk.Checkbutton(f, text="أظهر علامات النقاط على الشاشة (الأصفر = المحدد في القائمة)", variable=self.show_markers).pack(anchor="w")
        self.cursor_lbl = ttk.Label(f, text="")
        self.cursor_lbl.pack(anchor="w")
        self.lb = tk.Listbox(f, height=7, selectmode="extended")
        self.lb.pack(fill="both", expand=True)

        g = ttk.Frame(f); g.pack(fill="x", pady=8)
        ttk.Label(g, text="عدد المرات (0 = بلا نهاية):").grid(row=0, column=0, sticky="w")
        self.times = tk.IntVar(value=10)
        ttk.Spinbox(g, from_=0, to=10**9, textvariable=self.times, width=10).grid(row=0, column=1)
        ttk.Label(g, text="الفاصل بين الجولات (ms):").grid(row=1, column=0, sticky="w")
        self.delay = tk.IntVar(value=0)
        ttk.Spinbox(g, from_=0, to=10**6, textvariable=self.delay, width=10).grid(row=1, column=1)
        self.mode = tk.StringVar(value="bg")
        ttk.Radiobutton(f, text="خلفي متزامن (PostMessage): كل النوافذ معًا بدون تحريك الماوس", variable=self.mode, value="bg").pack(anchor="w")
        ttk.Radiobutton(f, text="نقر حقيقي (يحرّك الماوس، تتابع سريع جدًا): للتطبيقات التي ترفض الخلفي", variable=self.mode, value="real").pack(anchor="w")

        b = ttk.Frame(f); b.pack(fill="x", pady=8)
        self.btn = ttk.Button(b, text="▶ ابدأ (F8)", command=self.toggle)
        self.btn.pack(fill="x")
        self.status = ttk.Label(f, text="جاهز")
        self.status.pack(anchor="w")

        self._keys = {0x75: False, 0x77: False}  # F6, F8
        self.poll()

    # ---- النقاط ----
    def capture(self, pos=None):
        pt = wt.POINT()
        if pos:
            pt.x, pt.y = pos
        else:
            u32.GetCursorPos(ctypes.byref(pt))
        hwnd = u32.WindowFromPoint(pt)
        if not hwnd:
            return
        sx, sy = pt.x, pt.y
        c = wt.POINT(sx, sy)
        u32.ScreenToClient(hwnd, ctypes.byref(c))
        p = Point(hwnd, c.x, c.y, sx, sy)
        self.points.append(p)
        self.markers.append(Marker(self.root, len(self.points)))
        self.refresh()

    def add_delayed(self):
        """يعتم الشاشة بطبقة؛ انقر يسار على الهدف (النقرة تُستهلك ولا تصل للنافذة). Esc أو يمين = إلغاء."""
        if getattr(self, "picking", False):
            return
        self.picking = True
        self.root.withdraw()
        vx, vy = u32.GetSystemMetrics(76), u32.GetSystemMetrics(77)
        vw, vh = u32.GetSystemMetrics(78), u32.GetSystemMetrics(79)
        ov = tk.Toplevel(self.root)
        ov.overrideredirect(True)
        ov.attributes("-topmost", True)
        ov.attributes("-alpha", 0.35)
        ov.config(bg="black", cursor="crosshair")
        ov.geometry(f"{vw}x{vh}{vx:+d}{vy:+d}")
        cv = tk.Canvas(ov, bg="black", highlightthickness=0, cursor="crosshair")
        cv.pack(fill="both", expand=True)
        cv.create_text(vw // 2, 40, fill="white", font=("Tahoma", 18, "bold"),
                       text="انقر بزر الماوس الأيسر على المكان المطلوب  —  Esc أو زر يمين = إلغاء")
        ov.focus_force()
        ov.update_idletasks()
        ovh = u32.GetAncestor(ov.winfo_id(), GA_ROOT) or ov.winfo_id()
        state = {"pos": None}

        def under(x, y):
            """أعلى نافذة مرئية تحت النقطة (بتجاوز الطبقة)."""
            h = u32.GetWindow(ovh, 2)  # GW_HWNDNEXT
            r = wt.RECT()
            while h:
                if u32.IsWindowVisible(h) and not u32.IsIconic(h):
                    ex = u32.GetWindowLongW(h, GWL_EXSTYLE)
                    if not ex & WS_EX_TRANSPARENT:
                        u32.GetWindowRect(h, ctypes.byref(r))
                        if r.left <= x < r.right and r.top <= y < r.bottom:
                            return title_of(h) or "(بدون عنوان)"
                h = u32.GetWindow(h, 2)
            return ""

        def motion(e):
            cv.delete("cross")
            x, y = e.x, e.y
            cv.create_line(0, y, vw, y, fill="#ff5252", tags="cross")
            cv.create_line(x, 0, x, vh, fill="#ff5252", tags="cross")
            cv.create_oval(x - 8, y - 8, x + 8, y + 8, outline="#ffd600", width=2, tags="cross")
            t = under(e.x_root, e.y_root)
            cv.create_text(x + 16, y + 22, anchor="w", fill="#ffd600", font=("Tahoma", 12, "bold"),
                           text=f"({e.x_root},{e.y_root})  {t[:40]}", tags="cross")

        def press(e):
            state["pos"] = (e.x_root, e.y_root)

        def finish(cancel):
            ov.destroy()
            self.root.deiconify()
            self.picking = False
            if not cancel and state["pos"]:
                self.root.after(80, lambda: self.capture(state["pos"]))

        cv.bind("<Motion>", motion)
        cv.bind("<ButtonPress-1>", press)
        cv.bind("<ButtonRelease-1>", lambda e: finish(False))  # الإفلات يُستهلك أيضًا
        cv.bind("<ButtonPress-3>", lambda e: finish(True))
        ov.bind("<Escape>", lambda e: finish(True))
        cv.focus_set()

    def del_sel(self):
        for i in reversed(self.lb.curselection()):
            del self.points[i]
            self.markers.pop(i).destroy()
        self.refresh()

    def clear(self):
        self.points.clear()
        for m in self.markers:
            m.destroy()
        self.markers.clear()
        self.lb.delete(0, "end")

    def refresh(self):
        self.lb.delete(0, "end")
        for i, (p, m) in enumerate(zip(self.points, self.markers), 1):
            m.num = i
            m.draw()
            self.lb.insert("end", f"{i}. {p.title[:40]}  @({p.cx},{p.cy})")

    # ---- التشغيل ----
    def toggle(self):
        if self.running:
            self.stop_evt.set()
        else:
            self.start()

    def start(self):
        if not self.points:
            self.status.config(text="أضف نقطة أولًا")
            return
        times, delay = max(0, self.times.get()), max(0, self.delay.get()) / 1000
        self.running = True
        self.stop_evt.clear()
        self.ok = self.fail = self.round = 0
        self.btn.config(text="■ أوقف (F8)")
        pts = list(self.points)
        if self.mode.get() == "bg":
            barrier = threading.Barrier(len(pts))
            self.alive = len(pts)
            for p in pts:
                threading.Thread(target=self.worker, args=(p, times, delay, barrier), daemon=True).start()
        else:
            self.alive = 1
            threading.Thread(target=self.real_worker, args=(pts, times, delay), daemon=True).start()

    def worker(self, p, times, delay, barrier):
        # خيط لكل نافذة: كلها تنطلق معًا ثم تنقر بأقصى سرعة
        n = 0
        try:
            barrier.wait()
        except threading.BrokenBarrierError:
            pass
        nxt = time.perf_counter()
        while not self.stop_evt.is_set() and (times == 0 or n < times):
            if time.perf_counter() >= nxt:
                r = post_click(p)
                n += 1
                with self.lock:
                    if r: self.ok += 1
                    else: self.fail += 1
                    self.round = max(self.round, n)
                nxt = time.perf_counter() + delay
            elif delay > 0.005:
                time.sleep(0.001)
        with self.lock:
            self.alive -= 1

    def real_worker(self, pts, times, delay):
        n = 0
        while not self.stop_evt.is_set() and (times == 0 or n < times):
            for p in pts:
                r = real_click(p)
                with self.lock:
                    if r: self.ok += 1
                    else: self.fail += 1
            n += 1
            self.round = n
            if delay: time.sleep(delay)
        with self.lock:
            self.alive -= 1

    def update_markers(self):
        sel = set(self.lb.curselection())
        for i, (p, m) in enumerate(zip(self.points, self.markers)):
            m.set_sel(i in sel)
            ok = self.show_markers.get() and u32.IsWindow(p.hwnd)
            root = u32.GetAncestor(p.hwnd, GA_ROOT) if ok else None
            ok = ok and root and u32.IsWindowVisible(root) and not u32.IsIconic(root)
            if ok:
                pt = wt.POINT(p.cx, p.cy)
                u32.ClientToScreen(p.hwnd, ctypes.byref(pt))
                m.move(pt.x, pt.y, True)
            else:
                m.move(0, 0, False)
        c = wt.POINT()
        u32.GetCursorPos(ctypes.byref(c))
        h = u32.WindowFromPoint(c)
        t = title_of(u32.GetAncestor(h, GA_ROOT)) if h else ""
        self.cursor_lbl.config(text=f"المؤشر الآن: ({c.x},{c.y}) فوق: {t[:35] or '—'}   ← اضغط F6 لالتقاط الهدف")

    # ---- مؤقت الواجهة + اختصارات ----
    def poll(self):
        for vk, name in ((0x75, "f6"), (0x77, "f8")):
            down = bool(u32.GetAsyncKeyState(vk) & 0x8000)
            if down and not self._keys[vk]:
                (self.capture if name == "f6" else self.toggle)()
            self._keys[vk] = down
        self.update_markers()
        if self.running and self.alive <= 0:
            self.running = False
            self.btn.config(text="▶ ابدأ (F8)")
        self.status.config(text=f"{'يعمل' if self.running else 'متوقف'} — جولة {self.round} — نجح {self.ok} / فشل {self.fail}")
        self.root.after(80, self.poll)


if __name__ == "__main__":
    r = tk.Tk()
    App(r)
    r.mainloop()
