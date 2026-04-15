# OpenCode Config Switcher Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a Windows desktop app (Python + CustomTkinter) to visually edit `oh-my-openagent.jsonc` and switch between stored config presets.

**Architecture:** Two-file design — `config_manager.py` handles all file I/O (pure functions, fully testable), `switcher.py` owns the UI (CustomTkinter, reads/writes only through config_manager). Config paths are module-level constants in config_manager for easy mocking in tests.

**Tech Stack:** Python 3.11+, CustomTkinter ≥ 5.2.2, json5 ≥ 0.9.25, pytest, PyInstaller ≥ 6.0

---

## File Map

| File | Action | Responsibility |
|------|--------|----------------|
| `pyproject.toml` | Create | uv project + dependency declarations |
| `.gitignore` | Create | Exclude build/, dist/, .venv/, *.spec |
| `config_manager.py` | Create | All file I/O: load models, read/write config, manage presets |
| `switcher.py` | Create | Full CustomTkinter UI — one `App(CTk)` class |
| `tests/__init__.py` | Create | Empty — marks tests as a package |
| `tests/test_config_manager.py` | Create | Unit tests for all config_manager functions |

---

## Task 1: Project Scaffold

**Files:**
- Create: `pyproject.toml`
- Create: `.gitignore`
- Create: `tests/__init__.py`

- [ ] **Step 1: Create pyproject.toml**

```toml
[project]
name = "opencode-config-switcher"
version = "0.1.0"
description = "OpenCode Configuration Switcher and Editor"
requires-python = ">=3.11"
dependencies = [
    "customtkinter>=5.2.2",
    "json5>=0.9.25",
]

[tool.uv]
dev-dependencies = [
    "pytest>=8.0.0",
    "pyinstaller>=6.0.0",
]

[tool.pytest.ini_options]
testpaths = ["tests"]
pythonpath = ["."]
```

- [ ] **Step 2: Create .gitignore**

```
.venv/
__pycache__/
*.pyc
build/
dist/
*.spec
```

- [ ] **Step 3: Create tests/__init__.py**

Empty file — just `touch tests/__init__.py` or create it blank.

- [ ] **Step 4: Sync dependencies**

Run: `uv sync --dev`

Expected: uv creates `.venv/`, installs customtkinter, json5, pytest, pyinstaller. No errors.

- [ ] **Step 5: Commit**

```bash
git init
git add pyproject.toml .gitignore tests/__init__.py
git commit -m "feat: project scaffold with uv + dependencies"
```

---

## Task 2: Write Failing Tests for config_manager

**Files:**
- Create: `tests/test_config_manager.py`

- [ ] **Step 1: Write the tests**

