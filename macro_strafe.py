"""
ZQSD - Macro Strafe FiveM
Maintenir la keybind => la macro enchaine les touches de deplacement selon le
motif choisi, avec le delai regle. Relacher => tout est relache.

La keybind clavier est interceptee par un hook bas niveau : quand la macro est
active, la touche n'arrive PAS au jeu (pas de lettre tapee). Hors FiveM (option
cochee) ou macro desactivee, la touche passe normalement.

Aucune dependance : Python 3 + tkinter + ctypes (Windows uniquement).
Les touches sont envoyees en scancode (position physique), donc ca marche
quelle que soit la disposition clavier (AZERTY : Z Q S D / A E).
"""
import ctypes
import ctypes.wintypes as wt
import json
import os
import sys
import threading
import time
import tkinter as tk

# --------------------------------------------------------------------------
# Win32
# --------------------------------------------------------------------------
user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
winmm = ctypes.WinDLL("winmm")

INPUT_KEYBOARD = 1
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_SCANCODE = 0x0008
ULONG_PTR = ctypes.c_size_t
LRESULT = ctypes.c_ssize_t

WH_KEYBOARD_LL = 13
WM_KEYDOWN, WM_KEYUP, WM_SYSKEYDOWN, WM_SYSKEYUP = 0x100, 0x101, 0x104, 0x105
WM_QUIT = 0x0012
LLKHF_INJECTED = 0x10
VK_ESCAPE = 0x1B


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wt.WORD), ("wScan", wt.WORD), ("dwFlags", wt.DWORD),
                ("time", wt.DWORD), ("dwExtraInfo", ULONG_PTR)]


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", wt.LONG), ("dy", wt.LONG), ("mouseData", wt.DWORD),
                ("dwFlags", wt.DWORD), ("time", wt.DWORD), ("dwExtraInfo", ULONG_PTR)]


class _INPUTUNION(ctypes.Union):
    _fields_ = [("ki", KEYBDINPUT), ("mi", MOUSEINPUT)]


class INPUT(ctypes.Structure):
    _anonymous_ = ("u",)
    _fields_ = [("type", wt.DWORD), ("u", _INPUTUNION)]


class KBDLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [("vkCode", wt.DWORD), ("scanCode", wt.DWORD), ("flags", wt.DWORD),
                ("time", wt.DWORD), ("dwExtraInfo", ULONG_PTR)]


HOOKPROC = ctypes.WINFUNCTYPE(LRESULT, ctypes.c_int, wt.WPARAM, wt.LPARAM)

user32.SendInput.argtypes = (wt.UINT, ctypes.POINTER(INPUT), ctypes.c_int)
user32.GetAsyncKeyState.restype = ctypes.c_short
user32.SetWindowsHookExW.argtypes = (ctypes.c_int, HOOKPROC, wt.HINSTANCE, wt.DWORD)
user32.SetWindowsHookExW.restype = wt.HHOOK
user32.CallNextHookEx.argtypes = (wt.HHOOK, ctypes.c_int, wt.WPARAM, wt.LPARAM)
user32.CallNextHookEx.restype = LRESULT
user32.UnhookWindowsHookEx.argtypes = (wt.HHOOK,)
user32.GetMessageW.argtypes = (ctypes.POINTER(wt.MSG), wt.HWND, wt.UINT, wt.UINT)
user32.PostThreadMessageW.argtypes = (wt.DWORD, wt.UINT, wt.WPARAM, wt.LPARAM)
user32.GetForegroundWindow.restype = wt.HWND
user32.GetWindowThreadProcessId.argtypes = (wt.HWND, ctypes.POINTER(wt.DWORD))
kernel32.OpenProcess.restype = wt.HANDLE
kernel32.GetModuleHandleW.restype = wt.HMODULE


def send_scan(scan: int, up: bool) -> None:
    flags = KEYEVENTF_SCANCODE | (KEYEVENTF_KEYUP if up else 0)
    inp = INPUT(type=INPUT_KEYBOARD, ki=KEYBDINPUT(0, scan, flags, 0, 0))
    user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT))


def is_down(vk: int) -> bool:
    return bool(user32.GetAsyncKeyState(vk) & 0x8000)


