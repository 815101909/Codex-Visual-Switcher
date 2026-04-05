from __future__ import annotations

import datetime as dt
import os
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox

import switcher_core as core


BG = "#efe7db"
PANEL = "#fffdf8"
PANEL_ALT = "#f5efe5"
INK = "#1f2b33"
MUTED = "#667784"
ACCENT = "#0f766e"
ACCENT_HOVER = "#0b5f58"
ACCENT_SOFT = "#d8efec"
BORDER = "#d8cdbd"
DANGER = "#b85d53"
DANGER_HOVER = "#9d4c44"
HERO = "#18242d"
HERO_MUTED = "#9eb2c2"
EDITOR_BG = "#111a22"
EDITOR_FG = "#e8eef5"
EDITOR_LINE = "#22303b"
EDITOR_SELECT = "#196c65"


class CodexSwitcherApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Codex 配置切换器")
        self.root.geometry("1380x920")
        self.root.minsize(1120, 760)
        self.root.configure(bg=BG)

        self.settings = core.load_settings()
        self.state: dict[str, object] | None = None
        self.profile_lookup: dict[str, dict[str, object]] = {}
        self.profile_count_var = tk.StringVar(value="0")
        self.selected_profile_id: str | None = None
        self._busy_base_text = ""
        self._busy_after_id: str | None = None
        self._busy_frame = 0

        self.target_dir_var = tk.StringVar(value=self.settings.get("target_codex_dir", str(core.DEFAULT_TARGET_DIR)))
        self.active_profile_var = tk.StringVar(value="--")
        self.current_provider_var = tk.StringVar(value="--")
        self.current_model_var = tk.StringVar(value="--")
        self.current_key_var = tk.StringVar(value="--")
        self.current_config_status_var = tk.StringVar(value="--")
        self.current_auth_status_var = tk.StringVar(value="--")

        self.selected_profile_var = tk.StringVar(value="请先从左侧选择一个档案")
        self.selected_provider_var = tk.StringVar(value="--")
        self.selected_model_var = tk.StringVar(value="--")
        self.selected_key_var = tk.StringVar(value="--")
        self.selected_provider_count_var = tk.StringVar(value="--")
        self.selected_config_status_var = tk.StringVar(value="--")
        self.selected_auth_status_var = tk.StringVar(value="--")
        self.selected_path_var = tk.StringVar(value="--")

        self.editor_profile_id_var = tk.StringVar(value="")
        self.editor_hint_var = tk.StringVar(value="新建一个档案，或把当前 ~/.codex 里的两份文件导入后再保存。")
        self.status_var = tk.StringVar(value="准备就绪。")
        self.busy_var = tk.StringVar(value="")
        self.selected_profile_var.set("请选择左侧档案查看详情。")
        self.editor_hint_var.set(
            "新建一个档案，或者导入当前 ~/.codex 配置后保存为可复用预设。"
        )
        self.status_var.set("就绪。")

        self._build_ui()
        self._bind_shortcuts()
        self.prepare_new_profile()
        self.root.after(50, self.reload_state)

    def _build_ui(self) -> None:
        shell = tk.Frame(self.root, bg=BG)
        shell.pack(fill="both", expand=True)

        self.page_canvas = tk.Canvas(shell, bg=BG, highlightthickness=0, bd=0)
        self.page_canvas.pack(side="left", fill="both", expand=True)

        page_scrollbar = tk.Scrollbar(shell, orient="vertical", command=self.page_canvas.yview)
        page_scrollbar.pack(side="right", fill="y")
        self.page_canvas.configure(yscrollcommand=page_scrollbar.set)

        self.page = tk.Frame(self.page_canvas, bg=BG)
        self.page_window = self.page_canvas.create_window((0, 0), window=self.page, anchor="nw")
        self.page.bind("<Configure>", self._on_page_configure)
        self.page_canvas.bind("<Configure>", self._on_canvas_configure)
        self.root.bind_all("<MouseWheel>", self._on_mousewheel, add="+")
        self.root.bind_all("<Button-4>", self._on_mousewheel_linux, add="+")
        self.root.bind_all("<Button-5>", self._on_mousewheel_linux, add="+")

        self._build_header()
        self._build_target_card()
        self._build_main()
        self._build_status_bar()

    def _bind_shortcuts(self) -> None:
        self.root.bind("<Control-s>", self._save_shortcut)
        self.root.bind("<F5>", self._reload_shortcut)

    def _save_shortcut(self, _event: tk.Event) -> str:
        self.save_profile()
        return "break"

    def _reload_shortcut(self, _event: tk.Event) -> str:
        self.reload_state()
        return "break"

    def _make_button(self, parent: tk.Misc, text: str, command, variant: str = "secondary") -> tk.Button:
        palette = {
            "primary": (ACCENT, "white", ACCENT_HOVER, "white"),
            "danger": (DANGER, "white", DANGER_HOVER, "white"),
            "secondary": (PANEL_ALT, INK, "#ece3d5", INK),
        }
        bg, fg, active_bg, active_fg = palette[variant]
        return tk.Button(
            parent,
            text=text,
            command=command,
            bg=bg,
            fg=fg,
            activebackground=active_bg,
            activeforeground=active_fg,
            relief="flat",
            bd=0,
            padx=14,
            pady=9,
            font=("Segoe UI", 10),
            cursor="hand2",
            highlightthickness=0,
        )

    def _make_entry(self, parent: tk.Misc, variable: tk.StringVar, font: tuple[str, int] | tuple[str, int, str]) -> tk.Entry:
        return tk.Entry(
            parent,
            textvariable=variable,
            font=font,
            bg="white",
            fg=INK,
            insertbackground=INK,
            relief="flat",
            bd=0,
            highlightthickness=1,
            highlightbackground=BORDER,
            highlightcolor=ACCENT,
        )

    def _make_metric(self, parent: tk.Misc, label: str, variable: tk.StringVar, row: int, column: int) -> None:
        box = tk.Frame(parent, bg="#22323d", highlightthickness=1, highlightbackground="#2f4350")
        box.grid(row=row, column=column, sticky="nsew", padx=(0 if column == 0 else 8, 0), pady=(0 if row == 0 else 8, 0))
        tk.Label(box, text=label.upper(), bg="#22323d", fg=HERO_MUTED, font=("Segoe UI", 8, "bold")).pack(
            anchor="w", padx=12, pady=(10, 2)
        )
        tk.Label(box, textvariable=variable, bg="#22323d", fg="white", font=("Segoe UI Semibold", 12)).pack(
            anchor="w", padx=12, pady=(0, 10)
        )

    def _style_code_editor(self, widget: tk.Text) -> None:
        widget.configure(
            bg=EDITOR_BG,
            fg=EDITOR_FG,
            insertbackground=EDITOR_FG,
            selectbackground=EDITOR_SELECT,
            relief="flat",
            bd=0,
            padx=14,
            pady=14,
        )

    def _allow_page_scroll(self, widget: tk.Widget) -> bool:
        blocked = {"Text", "Entry", "Listbox", "Scrollbar", "TCombobox"}
        current = widget
        while current is not None:
            if current.winfo_class() in blocked:
                return False
            parent_name = current.winfo_parent()
            if not parent_name:
                break
            try:
                current = current.nametowidget(parent_name)
            except KeyError:
                break
        return True

    def _start_busy(self, message: str) -> None:
        self._stop_busy()
        self._busy_base_text = message
        self._busy_frame = 0
        try:
            self.root.configure(cursor="wait")
        except tk.TclError:
            pass
        self._animate_busy()

    def _animate_busy(self) -> None:
        dots = "." * (self._busy_frame % 4)
        self.busy_var.set(f"{self._busy_base_text}{dots}")
        self._busy_frame += 1
        self._busy_after_id = self.root.after(260, self._animate_busy)

    def _stop_busy(self) -> None:
        if self._busy_after_id is not None:
            self.root.after_cancel(self._busy_after_id)
            self._busy_after_id = None
        self.busy_var.set("")
        try:
            self.root.configure(cursor="")
        except tk.TclError:
            pass

    def _build_header(self) -> None:
        card = tk.Frame(self.page, bg=HERO, bd=0, highlightthickness=0)
        card.pack(fill="x", padx=24, pady=(22, 14))
        tk.Frame(card, bg=ACCENT, height=4).pack(fill="x")

        body = tk.Frame(card, bg=HERO)
        body.pack(fill="both", expand=True)
        body.grid_columnconfigure(0, weight=3)
        body.grid_columnconfigure(1, weight=2)

        intro = tk.Frame(body, bg=HERO)
        intro.grid(row=0, column=0, sticky="nsew", padx=24, pady=24)
        tk.Label(
            intro,
            text="Codex 配置切换器",
            bg=HERO,
            fg="white",
            font=("Segoe UI Semibold", 24),
        ).pack(anchor="w")
        tk.Label(
            intro,
            text="为 profile 化的 config.toml 与 auth.json 切换做一个更清爽的桌面工具。",
            bg=HERO,
            fg=HERO_MUTED,
            font=("Segoe UI", 10),
        ).pack(anchor="w", pady=(8, 0))
        tk.Label(
            intro,
            text="保存多套预设，预览当前 ~/.codex 的生效状态，并在切换时自动备份。",
            bg=HERO,
            fg=HERO_MUTED,
            font=("Segoe UI", 9),
            wraplength=620,
            justify="left",
        ).pack(anchor="w", pady=(6, 0))

        stats = tk.Frame(body, bg=HERO)
        stats.grid(row=0, column=1, sticky="nsew", padx=(0, 24), pady=24)
        stats.grid_columnconfigure(0, weight=1)
        stats.grid_columnconfigure(1, weight=1)
        stats.grid_rowconfigure(0, weight=1)
        stats.grid_rowconfigure(1, weight=1)
        self._make_metric(stats, "当前档案", self.active_profile_var, 0, 0)
        self._make_metric(stats, "提供商", self.current_provider_var, 0, 1)
        self._make_metric(stats, "模型", self.current_model_var, 1, 0)
        self._make_metric(stats, "已保存档案", self.profile_count_var, 1, 1)
        return
        header = tk.Frame(self.page, bg=BG)
        header.pack(fill="x", padx=20, pady=(18, 10))

        tk.Label(
            header,
            text="Codex Config Switchboard",
            bg=BG,
            fg=INK,
            font=("Microsoft YaHei UI", 20, "bold"),
        ).pack(anchor="w")
        tk.Label(
            header,
            text="每个档案单独保存一对 config.toml 和 auth.json。切换时会直接覆盖当前 ~/.codex 里的这两个文件。",
            bg=BG,
            fg=MUTED,
            font=("Microsoft YaHei UI", 10),
        ).pack(anchor="w", pady=(6, 0))

    def _build_target_card(self) -> None:
        card = tk.Frame(self.page, bg=BORDER, bd=0, highlightthickness=0)
        card.pack(fill="x", padx=24, pady=(0, 14))
        tk.Frame(card, bg=ACCENT, height=4).pack(fill="x")

        body = tk.Frame(card, bg=PANEL)
        body.pack(fill="both", expand=True, padx=1, pady=(0, 1))
        body.grid_columnconfigure(1, weight=1)

        tk.Label(body, text="当前生效目录", bg=PANEL, fg=INK, font=("Segoe UI Semibold", 12)).grid(
            row=0, column=0, sticky="w", padx=18, pady=(16, 4)
        )
        tk.Label(
            body,
            text="切换档案时，会把 config.toml 和 auth.json 写入这个目录。",
            bg=PANEL,
            fg=MUTED,
            font=("Segoe UI", 9),
        ).grid(row=1, column=0, columnspan=2, sticky="w", padx=18, pady=(0, 12))
        tk.Label(body, text="路径", bg=PANEL, fg=MUTED, font=("Segoe UI Semibold", 10)).grid(
            row=2, column=0, sticky="w", padx=18, pady=(0, 12)
        )
        self.target_entry = self._make_entry(body, self.target_dir_var, ("Cascadia Code", 10))
        self.target_entry.grid(row=2, column=1, sticky="ew", padx=(0, 18), pady=(0, 12))
        self.target_entry.bind("<Return>", lambda _event: self.reload_state())

        actions = tk.Frame(body, bg=PANEL)
        actions.grid(row=3, column=0, columnspan=2, sticky="w", padx=18, pady=(0, 18))
        self._make_button(actions, "浏览目录", self.pick_target_dir).pack(side="left")
        self._make_button(actions, "默认路径", self.use_default_target_dir).pack(side="left", padx=(8, 0))
        self._make_button(actions, "打开目录", self.open_target_dir).pack(side="left", padx=(8, 0))
        self._make_button(actions, "刷新状态", self.reload_state, "primary").pack(side="left", padx=(12, 0))
        return
        card = tk.Frame(self.page, bg=PANEL, bd=1, relief="solid")
        card.pack(fill="x", padx=20, pady=(0, 12))
        card.grid_columnconfigure(1, weight=1)

        tk.Label(card, text="当前生效目录", bg=PANEL, fg=INK, font=("Microsoft YaHei UI", 10, "bold")).grid(
            row=0, column=0, sticky="w", padx=14, pady=14
        )
        self.target_entry = tk.Entry(card, textvariable=self.target_dir_var, font=("Consolas", 10))
        self.target_entry.grid(row=0, column=1, sticky="ew", padx=(0, 10), pady=14)

        tk.Button(card, text="浏览目录", command=self.pick_target_dir).grid(row=0, column=2, padx=(0, 8), pady=14)
        tk.Button(card, text="默认路径", command=self.use_default_target_dir).grid(row=0, column=3, padx=(0, 8), pady=14)
        tk.Button(card, text="打开目录", command=self.open_target_dir).grid(row=0, column=4, padx=(0, 8), pady=14)
        tk.Button(
            card,
            text="重新加载",
            command=self.reload_state,
            bg=ACCENT,
            fg="white",
            activebackground=ACCENT,
            activeforeground="white",
        ).grid(row=0, column=5, padx=(0, 14), pady=14)

    def _build_main(self) -> None:
        main = tk.Frame(self.page, bg=BG)
        main.pack(fill="both", expand=True, padx=24, pady=(0, 14))
        main.grid_columnconfigure(0, weight=4)
        main.grid_columnconfigure(1, weight=7)
        main.grid_rowconfigure(0, weight=1)
        self._build_left_panel(main)
        self._build_right_panel(main)
        return
        main = tk.Frame(self.page, bg=BG)
        main.pack(fill="both", expand=True, padx=20, pady=(0, 12))
        main.grid_columnconfigure(0, weight=3)
        main.grid_columnconfigure(1, weight=5)
        main.grid_rowconfigure(0, weight=1)

        self._build_left_panel(main)
        self._build_right_panel(main)

    def _build_left_panel(self, parent: tk.Frame) -> None:
        card = tk.Frame(parent, bg=BORDER, bd=0, highlightthickness=0)
        card.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        tk.Frame(card, bg=ACCENT, height=4).pack(fill="x")

        body = tk.Frame(card, bg=PANEL)
        body.pack(fill="both", expand=True, padx=1, pady=(0, 1))
        body.grid_columnconfigure(0, weight=1)
        body.grid_rowconfigure(1, weight=1)

        top = tk.Frame(body, bg=PANEL)
        top.grid(row=0, column=0, sticky="ew", padx=18, pady=(16, 12))
        top.grid_columnconfigure(0, weight=1)
        tk.Label(top, text="档案列表", bg=PANEL, fg=INK, font=("Segoe UI Semibold", 12)).grid(
            row=0, column=0, sticky="w"
        )
        tk.Label(
            top,
            textvariable=self.profile_count_var,
            bg=ACCENT_SOFT,
            fg=ACCENT,
            font=("Segoe UI", 9, "bold"),
            padx=10,
            pady=4,
        ).grid(row=0, column=1, sticky="e")
        tk.Label(
            top,
            text="查看、保存并应用可复用的档案配置。",
            bg=PANEL,
            fg=MUTED,
            font=("Segoe UI", 9),
        ).grid(row=1, column=0, columnspan=2, sticky="w", pady=(4, 0))

        list_wrap = tk.Frame(body, bg=PANEL_ALT, highlightthickness=1, highlightbackground=BORDER)
        list_wrap.grid(row=1, column=0, sticky="nsew", padx=18)
        list_wrap.grid_rowconfigure(0, weight=1)
        list_wrap.grid_columnconfigure(0, weight=1)

        self.profile_listbox = tk.Listbox(
            list_wrap,
            font=("Cascadia Code", 10),
            activestyle="none",
            exportselection=False,
            bg=PANEL_ALT,
            fg=INK,
            selectbackground=ACCENT,
            selectforeground="white",
            relief="flat",
            bd=0,
            highlightthickness=0,
        )
        self.profile_listbox.grid(row=0, column=0, sticky="nsew")
        self.profile_listbox.bind("<<ListboxSelect>>", self.on_profile_selected)
        self.profile_listbox.bind("<Double-Button-1>", lambda _event: self.load_selected_into_editor())
        self.profile_listbox.bind("<Return>", lambda _event: self.load_selected_into_editor())

        list_scroll = tk.Scrollbar(
            list_wrap,
            orient="vertical",
            command=self.profile_listbox.yview,
            bg=PANEL_ALT,
            activebackground=PANEL_ALT,
            troughcolor=PANEL,
            relief="flat",
            bd=0,
        )
        list_scroll.grid(row=0, column=1, sticky="ns")
        self.profile_listbox.configure(yscrollcommand=list_scroll.set)

        actions = tk.Frame(body, bg=PANEL)
        actions.grid(row=2, column=0, sticky="ew", padx=18, pady=(12, 12))
        actions.grid_columnconfigure(0, weight=1)
        actions.grid_columnconfigure(1, weight=1)
        self._make_button(actions, "新建空白", self.prepare_new_profile, "primary").grid(row=0, column=0, sticky="ew")
        self._make_button(actions, "导入当前", self.import_current_to_editor).grid(
            row=0, column=1, sticky="ew", padx=(8, 0)
        )
        self._make_button(actions, "载入选中", self.load_selected_into_editor).grid(
            row=1, column=0, sticky="ew", pady=(8, 0)
        )
        self._make_button(actions, "删除选中", self.delete_selected_profile, "danger").grid(
            row=1, column=1, sticky="ew", padx=(8, 0), pady=(8, 0)
        )
        self._make_button(actions, "打开档案目录", self.open_profiles_dir).grid(
            row=2, column=0, columnspan=2, sticky="ew", pady=(8, 0)
        )

        summary = tk.Frame(body, bg=PANEL_ALT, highlightthickness=1, highlightbackground=BORDER)
        summary.grid(row=3, column=0, sticky="ew", padx=18, pady=(0, 18))
        summary.grid_columnconfigure(1, weight=1)
        tk.Label(summary, text="当前 ~/.codex 状态", bg=PANEL_ALT, fg=INK, font=("Segoe UI Semibold", 12)).grid(
            row=0, column=0, columnspan=2, sticky="w", padx=14, pady=(14, 10)
        )
        self._info_row(summary, 1, "匹配档案", self.active_profile_var, 240, bg=PANEL_ALT)
        self._info_row(summary, 2, "提供商", self.current_provider_var, 240, bg=PANEL_ALT)
        self._info_row(summary, 3, "模型", self.current_model_var, 240, bg=PANEL_ALT)
        self._info_row(summary, 4, "API Key", self.current_key_var, 240, bg=PANEL_ALT)
        self._info_row(summary, 5, "Config 状态", self.current_config_status_var, 240, bg=PANEL_ALT)
        self._info_row(summary, 6, "Auth 状态", self.current_auth_status_var, 240, bg=PANEL_ALT)
        return
        left = tk.Frame(parent, bg=PANEL, bd=1, relief="solid")
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        left.grid_rowconfigure(1, weight=1)
        left.grid_rowconfigure(3, weight=1)
        left.grid_columnconfigure(0, weight=1)

        top = tk.Frame(left, bg=PANEL)
        top.grid(row=0, column=0, sticky="ew", padx=14, pady=(14, 8))
        top.grid_columnconfigure(0, weight=1)
        tk.Label(top, text="档案列表", bg=PANEL, fg=INK, font=("Microsoft YaHei UI", 11, "bold")).grid(
            row=0, column=0, sticky="w"
        )
        tk.Button(top, text="新建空白", command=self.prepare_new_profile).grid(row=0, column=1, sticky="e")

        list_wrap = tk.Frame(left, bg=PANEL)
        list_wrap.grid(row=1, column=0, sticky="nsew", padx=14)
        list_wrap.grid_rowconfigure(0, weight=1)
        list_wrap.grid_columnconfigure(0, weight=1)

        self.profile_listbox = tk.Listbox(list_wrap, font=("Consolas", 10), activestyle="none", exportselection=False)
        self.profile_listbox.grid(row=0, column=0, sticky="nsew")
        self.profile_listbox.bind("<<ListboxSelect>>", self.on_profile_selected)

        list_scroll = tk.Scrollbar(list_wrap, orient="vertical", command=self.profile_listbox.yview)
        list_scroll.grid(row=0, column=1, sticky="ns")
        self.profile_listbox.configure(yscrollcommand=list_scroll.set)

        actions = tk.Frame(left, bg=PANEL)
        actions.grid(row=2, column=0, sticky="ew", padx=14, pady=(10, 10))
        tk.Button(actions, text="从当前导入", command=self.import_current_to_editor).pack(side="left")
        tk.Button(actions, text="载入选中", command=self.load_selected_into_editor).pack(side="left", padx=8)
        tk.Button(actions, text="删除选中", command=self.delete_selected_profile).pack(side="left")
        tk.Button(actions, text="打开档案目录", command=self.open_profiles_dir).pack(side="left", padx=8)

        summary = tk.Frame(left, bg=PANEL)
        summary.grid(row=3, column=0, sticky="nsew", padx=14, pady=(0, 14))
        summary.grid_columnconfigure(1, weight=1)

        tk.Label(summary, text="当前 ~/.codex", bg=PANEL, fg=INK, font=("Microsoft YaHei UI", 11, "bold")).grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 8)
        )
        self._info_row(summary, 1, "匹配档案", self.active_profile_var, 240)
        self._info_row(summary, 2, "Model Provider", self.current_provider_var, 240)
        self._info_row(summary, 3, "Model", self.current_model_var, 240)
        self._info_row(summary, 4, "API Key", self.current_key_var, 240)
        self._info_row(summary, 5, "config 状态", self.current_config_status_var, 240)
        self._info_row(summary, 6, "auth 状态", self.current_auth_status_var, 240)

    def _build_right_panel(self, parent: tk.Frame) -> None:
        right = tk.Frame(parent, bg=BG)
        right.grid(row=0, column=1, sticky="nsew")
        right.grid_rowconfigure(1, weight=1)
        right.grid_columnconfigure(0, weight=1)

        selected_card = tk.Frame(right, bg=BORDER, bd=0, highlightthickness=0)
        selected_card.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        tk.Frame(selected_card, bg=ACCENT, height=4).pack(fill="x")
        selected = tk.Frame(selected_card, bg=PANEL)
        selected.pack(fill="both", expand=True, padx=1, pady=(0, 1))
        selected.grid_columnconfigure(1, weight=1)

        tk.Label(selected, text="选中档案", bg=PANEL, fg=INK, font=("Segoe UI Semibold", 12)).grid(
            row=0, column=0, sticky="w", padx=18, pady=(16, 4)
        )
        tk.Label(
            selected,
            text="在载入编辑区或切换生效前，先查看这套档案的摘要。",
            bg=PANEL,
            fg=MUTED,
            font=("Segoe UI", 9),
        ).grid(row=1, column=0, sticky="w", padx=18, pady=(0, 10))

        selected_actions = tk.Frame(selected, bg=PANEL)
        selected_actions.grid(row=0, column=1, rowspan=2, sticky="e", padx=18, pady=(16, 10))
        self._make_button(selected_actions, "载入编辑区", self.load_selected_into_editor).pack(side="left")
        self._make_button(selected_actions, "切换生效", self.switch_selected_profile, "primary").pack(
            side="left", padx=(8, 0)
        )

        selected_name = tk.Frame(selected, bg=ACCENT_SOFT, highlightthickness=1, highlightbackground="#b8ddd8")
        selected_name.grid(row=2, column=0, columnspan=2, sticky="ew", padx=18, pady=(0, 12))
        tk.Label(
            selected_name,
            textvariable=self.selected_profile_var,
            bg=ACCENT_SOFT,
            fg=INK,
            font=("Segoe UI Semibold", 13),
            justify="left",
            anchor="w",
        ).pack(fill="x", padx=14, pady=12)

        details = tk.Frame(selected, bg=PANEL)
        details.grid(row=3, column=0, columnspan=2, sticky="ew", padx=18, pady=(0, 18))
        details.grid_columnconfigure(1, weight=1)
        self._info_row(details, 0, "提供商", self.selected_provider_var, 620)
        self._info_row(details, 1, "模型", self.selected_model_var, 620)
        self._info_row(details, 2, "API Key", self.selected_key_var, 620)
        self._info_row(details, 3, "提供商数量", self.selected_provider_count_var, 620)
        self._info_row(details, 4, "Config 状态", self.selected_config_status_var, 620)
        self._info_row(details, 5, "Auth 状态", self.selected_auth_status_var, 620)
        self._info_row(details, 6, "档案路径", self.selected_path_var, 620)

        editor_card = tk.Frame(right, bg=BORDER, bd=0, highlightthickness=0)
        editor_card.grid(row=1, column=0, sticky="nsew", pady=(0, 10))
        tk.Frame(editor_card, bg=ACCENT, height=4).pack(fill="x")
        editor = tk.Frame(editor_card, bg=PANEL)
        editor.pack(fill="both", expand=True, padx=1, pady=(0, 1))
        editor.grid_columnconfigure(1, weight=1)
        editor.grid_rowconfigure(4, weight=3)
        editor.grid_rowconfigure(6, weight=2)

        tk.Label(editor, text="编辑区", bg=PANEL, fg=INK, font=("Segoe UI Semibold", 12)).grid(
            row=0, column=0, columnspan=2, sticky="w", padx=18, pady=(16, 4)
        )
        tk.Label(
            editor,
            text="在这里编辑档案配置。保存时不会改动当前 ~/.codex，只有手动切换后才会真正生效。",
            bg=PANEL,
            fg=MUTED,
            font=("Segoe UI", 9),
            wraplength=760,
            justify="left",
        ).grid(row=1, column=0, columnspan=2, sticky="w", padx=18, pady=(0, 10))

        hint = tk.Frame(editor, bg=PANEL_ALT, highlightthickness=1, highlightbackground=BORDER)
        hint.grid(row=2, column=0, columnspan=2, sticky="ew", padx=18, pady=(0, 12))
        tk.Label(
            hint,
            textvariable=self.editor_hint_var,
            bg=PANEL_ALT,
            fg=INK,
            font=("Segoe UI", 9),
            wraplength=760,
            justify="left",
        ).pack(fill="x", padx=14, pady=12)

        tk.Label(editor, text="档案 ID", bg=PANEL, fg=MUTED, font=("Segoe UI Semibold", 10)).grid(
            row=3, column=0, sticky="w", padx=18, pady=(0, 10)
        )
        self.editor_profile_entry = self._make_entry(editor, self.editor_profile_id_var, ("Cascadia Code", 10))
        self.editor_profile_entry.grid(row=3, column=1, sticky="ew", padx=(0, 18), pady=(0, 10))
        self.editor_profile_entry.bind("<Return>", lambda _event: self.save_profile())

        tk.Label(editor, text="config.toml", bg=PANEL, fg=INK, font=("Segoe UI Semibold", 10)).grid(
            row=4, column=0, sticky="nw", padx=18, pady=(0, 6)
        )
        config_wrap = tk.Frame(editor, bg=EDITOR_LINE, highlightthickness=1, highlightbackground="#31414d")
        config_wrap.grid(row=4, column=1, sticky="nsew", padx=(0, 18), pady=(0, 12))
        config_wrap.grid_columnconfigure(0, weight=1)
        config_wrap.grid_rowconfigure(0, weight=1)
        self.config_text = tk.Text(config_wrap, height=16, font=("Cascadia Code", 10), wrap="none")
        self._style_code_editor(self.config_text)
        self.config_text.grid(row=0, column=0, sticky="nsew")
        config_y = tk.Scrollbar(config_wrap, orient="vertical", command=self.config_text.yview, bg=EDITOR_LINE, activebackground=EDITOR_LINE, troughcolor=EDITOR_BG, relief="flat", bd=0)
        config_y.grid(row=0, column=1, sticky="ns")
        config_x = tk.Scrollbar(config_wrap, orient="horizontal", command=self.config_text.xview, bg=EDITOR_LINE, activebackground=EDITOR_LINE, troughcolor=EDITOR_BG, relief="flat", bd=0)
        config_x.grid(row=1, column=0, sticky="ew")
        self.config_text.configure(yscrollcommand=config_y.set, xscrollcommand=config_x.set)

        tk.Label(editor, text="auth.json", bg=PANEL, fg=INK, font=("Segoe UI Semibold", 10)).grid(
            row=5, column=0, sticky="nw", padx=18, pady=(0, 6)
        )
        auth_wrap = tk.Frame(editor, bg=EDITOR_LINE, highlightthickness=1, highlightbackground="#31414d")
        auth_wrap.grid(row=5, column=1, sticky="nsew", padx=(0, 18), pady=(0, 12))
        auth_wrap.grid_columnconfigure(0, weight=1)
        auth_wrap.grid_rowconfigure(0, weight=1)
        self.auth_text = tk.Text(auth_wrap, height=8, font=("Cascadia Code", 10), wrap="none")
        self._style_code_editor(self.auth_text)
        self.auth_text.grid(row=0, column=0, sticky="nsew")
        auth_y = tk.Scrollbar(auth_wrap, orient="vertical", command=self.auth_text.yview, bg=EDITOR_LINE, activebackground=EDITOR_LINE, troughcolor=EDITOR_BG, relief="flat", bd=0)
        auth_y.grid(row=0, column=1, sticky="ns")
        auth_x = tk.Scrollbar(auth_wrap, orient="horizontal", command=self.auth_text.xview, bg=EDITOR_LINE, activebackground=EDITOR_LINE, troughcolor=EDITOR_BG, relief="flat", bd=0)
        auth_x.grid(row=1, column=0, sticky="ew")
        self.auth_text.configure(yscrollcommand=auth_y.set, xscrollcommand=auth_x.set)

        editor_actions = tk.Frame(editor, bg=PANEL)
        editor_actions.grid(row=6, column=0, columnspan=2, sticky="ew", padx=18, pady=(0, 18))
        self._make_button(editor_actions, "新建空白", self.prepare_new_profile).pack(side="left")
        self._make_button(editor_actions, "导入当前", self.import_current_to_editor).pack(side="left", padx=(8, 0))
        self._make_button(editor_actions, "保存档案", self.save_profile, "primary").pack(
            side="left", padx=(12, 0)
        )
        self._make_button(editor_actions, "切换选中", self.switch_selected_profile).pack(side="left", padx=(8, 0))

        log_card = tk.Frame(right, bg=HERO, bd=0, highlightthickness=0)
        log_card.grid(row=2, column=0, sticky="nsew")
        tk.Frame(log_card, bg=ACCENT, height=4).pack(fill="x")
        log_body = tk.Frame(log_card, bg=HERO)
        log_body.pack(fill="both", expand=True)
        log_body.grid_columnconfigure(0, weight=1)
        log_body.grid_rowconfigure(1, weight=1)

        tk.Label(log_body, text="操作日志", bg=HERO, fg="white", font=("Segoe UI Semibold", 12)).grid(
            row=0, column=0, sticky="w", padx=18, pady=(16, 8)
        )
        log_wrap = tk.Frame(log_body, bg=EDITOR_LINE, highlightthickness=1, highlightbackground="#31414d")
        log_wrap.grid(row=1, column=0, sticky="nsew", padx=18, pady=(0, 18))
        log_wrap.grid_columnconfigure(0, weight=1)
        log_wrap.grid_rowconfigure(0, weight=1)
        self.log_text = tk.Text(log_wrap, height=8, font=("Cascadia Code", 10), wrap="word")
        self._style_code_editor(self.log_text)
        self.log_text.grid(row=0, column=0, sticky="nsew")
        log_scroll = tk.Scrollbar(log_wrap, orient="vertical", command=self.log_text.yview, bg=EDITOR_LINE, activebackground=EDITOR_LINE, troughcolor=EDITOR_BG, relief="flat", bd=0)
        log_scroll.grid(row=0, column=1, sticky="ns")
        self.log_text.configure(yscrollcommand=log_scroll.set, state="disabled")
        return
        right = tk.Frame(parent, bg=BG)
        right.grid(row=0, column=1, sticky="nsew")
        right.grid_rowconfigure(1, weight=1)
        right.grid_rowconfigure(2, weight=2)
        right.grid_rowconfigure(3, weight=1)
        right.grid_columnconfigure(0, weight=1)

        selected = tk.Frame(right, bg=PANEL, bd=1, relief="solid")
        selected.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        selected.grid_columnconfigure(1, weight=1)

        tk.Label(selected, text="选中档案", bg=PANEL, fg=INK, font=("Microsoft YaHei UI", 11, "bold")).grid(
            row=0, column=0, columnspan=2, sticky="w", padx=14, pady=(14, 8)
        )
        tk.Label(selected, textvariable=self.selected_profile_var, bg=PANEL, fg=INK).grid(
            row=1, column=0, columnspan=2, sticky="w", padx=14, pady=(0, 10)
        )
        self._info_row(selected, 2, "Model Provider", self.selected_provider_var, 520, bg=PANEL)
        self._info_row(selected, 3, "Model", self.selected_model_var, 520, bg=PANEL)
        self._info_row(selected, 4, "API Key", self.selected_key_var, 520, bg=PANEL)
        self._info_row(selected, 5, "config 状态", self.selected_config_status_var, 520, bg=PANEL)
        self._info_row(selected, 6, "auth 状态", self.selected_auth_status_var, 520, bg=PANEL)
        self._info_row(selected, 7, "档案目录", self.selected_path_var, 520, bg=PANEL)

        selected_actions = tk.Frame(selected, bg=PANEL)
        selected_actions.grid(row=8, column=0, columnspan=2, sticky="ew", padx=14, pady=(12, 14))
        tk.Button(
            selected_actions,
            text="切换到当前 ~/.codex",
            command=self.switch_selected_profile,
            bg=ACCENT,
            fg="white",
            activebackground=ACCENT,
            activeforeground="white",
        ).pack(side="left")
        tk.Button(selected_actions, text="载入到编辑区", command=self.load_selected_into_editor).pack(side="left", padx=8)

        editor = tk.Frame(right, bg=PANEL, bd=1, relief="solid")
        editor.grid(row=1, column=0, sticky="nsew", pady=(0, 10))
        editor.grid_columnconfigure(1, weight=1)
        editor.grid_rowconfigure(3, weight=3)
        editor.grid_rowconfigure(5, weight=2)

        tk.Label(editor, text="编辑档案", bg=PANEL, fg=INK, font=("Microsoft YaHei UI", 11, "bold")).grid(
            row=0, column=0, columnspan=2, sticky="w", padx=14, pady=(14, 8)
        )
        tk.Label(editor, textvariable=self.editor_hint_var, bg=PANEL, fg=MUTED, justify="left", wraplength=700).grid(
            row=1, column=0, columnspan=2, sticky="w", padx=14, pady=(0, 10)
        )

        tk.Label(editor, text="档案 ID", bg=PANEL, fg=MUTED).grid(row=2, column=0, sticky="w", padx=14, pady=4)
        tk.Entry(editor, textvariable=self.editor_profile_id_var, font=("Consolas", 10)).grid(
            row=2, column=1, sticky="ew", padx=(0, 14), pady=4
        )

        tk.Label(editor, text="config.toml", bg=PANEL, fg=MUTED).grid(row=3, column=0, sticky="nw", padx=14, pady=(8, 4))
        config_wrap = tk.Frame(editor, bg=PANEL)
        config_wrap.grid(row=3, column=1, sticky="nsew", padx=(0, 14), pady=(8, 4))
        config_wrap.grid_columnconfigure(0, weight=1)
        config_wrap.grid_rowconfigure(0, weight=1)
        self.config_text = tk.Text(config_wrap, height=16, font=("Consolas", 10), wrap="none")
        self.config_text.grid(row=0, column=0, sticky="nsew")
        config_y = tk.Scrollbar(config_wrap, orient="vertical", command=self.config_text.yview)
        config_y.grid(row=0, column=1, sticky="ns")
        config_x = tk.Scrollbar(config_wrap, orient="horizontal", command=self.config_text.xview)
        config_x.grid(row=1, column=0, sticky="ew")
        self.config_text.configure(yscrollcommand=config_y.set, xscrollcommand=config_x.set)

        tk.Label(editor, text="auth.json", bg=PANEL, fg=MUTED).grid(row=4, column=0, sticky="nw", padx=14, pady=(8, 4))
        auth_wrap = tk.Frame(editor, bg=PANEL)
        auth_wrap.grid(row=4, column=1, sticky="nsew", padx=(0, 14), pady=(8, 4))
        auth_wrap.grid_columnconfigure(0, weight=1)
        auth_wrap.grid_rowconfigure(0, weight=1)
        self.auth_text = tk.Text(auth_wrap, height=8, font=("Consolas", 10), wrap="none")
        self.auth_text.grid(row=0, column=0, sticky="nsew")
        auth_y = tk.Scrollbar(auth_wrap, orient="vertical", command=self.auth_text.yview)
        auth_y.grid(row=0, column=1, sticky="ns")
        auth_x = tk.Scrollbar(auth_wrap, orient="horizontal", command=self.auth_text.xview)
        auth_x.grid(row=1, column=0, sticky="ew")
        self.auth_text.configure(yscrollcommand=auth_y.set, xscrollcommand=auth_x.set)

        editor_actions = tk.Frame(editor, bg=PANEL)
        editor_actions.grid(row=5, column=0, columnspan=2, sticky="ew", padx=14, pady=(12, 14))
        tk.Button(editor_actions, text="新建空白", command=self.prepare_new_profile).pack(side="left")
        tk.Button(editor_actions, text="从当前导入", command=self.import_current_to_editor).pack(side="left", padx=8)
        tk.Button(
            editor_actions,
            text="保存档案",
            command=self.save_profile,
            bg=ACCENT,
            fg="white",
            activebackground=ACCENT,
            activeforeground="white",
        ).pack(side="left")
        tk.Button(editor_actions, text="切换选中档案", command=self.switch_selected_profile).pack(side="left", padx=8)

        log_card = tk.Frame(right, bg=PANEL, bd=1, relief="solid")
        log_card.grid(row=3, column=0, sticky="nsew")
        log_card.grid_rowconfigure(1, weight=1)
        log_card.grid_columnconfigure(0, weight=1)

        tk.Label(log_card, text="操作日志", bg=PANEL, fg=INK, font=("Microsoft YaHei UI", 11, "bold")).grid(
            row=0, column=0, sticky="w", padx=14, pady=(14, 8)
        )
        log_wrap = tk.Frame(log_card, bg=PANEL)
        log_wrap.grid(row=1, column=0, sticky="nsew", padx=14, pady=(0, 14))
        log_wrap.grid_columnconfigure(0, weight=1)
        log_wrap.grid_rowconfigure(0, weight=1)
        self.log_text = tk.Text(log_wrap, height=8, font=("Consolas", 10), wrap="word")
        self.log_text.grid(row=0, column=0, sticky="nsew")
        log_scroll = tk.Scrollbar(log_wrap, orient="vertical", command=self.log_text.yview)
        log_scroll.grid(row=0, column=1, sticky="ns")
        self.log_text.configure(yscrollcommand=log_scroll.set)

    def _build_status_bar(self) -> None:
        card = tk.Frame(self.page, bg=HERO, bd=0, highlightthickness=0)
        card.pack(fill="x", padx=24, pady=(0, 22))
        tk.Frame(card, bg=ACCENT, height=4).pack(fill="x")

        body = tk.Frame(card, bg=HERO)
        body.pack(fill="both", expand=True)
        body.grid_columnconfigure(0, weight=1)
        tk.Label(body, textvariable=self.status_var, bg=HERO, fg="white", anchor="w", font=("Segoe UI", 10)).grid(
            row=0, column=0, sticky="ew", padx=18, pady=(14, 6)
        )
        tk.Label(body, textvariable=self.busy_var, bg=HERO, fg="#95dfd6", anchor="e", font=("Segoe UI", 9)).grid(
            row=0, column=1, sticky="e", padx=18, pady=(14, 6)
        )
        tk.Label(
            body,
            text="快捷键：Ctrl+S 保存档案，F5 刷新状态，双击档案可直接载入编辑区。",
            bg=HERO,
            fg=HERO_MUTED,
            anchor="w",
            font=("Segoe UI", 9),
        ).grid(row=1, column=0, columnspan=2, sticky="ew", padx=18, pady=(0, 14))
        return
        status = tk.Frame(self.page, bg=PANEL, bd=1, relief="solid")
        status.pack(fill="x", padx=20, pady=(0, 18))
        status.grid_columnconfigure(0, weight=1)
        tk.Label(status, textvariable=self.status_var, bg=PANEL, fg=MUTED, anchor="w").grid(
            row=0, column=0, sticky="ew", padx=12, pady=10
        )
        tk.Label(status, textvariable=self.busy_var, bg=PANEL, fg=ACCENT, anchor="e").grid(
            row=0, column=1, sticky="e", padx=12, pady=10
        )

    def _on_page_configure(self, _event: object) -> None:
        self.page_canvas.configure(scrollregion=self.page_canvas.bbox("all"))

    def _on_canvas_configure(self, event: tk.Event) -> None:
        self.page_canvas.itemconfigure(self.page_window, width=event.width)

    def _on_mousewheel(self, event: tk.Event) -> None:
        if not self._allow_page_scroll(event.widget):
            return
        delta = getattr(event, "delta", 0)
        if delta:
            self.page_canvas.yview_scroll(int(-delta / 120), "units")

    def _on_mousewheel_linux(self, event: tk.Event) -> None:
        if not self._allow_page_scroll(event.widget):
            return
        num = getattr(event, "num", 0)
        if num == 4:
            self.page_canvas.yview_scroll(-1, "units")
        elif num == 5:
            self.page_canvas.yview_scroll(1, "units")

    def _info_row(
        self,
        parent: tk.Frame,
        row: int,
        label: str,
        variable: tk.StringVar,
        wraplength: int,
        bg: str = PANEL,
    ) -> None:
        tk.Label(parent, text=label, bg=bg, fg=MUTED, anchor="w", font=("Segoe UI Semibold", 10)).grid(
            row=row, column=0, sticky="nw", pady=5
        )
        tk.Label(
            parent,
            textvariable=variable,
            bg=bg,
            fg=INK,
            anchor="w",
            justify="left",
            wraplength=wraplength,
            font=("Segoe UI", 10),
        ).grid(row=row, column=1, sticky="nw", pady=5, padx=(14, 0))
        return

    def _set_text(self, widget: tk.Text, text: str) -> None:
        widget.delete("1.0", "end")
        widget.insert("1.0", text)

    def _get_text(self, widget: tk.Text) -> str:
        return widget.get("1.0", "end")

    def log(self, message: str) -> None:
        self.log_text.configure(state="normal")
        self.log_text.insert("end", message.rstrip() + "\n")
        self.log_text.see("end")
        self.log_text.configure(state="disabled")
        self.status_var.set(message.splitlines()[0] if message else "就绪。")
        return
        self.log_text.insert("end", message.rstrip() + "\n")
        self.log_text.see("end")
        self.status_var.set(message.splitlines()[0] if message else "准备就绪。")

    def run_background(self, busy_text: str, worker, on_success, on_error=None) -> None:
        self._start_busy(busy_text)

        def target() -> None:
            try:
                result = worker()
            except Exception as exc:  # pragma: no cover
                self.root.after(0, lambda: self._finish_background_error(exc, on_error))
                return
            self.root.after(0, lambda: self._finish_background_success(result, on_success))

        threading.Thread(target=target, daemon=True).start()
        return
        self.busy_var.set(busy_text)

        def target() -> None:
            try:
                result = worker()
            except Exception as exc:  # pragma: no cover
                self.root.after(0, lambda: self._finish_background_error(exc, on_error))
                return
            self.root.after(0, lambda: self._finish_background_success(result, on_success))

        threading.Thread(target=target, daemon=True).start()

    def _finish_background_success(self, result, on_success) -> None:
        self._stop_busy()
        on_success(result)
        return
        self.busy_var.set("")
        on_success(result)

    def _finish_background_error(self, exc: Exception, on_error) -> None:
        self._stop_busy()
        if on_error is not None:
            on_error(exc)
            return
        messagebox.showerror("操作失败", str(exc))
        self.log(f"操作失败: {exc}")
        return
        self.busy_var.set("")
        if on_error is not None:
            on_error(exc)
            return
        messagebox.showerror("操作失败", str(exc))
        self.log(f"操作失败: {exc}")

    def save_preferences(self) -> None:
        core.remember_target_dir(self.target_dir_var.get())

    def pick_target_dir(self) -> None:
        current_dir = Path(self.target_dir_var.get()).expanduser()
        initial_dir = str(current_dir if current_dir.exists() else Path.home())
        selected = filedialog.askdirectory(title="选择当前生效的 .codex 目录", initialdir=initial_dir)
        if not selected:
            return
        self.target_dir_var.set(selected)
        self.save_preferences()
        self.reload_state()
        return
        current_dir = Path(self.target_dir_var.get()).expanduser()
        initial_dir = str(current_dir if current_dir.exists() else Path.home())
        selected = filedialog.askdirectory(title="选择当前生效的 .codex 目录", initialdir=initial_dir)
        if not selected:
            return
        self.target_dir_var.set(selected)
        self.save_preferences()
        self.reload_state()

    def use_default_target_dir(self) -> None:
        self.target_dir_var.set(str(core.DEFAULT_TARGET_DIR))
        self.save_preferences()
        self.reload_state()

    def open_target_dir(self) -> None:
        target_dir = Path(self.target_dir_var.get()).expanduser()
        try:
            target_dir.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            messagebox.showerror("打开失败", str(exc))
            return

        try:
            if hasattr(os, "startfile"):
                os.startfile(str(target_dir))
            else:
                messagebox.showinfo("目录路径", str(target_dir))
        except OSError as exc:
            messagebox.showerror("打开失败", str(exc))
        return
        target_dir = Path(self.target_dir_var.get()).expanduser()
        try:
            target_dir.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            messagebox.showerror("打开失败", str(exc))
            return

        try:
            if hasattr(os, "startfile"):
                os.startfile(str(target_dir))
            else:
                messagebox.showinfo("目录路径", str(target_dir))
        except OSError as exc:
            messagebox.showerror("打开失败", str(exc))

    def open_profiles_dir(self) -> None:
        profile_dir = core.ensure_profiles_dir()
        try:
            if hasattr(os, "startfile"):
                os.startfile(str(profile_dir))
            else:
                messagebox.showinfo("档案目录", str(profile_dir))
        except OSError as exc:
            messagebox.showerror("打开失败", str(exc))
        return
        profile_dir = core.ensure_profiles_dir()
        try:
            if hasattr(os, "startfile"):
                os.startfile(str(profile_dir))
            else:
                messagebox.showinfo("档案目录", str(profile_dir))
        except OSError as exc:
            messagebox.showerror("打开失败", str(exc))

    def prepare_new_profile(self) -> None:
        self.editor_profile_id_var.set("")
        self.editor_hint_var.set(
            "正在创建空白档案。保存只会写入本地 profiles 目录，只有手动切换后才会影响 ~/.codex。"
        )
        self._set_text(self.config_text, core.default_config_template())
        self._set_text(self.auth_text, core.default_auth_template())
        return
        self.editor_profile_id_var.set("")
        self.editor_hint_var.set("正在创建新档案。保存后只会写入程序自己的档案目录，不会立刻改动 ~/.codex。")
        self._set_text(self.config_text, core.default_config_template())
        self._set_text(self.auth_text, core.default_auth_template())

    def _selected_profile_index(self) -> int | None:
        selection = self.profile_listbox.curselection()
        return selection[0] if selection else None

    def _selected_profile_id(self) -> str | None:
        index = self._selected_profile_index()
        if index is None:
            return None
        keys = list(self.profile_lookup.keys())
        if 0 <= index < len(keys):
            return keys[index]
        return None

    def on_profile_selected(self, _event: object) -> None:
        profile_id = self._selected_profile_id()
        if profile_id:
            self.select_profile(profile_id)

    def select_profile(self, profile_id: str) -> None:
        profile = self.profile_lookup.get(profile_id)
        if not profile:
            return
        self.selected_profile_id = profile_id

        keys = list(self.profile_lookup.keys())
        if profile_id in keys:
            index = keys.index(profile_id)
            self.profile_listbox.selection_clear(0, "end")
            self.profile_listbox.selection_set(index)
            self.profile_listbox.see(index)

        title = profile_id
        if profile["is_active_match"]:
            title += "  |  当前生效"

        self.selected_profile_var.set(title)
        self.selected_provider_var.set(str(profile["model_provider"]))
        self.selected_model_var.set(str(profile["model"]))
        self.selected_key_var.set(str(profile["auth_key_preview"]))
        self.selected_provider_count_var.set(str(profile["provider_count"]))
        self.selected_config_status_var.set(str(profile["config_status"]))
        self.selected_auth_status_var.set(str(profile["auth_status"]))
        self.selected_path_var.set(str(profile["profile_dir"]))
        return
        profile = self.profile_lookup.get(profile_id)
        if not profile:
            return

        keys = list(self.profile_lookup.keys())
        if profile_id in keys:
            index = keys.index(profile_id)
            self.profile_listbox.selection_clear(0, "end")
            self.profile_listbox.selection_set(index)
            self.profile_listbox.see(index)

        title = profile_id
        if profile["is_active_match"]:
            title += "  |  当前生效中"

        self.selected_profile_var.set(title)
        self.selected_provider_var.set(str(profile["model_provider"]))
        self.selected_model_var.set(str(profile["model"]))
        self.selected_key_var.set(str(profile["auth_key_preview"]))
        self.selected_config_status_var.set(str(profile["config_status"]))
        self.selected_auth_status_var.set(str(profile["auth_status"]))
        self.selected_path_var.set(str(profile["profile_dir"]))

    def load_selected_into_editor(self) -> None:
        profile_id = self._selected_profile_id()
        if not profile_id:
            messagebox.showwarning("没有选中档案", "请先从左侧选择一个档案。")
            return

        def worker():
            return core.load_profile(profile_id)

        def on_success(profile) -> None:
            self.editor_profile_id_var.set(str(profile["profile_id"]))
            self._set_text(self.config_text, str(profile["config_text"]))
            self._set_text(self.auth_text, str(profile["auth_text"]))
            self.editor_hint_var.set(f"正在编辑档案：{profile['profile_id']}")
            self.log(f"已将档案载入编辑区：{profile['profile_id']}")

        self.run_background("正在载入档案", worker, on_success)
        return
        profile_id = self._selected_profile_id()
        if not profile_id:
            messagebox.showwarning("没有选中项", "请先从左侧选择一个档案。")
            return

        def worker():
            return core.load_profile(profile_id)

        def on_success(profile) -> None:
            self.editor_profile_id_var.set(str(profile["profile_id"]))
            self._set_text(self.config_text, str(profile["config_text"]))
            self._set_text(self.auth_text, str(profile["auth_text"]))
            self.editor_hint_var.set(f"正在编辑档案: {profile['profile_id']}")
            self.log(f"已载入档案到编辑区: {profile['profile_id']}")

        self.run_background("正在载入档案...", worker, on_success)

    def import_current_to_editor(self) -> None:
        target_dir = self.target_dir_var.get().strip()

        def worker():
            return core.load_current_files(target_dir)

        def on_success(result) -> None:
            suggested_id = self.editor_profile_id_var.get().strip()
            if not suggested_id:
                suggested_id = "snapshot-" + dt.datetime.now().strftime("%Y%m%d-%H%M%S")
                self.editor_profile_id_var.set(suggested_id)

            self._set_text(self.config_text, str(result["config_text"]))
            self._set_text(self.auth_text, str(result["auth_text"]))
            self.editor_hint_var.set(
                f"已从当前目录导入到编辑区：{result['target_dir']}。确认档案 ID 后点击“保存档案”即可。"
            )
            self.log(f"已从当前 ~/.codex 导入到编辑区，建议保存为档案：{suggested_id}")

        self.run_background("正在读取当前文件", worker, on_success)
        return
        target_dir = self.target_dir_var.get().strip()

        def worker():
            return core.load_current_files(target_dir)

        def on_success(result) -> None:
            suggested_id = self.editor_profile_id_var.get().strip()
            if not suggested_id:
                suggested_id = "snapshot-" + dt.datetime.now().strftime("%Y%m%d-%H%M%S")
                self.editor_profile_id_var.set(suggested_id)

            self._set_text(self.config_text, str(result["config_text"]))
            self._set_text(self.auth_text, str(result["auth_text"]))
            self.editor_hint_var.set(
                f"已从当前目录导入到编辑区: {result['target_dir']}。确认档案 ID 后点“保存档案”即可。"
            )
            self.log(f"已从当前 ~/.codex 导入到编辑区，建议保存为档案: {suggested_id}")

        self.run_background("正在读取当前文件...", worker, on_success)

    def reload_state(self, preferred_profile_id: str | None = None) -> None:
        target_dir = self.target_dir_var.get().strip() or str(core.DEFAULT_TARGET_DIR)
        self.save_preferences()

        def worker():
            return core.load_state(target_dir)

        def on_success(state) -> None:
            self._apply_loaded_state(state, preferred_profile_id)

        def on_error(exc: Exception) -> None:
            self._apply_load_error(exc)

        self.run_background("正在读取档案与当前文件", worker, on_success, on_error)
        return
        target_dir = self.target_dir_var.get().strip() or str(core.DEFAULT_TARGET_DIR)
        self.save_preferences()

        def worker():
            return core.load_state(target_dir)

        def on_success(state) -> None:
            self._apply_loaded_state(state, preferred_profile_id)

        def on_error(exc: Exception) -> None:
            self._apply_load_error(exc)

        self.run_background("正在读取档案和当前文件...", worker, on_success, on_error)

    def _apply_load_error(self, exc: Exception) -> None:
        self.state = None
        self.profile_lookup = {}
        self.profile_count_var.set("0")
        self.profile_listbox.delete(0, "end")
        self.active_profile_var.set("--")
        self.current_provider_var.set("--")
        self.current_model_var.set("--")
        self.current_key_var.set("--")
        self.current_config_status_var.set("--")
        self.current_auth_status_var.set("--")
        self.selected_profile_var.set("无法读取当前状态。")
        self.selected_provider_var.set("--")
        self.selected_model_var.set("--")
        self.selected_key_var.set("--")
        self.selected_provider_count_var.set("--")
        self.selected_config_status_var.set("--")
        self.selected_auth_status_var.set("--")
        self.selected_path_var.set("--")
        self.log(f"读取失败: {exc}")
        return
        self.state = None
        self.profile_lookup = {}
        self.profile_listbox.delete(0, "end")
        self.active_profile_var.set("--")
        self.current_provider_var.set("--")
        self.current_model_var.set("--")
        self.current_key_var.set("--")
        self.current_config_status_var.set("--")
        self.current_auth_status_var.set("--")
        self.selected_profile_var.set("未读取到有效状态")
        self.selected_provider_var.set("--")
        self.selected_model_var.set("--")
        self.selected_key_var.set("--")
        self.selected_config_status_var.set("--")
        self.selected_auth_status_var.set("--")
        self.selected_path_var.set("--")
        self.log(f"读取失败: {exc}")

    def _apply_loaded_state(self, state, preferred_profile_id: str | None = None) -> None:
        self.state = state
        self.profile_lookup = {item["profile_id"]: item for item in state["profiles"]}  # type: ignore[index]
        self.profile_count_var.set(str(len(self.profile_lookup)))

        active_profile_id = str(state["active_profile_id"] or "")
        self.active_profile_var.set(active_profile_id or "（未匹配到已保存档案）")
        self.current_provider_var.set(str(state["current_model_provider"] or "--"))
        self.current_model_var.set(str(state["current_model"] or "--"))
        self.current_key_var.set(str(state["current_auth_key_preview"] or "--"))
        self.current_config_status_var.set(str(state["current_config_status"] or "--"))
        self.current_auth_status_var.set(str(state["current_auth_status"] or "--"))

        self.profile_listbox.delete(0, "end")
        for profile in self.profile_lookup.values():
            prefix = "* " if profile["is_active_match"] else "  "
            model = profile["model"] if profile["model"] != "--" else "未设置模型"
            provider = profile["model_provider"] if profile["model_provider"] != "--" else "未设置提供商"
            self.profile_listbox.insert("end", f"{prefix}{profile['profile_id']}  |  {model}  [{provider}]")

        if self.profile_lookup:
            target = preferred_profile_id or active_profile_id or self.settings.get("last_profile_id") or next(iter(self.profile_lookup))
            if target not in self.profile_lookup:
                target = next(iter(self.profile_lookup))
            self.select_profile(str(target))
        else:
            self.selected_profile_var.set("还没有已保存档案。")
            self.selected_provider_var.set("--")
            self.selected_model_var.set("--")
            self.selected_key_var.set("--")
            self.selected_provider_count_var.set("--")
            self.selected_config_status_var.set("--")
            self.selected_auth_status_var.set("--")
            self.selected_path_var.set(str(core.ensure_profiles_dir()))

        self.log(f"状态已刷新: {state['target_dir']}")
        return
        self.state = state
        self.profile_lookup = {item["profile_id"]: item for item in state["profiles"]}  # type: ignore[index]

        active_profile_id = str(state["active_profile_id"] or "")
        self.active_profile_var.set(active_profile_id or "(未匹配到已保存档案)")
        self.current_provider_var.set(str(state["current_model_provider"] or "--"))
        self.current_model_var.set(str(state["current_model"] or "--"))
        self.current_key_var.set(str(state["current_auth_key_preview"] or "--"))
        self.current_config_status_var.set(str(state["current_config_status"] or "--"))
        self.current_auth_status_var.set(str(state["current_auth_status"] or "--"))

        self.profile_listbox.delete(0, "end")
        for profile in self.profile_lookup.values():
            prefix = "* " if profile["is_active_match"] else "  "
            model = profile["model"] if profile["model"] != "--" else "no-model"
            self.profile_listbox.insert("end", f"{prefix}{profile['profile_id']}  |  {model}")

        if self.profile_lookup:
            target = preferred_profile_id or active_profile_id or self.settings.get("last_profile_id") or next(iter(self.profile_lookup))
            if target not in self.profile_lookup:
                target = next(iter(self.profile_lookup))
            self.select_profile(str(target))
        else:
            self.selected_profile_var.set("还没有已保存档案")
            self.selected_provider_var.set("--")
            self.selected_model_var.set("--")
            self.selected_key_var.set("--")
            self.selected_config_status_var.set("--")
            self.selected_auth_status_var.set("--")
            self.selected_path_var.set(str(core.ensure_profiles_dir()))

        self.log(f"已加载状态: {state['target_dir']}")

    def save_profile(self) -> None:
        profile_id = self.editor_profile_id_var.get().strip()
        if not profile_id:
            messagebox.showwarning("缺少档案 ID", "请先填写档案 ID。")
            return

        if profile_id in self.profile_lookup:
            confirm = messagebox.askyesno("覆盖确认", f"档案 “{profile_id}” 已存在，是否覆盖保存？")
            if not confirm:
                return

        config_text = self._get_text(self.config_text)
        auth_text = self._get_text(self.auth_text)

        def worker():
            return core.save_profile(profile_id, config_text, auth_text)

        def on_success(result) -> None:
            message = (
                f"已保存档案：{result['profile_id']}\n"
                f"  档案目录：{result['profile_dir']}\n"
                f"  config.toml：{'已更新' if result['config_changed'] else '未变化'}\n"
                f"  auth.json：{'已更新' if result['auth_changed'] else '未变化'}"
            )
            self.editor_hint_var.set(f"档案已保存：{result['profile_id']}。现在可以直接切换到当前 ~/.codex。")
            self.log(message)
            self.reload_state(result["profile_id"])

        def on_error(exc: Exception) -> None:
            messagebox.showerror("保存失败", str(exc))
            self.log(f"保存失败: {exc}")

        self.run_background("正在保存档案", worker, on_success, on_error)
        return
        profile_id = self.editor_profile_id_var.get().strip()
        if not profile_id:
            messagebox.showwarning("缺少档案 ID", "请先填写档案 ID。")
            return

        if profile_id in self.profile_lookup:
            confirm = messagebox.askyesno("覆盖确认", f"档案 `{profile_id}` 已存在，是否覆盖保存？")
            if not confirm:
                return

        config_text = self._get_text(self.config_text)
        auth_text = self._get_text(self.auth_text)

        def worker():
            return core.save_profile(profile_id, config_text, auth_text)

        def on_success(result) -> None:
            message = (
                f"已保存档案: {result['profile_id']}\n"
                f"  档案目录: {result['profile_dir']}\n"
                f"  config.toml: {'已更新' if result['config_changed'] else '未变化'}\n"
                f"  auth.json: {'已更新' if result['auth_changed'] else '未变化'}"
            )
            self.editor_hint_var.set(f"档案已保存: {result['profile_id']}。现在可以直接点“切换到当前 ~/.codex”。")
            self.log(message)
            self.reload_state(result["profile_id"])

        def on_error(exc: Exception) -> None:
            messagebox.showerror("保存失败", str(exc))
            self.log(f"保存失败: {exc}")

        self.run_background("正在保存档案...", worker, on_success, on_error)

    def switch_selected_profile(self) -> None:
        profile_id = self._selected_profile_id()
        if not profile_id:
            messagebox.showwarning("没有选中档案", "请先从左侧选择一个档案。")
            return

        target_dir = self.target_dir_var.get().strip()

        def worker():
            return core.switch_profile(profile_id, target_dir)

        def on_success(result) -> None:
            message = (
                f"已切换到档案：{result['profile_id']}\n"
                f"  目标目录：{result['target_dir']}\n"
                f"  config 备份：{result['config_backup']}\n"
                f"  auth 备份：{result['auth_backup']}"
            )
            self.log(message)
            self.reload_state(result["profile_id"])

        def on_error(exc: Exception) -> None:
            messagebox.showerror("切换失败", str(exc))
            self.log(f"切换失败: {exc}")

        self.run_background("正在切换档案", worker, on_success, on_error)
        return
        profile_id = self._selected_profile_id()
        if not profile_id:
            messagebox.showwarning("没有选中档案", "请先从左侧选择一个档案。")
            return

        target_dir = self.target_dir_var.get().strip()

        def worker():
            return core.switch_profile(profile_id, target_dir)

        def on_success(result) -> None:
            message = (
                f"已切换到档案: {result['profile_id']}\n"
                f"  目标目录: {result['target_dir']}\n"
                f"  config 备份: {result['config_backup']}\n"
                f"  auth 备份: {result['auth_backup']}"
            )
            self.log(message)
            self.reload_state(result["profile_id"])

        def on_error(exc: Exception) -> None:
            messagebox.showerror("切换失败", str(exc))
            self.log(f"切换失败: {exc}")

        self.run_background("正在切换档案...", worker, on_success, on_error)

    def delete_selected_profile(self) -> None:
        profile_id = self._selected_profile_id()
        if not profile_id:
            messagebox.showwarning("没有选中档案", "请先从左侧选择一个档案。")
            return

        confirm = messagebox.askyesno(
            "删除确认",
            f"确定要删除档案 “{profile_id}” 吗？\n这不会删除当前 ~/.codex 里的文件。",
        )
        if not confirm:
            return

        def worker():
            return core.delete_profile(profile_id)

        def on_success(result) -> None:
            if self.editor_profile_id_var.get().strip() == profile_id:
                self.prepare_new_profile()
            self.log(f"已删除档案：{result['profile_id']}\n  档案目录：{result['profile_dir']}")
            self.reload_state()

        def on_error(exc: Exception) -> None:
            messagebox.showerror("删除失败", str(exc))
            self.log(f"删除失败: {exc}")

        self.run_background("正在删除档案", worker, on_success, on_error)
        return
        profile_id = self._selected_profile_id()
        if not profile_id:
            messagebox.showwarning("没有选中档案", "请先从左侧选择一个档案。")
            return

        confirm = messagebox.askyesno("删除确认", f"确定要删除档案 `{profile_id}` 吗？\n这不会删除当前 ~/.codex 里的文件。")
        if not confirm:
            return

        def worker():
            return core.delete_profile(profile_id)

        def on_success(result) -> None:
            if self.editor_profile_id_var.get().strip() == profile_id:
                self.prepare_new_profile()
            self.log(f"已删除档案: {result['profile_id']}\n  档案目录: {result['profile_dir']}")
            self.reload_state()

        def on_error(exc: Exception) -> None:
            messagebox.showerror("删除失败", str(exc))
            self.log(f"删除失败: {exc}")

        self.run_background("正在删除档案...", worker, on_success, on_error)


def main() -> None:
    root = tk.Tk()
    app = CodexSwitcherApp(root)
    app.log("界面已启动，档案模式已就绪。")
    root.mainloop()
    return
    app.log("界面已启动，档案模式已就绪。")
    root.mainloop()


if __name__ == "__main__":
    main()
