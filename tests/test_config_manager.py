"""Tests for ConfigManager (src/config/manager.py)."""

from unittest.mock import patch

import pytest

from src.config.manager import ConfigManager


MINIMAL_ENV = {
    "INSIGHT_FRESHRSS_URL": "https://rss.example.com",
    "INSIGHT_FRESHRSS_USER": "user",
    "INSIGHT_FRESHRSS_TOKEN": "token",
    "INSIGHT_OBSIDIAN_ROOT": "/tmp/vault",
    "ANTHROPIC_API_KEY": "sk-ant-test-key",
}


class TestConfigLoading:
    @patch.dict("os.environ", MINIMAL_ENV, clear=True)
    def test_loads_with_all_required_vars(self, tmp_path):
        cfg = ConfigManager(tmp_path).config
        assert cfg.freshrss.url == "https://rss.example.com"
        assert cfg.freshrss.user == "user"
        assert cfg.obsidian.root == "/tmp/vault"

    @patch.dict("os.environ", {}, clear=True)
    def test_missing_freshrss_url_raises(self, tmp_path):
        with pytest.raises(ValueError, match="INSIGHT_FRESHRSS_URL"):
            ConfigManager(tmp_path).config

    @patch.dict("os.environ", {**MINIMAL_ENV, "INSIGHT_BATCH_SIZE": "100"}, clear=True)
    def test_pipeline_defaults_overridden_by_env(self, tmp_path):
        cfg = ConfigManager(tmp_path).config
        assert cfg.pipeline.batch_size == 100

    def test_url_with_query_params_skips_user_token(self, tmp_path):
        env = {
            "INSIGHT_FRESHRSS_URL": "https://rss.example.com?api&user=x&pass=y",
            "INSIGHT_OBSIDIAN_ROOT": "/tmp/vault",
            "ANTHROPIC_API_KEY": "sk-ant-test-key",
        }
        with patch.dict("os.environ", env, clear=True):
            cfg = ConfigManager(tmp_path).config
            # Should load without raising even though user/token not set
            assert cfg.freshrss.url.startswith("https://rss")
            assert cfg.freshrss.user == ""

    @patch.dict("os.environ", {**MINIMAL_ENV, "INSIGHT_LLM_PROVIDER": "openai",
                                "INSIGHT_OPENAI_API_KEY": "sk-test"}, clear=True)
    def test_openai_provider_config(self, tmp_path):
        cfg = ConfigManager(tmp_path).config
        assert cfg.model.llm_provider == "openai"
        assert cfg.model.openai_api_key == "sk-test"

    @patch.dict("os.environ", MINIMAL_ENV, clear=True)
    def test_default_pipeline_values(self, tmp_path):
        cfg = ConfigManager(tmp_path).config
        assert cfg.pipeline.batch_size == 50
        assert cfg.pipeline.top_k == 10
        assert cfg.pipeline.min_score == 60
        assert cfg.pipeline.enable_evolution is False
        assert cfg.pipeline.enable_browser is False


class TestConfigValidation:
    @patch.dict("os.environ", MINIMAL_ENV, clear=True)
    def test_nonexistent_obsidian_path_warns(self, tmp_path):
        warnings = ConfigManager(tmp_path).validate()
        assert any("does not exist" in w for w in warnings)

    def test_missing_claude_api_key_raises(self, tmp_path):
        env = {
            "INSIGHT_FRESHRSS_URL": "https://rss.example.com?api",
            "INSIGHT_OBSIDIAN_ROOT": "/tmp/vault",
        }
        with patch.dict("os.environ", env, clear=True):
            with pytest.raises(ValueError, match="ANTHROPIC_API_KEY"):
                ConfigManager(tmp_path).validate()

    def test_missing_openai_api_key_raises(self, tmp_path):
        env = {
            "INSIGHT_FRESHRSS_URL": "https://rss.example.com?api",
            "INSIGHT_OBSIDIAN_ROOT": "/tmp/vault",
            "INSIGHT_LLM_PROVIDER": "openai",
        }
        with patch.dict("os.environ", env, clear=True):
            with pytest.raises(ValueError, match="INSIGHT_OPENAI_API_KEY"):
                ConfigManager(tmp_path).validate()

    @patch.dict("os.environ", {**MINIMAL_ENV,
                                "INSIGHT_ENABLE_EVOLUTION": "true"}, clear=True)
    def test_evolution_enabled_warns(self, tmp_path):
        warnings = ConfigManager(tmp_path).validate()
        assert any("evolution" in w.lower() for w in warnings)

    @patch.dict("os.environ", {**MINIMAL_ENV,
                                "INSIGHT_ENABLE_BROWSER": "true"}, clear=True)
    def test_browser_enabled_warns(self, tmp_path):
        warnings = ConfigManager(tmp_path).validate()
        assert any("browser" in w.lower() for w in warnings)


class TestLoadKeywords:
    @patch.dict("os.environ", MINIMAL_ENV, clear=True)
    def test_returns_defaults_when_no_file(self, tmp_path):
        mgr = ConfigManager(tmp_path)
        kw = mgr.load_keywords()
        assert kw == {"keywords": {}, "sources": {}, "thresholds": {}}

    @patch.dict("os.environ", MINIMAL_ENV, clear=True)
    def test_loads_from_file(self, tmp_path):
        config_dir = tmp_path / "config"
        config_dir.mkdir()
        kw_file = config_dir / "keywords.json"
        import json
        kw_file.write_text(json.dumps({
            "keywords": {"tech": ["AI", "ML"]},
            "sources": {},
            "thresholds": {},
        }))
        mgr = ConfigManager(tmp_path)
        kw = mgr.load_keywords()
        assert kw["keywords"]["tech"] == ["AI", "ML"]