def foreground_exe() -> str:
    hwnd = user32.GetForegroundWindow()
    pid = wt.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    h = kernel32.OpenProcess(0x1000, False, pid.value)  # QUERY_LIMITED_INFORMATION
    if not h:
        return ""
    try:
        buf = ctypes.create_unicode_buffer(520)
        size = wt.DWORD(520)
        if kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):
            return os.path.basename(buf.value).lower()
        return ""
    finally:
        kernel32.CloseHandle(h)


# Boutons souris acceptes comme keybind (clic gauche/droit exclus : tir / visee)
MOUSE_VKS = {0x04: "CLIC MOLETTE", 0x05: "SOURIS 4", 0x06: "SOURIS 5"}


def vk_name(vk: int) -> str:
    if vk in MOUSE_VKS:
        return MOUSE_VKS[vk]
    scan = user32.MapVirtualKeyW(vk, 0)
    buf = ctypes.create_unicode_buffer(32)
    if scan and user32.GetKeyNameTextW(scan << 16, buf, 32):
        return buf.value.upper()
    return f"VK {vk:#04x}"


# --------------------------------------------------------------------------
# Motifs (scancodes physiques ; noms AZERTY)
# --------------------------------------------------------------------------
SC = {"Z": 0x11, "Q": 0x1E, "S": 0x1F, "D": 0x20, "A": 0x10, "E": 0x12}
MACRO_SCANS = set(SC.values())

# Chaque etape = touches maintenues ensemble pendant le delai.
# "PENCHER" : chaque pas lateral est accompagne de la touche de penche
# du meme cote (A a gauche avec Q, E a droite avec D).
PATTERNS = {
    "ZQSD": [["Z"], ["Q"], ["S"], ["D"]],
    "ZDSQ": [["Z"], ["D"], ["S"], ["Q"]],
    "DSQZ PENCHER": [["D", "E"], ["S"], ["Q", "A"], ["Z"]],
    "ZQSD PENCHER": [["Z"], ["Q", "A"], ["S"], ["D", "E"]],
}

CONFIG_PATH = os.path.join(
    os.path.dirname(sys.executable if getattr(sys, "frozen", False) else os.path.abspath(__file__)),
    "macro_strafe.json",
)
DEFAULTS = {"enabled": True, "pattern": "ZQSD", "vk": 0x57, "delay": 50, "fivem_only": True}


def load_config() -> dict:
    cfg = dict(DEFAULTS)
    try:
        with open(CONFIG_PATH, encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            cfg.update({k: data[k] for k in DEFAULTS if k in data})
    except (OSError, ValueError):
        pass
    if cfg["pattern"] not in PATTERNS:
        cfg["pattern"] = DEFAULTS["pattern"]
    try:
        cfg["delay"] = min(max(int(cfg["delay"]), 10), 200)
        cfg["vk"] = int(cfg["vk"])
    except (TypeError, ValueError):
        cfg["delay"], cfg["vk"] = DEFAULTS["delay"], DEFAULTS["vk"]
    if not 0x04 <= cfg["vk"] <= 0xFE:
        cfg["vk"] = DEFAULTS["vk"]
    return cfg


def save_config(cfg: dict) -> None:
    try:
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2)
    except OSError:
        pass


# --------------------------------------------------------------------------
# Etat partage + hook clavier
# --------------------------------------------------------------------------
class State:
    def __init__(self, cfg: dict):
        self.cfg = cfg
        self.bind_down = False      # keybind clavier physiquement enfoncee
        self.bind_swallowed = False  # l'appui en cours a ete bloque (=> bloquer le relache aussi)
        self.capturing = False
        self.captured = None        # vk choisi pendant la capture (None = rien, -1 = annule)
        self.fg_ok = False          # FiveM au premier plan (mis a jour par le moteur)

    def target_ok(self) -> bool:
        c = self.cfg
        return c["enabled"] and (not c["fivem_only"] or self.fg_ok)

    def bind_pressed(self) -> bool:
        vk = self.cfg["vk"]
        return is_down(vk) if vk in MOUSE_VKS else self.bind_down


