from datetime import datetime

import pytest

from src.utils.scheduler import IdempotencyGuard, PipelineLock


class TestPipelineLock:
    def test_acquire_and_release(self, tmp_path):
        lock = PipelineLock(tmp_path)
        with lock.acquire():
            assert (tmp_path / ".pipeline.lock").exists()

    def test_double_acquire_raises(self, tmp_path):
        lock1 = PipelineLock(tmp_path)
        lock2 = PipelineLock(tmp_path)
        with lock1.acquire():
            with pytest.raises(RuntimeError, match="already running"):
                with lock2.acquire():
                    pass


class TestIdempotencyGuard:
    def test_has_run_today_false(self, tmp_path):
        inbox = tmp_path / "Agent_Inbox"
        inbox.mkdir()
        guard = IdempotencyGuard(inbox)
        assert not guard.has_run_today()

    def test_has_run_today_true(self, tmp_path):
        inbox = tmp_path / "Agent_Inbox"
        inbox.mkdir()
        date_str = datetime.now().strftime("%Y-%m-%d")
        (inbox / f"Daily_Brief_{date_str}.md").write_text("test")
        guard = IdempotencyGuard(inbox)
        assert guard.has_run_today()
