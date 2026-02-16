"""Centralized logging configuration for PRIME."""
from __future__ import annotations

import logging
import os
import sys


def setup_logging(level: str | None = None) -> logging.Logger:
    """
    Configure and return the root PRIME logger.

    Level is read from (in priority order):
      1. `level` argument
      2. PRIME_LOG_LEVEL env var
      3. default: INFO
    """
    effective_level = (level or os.getenv("PRIME_LOG_LEVEL", "INFO")).upper()

    logger = logging.getLogger("prime")
    if logger.handlers:
        # Already configured — just update level
        logger.setLevel(effective_level)
        return logger

    logger.setLevel(effective_level)

    handler = logging.StreamHandler(sys.stderr)
    handler.setLevel(effective_level)

    fmt = logging.Formatter(
        "[%(asctime)s] %(levelname)-8s %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    handler.setFormatter(fmt)
    logger.addHandler(handler)

    # Prevent propagation to root logger
    logger.propagate = False

    return logger


def get_logger(name: str) -> logging.Logger:
    """Get a child logger under the 'prime' namespace."""
    return logging.getLogger(f"prime.{name}")
