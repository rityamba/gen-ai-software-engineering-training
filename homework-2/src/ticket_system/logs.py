"""Application logging. Uvicorn adds no handler for application loggers."""

import logging
import sys

LOGGER_NAME = "ticket_system"


class StderrHandler(logging.Handler):
    """Write to the current sys.stderr, which can be replaced while running."""

    def emit(self, record: logging.LogRecord) -> None:
        try:
            print(self.format(record), file=sys.stderr, flush=True)
        except Exception:
            self.handleError(record)


def configure_logging(level: str) -> None:
    """Set the level and add the handler, once per process."""
    logger = logging.getLogger(LOGGER_NAME)
    logger.setLevel(level)
    if not any(isinstance(handler, StderrHandler) for handler in logger.handlers):
        handler = StderrHandler()
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s"))
        logger.addHandler(handler)
