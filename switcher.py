# switcher.py
import copy
import json
from pathlib import Path
from tkinter import messagebox

import customtkinter as ctk

import config_manager as cm

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

ACCENT = "#1f6aa5"
DANGER_COLOR = "#c0392b"
DANGER_HOVER = "#922b21"
TOOLTIP_BG = "#2a2a2a"
TOOLTIP_FG = "#e0e0e0"


# ── 轻量级 Tooltip（CTkToplevel 浮动提示）────────────────────────


class Tooltip:
    """鼠标悬停 tooltip，绑定到任意 widget 上显示注释。"""

    def __init__(self, master, text: str, delay: int = 400):
        self._master = master
        self._text = text
        self._tip: ctk.CTkToplevel | None = None
        self._after_id = None

        master.bind("<Enter>", self._schedule_show, add="+")
        master.bind("<Leave>", self._schedule_hide, add="+")

    def _schedule_show(self, _event=None):
        self._after_id = self._master.after(400, self._show)

    def _show(self):
        if self._tip is not None:
            return
        x = self._master.winfo_rootx() + self._master.winfo_width() + 8
        y = self._master.winfo_rooty()

        self._tip = ctk.CTkToplevel(self._master)
        self._tip.wm_overrideredirect(True)
        self._tip.wm_geometry(f"+{x}+{y}")
        self._tip.attributes("-topmost", True)

        ctk.CTkLabel(
            self._tip,
            text=self._text,
            font=ctk.CTkFont(size=12),
            text_color=TOOLTIP_FG,
            fg_color=TOOLTIP_BG,
            corner_radius=6,
            padx=10,
            pady=6,
            wraplength=400,
            justify="left",
        ).pack()

    def _schedule_hide(self, _event=None):
        if self._after_id:
            self._master.after_cancel(self._after_id)
            self._after_id = None
        self._master.after(50, self._hide)

    def _hide(self):
        if self._tip is not None:
            self._tip.destroy()
            self._tip = None


# ── 自定义输入弹窗（大字体，替代 simpledialog）────────────────────


class CTkInputDialog(ctk.CTkToplevel):
    """CustomTkinter 输入弹窗，字体大小与主窗口一致。"""

    def __init__(self, master, title: str, prompt: str):
        super().__init__(master)
        self.title(title)
        self.geometry("420x200")
        self.resizable(False, False)
        self.transient(master)
        self.grab_set()

        self._result: str | None = None

        ctk.CTkLabel(
            self, text=prompt, font=ctk.CTkFont(size=14), wraplength=380, justify="left"
        ).pack(padx=20, pady=(20, 10), anchor="w")

        self._entry = ctk.CTkEntry(
            self, font=ctk.CTkFont(size=14), height=36, width=360
        )
        self._entry.pack(padx=20, pady=(0, 16))
        self._entry.focus_set()

        btn_frame = ctk.CTkFrame(self, fg_color="transparent")
        btn_frame.pack(pady=(0, 16))
        ctk.CTkButton(btn_frame, text="确定", width=100, command=self._on_ok).pack(
            side="left", padx=8
        )
        ctk.CTkButton(
            btn_frame,
            text="取消",
            width=100,
            fg_color="gray40",
            hover_color="gray30",
            command=self._on_cancel,
        ).pack(side="left", padx=8)

        self._entry.bind("<Return>", lambda e: self._on_ok())
        self._entry.bind("<Escape>", lambda e: self._on_cancel())

        # 等待窗口关闭
        self.wait_window()

    def _on_ok(self):
        self._result = self._entry.get().strip() or None
        self.destroy()

    def _on_cancel(self):
        self._result = None
        self.destroy()

    def get_value(self) -> str | None:
        return self._result


# ── 主应用 ────────────────────────────────────────────────────────


