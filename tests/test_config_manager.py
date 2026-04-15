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
    opencode_json.write_text(
        json.dumps(
            {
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
            }
        ),
        encoding="utf-8",
    )

    # 模拟真实 JSONC 文件，带注释
    current = tmp_path / "oh-my-openagent.jsonc"
    current.write_text(
        """{
  "$schema": "...",
  "agents": {
    // Sisyphus: 总指挥官 / 核心大脑
    // 负责理解整体意图、拆解复杂需求
    "sisyphus": {
      "model": "qwen-free/qwen3.6-plus",
      "temperature": 0.3,
      "stream": true
    },
    // Oracle: 负责解答疑问和架构建议
    "oracle": {
      "model": "AIPing/GLM-5",
      "temperature": 0.3
    }
  },
  "categories": {
    // 快速问答：日常简单查漏补缺
    "quick": {
      "model": "qwen-free/qwen3.5-flash",
      "temperature": 0.5
    },
    // 深度思考：深挖技术细节
    "deep": {
      "model": "qwen-free/qwen3.6-plus",
      "temperature": 0.3
    }
  }
}""",
        encoding="utf-8",
    )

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


# ── 新增: load_comments 测试 ──────────────────────────────────────


def test_load_comments_extracts_single_line_comments(tmp_env):
    comments = cm.load_comments(cm.CURRENT_CONFIG)
    assert "oracle" in comments
    assert "解答疑问" in comments["oracle"]


def test_load_comments_extracts_multi_line_comments(tmp_env):
    comments = cm.load_comments(cm.CURRENT_CONFIG)
    assert "sisyphus" in comments
    # 多行注释应合并为一行
    assert "总指挥官" in comments["sisyphus"]
    assert "拆解复杂需求" in comments["sisyphus"]


def test_load_comments_extracts_category_comments(tmp_env):
    comments = cm.load_comments(cm.CURRENT_CONFIG)
    assert "quick" in comments
    assert "快速问答" in comments["quick"]
    assert "deep" in comments
    assert "深度思考" in comments["deep"]


def test_load_comments_no_comment_keys_absent(tmp_env):
    comments = cm.load_comments(cm.CURRENT_CONFIG)
    # "$schema" 没有 key 行匹配 (不在 agents/categories 的值上下文中)
    # 但我们的正则会匹配所有 "key": 模式，所以 "$schema" 如果上方没有注释则不在结果中
    assert "$schema" not in comments


def test_load_comments_empty_when_no_comments(tmp_path):
    f = tmp_path / "no_comments.jsonc"
    f.write_text(
        '{"agents": {"sisyphus": {"model": "test/m1", "temperature": 0.3}}}',
        encoding="utf-8",
    )
    comments = cm.load_comments(f)
    assert comments == {}


# ── 新增: load_preset_config 测试 ─────────────────────────────────


def test_load_preset_config_parses_preset_file(tmp_env):
    cm.backup_current("test-load")
    config = cm.load_preset_config("test-load")
    assert "agents" in config
    assert "sisyphus" in config["agents"]


def test_load_preset_config_reflects_modifications(tmp_env):
    config = cm.load_current_config()
    config["agents"]["sisyphus"]["model"] = "AIPing/GLM-5"
    cm.save_current_config(config)
    cm.backup_current("modified")

    preset = cm.load_preset_config("modified")
    assert preset["agents"]["sisyphus"]["model"] == "AIPing/GLM-5"