```python
# tests/test_config_manager.py
import json
from pathlib import Path
from unittest.mock import patch

import pytest

import config_manager as cm


@pytest.fixture
def tmp_env(tmp_path):
    """Wire up a temporary opencode directory and patch module constants."""
    config_list = tmp_path / "config_list"
    config_list.mkdir()

    opencode_json = tmp_path / "opencode.json"
    opencode_json.write_text(json.dumps({
        "provider": {
            "qwen-free": {
                "models": {
                    "qwen3.6-plus": {"name": "qwen3.6-plus"},
                    "qwen3.5-flash": {"name": "qwen3.5-flash"},
                }
            },
            "AIPing": {
                "models": {
                    "GLM-5": {"name": "GLM-5"},
                }
            },
        }
    }), encoding="utf-8")

    current = tmp_path / "oh-my-openagent.jsonc"
    current.write_text(json.dumps({
        "$schema": "...",
        "agents": {
            "sisyphus": {"model": "qwen-free/qwen3.6-plus", "temperature": 0.3, "stream": True},
        },
        "categories": {
            "quick": {"model": "qwen-free/qwen3.5-flash", "temperature": 0.5},
        },
    }, indent=2), encoding="utf-8")

    with patch.multiple(
        "config_manager",
        OPENCODE_JSON=opencode_json,
        CURRENT_CONFIG=current,
        CONFIG_LIST_DIR=config_list,
    ):
        yield tmp_path


def test_load_models_returns_provider_model_pairs(tmp_env):
    models = cm.load_models()
    assert "qwen-free/qwen3.6-plus" in models
    assert "qwen-free/qwen3.5-flash" in models
    assert "AIPing/GLM-5" in models


def test_load_models_format_is_provider_slash_model(tmp_env):
    models = cm.load_models()
    for m in models:
        assert "/" in m, f"Expected 'provider/model' format, got: {m}"


def test_load_current_config_parses_agents(tmp_env):
    config = cm.load_current_config()
    assert "agents" in config
    assert config["agents"]["sisyphus"]["model"] == "qwen-free/qwen3.6-plus"
    assert config["agents"]["sisyphus"]["temperature"] == 0.3


def test_load_current_config_preserves_extra_fields(tmp_env):
    config = cm.load_current_config()
    assert config["agents"]["sisyphus"]["stream"] is True


def test_save_current_config_updates_model(tmp_env):
    config = cm.load_current_config()
    config["agents"]["sisyphus"]["model"] = "AIPing/GLM-5"
    cm.save_current_config(config)
    reloaded = cm.load_current_config()
    assert reloaded["agents"]["sisyphus"]["model"] == "AIPing/GLM-5"


def test_save_current_config_preserves_extra_fields(tmp_env):
    config = cm.load_current_config()
    config["agents"]["sisyphus"]["temperature"] = 0.7
    cm.save_current_config(config)
    reloaded = cm.load_current_config()
    assert reloaded["agents"]["sisyphus"]["stream"] is True


def test_list_presets_empty_when_no_files(tmp_env):
    assert cm.list_presets() == []


def test_backup_current_creates_file(tmp_env):
    cm.backup_current("my-backup")
    presets = cm.list_presets()
    assert "my-backup" in presets


def test_apply_preset_replaces_current_config(tmp_env):
    # Modify and backup
    config = cm.load_current_config()
    config["agents"]["sisyphus"]["model"] = "AIPing/GLM-5"
    cm.save_current_config(config)
    cm.backup_current("test-preset")

    # Restore original
    config["agents"]["sisyphus"]["model"] = "qwen-free/qwen3.6-plus"
    cm.save_current_config(config)

    # Apply preset
    cm.apply_preset("test-preset")
    reloaded = cm.load_current_config()
    assert reloaded["agents"]["sisyphus"]["model"] == "AIPing/GLM-5"


def test_delete_preset_removes_file(tmp_env):
    cm.backup_current("to-delete")
    assert "to-delete" in cm.list_presets()
    cm.delete_preset("to-delete")
    assert "to-delete" not in cm.list_presets()


def test_list_presets_sorted_alphabetically(tmp_env):
    cm.backup_current("zebra")
    cm.backup_current("alpha")
    cm.backup_current("middle")
    presets = cm.list_presets()
    assert presets == sorted(presets)
```

- [ ] **Step 2: Run tests to confirm they all fail (ImportError expected)**

Run: `uv run pytest tests/test_config_manager.py -v`

Expected: `ImportError: No module named 'config_manager'` — this is correct, the module doesn't exist yet.

---

## Task 3: Implement config_manager (Make Tests Pass)

**Files:**
- Create: `config_manager.py`

- [ ] **Step 1: Write config_manager.py**

```python
# config_manager.py
import json
import shutil
from pathlib import Path

import json5

OPENCODE_JSON = Path.home() / ".config" / "opencode" / "opencode.json"
CURRENT_CONFIG = Path.home() / ".config" / "opencode" / "oh-my-openagent.jsonc"
CONFIG_LIST_DIR = Path.home() / ".config" / "opencode" / "config_list"


def load_models() -> list[str]:
    """Return all provider/model pairs from opencode.json."""
    data = json5.loads(OPENCODE_JSON.read_text(encoding="utf-8"))
    models = []
    for provider_id, provider_data in data.get("provider", {}).items():
        for model_id in provider_data.get("models", {}).keys():
            models.append(f"{provider_id}/{model_id}")
    return models


def load_current_config() -> dict:
    """Parse oh-my-openagent.jsonc (supports // comments and trailing commas)."""
    return json5.loads(CURRENT_CONFIG.read_text(encoding="utf-8"))


def save_current_config(data: dict) -> None:
    """Write config as standard JSON (comments not preserved after editing)."""
    CURRENT_CONFIG.write_text(
        json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8"
    )


def list_presets() -> list[str]:
    """Return sorted list of preset stems from config_list/*.jsonc."""
    if not CONFIG_LIST_DIR.exists():
        return []
    return sorted(f.stem for f in CONFIG_LIST_DIR.glob("*.jsonc") if f.is_file())


def apply_preset(name: str) -> None:
    """Copy preset file over current config (preserves comments in preset)."""
    shutil.copy2(CONFIG_LIST_DIR / f"{name}.jsonc", CURRENT_CONFIG)


def backup_current(name: str) -> None:
    """Save current config to config_list/{name}.jsonc."""
    CONFIG_LIST_DIR.mkdir(parents=True, exist_ok=True)
    shutil.copy2(CURRENT_CONFIG, CONFIG_LIST_DIR / f"{name}.jsonc")


def delete_preset(name: str) -> None:
    """Delete config_list/{name}.jsonc."""
    (CONFIG_LIST_DIR / f"{name}.jsonc").unlink()
```