class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("OpenCode Config Switcher")
        self.geometry("960x720")
        self.minsize(800, 580)
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        self._models: list[str] = []
        self._config_data: dict = {}
        self._original_data: dict = {}
        self._comments: dict[str, str] = {}  # {"agents/sisyphus": "注释文本", ...}
        self._selected_preset: str | None = None
        self._editing_source: str = "current"  # "current" 或 preset name
        self._preset_buttons: dict[str, ctk.CTkButton] = {}
        self._row_widgets: dict[str, dict] = {}

        self._build_preset_panel()
        self._build_editor_panel()
        self._build_action_bar()
        self.bind("<Control-s>", lambda e: self._save_config())
        self._load_all()

    # ── UI BUILDERS ───────────────────────────────────────────────

    def _build_preset_panel(self):
        frame = ctk.CTkFrame(self)
        frame.grid(row=0, column=0, padx=12, pady=(12, 4), sticky="ew")
        frame.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            frame, text="预设管理", font=ctk.CTkFont(size=14, weight="bold")
        ).grid(row=0, column=0, columnspan=2, padx=12, pady=(8, 4), sticky="w")

        scroll_row = ctk.CTkFrame(frame, fg_color="transparent")
        scroll_row.grid(row=1, column=0, columnspan=2, sticky="ew", padx=8, pady=(0, 8))
        scroll_row.grid_columnconfigure(0, weight=1)

        self._preset_scroll = ctk.CTkScrollableFrame(
            scroll_row, height=44, orientation="horizontal", fg_color="transparent"
        )
        self._preset_scroll.grid(row=0, column=0, sticky="ew")

        btn_bar = ctk.CTkFrame(scroll_row, fg_color="transparent")
        btn_bar.grid(row=0, column=1, padx=(8, 4))

        # 应用 + 当前配置 + 备份 + 新建 + 删除
        for text, cmd, kw in [
            ("▶ 应用", self._apply_preset, {}),
            ("📄 当前", self._load_current_config, {}),
            ("💾 备份", self._backup_config, {}),
            ("＋ 新建", self._new_preset, {}),
            (
                "🗑 删除",
                self._delete_preset,
                {"fg_color": DANGER_COLOR, "hover_color": DANGER_HOVER},
            ),
        ]:
            ctk.CTkButton(btn_bar, text=text, width=78, command=cmd, **kw).pack(
                side="left", padx=2
            )

    def _build_editor_panel(self):
        outer = ctk.CTkFrame(self)
        outer.grid(row=1, column=0, padx=12, pady=4, sticky="nsew")
        outer.grid_columnconfigure(0, weight=1)
        outer.grid_rowconfigure(1, weight=1)

        # 顶部：来源标签 + 批量切换
        top_row = ctk.CTkFrame(outer, fg_color="transparent")
        top_row.grid(row=0, column=0, sticky="ew", padx=12, pady=(8, 4))

        self._source_label = ctk.CTkLabel(
            top_row,
            text="编辑: 当前配置",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color=ACCENT,
        )
        self._source_label.pack(side="left", padx=(0, 16))

        ctk.CTkLabel(top_row, text="批量切换:").pack(side="left", padx=(0, 6))
        self._batch_var = ctk.StringVar(value="选择模型...")
        self._batch_menu = ctk.CTkOptionMenu(
            top_row, variable=self._batch_var, values=["加载中..."], width=260
        )
        self._batch_menu.pack(side="left", padx=(0, 6))
        ctk.CTkButton(
            top_row, text="应用到全部", width=100, command=self._apply_batch
        ).pack(side="left")

        self._editor = ctk.CTkScrollableFrame(outer)
        self._editor.grid(row=1, column=0, sticky="nsew", padx=0, pady=(0, 4))
        self._editor.grid_columnconfigure(1, weight=1)

    def _build_action_bar(self):
        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.grid(row=2, column=0, padx=12, pady=(4, 10), sticky="ew")
        self._status = ctk.CTkLabel(bar, text="", text_color="gray60", anchor="w")
        self._status.pack(side="left", padx=10, fill="x", expand=True)
        ctk.CTkButton(
            bar,
            text="重置修改",
            width=110,
            fg_color="gray40",
            hover_color="gray30",
            command=self._reset,
        ).pack(side="right", padx=4)
        ctk.CTkButton(bar, text="保存配置", width=110, command=self._save_config).pack(
            side="right", padx=4
        )

    # ── DATA LOADING ──────────────────────────────────────────────

    def _load_all(self):
        try:
            self._models = cm.load_models()
            self._config_data = cm.load_current_config()
            self._original_data = copy.deepcopy(self._config_data)
            self._comments = cm.load_comments(cm.CURRENT_CONFIG)
        except Exception as exc:
            messagebox.showerror("加载失败", str(exc))
            return
        self._editing_source = "current"
        self._source_label.configure(text="编辑: 当前配置")
        self._batch_menu.configure(values=self._models)
        self._refresh_presets()
        self._refresh_editor()

    def _load_current_config(self):
        """切换回当前配置编辑。"""
        try:
            self._config_data = cm.load_current_config()
            self._original_data = copy.deepcopy(self._config_data)
            self._comments = cm.load_comments(cm.CURRENT_CONFIG)
        except Exception as exc:
            messagebox.showerror("加载失败", str(exc))
            return
        self._editing_source = "current"
        self._selected_preset = None
        self._source_label.configure(text="编辑: 当前配置")
        self._refresh_presets()
        self._refresh_editor()
        self._show_status("已切换到当前配置")

    # ── PRESETS ───────────────────────────────────────────────────

    def _refresh_presets(self):
        for w in self._preset_scroll.winfo_children():
            w.destroy()
        self._preset_buttons.clear()

        presets = cm.list_presets()
        if not presets:
            ctk.CTkLabel(
                self._preset_scroll, text="暂无预设", text_color="gray60"
            ).pack(side="left", padx=10)
            return

        for name in presets:
            btn = ctk.CTkButton(
                self._preset_scroll,
                text=name,
                width=max(100, len(name) * 8),
                fg_color="gray30",
                hover_color="gray40",
                command=lambda n=name: self._select_preset(n),
            )
            btn.pack(side="left", padx=3, pady=4)
            self._preset_buttons[name] = btn

        # 高亮当前编辑中的预设
        if (
            self._editing_source != "current"
            and self._editing_source in self._preset_buttons
        ):
            self._preset_buttons[self._editing_source].configure(fg_color=ACCENT)

    def _select_preset(self, name: str):
        """点击预设 → 直接加载该预设到编辑器（无需确认）。"""
        try:
            self._config_data = cm.load_preset_config(name)
            self._original_data = copy.deepcopy(self._config_data)
            preset_path = cm.CONFIG_LIST_DIR / f"{name}.jsonc"
            self._comments = cm.load_comments(preset_path)
        except Exception as exc:
            messagebox.showerror("加载预设失败", str(exc))
            return
        self._editing_source = name
        self._selected_preset = name
        self._source_label.configure(text=f"编辑: {name}")
        # 更新按钮高亮
        for n, btn in self._preset_buttons.items():
            btn.configure(fg_color=ACCENT if n == name else "gray30")
        self._refresh_editor()
        self._show_status(f"已加载: {name}")

    def _apply_preset(self):
        """将选中的预设应用为当前生效配置（覆盖 oh-my-openagent.jsonc）。"""
        if not self._selected_preset:
            return self._show_status("请先选择一个预设", error=True)
        if not messagebox.askyesno(
            "应用预设", f"将当前配置替换为预设\n'{self._selected_preset}'\n是否继续？"
        ):
            return
        cm.apply_preset(self._selected_preset)
        # 应用成功后切回"当前配置"视图
        self._load_current_config()
        self._show_status(f"已应用预设: {self._selected_preset}")

    def _backup_config(self):
        dialog = CTkInputDialog(
            self, "备份当前配置", "输入备份文件名（不含 .jsonc 扩展名）:"
        )
        name = dialog.get_value()
        if not name:
            return
        cm.backup_current(name)
        self._refresh_presets()
        self._show_status(f"已备份: {name}.jsonc")

    def _new_preset(self):
        dialog = CTkInputDialog(self, "新建预设", "输入预设名称:")
        name = dialog.get_value()
        if not name:
            return
        cm.backup_current(name)
        self._refresh_presets()
        self._show_status(f"已创建: {name}.jsonc")

    def _delete_preset(self):
        if not self._selected_preset:
            return self._show_status("请先选择一个预设", error=True)
        if not messagebox.askyesno(
            "确认删除", f"确定删除预设\n'{self._selected_preset}'\n此操作不可撤销。"
        ):
            return
        cm.delete_preset(self._selected_preset)
        # 如果正在编辑被删除的预设，切回当前配置
        if self._editing_source == self._selected_preset:
            self._load_current_config()
        self._selected_preset = None
        self._refresh_presets()
        self._show_status("预设已删除")

    # ── EDITOR ────────────────────────────────────────────────────

    def _refresh_editor(self):
        for w in self._editor.winfo_children():
            w.destroy()
        self._row_widgets.clear()
        row = [0]

        self._add_section("agents", "Agents", row)
        ctk.CTkButton(
            self._editor,
            text="＋ 添加 Agent",
            width=130,
            height=28,
            fg_color="gray30",
            hover_color="gray40",
            command=lambda: self._add_entry_dialog("agents"),
        ).grid(row=row[0], column=0, columnspan=4, padx=14, pady=(4, 8), sticky="w")
        row[0] += 1

        ctk.CTkFrame(self._editor, height=1, fg_color="gray25").grid(
            row=row[0], column=0, columnspan=4, padx=10, pady=6, sticky="ew"
        )
        row[0] += 1

        self._add_section("categories", "Categories", row)
        ctk.CTkButton(
            self._editor,
            text="＋ 添加 Category",
            width=140,
            height=28,
            fg_color="gray30",
            hover_color="gray40",
            command=lambda: self._add_entry_dialog("categories"),
        ).grid(row=row[0], column=0, columnspan=4, padx=14, pady=(4, 8), sticky="w")
        row[0] += 1

    def _add_section(self, section: str, label: str, row: list):
        ctk.CTkLabel(
            self._editor, text=label, font=ctk.CTkFont(size=13, weight="bold")
        ).grid(row=row[0], column=0, columnspan=4, padx=14, pady=(10, 2), sticky="w")
        row[0] += 1

        for col, text in enumerate(["角色 / 分类", "模型", "Temperature"]):
            ctk.CTkLabel(self._editor, text=text, text_color="gray55", anchor="w").grid(
                row=row[0],
                column=col,
                padx=(14 if col == 0 else 6, 6),
                pady=(0, 2),
                sticky="w",
            )
        row[0] += 1

        for key, val in self._config_data.get(section, {}).items():
            self._add_entry_row(section, key, val, self._comments.get(key, ""), row[0])
            row[0] += 1

    def _add_entry_row(self, section: str, key: str, val: dict, comment: str, row: int):
        widget_key = f"{section}/{key}"

        key_label = ctk.CTkLabel(
            self._editor, text=key, width=165, anchor="w", cursor="hand2"
        )
        key_label.grid(row=row, column=0, padx=(14, 6), pady=3, sticky="w")

        # 有注释则绑定 tooltip
        if comment:
            Tooltip(key_label, comment)

        model_values = list(self._models)
        current_model = val.get("model", "")
        if current_model and current_model not in model_values:
            model_values.insert(0, current_model)

        model_var = ctk.StringVar(value=current_model)
        ctk.CTkOptionMenu(
            self._editor,
            variable=model_var,
            values=model_values or ["(无可用模型)"],
            width=280,
        ).grid(row=row, column=1, padx=6, pady=3, sticky="ew")

        temp_var = ctk.StringVar(value=str(val.get("temperature", 0.5)))
        ctk.CTkEntry(
            self._editor, textvariable=temp_var, width=80, justify="center"
        ).grid(row=row, column=2, padx=6, pady=3)

        ctk.CTkButton(
            self._editor,
            text="✕",
            width=28,
            height=28,
            fg_color="transparent",
            hover_color=DANGER_COLOR,
            command=lambda s=section, k=key: self._delete_row(s, k),
        ).grid(row=row, column=3, padx=(2, 10), pady=3)

        self._row_widgets[widget_key] = {
            "section": section,
            "key": key,
            "model_var": model_var,
            "temp_var": temp_var,
        }

    def _add_entry_dialog(self, section: str):
        existing = set(self._config_data.get(section, {}).keys())
        label = "Agent" if section == "agents" else "Category"
        dialog = CTkInputDialog(self, f"添加 {label}", f"输入 {label} 名称:")
        name = dialog.get_value()
        if not name:
            return
        if name in existing:
            return self._show_status(f"'{name}' 已存在", error=True)
        default_model = self._models[0] if self._models else ""
        self._config_data.setdefault(section, {})[name] = {
            "model": default_model,
            "temperature": 0.5,
        }
        self._refresh_editor()

    def _delete_row(self, section: str, key: str):
        if not messagebox.askyesno("确认删除", f"确定删除 '{key}' 吗？"):
            return
        self._config_data.get(section, {}).pop(key, None)
        self._refresh_editor()

    # ── ACTIONS ───────────────────────────────────────────────────

    def _apply_batch(self):
        model = self._batch_var.get()
        if not model or model == "选择模型...":
            return self._show_status("请先选择一个模型", error=True)
        for w in self._row_widgets.values():
            w["model_var"].set(model)
        self._show_status(f"已批量切换为: {model}")

    def _save_config(self):
        for w in self._row_widgets.values():
            section, key = w["section"], w["key"]
            try:
                temp = float(w["temp_var"].get())
            except ValueError:
                return self._show_status(f"'{key}' 的 temperature 值无效", error=True)
            self._config_data[section][key]["model"] = w["model_var"].get()
            self._config_data[section][key]["temperature"] = temp

        try:
            if self._editing_source == "current":
                # 保存到当前配置文件
                cm.save_current_config(self._config_data)
            else:
                # 保存到预设文件（写入纯JSON，注释不保留）
                preset_path = cm.CONFIG_LIST_DIR / f"{self._editing_source}.jsonc"
                preset_path.write_text(
                    json.dumps(self._config_data, indent=2, ensure_ascii=False),
                    encoding="utf-8",
                )
            self._original_data = copy.deepcopy(self._config_data)
            self._show_status("配置已保存 ✓")
        except Exception as exc:
            self._show_status(str(exc), error=True)

    def _reset(self):
        self._config_data = copy.deepcopy(self._original_data)
        self._refresh_editor()
        self._show_status("已重置")

    def _show_status(self, msg: str, error: bool = False):
        color = "#e74c3c" if error else "#2ecc71"
        self._status.configure(text=msg, text_color=color)
        self.after(3000, lambda: self._status.configure(text="", text_color="gray60"))


if __name__ == "__main__":
    app = App()
    app.mainloop()
