#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""
sidekit_gui.py
===============

A cross‑platform Tkinter graphical interface for the SideKit library,
providing an intuitive way to create, edit, view, and validate Selenium
IDE `.side` project files without writing code.

This GUI wraps the functionality in `sidekit.py` and adds:

- Test browser (view/add/rename/delete tests)
- Command editor (add/edit/delete Selenium IDE commands)
- Suite management (create suites, assign tests, inspect suite metadata)
- Project‑level editing (name, base URL)
- File operations (new, open, save, save‑as)
- Automated validation of test/suite references
- Change‑tracking with unsaved‑changes indicator

----------------------------------------------------------------------
PURPOSE
----------------------------------------------------------------------
The GUI aims to be a simple, script‑free editor for `.side` files,
useful for:

- QA engineers who prefer a visual editor
- Developers who need to inspect `.side` files quickly
- Anyone generating `.side` tests programmatically but needing a GUI
  to audit or refine the output
- Tools that ship `.side` files and want an editor on all OSes

It is designed to be **100% offline** and does not execute tests.

----------------------------------------------------------------------
BASIC USAGE
----------------------------------------------------------------------

Run directly:
    $ python3 sidekit_gui.py

Open an existing `.side` project, or create a new one.

To test Tkinter installation:
    $ python3 -m tkinter

If a window appears, Tk is working.

----------------------------------------------------------------------
DEPENDENCIES
----------------------------------------------------------------------
- Standard Python installation with Tkinter support.
- Requires `sidekit.py` to be located in the same directory or on PATH.

No external packages are required.

----------------------------------------------------------------------
PLATFORM SUPPORT
----------------------------------------------------------------------
Runs on:

- **macOS Sequoia** (via python.org or Homebrew Python with Tk)
- **Ubuntu / Debian / Linux** (requires package `python3-tk`)
- **Windows 10/11** (Tkinter is included with python.org installers)

Recommended setup on macOS:
    $ brew install python
    $ python3 -m tkinter

----------------------------------------------------------------------
PACKAGING NOTES
----------------------------------------------------------------------
You can bundle this GUI into a standalone application using PyInstaller:

macOS:
    $ pyinstaller --windowed --name SideKitGUI sidekit_gui.py

Windows:
    $ pyinstaller --noconsole --name SideKitGUI sidekit_gui.py

Linux:
    $ pyinstaller --noconsole --name sidekit-gui sidekit_gui.py