class KeyboardHook(threading.Thread):
    def __init__(self, state: State):
        super().__init__(daemon=True)
        self.state = state
        self.tid = 0
        self._proc = HOOKPROC(self._callback)  # garder la reference (sinon crash)

    def _callback(self, code, wparam, lparam):
        if code == 0:
            kb = ctypes.cast(lparam, ctypes.POINTER(KBDLLHOOKSTRUCT)).contents
            if not kb.flags & LLKHF_INJECTED:  # ignore nos propres SendInput
                if self._handle(kb.vkCode, wparam in (WM_KEYDOWN, WM_SYSKEYDOWN)):
                    return 1  # touche bloquee
        return user32.CallNextHookEx(None, code, wparam, lparam)

    def _handle(self, vk: int, down: bool) -> bool:
        s = self.state
        if s.capturing:
            if down and s.captured is None:
                s.captured = -1 if vk == VK_ESCAPE else vk
            return True  # rien ne fuit pendant la capture
        if vk != s.cfg["vk"]:
            return False
        if down:
            if not s.bind_down:  # premier appui (pas l'auto-repeat)
                s.bind_swallowed = s.target_ok()
            s.bind_down = True
        else:
            s.bind_down = False
        return s.bind_swallowed

    def run(self):
        self.tid = kernel32.GetCurrentThreadId()
        hook = user32.SetWindowsHookExW(WH_KEYBOARD_LL, self._proc, kernel32.GetModuleHandleW(None), 0)
        if not hook:
            return
        msg = wt.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            pass
        user32.UnhookWindowsHookEx(hook)

    def stop(self):
        if self.tid:
            user32.PostThreadMessageW(self.tid, WM_QUIT, 0, 0)


# --------------------------------------------------------------------------
# Moteur
# --------------------------------------------------------------------------
class Engine(threading.Thread):
    def __init__(self, state: State):
        super().__init__(daemon=True)
        self.state = state
        self.running = True
        self.held: set[int] = set()
        self._fg_next = 0.0

    def _refresh_fg(self):
        now = time.perf_counter()
        if now >= self._fg_next:
            self._fg_next = now + 0.1
            self.state.fg_ok = "fivem" in foreground_exe()

    def _press(self, keys):
        scans = {SC[k] for k in keys}
        for sc in self.held - scans:
            send_scan(sc, True)
        for sc in scans - self.held:
            send_scan(sc, False)
        self.held = scans

    def _release_all(self):
        for sc in self.held:
            send_scan(sc, True)
        self.held = set()

    def _active(self) -> bool:
        self._refresh_fg()
        s = self.state
        return not s.capturing and s.target_ok() and s.bind_pressed()

    def run(self):
        winmm.timeBeginPeriod(1)
        try:
            while self.running:
                if not self._active():
                    if self.held:
                        self._release_all()
                    time.sleep(0.002)
                    continue
                for step in PATTERNS[self.state.cfg["pattern"]]:
                    if not self.running or not self._active():
                        break
                    self._press(step)
                    end = time.perf_counter() + self.state.cfg["delay"] / 1000
                    while time.perf_counter() < end and self.running and self._active():
                        time.sleep(0.001)
        finally:
            self._release_all()
            winmm.timeEndPeriod(1)


# --------------------------------------------------------------------------
# Interface
# --------------------------------------------------------------------------
BG = "#120d1c"
PANEL = "#1c1530"
LINE = "#2a2140"
PURPLE = "#8b45f0"
PURPLE_HI = "#a66bff"
PURPLE_DK = "#4a1d9e"
TEXT = "#f2eefa"
MUTED = "#8f86a6"
FONT = "Segoe UI"


class Slider(tk.Canvas):
    def __init__(self, master, lo, hi, value, on_change, on_commit, width=160):
        super().__init__(master, width=width, height=24, bg=BG, highlightthickness=0, cursor="hand2")
        self.lo, self.hi, self.value, self.w = lo, hi, value, width
        self.on_change, self.on_commit = on_change, on_commit
        self.bind("<Button-1>", self._drag)
        self.bind("<B1-Motion>", self._drag)
        self.bind("<ButtonRelease-1>", lambda e: self.on_commit())
        self.bind("<MouseWheel>", self._wheel)
        self._draw()

    def _x(self):
        return 10 + (self.value - self.lo) / (self.hi - self.lo) * (self.w - 20)

    def _draw(self):
        self.delete("all")
        x = self._x()
        self.create_line(10, 12, self.w - 10, 12, fill=LINE, width=6, capstyle="round")
        self.create_line(10, 12, x, 12, fill=PURPLE, width=6, capstyle="round")
        self.create_oval(x - 9, 3, x + 9, 21, fill=PURPLE_HI, outline="")

    def _drag(self, e):
        ratio = min(max((e.x - 10) / (self.w - 20), 0), 1)
        self.set(round(self.lo + ratio * (self.hi - self.lo)))

    def _wheel(self, e):
        self.set(self.value + (5 if e.delta > 0 else -5))
        self.on_commit()

    def set(self, v):
        v = min(max(int(v), self.lo), self.hi)
        if v != self.value:
            self.value = v
            self._draw()
            self.on_change(v)


