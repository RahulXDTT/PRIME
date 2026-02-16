# tests/test_logging.py
"""Tests for logging configuration."""
import logging
from prime.core.logging import setup_logging, get_logger


def test_setup_logging_returns_logger():
    logger = setup_logging("WARNING")
    assert isinstance(logger, logging.Logger)
    assert logger.name == "prime"
    assert logger.level == logging.WARNING


def test_get_logger_is_child():
    logger = get_logger("test_module")
    assert logger.name == "prime.test_module"


def test_setup_logging_env_default():
    logger = setup_logging()
    assert logger.level == logging.INFO


def test_get_logger_inherits_level():
    setup_logging("DEBUG")
    child = get_logger("child_test")
    assert child.getEffectiveLevel() == logging.DEBUG