- [ ] **Step 2: Run tests**

Run: `uv run pytest tests/test_config_manager.py -v`

Expected: All 11 tests PASS. Output ends with `11 passed`.

- [ ] **Step 3: Commit**

```bash
git add config_manager.py tests/test_config_manager.py
git commit -m "feat: config_manager data layer with full test coverage"
```

---

## Task 4: Create switcher.py — Window + Preset Panel

**Files:**
- Create: `switcher.py`

- [ ] **Step 1: Write switcher.py with window scaffold and preset panel**

```python
# switcher.py
import copy
from tkinter import messagebox, simpledialog

import customtkinter as ctk

import config_manager as cm

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

ACCENT = "#1f6aa5"
DANGER_COLOR = "#c0392b"
DANGER_HOVER = "#922b21"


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
        self._selected_preset: str | None = None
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

        for text, cmd, kw in [
            ("▶ 应用", self._apply_preset, {}),
            ("💾 备份", self._backup_config, {}),
            ("＋ 新建", self._new_preset, {}),
            ("🗑 删除", self._delete_preset,
             {"fg_color": DANGER_COLOR, "hover_color": DANGER_HOVER}),
        ]:
            ctk.CTkButton(btn_bar, text=text, width=78, command=cmd, **kw).pack(
                side="left", padx=2
            )

    def _build_editor_panel(self):
        outer = ctk.CTkFrame(self)
        outer.grid(row=1, column=0, padx=12, pady=4, sticky="nsew")
        outer.grid_columnconfigure(0, weight=1)
        outer.grid_rowconfigure(1, weight=1)

        batch = ctk.CTkFrame(outer, fg_color="transparent")
        batch.grid(row=0, column=0, sticky="ew", padx=12, pady=(8, 4))
        ctk.CTkLabel(batch, text="批量切换:").pack(side="left", padx=(0, 6))
        self._batch_var = ctk.StringVar(value="选择模型...")
        self._batch_menu = ctk.CTkOptionMenu(
            batch, variable=self._batch_var, values=["加载中..."], width=260
        )
        self._batch_menu.pack(side="left", padx=(0, 6))
        ctk.CTkButton(batch, text="应用到全部", width=100, command=self._apply_batch).pack(
            side="left"
        )

        self._editor = ctk.CTkScrollableFrame(outer)
        self._editor.grid(row=1, column=0, sticky="nsew", padx=0, pady=(0, 4))
        self._editor.grid_columnconfigure(1, weight=1)

    def _build_action_bar(self):
        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.grid(row=2, column=0, padx=12, pady=(4, 10), sticky="ew")
        self._status = ctk.CTkLabel(bar, text="", text_color="gray60", anchor="w")
        self._status.pack(side="left", padx=10, fill="x", expand=True)
        ctk.CTkButton(
            bar, text="重置修改", width=110,
            fg_color="gray40", hover_color="gray30",
            command=self._reset
        ).pack(side="right", padx=4)
        ctk.CTkButton(bar, text="保存配置", width=110, command=self._save_config).pack(
            side="right", padx=4
        )

    # ── STUBS (implemented in later tasks) ───────────────────────

    def _load_all(self): pass
    def _refresh_presets(self): pass
    def _select_preset(self, name): pass
    def _apply_preset(self): pass
    def _backup_config(self): pass
    def _new_preset(self): pass
    def _delete_preset(self): pass
    def _refresh_editor(self): pass
    def _add_section(self, section, label, row): pass
    def _add_entry_row(self, section, key, val, row): pass
    def _add_entry_dialog(self, section): pass
    def _delete_row(self, section, key): pass
    def _apply_batch(self): pass
    def _save_config(self): pass
    def _reset(self): pass
    def _show_status(self, msg, error=False): pass


if __name__ == "__main__":
    app = App()
    app.mainloop()
```