class App:
    def __init__(self):
        self.cfg = load_config()
        self.state = State(self.cfg)
        self.hook = KeyboardHook(self.state)
        self.engine = Engine(self.state)

        r = self.root = tk.Tk()
        r.title("ZQSD - Macro Strafe")
        r.configure(bg=BG)
        r.resizable(False, False)
        r.attributes("-topmost", True)
        r.protocol("WM_DELETE_WINDOW", self.quit)

        self._logo()
        tk.Label(r, text="MACRO STRAFE", bg=BG, fg=PURPLE_HI, font=(FONT, 22, "bold")).pack()
        tk.Label(r, text="FiveM  •  Strafe automatique", bg=BG, fg=MUTED, font=(FONT, 9)).pack()
        self._sep()

        body = tk.Frame(r, bg=BG)
        body.pack(fill="x", padx=28)

        self.v_enabled = tk.BooleanVar(value=self.cfg["enabled"])
        self._check(body, "Activer la macro", self.v_enabled, big=True).pack(anchor="w", pady=(0, 4))
        self.v_fivem = tk.BooleanVar(value=self.cfg["fivem_only"])
        self._check(body, "Uniquement quand FiveM est au premier plan", self.v_fivem).pack(anchor="w")

        tk.Label(body, text="CHOISISSEZ LA MACRO", bg=BG, fg=MUTED,
                 font=(FONT, 8, "bold")).pack(anchor="w", pady=(14, 6))
        grid = tk.Frame(body, bg=BG)
        grid.pack(fill="x")
        grid.columnconfigure((0, 1), weight=1)
        self.v_pattern = tk.StringVar(value=self.cfg["pattern"])
        for i, name in enumerate(PATTERNS):
            tk.Radiobutton(grid, text=name, value=name, variable=self.v_pattern, command=self._sync,
                           bg=BG, fg=TEXT, selectcolor=PANEL, activebackground=BG,
                           activeforeground=PURPLE_HI, font=(FONT, 10, "bold"), bd=0,
                           highlightthickness=0, cursor="hand2", takefocus=0
                           ).grid(row=i // 2, column=i % 2, sticky="w", pady=4)

        self._sep()
        row = tk.Frame(r, bg=BG)
        row.pack(fill="x", padx=28)
        left = tk.Frame(row, bg=BG)
        left.pack(side="left")
        tk.Label(left, text="KEYBIND STRAFE", bg=BG, fg=MUTED, font=(FONT, 8, "bold")).pack(anchor="w")
        self.bind_btn = tk.Label(left, text=vk_name(self.cfg["vk"]), bg=PANEL, fg=TEXT, width=11,
                                 font=(FONT, 10, "bold"), pady=5, cursor="hand2",
                                 highlightthickness=2, highlightbackground=TEXT)
        self.bind_btn.pack(anchor="w", pady=(6, 0))
        self.bind_btn.bind("<Button-1>", lambda e: self._start_capture())

        right = tk.Frame(row, bg=BG)
        right.pack(side="left", padx=(26, 0), fill="x", expand=True)
        tk.Label(right, text="DELAY STRAFE", bg=BG, fg=MUTED, font=(FONT, 8, "bold")).pack(anchor="w")
        srow = tk.Frame(right, bg=BG)
        srow.pack(anchor="w", pady=(8, 0))
        Slider(srow, 10, 200, self.cfg["delay"], self._on_delay,
               lambda: save_config(self.cfg)).pack(side="left")
        self.delay_lbl = tk.Label(srow, text=f"{self.cfg['delay']} ms", bg=BG, fg=PURPLE_HI,
                                  font=(FONT, 11, "bold"), width=6, anchor="e")
        self.delay_lbl.pack(side="left")

        self.status = tk.Label(r, bg=BG, fg=MUTED, font=(FONT, 9))
        self.status.pack(pady=(16, 0))

        quit_btn = tk.Label(r, text="QUITTER", bg=PURPLE, fg="white", font=(FONT, 11, "bold"),
                            pady=9, cursor="hand2")
        quit_btn.pack(fill="x", padx=28, pady=(8, 22))
        quit_btn.bind("<Button-1>", lambda e: self.quit())
        quit_btn.bind("<Enter>", lambda e: quit_btn.config(bg=PURPLE_HI))
        quit_btn.bind("<Leave>", lambda e: quit_btn.config(bg=PURPLE))

        self.v_enabled.trace_add("write", lambda *a: self._sync())
        self.v_fivem.trace_add("write", lambda *a: self._sync())
        r.update_idletasks()
        r.geometry(f"{max(420, r.winfo_reqwidth())}x{r.winfo_reqheight()}")
        self.hook.start()
        self.engine.start()
        self._tick_status()

    # ---- widgets ---------------------------------------------------------
    def _logo(self):
        c = tk.Canvas(self.root, width=420, height=96, bg=BG, highlightthickness=0)
        c.pack(pady=(14, 0))
        font = ("Segoe UI Black", 58, "bold")
        x, y = 210, 50
        for dx, dy in [(-5, 0), (5, 0), (0, -5), (0, 5), (-4, -4), (4, 4), (-4, 4), (4, -4)]:
            c.create_text(x + dx, y + dy, text="ZQSD", font=font, fill=PURPLE_DK)
        for d in range(6, 0, -1):  # profondeur
            c.create_text(x + d, y + d, text="ZQSD", font=font, fill=PURPLE)
        c.create_text(x - 2, y - 2, text="ZQSD", font=font, fill="#ffffff")

    def _sep(self):
        tk.Frame(self.root, bg=LINE, height=1).pack(fill="x", padx=28, pady=14)

    def _check(self, master, text, var, big=False):
        return tk.Checkbutton(master, text=text, variable=var, bg=BG, fg=TEXT if big else MUTED,
                              selectcolor=PANEL, activebackground=BG, activeforeground=PURPLE_HI,
                              font=(FONT, 12 if big else 9, "bold" if big else "normal"),
                              bd=0, highlightthickness=0, cursor="hand2", takefocus=0)

    # ---- logique ---------------------------------------------------------
    def _sync(self):
        self.cfg["enabled"] = self.v_enabled.get()
        self.cfg["fivem_only"] = self.v_fivem.get()
        self.cfg["pattern"] = self.v_pattern.get()
        save_config(self.cfg)

    def _on_delay(self, v):
        self.cfg["delay"] = v
        self.delay_lbl.config(text=f"{v} ms")

    def _start_capture(self):
        if self.state.capturing:
            return
        self.state.captured = None
        self.state.capturing = True
        self.bind_btn.config(text="APPUIE...", fg=PURPLE_HI, highlightbackground=PURPLE_HI)
        # on attend que le clic qui a ouvert la capture soit relache
        self.root.after(200, self._poll_capture)

    def _poll_capture(self):
        s = self.state
        vk = s.captured  # touche clavier (via le hook)
        if vk is None:
            vk = next((m for m in MOUSE_VKS if is_down(m)), None)  # bouton souris
        if vk is None:
            self.root.after(10, self._poll_capture)
            return
        if vk != -1:
            self.cfg["vk"] = vk
            s.bind_down = s.bind_swallowed = False
            save_config(self.cfg)
        self.bind_btn.config(text=vk_name(self.cfg["vk"]), fg=TEXT, highlightbackground=TEXT)
        self.root.after(250, self._end_capture)  # laisse le temps de relacher la touche

    def _end_capture(self):
        self.state.captured = None
        self.state.capturing = False

    def _tick_status(self):
        s = self.state
        name = vk_name(self.cfg["vk"])
        if s.capturing:
            txt, col = "Appuie sur une touche ou Souris 4/5 (Échap = annuler)", PURPLE_HI
        elif not self.cfg["enabled"]:
            txt, col = "Macro désactivée", MUTED
        elif self.engine.held:
            txt, col = "● STRAFE EN COURS", PURPLE_HI
        elif self.cfg["fivem_only"] and not s.fg_ok:
            txt, col = "En attente de FiveM (macro inactive ailleurs)", MUTED
        else:
            txt, col = f"Prêt — maintiens [{name}]", MUTED
        self.status.config(text=txt, fg=col)
        self.root.after(80, self._tick_status)

    def quit(self):
        self.engine.running = False
        self.hook.stop()
        self.engine.join(timeout=0.5)
        save_config(self.cfg)
        self.root.destroy()

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    App().run()