----------------------------------------------------------------------
AUTHORSHIP
----------------------------------------------------------------------
Part of the SideKit toolset, providing a friendly GUI layer on top of
the core `.side` project manipulation library.
Copyright 2026 Thomas Fahey. Licensed under the MIT License.
Author: Thomas Fahey
Date: 2026-01-28
"""
# sidekit_gui.py
# Cross-platform GUI for SideKit (Python 3.14.2)
# Runs on macOS, Ubuntu, and Windows using stdlib Tkinter/ttk only.

from __future__ import annotations

import cmd
import json
import os
import sys
import threading
import traceback
from dataclasses import asdict
from pathlib import Path
from typing import Optional

import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog

# ---- Import your existing sidekit module ----
# Make sure sidekit.py is in the same directory or in PYTHONPATH
try:
    from sidekit import SideProject, SideTest, SideCommand, SideSuite
except Exception as e:
    print("Could not import sidekit module. Ensure sidekit.py is available.", file=sys.stderr)
    raise


APP_TITLE = "SideKit GUI"
DEFAULT_SUITE_NAME = "Default Suite"


class StatusBar(ttk.Frame):
    def __init__(self, master):
        super().__init__(master)
        self.var = tk.StringVar(value="Ready")
        self.label = ttk.Label(self, textvariable=self.var, anchor="w")
        self.label.pack(fill="x", padx=8, pady=2)

    def set(self, text: str):
        self.var.set(text)
        self.update_idletasks()


class SideKitGUI(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(APP_TITLE)
        self.minsize(980, 620)

        # High DPI/Scaling (reasonable default; users can change in OS settings)
        try:
            # Mac/Retina sometimes benefits from 1.5-2.0 scaling
            self.call("tk", "scaling", 1.2)
        except Exception:
            pass

        self.project: Optional[SideProject] = None
        self.current_path: Optional[Path] = None
        self.dirty = False  # unsaved changes tracking
        self.editing_command_id: str | None = None

        self._build_menu()
        self._build_main()
        self._bind_shortcuts()
        self._update_title()

    # ---------- UI Construction ----------

    def _build_menu(self):
        menubar = tk.Menu(self)

        # File
        m_file = tk.Menu(menubar, tearoff=0)
        m_file.add_command(label="New Project…", accelerator="Ctrl+N", command=self.new_project)
        m_file.add_command(label="Open…", accelerator="Ctrl+O", command=self.open_project)
        m_file.add_separator()
        m_file.add_command(label="Save", accelerator="Ctrl+S", command=self.save_project)
        m_file.add_command(label="Save As…", command=self.save_project_as)
        m_file.add_separator()
        m_file.add_command(label="Exit", command=self._on_exit)
        menubar.add_cascade(label="File", menu=m_file)

        # Project
        m_proj = tk.Menu(menubar, tearoff=0)
        m_proj.add_command(label="Edit Project Info…", command=self.edit_project_info)
        m_proj.add_command(label="Validate", command=self.validate_project)
        menubar.add_cascade(label="Project", menu=m_proj)

        # Tests
        m_tests = tk.Menu(menubar, tearoff=0)
        m_tests.add_command(label="Add Test…", command=self.add_test_dialog)
        m_tests.add_command(label="Rename Test…", command=self.rename_selected_test)
        m_tests.add_command(label="Delete Test", command=self.delete_selected_test)
        menubar.add_cascade(label="Tests", menu=m_tests)

        # Suites
        m_suites = tk.Menu(menubar, tearoff=0)
        m_suites.add_command(label="Add Suite…", command=self.add_suite_dialog)
        m_suites.add_command(label="View Suites…", command=self.view_suites_dialog)
        menubar.add_cascade(label="Suites", menu=m_suites)

        # Help
        m_help = tk.Menu(menubar, tearoff=0)
        m_help.add_command(label="About", command=lambda: messagebox.showinfo(APP_TITLE, "SideKit GUI\n© You"))
        menubar.add_cascade(label="Help", menu=m_help)

        self.config(menu=menubar)

    def _build_main(self):
        # Top-level panes: left = tests, right = commands of selected test
        container = ttk.PanedWindow(self, orient="horizontal")
        container.pack(fill="both", expand=True)

        # Left pane: Tests list and quick actions
        left = ttk.Frame(container, padding=6)
        container.add(left, weight=1)

        lbl_tests = ttk.Label(left, text="Tests")
        lbl_tests.pack(anchor="w")

        self.tests_list = tk.Listbox(left, exportselection=False)
        self.tests_list.pack(fill="both", expand=True, pady=(4, 8))
        self.tests_list.bind("<<ListboxSelect>>", lambda e: self._on_test_selected())

        btns = ttk.Frame(left)
        btns.pack(fill="x")
        ttk.Button(btns, text="Add", command=self.add_test_dialog).pack(side="left")
        ttk.Button(btns, text="Rename", command=self.rename_selected_test).pack(side="left", padx=4)
        ttk.Button(btns, text="Delete", command=self.delete_selected_test).pack(side="left")
        ttk.Button(btns, text="Validate", command=self.validate_project).pack(side="right")

        # Right pane: Command table + editor
        right = ttk.Frame(container, padding=6)
        container.add(right, weight=3)

        header = ttk.Frame(right)
        header.pack(fill="x")
        self.project_label_var = tk.StringVar(value="No project loaded")
        ttk.Label(header, textvariable=self.project_label_var).pack(side="left")
        ttk.Button(header, text="Edit Project", command=self.edit_project_info).pack(side="right")

        # Commands table
        self.commands = ttk.Treeview(
            right, columns=("command", "target", "value", "comment"), show="headings", height=12
        )
        self.commands.heading("command", text="Command")
        self.commands.heading("target", text="Target")
        self.commands.heading("value", text="Value")
        self.commands.heading("comment", text="Comment")

        self.commands.column("command", width=150, anchor="w")
        self.commands.column("target", width=280, anchor="w")
        self.commands.column("value", width=160, anchor="w")
        self.commands.column("comment", width=220, anchor="w")

        self.commands.pack(fill="both", expand=True, pady=(6, 4))
        self.commands.bind("<Double-1>", lambda e: self.populate_editor_from_selected_command())
        self.commands.bind("<<TreeviewSelect>>", lambda e: self.populate_editor_from_selected_command())

        # Command editor row
        editor = ttk.LabelFrame(right, text="Add / Edit Command")
        editor.pack(fill="x", pady=(4, 0))

        self.var_cmd = tk.StringVar()
        self.var_tgt = tk.StringVar()
        self.var_val = tk.StringVar()
        self.var_cmt = tk.StringVar()

        ttk.Label(editor, text="Command").grid(row=0, column=0, sticky="w", padx=6, pady=4)
        self.entry_cmd = ttk.Entry(editor, textvariable=self.var_cmd, width=22)
        self.entry_cmd.grid(row=0, column=1, sticky="we", padx=6, pady=4)
        # ttk.Entry(editor, textvariable=self.var_cmd, width=22).grid(row=0, column=1, sticky="we", padx=6, pady=4)

        ttk.Label(editor, text="Target").grid(row=0, column=2, sticky="w", padx=6, pady=4)
        ttk.Entry(editor, textvariable=self.var_tgt).grid(row=0, column=3, sticky="we", padx=6, pady=4)

        ttk.Label(editor, text="Value").grid(row=1, column=0, sticky="w", padx=6, pady=4)
        ttk.Entry(editor, textvariable=self.var_val, width=22).grid(row=1, column=1, sticky="we", padx=6, pady=4)

        ttk.Label(editor, text="Comment").grid(row=1, column=2, sticky="w", padx=6, pady=4)
        ttk.Entry(editor, textvariable=self.var_cmt).grid(row=1, column=3, sticky="we", padx=6, pady=4)

        editor.columnconfigure(1, weight=1)
        editor.columnconfigure(3, weight=2)

        row_btns = ttk.Frame(right)
        row_btns.pack(fill="x", pady=(6, 4))
        ttk.Button(row_btns, text="Add Command", command=self.add_command_from_fields).pack(side="left")
        ttk.Button(row_btns, text="Apply Changes", command=self.apply_editor_to_selected_command).pack(side="left", padx=4)
        ttk.Button(row_btns, text="Delete Selected", command=self.delete_selected_command).pack(side="left")
        ttk.Button(row_btns, text="Clear", command=self.clear_command_editor).pack(side="left", padx=4)
        ttk.Button(row_btns, text="Save", command=self.save_project).pack(side="right")

        # Status bar
        self.status = StatusBar(self)
        self.status.pack(fill="x")

    def _accel(self) -> str:
        """Return platform-appropriate modifier for shortcuts."""
        return "Command" if sys.platform == "darwin" else "Control"

    def _bind_shortcuts(self):
        accel = "Command" if sys.platform == "darwin" else "Control"

        # File shortcuts (existing)
        self.bind_all(f"<{accel}-n>", lambda e: (self.new_project(), "break"))
        self.bind_all(f"<{accel}-o>", lambda e: (self.open_project(), "break"))
        self.bind_all(f"<{accel}-s>", lambda e: (self.save_project(), "break"))

        # Editor shortcuts
        # Ctrl/Cmd+Enter -> Add Command
        self.bind_all(f"<{accel}-Return>", self._on_add_command_shortcut)

        # Enter -> Apply changes (only when a command is selected)
        self.bind_all("<Return>", self._on_apply_changes_shortcut)
        # Esc -> Clear editor (optional but helpful)
        self.bind_all("<Escape>", lambda e: (self.clear_command_editor(), "break"))

        # Delete/Backspace -> Delete selected command (only when commands table has focus)
        self.commands.bind("<Delete>", self._on_delete_command_shortcut)
        self.commands.bind("<BackSpace>", self._on_delete_command_shortcut)

        # Optional: Ctrl/Cmd+F -> focus Command field
        self.bind_all(f"<{accel}-f>", self._focus_command_field)

        self.protocol("WM_DELETE_WINDOW", self._on_exit)

    # ---------- Utility ----------

    def _confirm_discard(self) -> bool:
        if self.dirty:
            return messagebox.askyesno(
                APP_TITLE,
                "You have unsaved changes. Discard them?",
                icon=messagebox.WARNING,
            )
        return True

    def _mark_dirty(self, dirty: bool = True):
        self.dirty = dirty
        self._update_title()

    def _update_title(self):
        star = " •" if self.dirty else ""
        path_part = f" — {self.current_path}" if self.current_path else ""
        self.title(f"{APP_TITLE}{star}{path_part}")

        if self.project:
            self.project_label_var.set(f"Project: {self.project.name}  |  Base URL: {self.project.url}")
        else:
            self.project_label_var.set("No project loaded")

    def _with_status(self, text: str, func, *args, **kwargs):
        def run():
            try:
                self.status.set(text)
                func(*args, **kwargs)
            except Exception as ex:
                traceback.print_exc()
                messagebox.showerror(APP_TITLE, f"Error:\n{ex}")
            finally:
                self.status.set("Ready")

        threading.Thread(target=run, daemon=True).start()

    # ---------- File / Project ops ----------

    def new_project(self):
        if not self._confirm_discard():
            return
        name = simpledialog.askstring(APP_TITLE, "Project name:")
        if not name:
            return
        base = simpledialog.askstring(APP_TITLE, "Base URL (e.g., https://example.com):", initialvalue="https://")
        if not base:
            return
        self.project = SideProject.create(name, base)
        # Ensure a default suite exists
        self.project.suites.clear()
        self.project.add_suite(DEFAULT_SUITE_NAME, [])
        self.current_path = None
        self._reload_tests()
        self._clear_commands()
        self._mark_dirty(False)

    def open_project(self):
        if not self._confirm_discard():
            return
        path = filedialog.askopenfilename(
            title="Open .side project",
            filetypes=[("Selenium IDE Project", "*.side"), ("All Files", "*.*")]
        )
        if not path:
            return
        def _load():
            self.project = SideProject.load(path)
            self.current_path = Path(path)
            self._reload_tests()
            self._clear_commands()
            self._mark_dirty(False)
        self._with_status("Loading project…", _load)

    def save_project(self):
        if not self.project:
            return self.save_project_as()
        if not self.current_path:
            return self.save_project_as()

        def _save():
            self.project.save(self.current_path)
            self._mark_dirty(False)

        self._with_status("Saving…", _save)

    def save_project_as(self):
        if not self.project:
            messagebox.showinfo(APP_TITLE, "No project to save.")
            return
        path = filedialog.asksaveasfilename(
            title="Save .side project",
            defaultextension=".side",
            filetypes=[("Selenium IDE Project", "*.side")]
        )
        if not path:
            return
        self.current_path = Path(path)
        self.save_project()

    def edit_project_info(self):
        if not self.project:
            messagebox.showinfo(APP_TITLE, "Open or create a project first.")
            return
        name = simpledialog.askstring(APP_TITLE, "Project name:", initialvalue=self.project.name)
        if not name:
            return
        base = simpledialog.askstring(APP_TITLE, "Base URL:", initialvalue=self.project.url)
        if not base:
            return
        self.project.name = name
        self.project.url = base
        if self.project.urls and self.project.urls[0] != base:
            # keep urls[0] aligned with base if user wants to
            if messagebox.askyesno(APP_TITLE, "Replace first entry in 'urls' with new base URL?"):
                self.project.urls[0] = base
        elif not self.project.urls:
            self.project.urls = [base]
        self._mark_dirty(True)
        self._update_title()

    def validate_project(self):
        if not self.project:
            messagebox.showinfo(APP_TITLE, "Open or create a project first.")
            return
        warnings = self.project.validate()
        if warnings:
            messagebox.showwarning(APP_TITLE, "Warnings:\n\n" + "\n".join("• " + w for w in warnings))
        else:
            messagebox.showinfo(APP_TITLE, "Validation OK.")

    # ---------- Tests ops ----------

    def _reload_tests(self):
        self.tests_list.delete(0, tk.END)
        if not self.project:
            return
        for t in self.project.tests:
            self.tests_list.insert(tk.END, f"{t.name}  ({t.id})")

    def _selected_test(self) -> Optional[SideTest]:
        if not self.project:
            return None
        idx = self.tests_list.curselection()
        if not idx:
            return None
        return self.project.tests[idx[0]]

    def add_test_dialog(self):
        if not self.project:
            messagebox.showinfo(APP_TITLE, "Create or open a project first.")
            return
        name = simpledialog.askstring(APP_TITLE, "New test name:")
        if not name:
            return
        t = self.project.add_test(name)
        # optionally auto-append to default suite
        default_suite = self._get_suite_by_name(DEFAULT_SUITE_NAME)
        if default_suite and t.id not in default_suite.tests:
            default_suite.tests.append(t.id)
        self._reload_tests()
        self._mark_dirty(True)

    def rename_selected_test(self):
        t = self._selected_test()
        if not t:
            return
        new_name = simpledialog.askstring(APP_TITLE, "Rename test:", initialvalue=t.name)
        if not new_name:
            return
        t.name = new_name
        self._reload_tests()
        self._mark_dirty(True)

    def delete_selected_test(self):
        if not self.project:
            return
        t = self._selected_test()
        if not t:
            return
        if not messagebox.askyesno(APP_TITLE, f"Delete test '{t.name}'?"):
            return
        self.project.delete_test(t.id)
        self._reload_tests()
        self._clear_commands()
        self._mark_dirty(True)

    def _on_test_selected(self):
        self._load_commands_for_selected_test()

    # ---------- Command ops ----------

    def populate_editor_from_selected_command(self):
        """Load the selected command into the editor fields."""
        t = self._selected_test()
        if not t:
            self.editing_command_id = None
            return

        sel = self.commands.selection()
        if not sel:
            self.editing_command_id = None
            return

        cid = sel[0]
        cmd = next((c for c in t.commands if c.id == cid), None)
        if not cmd:
            self.editing_command_id = None
            return
        
        self.editing_command_id = cid
        self.var_cmd.set(cmd.command)
        self.var_tgt.set(cmd.target)
        self.var_val.set(cmd.value)
        self.var_cmt.set(cmd.comment or "")
        
    def apply_editor_to_selected_command(self):
        """Apply editor field values to the currently selected command."""
        t = self._selected_test()
        if not t:
            messagebox.showinfo(APP_TITLE, "Select a test first.")
            return
        
        if not self.editing_command_id:
            messagebox.showinfo(APP_TITLE, "Select a command row to edit.")
            return

        cid = self.editing_command_id
        cmd = next((c for c in t.commands if c.id == cid), None)
        if not cmd:
            messagebox.showerror(APP_TITLE, "Selected command no longer exists.")
            self.editing_command_id = None
            return

        new_command = self.var_cmd.get().strip()
        if not new_command:
            messagebox.showinfo(APP_TITLE, "Command cannot be empty.")
            return

        cmd.command = new_command
        cmd.target = self.var_tgt.get()
        cmd.value = self.var_val.get()
        cmt = self.var_cmt.get().strip()
        cmd.comment = cmt if cmt else None

        # update view row
        self.commands.item(cid, values=(cmd.command, cmd.target, cmd.value, cmd.comment or ""))

        self._mark_dirty(True)
        self.status.set("Applied changes to selected command.")

    def clear_command_editor(self):
        """Clear the editor fields and editing state (does not modify any commands)."""
        self.editing_command_id = None
        self.var_cmd.set("")
        self.var_tgt.set("")
        self.var_val.set("")
        self.var_cmt.set("")
        self.commands.selection_remove(self.commands.selection())

    def _clear_commands(self):
        self.editing_command_id = None
        for r in self.commands.get_children():
            self.commands.delete(r)
        self.var_cmd.set("")
        self.var_tgt.set("")
        self.var_val.set("")
        self.var_cmt.set("")

    def _load_commands_for_selected_test(self):
        self._clear_commands()
        t = self._selected_test()
        if not t:
            return
        for c in t.commands:
            self.commands.insert(
                "", "end", iid=c.id,
                values=(c.command, c.target, c.value, getattr(c, "comment", "")),
            )

    def add_command_from_fields(self):
        t = self._selected_test()
        if not t:
            return
        cmd = self.var_cmd.get().strip()
        if not cmd:
            messagebox.showinfo(APP_TITLE, "Enter a command (e.g., open, click, assertTitle).")
            return
        target = self.var_tgt.get()
        value = self.var_val.get()
        comment = self.var_cmt.get().strip() or None

        newc = SideCommand(command=cmd, target=target, value=value, comment=comment)
        t.commands.append(newc)
        self.commands.insert("", "end", iid=newc.id, values=(cmd, target, value, comment or ""))

        self._mark_dirty(True)

        # Select new row and load it into editor (optional, but nice UX)
        self.commands.selection_set(newc.id)
        self.commands.see(newc.id)
        self.populate_editor_from_selected_command()

        # If you prefer to keep the fields cleared after adding, comment the above
        # and keep your existing clear logic instead.

        # reset quick-entry fields for fast data entry
        # self.var_cmd.set("")
        # self.var_tgt.set("")
        # self.var_val.set("")
        # self.var_cmt.set("")

    def delete_selected_command(self):
        t = self._selected_test()
        if not t:
            return
        sel = self.commands.selection()
        if not sel:
            return
        cid = sel[0]
        if not messagebox.askyesno(APP_TITLE, "Delete selected command?"):
            return
        # remove from model
        t.commands = [c for c in t.commands if c.id != cid]
        # remove from view
        self.commands.delete(cid)
        if self.editing_command_id == cid:
            self.clear_command_editor()
        self._mark_dirty(True)

    def _on_add_command_shortcut(self, event=None):
        """
        Ctrl/Cmd+Enter: Add a new command using editor fields.
        Works anywhere in the window (bind_all).
        """
        try:
            self.add_command_from_fields()
        except Exception as e:
            # Handle any exceptions if necessary
            print(f"Error adding command: {e}")
        return "break"  # Move return outside of finally

    def _on_apply_changes_shortcut(self, event=None):
        """
        Enter: Apply edits to selected command ONLY if we are in edit mode.
        Otherwise, let normal widget behavior continue (e.g., buttons, dialogs).
        """
        # If a modal dialog is open, don't interfere
        if self.focus_get() and isinstance(self.focus_get(), tk.Entry):
            # If user is typing and a command is selected for editing, apply.
            if getattr(self, "editing_command_id", None):
                self.apply_editor_to_selected_command()
                return "break"
            # Otherwise allow normal behavior in entry fields
            return None

        # If not in an entry, still apply if in edit mode
        if getattr(self, "editing_command_id", None):
            self.apply_editor_to_selected_command()
            return "break"

        return None


    def _on_delete_command_shortcut(self, event=None):
        """
        Delete/Backspace: Delete the selected command row
        when focus is on the command Treeview.
        """
        try:
            self.delete_selected_command()
        except Exception as e:
            # Handle any exceptions if necessary
            print(f"Error deleting command: {e}")
        return "break"  # Move return outside of finally

    def _focus_command_field(self, event=None):
        """Ctrl/Cmd+F: Focus the Command entry field for fast editing."""
        try:
            # If you stored the Entry widget, call .focus_set() on it.
            # If not stored, you can focus by name. Recommended: store it (see below).
            if hasattr(self, "entry_cmd"):
                self.entry_cmd.focus_set()
                self.entry_cmd.select_range(0, tk.END)
        except Exception as e:
            # Handle any exceptions if necessary
            print(f"Error focusing command field: {e}")
        return "break"

    # ---------- Suites ops ----------

    def _get_suite_by_name(self, name: str) -> Optional[SideSuite]:
        if not self.project:
            return None
        for s in self.project.suites:
            if s.name == name:
                return s
        return None

    def add_suite_dialog(self):
        if not self.project:
            return
        name = simpledialog.askstring(APP_TITLE, "Suite name:")
        if not name:
            return

        # multi-select dialog of tests
        dlg = tk.Toplevel(self)
        dlg.title("Select tests for suite")
        dlg.transient(self)
        dlg.grab_set()

        lb = tk.Listbox(dlg, selectmode=tk.MULTIPLE, width=60)
        lb.pack(fill="both", expand=True, padx=8, pady=8)

        for i, t in enumerate(self.project.tests):
            lb.insert(tk.END, f"{t.name}  ({t.id})")

        flags = ttk.Frame(dlg)
        flags.pack(fill="x", padx=8, pady=(0, 8))
        par = tk.BooleanVar(value=False)
        per = tk.BooleanVar(value=False)
        ttk.Checkbutton(flags, text="Parallel", variable=par).pack(side="left")
        ttk.Checkbutton(flags, text="Persist session", variable=per).pack(side="left", padx=10)

        btns = ttk.Frame(dlg)
        btns.pack(fill="x", padx=8, pady=(0, 8))
        ok = ttk.Button(btns, text="Create", command=dlg.destroy)
        ok.pack(side="right")
        ttk.Button(btns, text="Cancel", command=lambda: (setattr(ok, "cancelled", True), dlg.destroy())).pack(side="right", padx=6)

        self.wait_window(dlg)
        if getattr(ok, "cancelled", False):
            return

        sel_ids = []
        sel = lb.curselection()
        for idx in sel:
            sel_ids.append(self.project.tests[idx].id)

        self.project.add_suite(name, sel_ids, parallel=par.get(), persistSession=per.get())
        self._mark_dirty(True)
        messagebox.showinfo(APP_TITLE, f"Suite '{name}' created with {len(sel_ids)} test(s).")

    def view_suites_dialog(self):
        if not self.project:
            return
        dlg = tk.Toplevel(self)
        dlg.title("Suites")
        dlg.transient(self)
        dlg.grab_set()

        tv = ttk.Treeview(dlg, columns=("tests", "parallel", "persist", "timeout"), show="headings")
        tv.heading("tests", text="Tests")
        tv.heading("parallel", text="Parallel")
        tv.heading("persist", text="Persist Session")
        tv.heading("timeout", text="Timeout (ms)")
        tv.column("tests", width=360, anchor="w")
        tv.column("parallel", width=80, anchor="center")
        tv.column("persist", width=120, anchor="center")
        tv.column("timeout", width=100, anchor="e")
        tv.pack(fill="both", expand=True, padx=8, pady=8)

        for s in self.project.suites:
            tv.insert("", "end", iid=s.id, values=(
                ", ".join(s.tests),
                "Yes" if s.parallel else "No",
                "Yes" if s.persistSession else "No",
                s.timeout
            ))

        ttk.Button(dlg, text="Close", command=dlg.destroy).pack(pady=(0, 8))

    # ---------- Exit ----------

    def _on_exit(self):
        if not self._confirm_discard():
            return
        self.destroy()


def main():
    app = SideKitGUI()
    app.mainloop()


if __name__ == "__main__":
    main()