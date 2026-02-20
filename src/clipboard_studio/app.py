"""Clipboard Studio - a polished clipboard history manager.

Features:
- Live clipboard monitoring with de-duplication
- Pinned items that stay on top
- Search/filter, export, and quick copy
- Persistent history on disk (optional)
"""

from __future__ import annotations

import json
import os
import sys
import tkinter as tk
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox
from typing import List, Optional

APP_TITLE = "Clipboard Studio"


@dataclass
class ClipItem:
    text: str
    ts: str
    pinned: bool = False


@dataclass
class AppConfig:
    poll_ms: int = 600
    max_items: int = 200
    dedupe: bool = True
    start_on_top: bool = True
    persist_history: bool = True


def _now_ts() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _base_dir() -> Path:
    return Path(os.path.dirname(os.path.abspath(sys.argv[0])))


def _data_dir() -> Path:
    return _base_dir() / "data"


def _history_path() -> Path:
    return _data_dir() / "history.json"


def load_config(path: str = "config.json") -> AppConfig:
    if not os.path.exists(path):
        return AppConfig()
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    return AppConfig(
        poll_ms=int(data.get("poll_ms", 600)),
        max_items=int(data.get("max_items", 200)),
        dedupe=bool(data.get("dedupe", True)),
        start_on_top=bool(data.get("start_on_top", True)),
        persist_history=bool(data.get("persist_history", True)),
    )


def load_history() -> List[ClipItem]:
    path = _history_path()
    if not path.exists():
        return []
    try:
        with open(path, "r", encoding="utf-8") as f:
            raw = json.load(f)
        out = []
        for r in raw:
            text = str(r.get("text", "")).strip()
            if text == "":
                continue
            out.append(ClipItem(text=text, ts=r.get("ts", _now_ts()), pinned=bool(r.get("pinned"))))
        return out
    except Exception:
        return []


