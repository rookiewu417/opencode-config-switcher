# config_manager.py
import json
import re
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


def load_preset_config(name: str) -> dict:
    """Parse a preset file from config_list/{name}.jsonc."""
    path = CONFIG_LIST_DIR / f"{name}.jsonc"
    return json5.loads(path.read_text(encoding="utf-8"))


def save_current_config(data: dict) -> None:
    """Write config as standard JSON (comments not preserved after editing)."""
    CURRENT_CONFIG.write_text(
        json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8"
    )


def load_comments(path: Path) -> dict[str, str]:
    """
    Parse a JSONC file and extract comments that appear directly above
    each key in 'agents' or 'categories' sections.

    Returns: {"agents/sisyphus": "Sisyphus: 总指挥官...", "categories/quick": "快速问答: ..."}
    """
    text = path.read_text(encoding="utf-8")
    comments: dict[str, str] = {}

    lines = text.split("\n")
    for i, line in enumerate(lines):
        stripped = line.strip()
        # Look for quoted keys: "key_name":
        match = re.match(r'^"([^"]+)"\s*:', stripped)
        if match:
            key = match.group(1)
            # Collect comment lines above this key
            comment_lines: list[str] = []
            j = i - 1
            while j >= 0 and lines[j].strip().startswith("//"):
                comment_text = lines[j].strip().lstrip("//").strip()
                comment_lines.insert(0, comment_text)
                j -= 1
            if comment_lines:
                comments[key] = " ".join(comment_lines)

    return comments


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
