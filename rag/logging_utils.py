"""Local, rotated, and redacted operational logging for Evidence Desk."""

from __future__ import annotations

import logging
import re
from logging.handlers import RotatingFileHandler
from pathlib import Path


class SecretRedactionFilter(logging.Filter):
    """Prevent common API-token patterns from reaching local logs."""

    patterns = (
        re.compile(r"sk-or-v1-[A-Za-z0-9_-]+"),
        re.compile(r"Bearer\s+[A-Za-z0-9._-]+", re.IGNORECASE),
    )

    def filter(self, record: logging.LogRecord) -> bool:
        message = record.getMessage()
        for pattern in self.patterns:
            message = pattern.sub("[REDACTED]", message)
        record.msg = message
        record.args = ()
        return True


def get_logger(name: str) -> logging.Logger:
    """Return an idempotent logger that writes only below this D: project workspace."""

    logger = logging.getLogger(name)
    if logger.handlers:
        return logger
    log_path = Path(__file__).resolve().parents[1] / "data" / "evidence_desk.log"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(log_path, maxBytes=1_000_000, backupCount=3, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s"))
    handler.addFilter(SecretRedactionFilter())
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False
    return logger
