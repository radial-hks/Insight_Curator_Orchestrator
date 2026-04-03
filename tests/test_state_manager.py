"""Tests for StateManager (src/state/manager.py)."""

import json

from src.state.manager import StateManager
from src.state.schemas import PreferenceSignal


class TestAtomicWrite:
    def test_creates_file(self, tmp_path):
        sm = StateManager(tmp_path)
        target = tmp_path / "test.json"
        sm._atomic_write(target, {"key": "value"})
        assert target.exists()
        assert json.loads(target.read_text()) == {"key": "value"}

    def test_string_content(self, tmp_path):
        sm = StateManager(tmp_path)
        target = tmp_path / "test.md"
        sm._atomic_write(target, "hello world")
        assert target.read_text() == "hello world"

    def test_no_temp_file_on_success(self, tmp_path):
        sm = StateManager(tmp_path)
        sm._atomic_write(tmp_path / "test.json", {"a": 1})
        tmp_files = list(tmp_path.glob(".tmp_*"))
        assert len(tmp_files) == 0

    def test_overwrites_existing(self, tmp_path):
        sm = StateManager(tmp_path)
        target = tmp_path / "test.json"
        sm._atomic_write(target, {"v": 1})
        sm._atomic_write(target, {"v": 2})
        assert json.loads(target.read_text()) == {"v": 2}


class TestRssCursor:
    def test_default_cursor_is_zero(self, tmp_path):
        sm = StateManager(tmp_path)
        assert sm.get_rss_cursor() == "0"

    def test_update_and_get_cursor(self, tmp_path):
        sm = StateManager(tmp_path)
        sm.update_rss_cursor("1234567890")
        assert sm.get_rss_cursor() == "1234567890"

    def test_cursor_persists_across_instances(self, tmp_path):
        sm1 = StateManager(tmp_path)
        sm1.update_rss_cursor("999")
        sm2 = StateManager(tmp_path)
        assert sm2.get_rss_cursor() == "999"


class TestScoringCriteria:
    def test_default_criteria_when_no_file(self, tmp_path):
        sm = StateManager(tmp_path)
        criteria = sm.load_scoring_criteria()
        assert "Scoring Criteria" in criteria
        assert "Resonance" in criteria

    def test_save_and_load_criteria(self, tmp_path):
        sm = StateManager(tmp_path)
        sm.save_scoring_criteria("Custom criteria text")
        assert sm.load_scoring_criteria() == "Custom criteria text"

    def test_save_creates_history_backup(self, tmp_path):
        sm = StateManager(tmp_path)
        sm.save_scoring_criteria("v1 criteria", version="v1")
        history = tmp_path / "logs" / "history_prompts" / "criteria_v1.md"
        assert history.exists()
        assert history.read_text() == "v1 criteria"


class TestBuffer:
    def test_write_and_read(self, tmp_path):
        sm = StateManager(tmp_path)
        data = [{"title": "Test", "score": 90}, {"title": "Test2", "score": 80}]
        sm.write_buffer("l1_pending", data)
        result = sm.read_buffer("l1_pending")
        assert len(result) == 2
        assert result[0]["title"] == "Test"

    def test_read_empty_buffer(self, tmp_path):
        sm = StateManager(tmp_path)
        assert sm.read_buffer("nonexistent") == []


class TestPipelineRun:
    def test_start_pipeline_run(self, tmp_path):
        sm = StateManager(tmp_path)
        run = sm.start_pipeline_run()
        assert run.status == "running"
        assert run.run_id is not None

    def test_update_pipeline_run(self, tmp_path):
        sm = StateManager(tmp_path)
        run = sm.start_pipeline_run()
        run.status = "completed"
        run.articles_collected = 42
        sm.update_pipeline_run(run)
        run_file = tmp_path / "logs" / "pipeline_runs" / f"{run.run_id}.json"
        data = json.loads(run_file.read_text())
        assert data["status"] == "completed"
        assert data["articles_collected"] == 42


class TestPreferences:
    def test_append_and_get(self, tmp_path):
        sm = StateManager(tmp_path)
        signal = PreferenceSignal(
            emerging_topics=["AI agents"],
            deprecated_topics=["crypto"],
            reasoning="Based on reading patterns",
            timestamp="2026-01-01T00:00:00",
        )
        sm.append_preference_signal(signal)
        prefs = sm.get_recent_preferences(limit=10)
        assert len(prefs) == 1
        assert prefs[0].emerging_topics == ["AI agents"]

    def test_empty_when_no_file(self, tmp_path):
        sm = StateManager(tmp_path)
        assert sm.get_recent_preferences() == []
