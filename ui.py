#!/usr/bin/env python3
"""
Steam Review Downloader — Modern Dark UI
Requires: pip install customtkinter
Run:      python ui.py
"""
from __future__ import annotations

import csv as csv_mod
import json
import os
import re
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox
import urllib.request

import customtkinter as ctk

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import steam_reviews as core

# ── Appearance ────────────────────────────────────────────────────────────────
ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

# Palette (Catppuccin Mocha-inspired)
C_BASE    = "#1e1e2e"   # window background
C_SURFACE = "#27273a"   # card background
C_OVERLAY = "#313145"   # input / textbox background
C_BORDER  = "#45475a"   # subtle borders
C_TEXT    = "#cdd6f4"   # primary text
C_SUBTEXT = "#a6adc8"   # muted labels
C_ACCENT  = "#89b4fa"   # blue accent  (buttons, progress)
C_GREEN   = "#a6e3a1"
C_RED     = "#f38ba8"
C_YELLOW  = "#f9e2af"
C_PURPLE  = "#cba6f7"

STEAM_APPDETAILS = "https://store.steampowered.com/api/appdetails?appids={}&filters=basic"
LANGUAGES = [
    "all", "english", "schinese", "tchinese", "japanese", "korean",
    "russian", "french", "german", "spanish", "portuguese", "italian",
    "polish", "thai", "brazilian", "turkish", "dutch", "hungarian",
    "romanian", "czech", "danish", "finnish", "norwegian", "swedish",
    "greek", "arabic", "ukrainian",
]


def lookup_game_name(appid: str) -> str | None:
    try:
        url = STEAM_APPDETAILS.format(appid)
        req = urllib.request.Request(url, headers={"User-Agent": core.USER_AGENT})
        with urllib.request.urlopen(req, timeout=10) as r:
            data = json.loads(r.read().decode("utf-8"))
        info = data.get(appid, {})
        if info.get("success"):
            return info["data"].get("name")
    except Exception:
        pass
    return None


# ── Reusable components ───────────────────────────────────────────────────────

class Card(ctk.CTkFrame):
    """A slightly raised card section with an optional title label."""
    def __init__(self, master, title: str = "", **kw):
        kw.setdefault("fg_color", C_SURFACE)
        kw.setdefault("corner_radius", 12)
        super().__init__(master, **kw)
        if title:
            ctk.CTkLabel(
                self, text=title,
                font=ctk.CTkFont(size=11, weight="bold"),
                text_color=C_SUBTEXT,
            ).pack(anchor="w", padx=16, pady=(12, 0))


class FieldLabel(ctk.CTkLabel):
    def __init__(self, master, text: str, **kw):
        kw.setdefault("font", ctk.CTkFont(size=12))
        kw.setdefault("text_color", C_SUBTEXT)
        kw.setdefault("anchor", "w")
        super().__init__(master, text=text, **kw)


def ghost_btn(master, text: str, command, width=90, height=34) -> ctk.CTkButton:
    """A secondary (ghost-style) button."""
    return ctk.CTkButton(
        master, text=text, command=command,
        width=width, height=height,
        fg_color=C_OVERLAY,
        hover_color=C_BORDER,
        text_color=C_TEXT,
        border_width=1,
        border_color=C_BORDER,
        font=ctk.CTkFont(size=12),
    )


# ── Main window ───────────────────────────────────────────────────────────────

