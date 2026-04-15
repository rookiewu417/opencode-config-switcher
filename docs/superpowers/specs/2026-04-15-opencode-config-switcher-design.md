# OpenCode Config Switcher — 设计文档

**日期:** 2026-04-15  
**状态:** 已批准，待实现

---

## 概述

一个轻量的 Windows 桌面工具，用于管理 opencode 的 `oh-my-openagent.jsonc` 配置文件。核心能力：
1. 从 `opencode.json` 读取已配置的模型列表，用于编辑每个 agent/category 的模型分配
2. 一键切换 `config_list/` 中存储的配置预设
3. 将当前配置备份为新预设

---

## 文件路径约定

| 变量 | 路径 |
|------|------|
| opencode.json | `~/.config/opencode/opencode.json` |
| 当前生效配置 | `~/.config/opencode/oh-my-openagent.jsonc` |
| 预设存储目录 | `~/.config/opencode/config_list/` |

---

## 技术栈

| 层 | 选型 |
|----|------|
| UI 框架 | **CustomTkinter ≥ 5.2.2** — 暗色/亮色主题，现代扁平风格，零构建 |
| JSONC 解析 | **json5 ≥ 0.9.25** — 原生处理注释和尾逗号 |
| 包管理 | **uv** — `uv run switcher.py` 一条命令启动 |
| Python | ≥ 3.11 |

---

## 文件结构

```
OpenCodeConfigSwitcher/
├── pyproject.toml       # uv 项目配置 + 依赖
├── config_manager.py    # 数据层：文件读写逻辑
└── switcher.py          # UI 层：主程序入口
```

---

## 数据层 (config_manager.py)

### 函数列表

| 函数 | 说明 |
|------|------|
| `load_models() -> list[str]` | 解析 opencode.json，返回 `["provider/model", ...]` |
| `load_current_config() -> dict` | 用 json5 解析当前 oh-my-openagent.jsonc |
| `save_current_config(data)` | 用 json.dumps 写回（纯 JSON，注释不保留） |
| `list_presets() -> list[str]` | 扫描 config_list/*.jsonc，返回文件 stem 列表 |
| `apply_preset(name)` | 直接 copy 预设文件到当前配置路径（保留注释） |
| `backup_current(name)` | copy 当前配置到 config_list/{name}.jsonc |
| `delete_preset(name)` | 删除 config_list/{name}.jsonc |

### 注意事项

- **JSONC 读取**：`json5.loads()` 处理 `//` 注释和尾逗号（opencode.json 有尾逗号）
- **JSON 写入**：`json.dumps(indent=2)` 写纯 JSON，注释会在编辑后丢失（可接受的权衡）
- **apply_preset**：直接文件复制，不经过解析，预设文件中的注释得以保留
- **模型引用格式**：`provider_id/model_id`（例如 `qwen-free/qwen3.6-plus`）

---

## UI 层 (switcher.py)

### 窗口布局

```
┌─ OpenCode Config Switcher ──────────────── _ □ ✕ ─┐
│                                                     │
│  ┌─ 预设管理 ─────────────────────────────────────┐ │
│  │  [oh-my-openagent(aiping)] [oh-my-...(qwen)] … │ │
│  │  [▶ 应用]  [💾 备份]  [＋ 新建]  [🗑 删除]     │ │
│  └─────────────────────────────────────────────────┘ │
│                                                     │
│  ┌─ 配置编辑器 ───────────────────────────────────┐ │
│  │  批量切换: [provider/model ▾] [应用到全部]      │ │
│  │  ─────────────────────────────────────────────  │ │
│  │  Agents                                         │ │
│  │  角色/分类      模型                Temperature  │ │
│  │  sisyphus       [qwen-free/qwen3.6+ ▾]  [0.3] ✕│ │
│  │  hephaestus     [qwen-free/qwen3.6+ ▾]  [0.1] ✕│ │
│  │  ...                                            │ │
│  │  [＋ 添加 Agent]                                │ │
│  │  ─────────────────────────────────────────────  │ │
│  │  Categories                                     │ │
│  │  ...                                            │ │
│  │  [＋ 添加 Category]                             │ │
│  └─────────────────────────────────────────────────┘ │
│                                                     │
│  ● 配置已保存 ✓          [重置修改]  [保存配置]     │
└─────────────────────────────────────────────────────┘
```

### UI 组件

| 组件 | 实现 |
|------|------|
| 预设列表 | 水平滚动的 CTkScrollableFrame，每个预设一个 CTkButton |
| 模型下拉 | CTkOptionMenu，值来自 load_models()，当前值不在列表则插入首位 |
| Temperature | CTkEntry，居中对齐，宽度 80px |
| 编辑区域 | 垂直 CTkScrollableFrame，col 1 weight=1 自动展开 |
| 状态栏 | 底部 CTkLabel，3 秒后自动清空，绿色=成功/红色=错误 |
| 删除行 | 每行末尾的 ✕ 透明按钮，hover 变红 |

### 交互行为

- **应用预设**：弹确认框 → 文件复制 → 重新加载编辑器
- **备份/新建预设**：simpledialog 输入名称 → 写入 config_list/
- **删除预设**：弹确认框 → 删除文件 → 刷新预设列表
- **批量切换**：将所有行的 model_var 设置为选中模型
- **保存**：读取所有行的 model_var + temp_var → 更新 _config_data → 写文件
- **重置**：将 _config_data 恢复为上次保存时的深拷贝 → 重建编辑器行
- **添加行**：simpledialog 输入名称 → 追加到 _config_data → 重建编辑器
- **删除行**：弹确认框 → 从 _config_data 移除 → 重建编辑器
- **Ctrl+S**：触发保存

### 已保留字段

保存时只更新 `model` 和 `temperature`，其余字段（如 `stream: true`）原样保留。

---

## 错误处理

- 文件不存在或解析失败：`messagebox.showerror` 弹窗
- temperature 非数字：状态栏红色提示，拒绝保存
- 模型不在列表中：仍显示原始值（插入 OptionMenu 首位），允许保存

---

## 打包为 exe

使用 **PyInstaller** 打包为单文件 Windows 可执行程序。

### 依赖

在 `pyproject.toml` 的 dev-dependencies 中添加 `pyinstaller`。

### 打包命令

```bash
uv run pyinstaller --onefile --windowed --name OpenCodeConfigSwitcher switcher.py
```

| 参数 | 说明 |
|------|------|
| `--onefile` | 打包为单个 exe，无需附带其他文件 |
| `--windowed` | 不显示控制台窗口（纯 GUI 模式） |
| `--name` | 输出文件名 |

输出在 `dist/OpenCodeConfigSwitcher.exe`。

### 注意事项

- CustomTkinter 的主题资源文件需要用 `--collect-data customtkinter` 包含
- 完整命令：`uv run pyinstaller --onefile --windowed --collect-data customtkinter --name OpenCodeConfigSwitcher switcher.py`
- 生成的 exe 约 30–50 MB（包含 Python 运行时）
- `build/` 和 `dist/` 目录加入 `.gitignore`

---

## 启动方式

**开发时：**
```bash
cd OpenCodeConfigSwitcher
uv run switcher.py
```

**打包后：**
```
dist/OpenCodeConfigSwitcher.exe  # 双击运行，无需 Python 环境
```
