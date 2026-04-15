# OpenCode Config Switcher

OpenCode 配置管理工具 — 可视化编辑 `oh-my-openagent.jsonc` 并一键切换配置预设。

## 功能
- 📝 **可视化编辑** — 管理每个 Agent/Category 的模型和 Temperature
- 🔄 **预设切换** — 一键加载/应用备份的配置预设
- 💬 **注释悬停** — 鼠标悬停查看 JSONC 中的角色描述
- 📦 **单文件 exe** — 无需 Python 环境，双击运行

## 开发环境

```bash
# 安装依赖
uv sync --dev

# 运行应用
uv run switcher.py

# 运行测试
uv run pytest tests/ -v
```

## 打包

```bash
uv run pyinstaller --onefile --windowed --collect-data customtkinter --name OpenCodeConfigSwitcher switcher.py
```

输出在 `dist/OpenCodeConfigSwitcher.exe`。

## 技术栈
- Python 3.11+
- CustomTkinter ≥ 5.2.2
- json5 ≥ 0.9.25
- PyInstaller ≥ 6.0

## 文件路径
| 文件 | 路径 |
|------|------|
| opencode.json | `~/.config/opencode/opencode.json` |
| 当前配置 | `~/.config/opencode/oh-my-openagent.jsonc` |
| 预设目录 | `~/.config/opencode/config_list/` |