class App(ctk.CTk):
    def __init__(self):
        super().__init__(fg_color=C_BASE)
        self.title("Steam Review Downloader")
        self.geometry("800x720")
        self.minsize(680, 600)
        self.resizable(True, True)

        self._stop_event = threading.Event()
        self._animating = False
        self._anim_pos  = 0.0
        self._anim_dir  = 1

        self._build()

    # ── Layout ────────────────────────────────────────────────────────────────

    def _build(self):
        # ── Header ────────────────────────────────────────────────────────────
        hdr = ctk.CTkFrame(self, fg_color="transparent")
        hdr.pack(fill="x", padx=24, pady=(22, 14))

        ctk.CTkLabel(
            hdr,
            text="Steam Review Downloader",
            font=ctk.CTkFont(size=24, weight="bold"),
            text_color=C_TEXT,
        ).pack(side="left")

        ctk.CTkLabel(
            hdr,
            text="Downloads all reviews via Steam's public API",
            font=ctk.CTkFont(size=12),
            text_color=C_SUBTEXT,
        ).pack(side="left", padx=(14, 0), pady=(6, 0))

        # ── Game card ─────────────────────────────────────────────────────────
        gc = Card(self, "GAME")
        gc.pack(fill="x", padx=20, pady=(0, 10))

        url_row = ctk.CTkFrame(gc, fg_color="transparent")
        url_row.pack(fill="x", padx=14, pady=(8, 6))

        self.url_var = tk.StringVar()
        self.url_entry = ctk.CTkEntry(
            url_row,
            textvariable=self.url_var,
            placeholder_text="Paste a Steam store URL, or just the app ID  (e.g. 620)",
            height=38,
            fg_color=C_OVERLAY,
            border_color=C_BORDER,
            text_color=C_TEXT,
            placeholder_text_color=C_BORDER,
            font=ctk.CTkFont(size=13),
        )
        self.url_entry.pack(side="left", fill="x", expand=True, padx=(0, 10))

        self.lookup_btn = ctk.CTkButton(
            url_row, text="Look up", width=88, height=38,
            fg_color=C_ACCENT, hover_color="#74a7e8",
            text_color="#1e1e2e", font=ctk.CTkFont(size=13, weight="bold"),
            command=self._lookup,
        )
        self.lookup_btn.pack(side="left")

        self.game_name_var = tk.StringVar(value="")
        ctk.CTkLabel(
            gc, textvariable=self.game_name_var,
            font=ctk.CTkFont(size=13), text_color=C_PURPLE,
            anchor="w",
        ).pack(anchor="w", padx=16, pady=(0, 12))

        # ── Filters card ──────────────────────────────────────────────────────
        fc = Card(self, "FILTERS")
        fc.pack(fill="x", padx=20, pady=(0, 10))

        frow1 = ctk.CTkFrame(fc, fg_color="transparent")
        frow1.pack(fill="x", padx=14, pady=(8, 10))

        for col_i, (label, attr, vals) in enumerate([
            ("Language",      "lang_var",  LANGUAGES),
            ("Review type",   "rtype_var", ["all", "positive", "negative"]),
            ("Purchase type", "ptype_var", ["all", "steam", "non_steam_purchase"]),
        ]):
            col = ctk.CTkFrame(frow1, fg_color="transparent")
            col.grid(row=0, column=col_i, sticky="w", padx=(0, 28))
            FieldLabel(col, text=label).pack(anchor="w", pady=(0, 4))
            var = tk.StringVar(value=vals[0])
            setattr(self, attr, var)
            ctk.CTkOptionMenu(
                col, variable=var, values=vals,
                width=168, height=32,
                fg_color=C_OVERLAY, button_color=C_BORDER,
                button_hover_color=C_ACCENT, text_color=C_TEXT,
                dropdown_fg_color=C_SURFACE, dropdown_hover_color=C_OVERLAY,
                font=ctk.CTkFont(size=12),
            ).pack(anchor="w")

        frow2 = ctk.CTkFrame(fc, fg_color="transparent")
        frow2.pack(fill="x", padx=14, pady=(0, 14))

        for label, attr, default, w, hint in [
            ("Max reviews",    "max_var",   "",    110, "blank = all"),
            ("Page delay (s)", "delay_var", "0.3",  80, ""),
        ]:
            col = ctk.CTkFrame(frow2, fg_color="transparent")
            col.pack(side="left", padx=(0, 28))
            FieldLabel(col, text=label).pack(anchor="w", pady=(0, 4))
            var = tk.StringVar(value=default)
            setattr(self, attr, var)
            ctk.CTkEntry(
                col, textvariable=var, width=w, height=32,
                fg_color=C_OVERLAY, border_color=C_BORDER,
                text_color=C_TEXT, placeholder_text=hint,
                placeholder_text_color=C_BORDER,
                font=ctk.CTkFont(size=12),
            ).pack(anchor="w")

        self.offtopic_var = tk.BooleanVar(value=False)
        offtopic_col = ctk.CTkFrame(frow2, fg_color="transparent")
        offtopic_col.pack(side="left", pady=(20, 0))
        ctk.CTkCheckBox(
            offtopic_col, text="Include review-bomb / off-topic reviews",
            variable=self.offtopic_var,
            font=ctk.CTkFont(size=12), text_color=C_TEXT,
            fg_color=C_ACCENT, hover_color="#74a7e8",
            checkmark_color="#1e1e2e",
        ).pack(anchor="w")

        # ── Export card ───────────────────────────────────────────────────────
        ec = Card(self, "EXPORT")
        ec.pack(fill="x", padx=20, pady=(0, 12))

        fmt_row = ctk.CTkFrame(ec, fg_color="transparent")
        fmt_row.pack(fill="x", padx=14, pady=(8, 10))
        FieldLabel(fmt_row, text="Format").pack(anchor="w", pady=(0, 6))

        self._fmt_var = tk.StringVar(value="JSON (.json)")
        ctk.CTkSegmentedButton(
            fmt_row,
            values=["JSON (.json)", "JSONL (.jsonl)", "CSV (.csv)"],
            variable=self._fmt_var,
            command=self._on_fmt_change,
            height=34,
            fg_color=C_OVERLAY,
            selected_color=C_ACCENT,
            selected_hover_color="#74a7e8",
            unselected_color=C_OVERLAY,
            unselected_hover_color=C_BORDER,
            text_color="#1e1e2e",
            text_color_disabled=C_SUBTEXT,
            font=ctk.CTkFont(size=12),
        ).pack(anchor="w")

        dest_row = ctk.CTkFrame(ec, fg_color="transparent")
        dest_row.pack(fill="x", padx=14, pady=(0, 14))
        FieldLabel(dest_row, text="Save to").pack(anchor="w", pady=(0, 6))

        dr2 = ctk.CTkFrame(dest_row, fg_color="transparent")
        dr2.pack(fill="x")
        self.dest_var = tk.StringVar()
        ctk.CTkEntry(
            dr2, textvariable=self.dest_var, height=34,
            fg_color=C_OVERLAY, border_color=C_BORDER,
            text_color=C_TEXT, placeholder_text="Output file path…",
            placeholder_text_color=C_BORDER,
            font=ctk.CTkFont(size=12),
        ).pack(side="left", fill="x", expand=True, padx=(0, 10))
        ghost_btn(dr2, "Browse…", self._browse, width=90, height=34).pack(side="left")

        # ── Action buttons ────────────────────────────────────────────────────
        btn_bar = ctk.CTkFrame(self, fg_color="transparent")
        btn_bar.pack(fill="x", padx=20, pady=(0, 12))

        self.start_btn = ctk.CTkButton(
            btn_bar, text="▶  Download", height=44, width=160,
            fg_color=C_ACCENT, hover_color="#74a7e8",
            text_color="#1e1e2e",
            font=ctk.CTkFont(size=15, weight="bold"),
            command=self._start,
        )
        self.start_btn.pack(side="left", padx=(0, 8))

        self.stop_btn = ctk.CTkButton(
            btn_bar, text="■  Stop", height=44, width=100,
            fg_color="#3d1a1a", hover_color="#5c2020",
            text_color=C_RED, border_width=1, border_color="#6b2020",
            font=ctk.CTkFont(size=13, weight="bold"),
            state="disabled",
            command=self._stop,
        )
        self.stop_btn.pack(side="left", padx=(0, 8))

        ghost_btn(btn_bar, "Clear log", self._clear_log, width=90, height=44).pack(side="left")

        self.open_btn = ghost_btn(
            btn_bar, "Open folder", self._open_folder, width=108, height=44)
        self.open_btn.configure(state="disabled")
        self.open_btn.pack(side="right")

        # ── Progress card ─────────────────────────────────────────────────────
        pc = Card(self, "PROGRESS")
        pc.pack(fill="both", expand=True, padx=20, pady=(0, 20))

        bar_row = ctk.CTkFrame(pc, fg_color="transparent")
        bar_row.pack(fill="x", padx=14, pady=(10, 4))

        self.progress = ctk.CTkProgressBar(
            bar_row, height=8, corner_radius=4,
            fg_color=C_OVERLAY,
            progress_color=C_ACCENT,
        )
        self.progress.set(0)
        self.progress.pack(side="left", fill="x", expand=True, padx=(0, 14))

        self.count_lbl = ctk.CTkLabel(
            bar_row, text="", width=170, anchor="e",
            font=ctk.CTkFont(size=12), text_color=C_SUBTEXT,
        )
        self.count_lbl.configure(text="")
        self.count_lbl.pack(side="right")

        self.status_var = tk.StringVar(value="Ready.")
        ctk.CTkLabel(
            pc, textvariable=self.status_var,
            font=ctk.CTkFont(size=12), text_color=C_SUBTEXT, anchor="w",
        ).pack(anchor="w", padx=16, pady=(0, 8))

        # Log — using tk.Text for tag-based colouring inside a ctk container
        log_wrap = ctk.CTkFrame(pc, fg_color=C_OVERLAY, corner_radius=8)
        log_wrap.pack(fill="both", expand=True, padx=14, pady=(0, 14))

        self.log = tk.Text(
            log_wrap,
            font=("Consolas", 11),
            bg=C_OVERLAY, fg=C_TEXT,
            insertbackground=C_TEXT,
            relief="flat", bd=0,
            padx=12, pady=10,
            wrap="word", state="disabled",
            selectbackground=C_BORDER,
        )
        self.log.tag_configure("ok",     foreground=C_GREEN)
        self.log.tag_configure("error",  foreground=C_RED)
        self.log.tag_configure("warn",   foreground=C_YELLOW)
        self.log.tag_configure("muted",  foreground=C_SUBTEXT)
        self.log.tag_configure("accent", foreground=C_ACCENT)

        sb = tk.Scrollbar(log_wrap, command=self.log.yview,
                          bg=C_SURFACE, troughcolor=C_OVERLAY,
                          activebackground=C_BORDER, relief="flat", bd=0)
        self.log.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y", padx=(0, 2), pady=4)
        self.log.pack(side="left", fill="both", expand=True)

    # ── Format / file helpers ─────────────────────────────────────────────────

    def _fmt_key_ext(self) -> tuple[str, str]:
        val = self._fmt_var.get()
        if "JSONL" in val: return "jsonl", ".jsonl"
        if "CSV"  in val: return "csv",   ".csv"
        return "json", ".json"

    def _on_fmt_change(self, _=None):
        _, ext = self._fmt_key_ext()
        cur = self.dest_var.get()
        if cur:
            self.dest_var.set(
                re.sub(r"\.(json|jsonl|csv)$", "", cur, flags=re.I) + ext)

    def _browse(self):
        fmt, ext = self._fmt_key_ext()
        filetypes = {
            "json":  [("JSON file", "*.json")],
            "jsonl": [("JSONL file", "*.jsonl")],
            "csv":   [("CSV file", "*.csv")],
        }
        path = filedialog.asksaveasfilename(
            defaultextension=ext,
            filetypes=filetypes[fmt] + [("All files", "*.*")],
            title="Save reviews as…",
        )
        if path:
            self.dest_var.set(path)

    def _open_folder(self):
        dest = self.dest_var.get().strip()
        if dest and os.path.exists(dest):
            if sys.platform == "win32":
                subprocess.Popen(["explorer", "/select,", os.path.abspath(dest)])
            elif sys.platform == "darwin":
                subprocess.Popen(["open", "-R", os.path.abspath(dest)])
            else:
                subprocess.Popen(["xdg-open", os.path.dirname(os.path.abspath(dest))])

    # ── Log helpers ───────────────────────────────────────────────────────────

    def _log(self, msg: str, tag: str = ""):
        self.log.configure(state="normal")
        self.log.insert("end", msg + "\n", tag)
        self.log.see("end")
        self.log.configure(state="disabled")

    def _clear_log(self):
        self.log.configure(state="normal")
        self.log.delete("1.0", "end")
        self.log.configure(state="disabled")

    # ── Progress animation (bounce) ───────────────────────────────────────────

    def _start_animation(self):
        self._animating = True
        self._anim_pos  = 0.0
        self._anim_dir  = 1
        self._tick()

    def _tick(self):
        if not self._animating:
            return
        self._anim_pos += 0.025 * self._anim_dir
        if self._anim_pos >= 1.0:
            self._anim_pos, self._anim_dir = 1.0, -1
        elif self._anim_pos <= 0.0:
            self._anim_pos, self._anim_dir = 0.0,  1
        self.progress.set(self._anim_pos)
        self.after(18, self._tick)

    def _stop_animation(self, final: float = 1.0):
        self._animating = False
        self.progress.set(final)

    # ── Running state ─────────────────────────────────────────────────────────

    def _set_running(self, running: bool):
        on  = "disabled" if running else "normal"
        off = "normal"   if running else "disabled"
        for w in (self.start_btn, self.url_entry, self.lookup_btn):
            w.configure(state=on)
        self.stop_btn.configure(state=off)
        if running:
            self.open_btn.configure(state="disabled")
            self._start_animation()
        else:
            self._stop_animation(final=0 if self._stop_event.is_set() else 1)

    # ── Actions ───────────────────────────────────────────────────────────────

    def _lookup(self):
        url = self.url_var.get().strip()
        if not url:
            return
        try:
            appid = core.parse_appid(url)
        except ValueError as e:
            messagebox.showerror("Invalid input", str(e))
            return

        self.game_name_var.set("  Looking up…")
        self.lookup_btn.configure(state="disabled")

        def _fetch():
            name = lookup_game_name(appid)
            self.after(0, _done, name, appid)

        def _done(name, appid):
            self.lookup_btn.configure(state="normal")
            if name:
                self.game_name_var.set(f"  ✓  {name}  (app {appid})")
                if not self.dest_var.get().strip():
                    _, ext = self._fmt_key_ext()
                    safe = re.sub(r'[<>:"/\\|?*]', "_", name)
                    dl = os.path.join(os.path.expanduser("~"), "Downloads",
                                      f"{safe}{ext}")
                    self.dest_var.set(dl)
            else:
                self.game_name_var.set(f"  App {appid}  (name lookup failed)")

        threading.Thread(target=_fetch, daemon=True).start()

    def _start(self):
        url = self.url_var.get().strip()
        if not url:
            messagebox.showwarning("Missing input",
                                   "Enter a Steam store URL or numeric app id.")
            return
        try:
            appid = core.parse_appid(url)
        except ValueError as e:
            messagebox.showerror("Invalid input", str(e))
            return

        fmt, ext = self._fmt_key_ext()
        dest = self.dest_var.get().strip()
        if not dest:
            dest = os.path.join(os.path.expanduser("~"), "Downloads",
                                f"{appid}_reviews{ext}")
            self.dest_var.set(dest)

        try:
            delay = float(self.delay_var.get() or "0.3")
        except ValueError:
            messagebox.showerror("Invalid delay", "Delay must be a number, e.g. 0.3")
            return

        max_reviews: int | None = None
        raw = self.max_var.get().strip()
        if raw:
            try:
                max_reviews = int(raw)
                if max_reviews <= 0:
                    raise ValueError
            except ValueError:
                messagebox.showerror("Invalid max",
                                     "Max reviews must be a positive whole number.")
                return

        params = {
            "json": 1,
            "filter": "recent",
            "language": self.lang_var.get(),
            "review_type": self.rtype_var.get(),
            "purchase_type": self.ptype_var.get(),
            "num_per_page": 100,
            "filter_offtopic_activity": 0 if self.offtopic_var.get() else 1,
        }

        self._stop_event.clear()
        self._set_running(True)
        self.count_lbl.configure(text="")
        self.status_var.set("Connecting…")
        suffix = f"  ·  max {max_reviews:,}" if max_reviews else ""
        self._log(f"▶  app {appid}{suffix}", "accent")

        threading.Thread(
            target=self._run,
            args=(appid, params, max_reviews, delay, dest, fmt),
            daemon=True,
        ).start()

    def _stop(self):
        self._stop_event.set()
        self.status_var.set("Stopping after current page…")

    def _run(self, appid, params, max_reviews, delay, dest, fmt):
        try:
            os.makedirs(os.path.dirname(os.path.abspath(dest)), exist_ok=True)
            write_one, finish = self._make_writer(fmt, dest)
            count = 0
            stopped = False

            def on_progress(n):
                self.after(0, self._on_progress, n)

            for review in core.download_reviews(appid, params, max_reviews,
                                                delay, on_progress=on_progress):
                if self._stop_event.is_set():
                    stopped = True
                    break
                write_one(review)
                count += 1

            finish()
            self.after(0, self._on_done, count, dest, stopped)
        except Exception as e:
            self.after(0, self._on_error, str(e))

    def _make_writer(self, fmt: str, dest: str):
        if fmt == "json":
            f = open(dest, "w", encoding="utf-8")
            f.write("[\n")
            state = {"first": True}

            def write(r):
                if not state["first"]:
                    f.write(",\n")
                state["first"] = False
                f.write(json.dumps(r, ensure_ascii=False))

            def finish():
                f.write("\n]\n")
                f.close()

        elif fmt == "jsonl":
            f = open(dest, "w", encoding="utf-8")

            def write(r):
                f.write(json.dumps(r, ensure_ascii=False) + "\n")

            def finish():
                f.close()

        else:  # csv
            f = open(dest, "w", encoding="utf-8", newline="")
            cw = csv_mod.DictWriter(f, fieldnames=core.CSV_FIELDS)
            cw.writeheader()

            def write(r):
                cw.writerow(core.flatten_for_csv(r))

            def finish():
                f.close()

        return write, finish

    # ── Callbacks (main thread) ───────────────────────────────────────────────

    def _on_progress(self, count: int):
        self.status_var.set("Downloading…")
        self.count_lbl.configure(text=f"{count:,} reviews")

    def _on_done(self, count: int, dest: str, stopped: bool):
        self._set_running(False)
        icon = "■" if stopped else "✓"
        word = "Stopped" if stopped else "Done"
        try:
            size = f"  ·  {os.path.getsize(dest) / 1024:.0f} KB"
        except OSError:
            size = ""
        msg = f"{word}  ·  {count:,} reviews  ·  {os.path.basename(dest)}{size}"
        self.status_var.set(msg)
        self.count_lbl.configure(text=f"{count:,} reviews")
        self._log(f"{icon}  {msg}", "ok" if not stopped else "warn")
        self._log(f"   {dest}", "muted")
        self.open_btn.configure(state="normal")

    def _on_error(self, msg: str):
        self._set_running(False)
        self.status_var.set(f"Error: {msg}")
        self._log(f"✗  {msg}", "error")
        messagebox.showerror("Download error", msg)


def main():
    app = App()
    app.mainloop()


if __name__ == "__main__":
    main()