- [ ] **Step 2: Verify window opens**

Run: `uv run switcher.py`

Expected: Dark-themed window 960×720 appears. Top panel shows "预设管理" label and four buttons (▶ 应用, 💾 备份, ＋ 新建, 🗑 删除). Middle and bottom areas exist but are empty/inert. Close the window.

- [ ] **Step 3: Commit**

```bash
git add switcher.py
git commit -m "feat: main window scaffold with panel layout"
```

---

## Task 5: Implement Data Loading + Preset Panel Logic

**Files:**
- Modify: `switcher.py` — replace stub methods with real implementations

- [ ] **Step 1: Replace the stub methods section with full implementations**

Remove all the stub methods (everything after `def _build_action_bar(self):` up to `if __name__ == "__main__":`) and replace with:

```python
    # ── DATA LOADING ──────────────────────────────────────────────

    def _load_all(self):
        try:
            self._models = cm.load_models()
            self._config_data = cm.load_current_config()
            self._original_data = copy.deepcopy(self._config_data)
        except Exception as exc:
            messagebox.showerror("加载失败", str(exc))
            return
        self._batch_menu.configure(values=self._models)
        self._refresh_presets()
        self._refresh_editor()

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

        if self._selected_preset and self._selected_preset in self._preset_buttons:
            self._preset_buttons[self._selected_preset].configure(fg_color=ACCENT)

    def _select_preset(self, name: str):
        self._selected_preset = name
        for n, btn in self._preset_buttons.items():
            btn.configure(fg_color=ACCENT if n == name else "gray30")

    def _apply_preset(self):
        if not self._selected_preset:
            return self._show_status("请先选择一个预设", error=True)
        if not messagebox.askyesno(
            "应用预设", f"将当前配置替换为预设\n'{self._selected_preset}'\n是否继续？"
        ):
            return
        cm.apply_preset(self._selected_preset)
        self._config_data = cm.load_current_config()
        self._original_data = copy.deepcopy(self._config_data)
        self._refresh_editor()
        self._show_status(f"已应用: {self._selected_preset}")

    def _backup_config(self):
        name = simpledialog.askstring(
            "备份当前配置", "输入备份文件名（不含 .jsonc 扩展名）:", parent=self
        )
        if not name:
            return
        cm.backup_current(name)
        self._refresh_presets()
        self._show_status(f"已备份: {name}.jsonc")

    def _new_preset(self):
        name = simpledialog.askstring("新建预设", "输入预设名称:", parent=self)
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
            width=130, height=28,
            fg_color="gray30", hover_color="gray40",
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
            width=140, height=28,
            fg_color="gray30", hover_color="gray40",
            command=lambda: self._add_entry_dialog("categories"),
        ).grid(row=row[0], column=0, columnspan=4, padx=14, pady=(4, 8), sticky="w")
        row[0] += 1

    def _add_section(self, section: str, label: str, row: list):
        ctk.CTkLabel(
            self._editor, text=label, font=ctk.CTkFont(size=13, weight="bold")
        ).grid(row=row[0], column=0, columnspan=4, padx=14, pady=(10, 2), sticky="w")
        row[0] += 1

        for col, text in enumerate(["角色 / 分类", "模型", "Temperature"]):
            ctk.CTkLabel(
                self._editor, text=text, text_color="gray55", anchor="w"
            ).grid(
                row=row[0], column=col,
                padx=(14 if col == 0 else 6, 6), pady=(0, 2), sticky="w"
            )
        row[0] += 1

        for key, val in self._config_data.get(section, {}).items():
            self._add_entry_row(section, key, val, row[0])
            row[0] += 1

    def _add_entry_row(self, section: str, key: str, val: dict, row: int):
        widget_key = f"{section}/{key}"

        ctk.CTkLabel(self._editor, text=key, width=165, anchor="w").grid(
            row=row, column=0, padx=(14, 6), pady=3, sticky="w"
        )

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
            text="✕", width=28, height=28,
            fg_color="transparent", hover_color=DANGER_COLOR,
            command=lambda s=section, k=key: self._delete_row(s, k),
        ).grid(row=row, column=3, padx=(2, 10), pady=3)

        self._row_widgets[widget_key] = {
            "section": section, "key": key,
            "model_var": model_var, "temp_var": temp_var,
        }

    def _add_entry_dialog(self, section: str):
        existing = set(self._config_data.get(section, {}).keys())
        label = "Agent" if section == "agents" else "Category"
        name = simpledialog.askstring(f"添加 {label}", f"输入 {label} 名称:", parent=self)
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
            cm.save_current_config(self._config_data)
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
```

