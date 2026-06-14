"""Structured logging via structlog."""
from __future__ import annotations
import logging, sys
from typing import Any
try:
    import structlog
    HAS_STRUCTLOG = True
except ImportError:
    HAS_STRUCTLOG = False


def configure_logging(log_level: str = "INFO") -> None:
    logging.basicConfig(
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        stream=sys.stdout,
        level=getattr(logging, log_level, logging.INFO),
    )
    if HAS_STRUCTLOG:
        structlog.configure(
            processors=[
                structlog.stdlib.add_log_level,
                structlog.processors.TimeStamper(fmt="iso"),
                structlog.dev.ConsoleRenderer(),
            ],
            wrapper_class=structlog.make_filtering_bound_logger(
                getattr(logging, log_level, logging.INFO)
            ),
            logger_factory=structlog.PrintLoggerFactory(),
        )


def get_logger(name: str, **kw: Any):
    if HAS_STRUCTLOG:
        import structlog
        return structlog.get_logger(name, **kw)
    return logging.getLogger(name)