def save_history(items: List[ClipItem]) -> None:
    _data_dir().mkdir(parents=True, exist_ok=True)
    payload = [{"text": i.text, "ts": i.ts, "pinned": i.pinned} for i in items]
    with open(_history_path(), "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)


class ClipboardApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()

        self.cfg = load_config()
        self.items: List[ClipItem] = load_history() if self.cfg.persist_history else []
        self.filtered_map: List[int] = []
        self.last_clip: Optional[str] = None
        self.paused = False

        self.title(APP_TITLE)
        self.geometry("700x520+200+160")
        self.configure(bg="#121417")
        self.minsize(640, 460)
        self.attributes("-topmost", self.cfg.start_on_top)

        self._build_ui()
        self._refresh_list()
        self.after(self.cfg.poll_ms, self._poll_clipboard)

    def _build_ui(self) -> None:
        header = tk.Frame(self, bg="#1b1f24", height=48)
        header.pack(fill="x")

        title = tk.Label(
            header,
            text=APP_TITLE,
            bg="#1b1f24",
            fg="#e8eaed",
            font=("Segoe UI", 12, "bold"),
        )
        title.pack(side="left", padx=14)

        self.topmost_var = tk.BooleanVar(value=self.cfg.start_on_top)
        top_btn = tk.Checkbutton(
            header,
            text="Always On Top",
            variable=self.topmost_var,
            bg="#1b1f24",
            fg="#cfd8dc",
            selectcolor="#1b1f24",
            activebackground="#1b1f24",
            activeforeground="#cfd8dc",
            command=self._toggle_topmost,
        )
        top_btn.pack(side="right", padx=12)

        search_bar = tk.Frame(self, bg="#121417")
        search_bar.pack(fill="x", padx=14, pady=(12, 6))

        tk.Label(search_bar, text="Search", bg="#121417", fg="#aab2bd").pack(side="left")
        self.search_var = tk.StringVar(value="")
        self.search_entry = tk.Entry(
            search_bar,
            textvariable=self.search_var,
            bg="#1f242b",
            fg="#e6edf3",
            insertbackground="#e6edf3",
            relief="flat",
        )
        self.search_entry.pack(side="left", fill="x", expand=True, padx=10)
        self.search_entry.bind("<KeyRelease>", lambda _e: self._refresh_list())

        actions = tk.Frame(self, bg="#121417")
        actions.pack(fill="x", padx=14, pady=(0, 10))

        self.pause_btn = tk.Button(actions, text="Pause", command=self._toggle_pause, width=10)
        self.pause_btn.pack(side="left", padx=4)

        tk.Button(actions, text="Copy", command=self._copy_selected, width=10).pack(
            side="left", padx=4
        )
        tk.Button(actions, text="Pin/Unpin", command=self._toggle_pin, width=10).pack(
            side="left", padx=4
        )
        tk.Button(actions, text="Delete", command=self._delete_selected, width=10).pack(
            side="left", padx=4
        )
        tk.Button(actions, text="Clear Unpinned", command=self._clear_unpinned, width=14).pack(
            side="left", padx=4
        )
        tk.Button(actions, text="Export", command=self._export_items, width=10).pack(
            side="left", padx=4
        )

        list_frame = tk.Frame(self, bg="#121417")
        list_frame.pack(fill="both", expand=True, padx=14, pady=(0, 10))

        self.listbox = tk.Listbox(
            list_frame,
            bg="#111418",
            fg="#e6edf3",
            selectbackground="#2c3847",
            selectforeground="#ffffff",
            activestyle="none",
        )
        self.listbox.pack(side="left", fill="both", expand=True)
        self.listbox.bind("<Double-Button-1>", lambda _e: self._copy_selected())

        scrollbar = tk.Scrollbar(list_frame, command=self.listbox.yview)
        scrollbar.pack(side="right", fill="y")
        self.listbox.config(yscrollcommand=scrollbar.set)

        footer = tk.Frame(self, bg="#121417")
        footer.pack(fill="x", padx=14, pady=(0, 10))

        self.status_var = tk.StringVar(value="Ready")
        tk.Label(footer, textvariable=self.status_var, bg="#121417", fg="#8b949e").pack(side="left")

    def _toggle_topmost(self) -> None:
        self.attributes("-topmost", bool(self.topmost_var.get()))

    def _toggle_pause(self) -> None:
        self.paused = not self.paused
        self.pause_btn.config(text="Resume" if self.paused else "Pause")
        self.status_var.set("Paused" if self.paused else "Monitoring")

    def _poll_clipboard(self) -> None:
        if not self.paused:
            try:
                text = self.clipboard_get()
            except tk.TclError:
                text = ""

            text = str(text).strip()
            if text:
                if text != self.last_clip:
                    self._add_item(text)
                    self.last_clip = text

        self.after(self.cfg.poll_ms, self._poll_clipboard)

    def _add_item(self, text: str) -> None:
        if self.cfg.dedupe:
            for idx, item in enumerate(self.items):
                if item.text == text:
                    item.ts = _now_ts()
                    # Move to the top for recency
                    self.items.insert(0, self.items.pop(idx))
                    self._refresh_list()
                    return

        self.items.insert(0, ClipItem(text=text, ts=_now_ts(), pinned=False))
        self.items = self.items[: self.cfg.max_items]
        self._refresh_list()

        if self.cfg.persist_history:
            save_history(self.items)

    def _sorted_items(self) -> List[ClipItem]:
        pinned = [i for i in self.items if i.pinned]
        normal = [i for i in self.items if not i.pinned]
        return pinned + normal

    def _refresh_list(self) -> None:
        query = self.search_var.get().strip().lower()
        self.listbox.delete(0, tk.END)
        self.filtered_map = []

        display_items = self._sorted_items()
        for idx, item in enumerate(display_items):
            if query and query not in item.text.lower():
                continue
            prefix = "? " if item.pinned else "  "
            summary = item.text.replace("\n", " ")
            if len(summary) > 140:
                summary = summary[:137] + "..."
            self.listbox.insert(tk.END, f"{prefix}{summary}")
            self.filtered_map.append(idx)

        self.status_var.set(f"Items: {len(display_items)} | Showing: {len(self.filtered_map)}")

    def _selected_item(self) -> Optional[ClipItem]:
        sel = self.listbox.curselection()
        if not sel:
            return None
        display_idx = sel[0]
        if display_idx >= len(self.filtered_map):
            return None
        real_idx = self.filtered_map[display_idx]
        return self._sorted_items()[real_idx]

    def _copy_selected(self) -> None:
        item = self._selected_item()
        if not item:
            return
        self.clipboard_clear()
        self.clipboard_append(item.text)
        self.status_var.set("Copied to clipboard")

    def _toggle_pin(self) -> None:
        item = self._selected_item()
        if not item:
            return
        item.pinned = not item.pinned
        self._refresh_list()
        if self.cfg.persist_history:
            save_history(self.items)

    def _delete_selected(self) -> None:
        item = self._selected_item()
        if not item:
            return
        try:
            self.items.remove(item)
        except ValueError:
            return
        self._refresh_list()
        if self.cfg.persist_history:
            save_history(self.items)

    def _clear_unpinned(self) -> None:
        if not messagebox.askyesno(APP_TITLE, "Clear all unpinned items?"):
            return
        self.items = [i for i in self.items if i.pinned]
        self._refresh_list()
        if self.cfg.persist_history:
            save_history(self.items)

    def _export_items(self) -> None:
        path = filedialog.asksaveasfilename(
            title="Export clipboard history",
            defaultextension=".txt",
            filetypes=[("Text", "*.txt"), ("CSV", "*.csv")],
        )
        if not path:
            return

        items = self._sorted_items()
        try:
            if path.lower().endswith(".csv"):
                import csv

                with open(path, "w", newline="", encoding="utf-8") as f:
                    w = csv.writer(f)
                    w.writerow(["timestamp", "pinned", "text"])
                    for i in items:
                        w.writerow([i.ts, "1" if i.pinned else "0", i.text])
            else:
                with open(path, "w", encoding="utf-8") as f:
                    for i in items:
                        tag = "[PINNED] " if i.pinned else ""
                        f.write(f"{tag}{i.ts} | {i.text}\n")
            self.status_var.set("Export complete")
        except Exception as e:
            messagebox.showerror(APP_TITLE, f"Export failed: {e}")

    def on_close(self) -> None:
        if self.cfg.persist_history:
            save_history(self.items)
        self.destroy()


def main() -> None:
    app = ClipboardApp()
    app.protocol("WM_DELETE_WINDOW", app.on_close)
    app.mainloop()


if __name__ == "__main__":
    main()
