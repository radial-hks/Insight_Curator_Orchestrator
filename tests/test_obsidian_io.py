"""Tests for ObsidianIO (src/utils/obsidian_io.py)."""

from datetime import datetime
from pathlib import Path
from unittest.mock import patch

import pytest

from src.utils.obsidian_io import ObsidianIO


class TestObsidianIO:
    @pytest.fixture
    def obsidian(self, tmp_path):
        return ObsidianIO(vault_path=tmp_path)

    def test_inbox_created(self, obsidian, tmp_path):
        assert (tmp_path / "Agent_Inbox").is_dir()

    def test_create_daily_brief(self, obsidian):
        path = obsidian.create_daily_brief("# Test Brief", date=datetime(2026, 1, 1))
        assert path.exists()
        content = path.read_text()
        assert "Test Brief" in content
        assert "date: 2026-01-01" in content
        assert "tags:" in content

    def test_atomic_write_no_temp_remaining(self, obsidian, tmp_path):
        obsidian.atomic_write(Path("test.md"), "content")
        inbox = tmp_path / "Agent_Inbox"
        tmp_files = list(inbox.glob(".tmp_*"))
        assert len(tmp_files) == 0

    def test_read_file(self, obsidian):
        obsidian.atomic_write(Path("read_test.md"), "hello")
        content = obsidian.read_file("read_test.md")
        assert content == "hello"

    def test_read_nonexistent_file(self, obsidian):
        assert obsidian.read_file("nope.md") is None

    def test_list_files(self, obsidian):
        obsidian.atomic_write(Path("a.md"), "aaa")
        obsidian.atomic_write(Path("b.md"), "bbb")
        files = obsidian.list_files("*.md")
        assert len(files) == 2

    def test_missing_env_var_raises(self):
        with patch.dict("os.environ", {}, clear=True):
            with pytest.raises(ValueError, match="INSIGHT_OBSIDIAN_ROOT"):
                ObsidianIO()