- [ ] **Step 2: Verify the complete app works**

Run: `uv run switcher.py`

Manual checks (work through each one):
1. Window opens with preset buttons (oh-my-openagent(aiping), oh-my-openagent(qwen), etc.)
2. Click a preset button → it highlights blue
3. Editor shows all 10 agents and 8 categories, each with a model dropdown and temperature field
4. Batch dropdown lists all models from opencode.json
5. Click "应用到全部" with a model selected → all dropdowns update
6. Edit one temperature value to something invalid (e.g., "abc") → click "保存配置" → red status message appears
7. Edit a temperature to 0.1 → click "保存配置" → green "配置已保存 ✓" appears
8. Press Ctrl+S → same save behavior
9. Click "重置修改" → editor reverts to last saved state
10. Click "＋ 添加 Agent" → dialog appears → enter a name → new row appears
11. Click ✕ on a row → confirm dialog → row removed
12. Click "💾 备份" → enter a name → new preset button appears
13. Select a preset → click "▶ 应用" → confirm → editor reloads with that preset's config
14. Select a preset → click "🗑 删除" → confirm → button disappears

Close the window.

- [ ] **Step 3: Commit**

```bash
git add switcher.py
git commit -m "feat: complete UI with editor, preset management, and all actions"
```

---

## Task 6: Build exe with PyInstaller

**Files:**
- No new source files. PyInstaller produces `dist/OpenCodeConfigSwitcher.exe`.

- [ ] **Step 1: Build the exe**

Run:
```bash
uv run pyinstaller --onefile --windowed --collect-data customtkinter --name OpenCodeConfigSwitcher switcher.py
```

Expected: PyInstaller prints analysis/build output. Ends with:
```
Building EXE from EXE-00.toc completed successfully.
```
`dist/OpenCodeConfigSwitcher.exe` is created (~30–60 MB).

If the build fails with "collect-data" not recognized, try:
```bash
uv run pyinstaller --onefile --windowed --name OpenCodeConfigSwitcher switcher.py
```
(CustomTkinter ≥ 5.2 bundles its own hook; the explicit collect-data flag may not be needed.)

- [ ] **Step 2: Add build artifacts to .gitignore (if not already present)**

Verify `.gitignore` contains these lines (add if missing):
```
build/
dist/
*.spec
```

- [ ] **Step 3: Test the exe**

Double-click `dist/OpenCodeConfigSwitcher.exe`.

Expected: App opens without a console window, same behavior as `uv run switcher.py`. No Python installation required.

If the app opens but shows a blank editor (no models or agents loaded), it means the config files are being read correctly — the paths resolve from `Path.home()` which works in an exe context.

If the window doesn't open at all, run from terminal to see the error:
```bash
dist\OpenCodeConfigSwitcher.exe
```

- [ ] **Step 4: Commit**

```bash
git add .gitignore
git commit -m "feat: add PyInstaller packaging, update gitignore for build artifacts"
```

Note: Do NOT commit `dist/` or `build/` or the `.spec` file.

---

## Self-Review

**Spec coverage check:**
- ✅ Read opencode.json for model list → `load_models()` + OptionMenu values
- ✅ Edit each agent/category model + temperature → `_add_entry_row()` + `_save_config()`
- ✅ One-click apply preset → `_apply_preset()` + `cm.apply_preset()`
- ✅ Backup current config → `_backup_config()` + `cm.backup_current()`
- ✅ Lightweight modern UI → CustomTkinter dark theme
- ✅ Windows exe → PyInstaller Task 6
- ✅ uv package manager → pyproject.toml with `[tool.uv]`

**Placeholder scan:** No TBDs, TODOs, or vague steps found.

**Type consistency:** `_row_widgets` dict keys are always `"section/key"` strings; `_preset_buttons` keys are preset name strings. `load_models()` always returns `list[str]` in `"provider/model"` format. Consistent throughout.
