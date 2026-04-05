"""Shared I/O utilities for Insight Curator."""

import json
import os
import tempfile
from pathlib import Path
from typing import Any


def atomic_write_file(path: Path, data: Any) -> None:
    """
    Write data to file atomically using temp file + rename.

    Args:
        path: Target file path
        data: Data to write (will be converted to JSON if not string)
    """
    path.parent.mkdir(parents=True, exist_ok=True)

    fd, temp_path = tempfile.mkstemp(
        suffix=".tmp", dir=path.parent, prefix=f".tmp_{path.stem}"
    )

    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            if isinstance(data, str):
                f.write(data)
            else:
                json.dump(data, f, ensure_ascii=False, indent=2)

        os.rename(temp_path, path)

    except Exception:
        if os.path.exists(temp_path):
            os.unlink(temp_path)
        raise
