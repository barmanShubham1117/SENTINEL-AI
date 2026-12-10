import logging
from logging.handlers import TimedRotatingFileHandler
from pathlib import Path
from typing import Final

_HANDLER_MARKER: Final = "_sentinel_logging_handler"
_FILE_HANDLER_NAME: Final = "daily_file"
_CONSOLE_HANDLER_NAME: Final = "console"


def configure_logging(logs_dir: Path | None = None) -> None:
    directory = logs_dir or Path(__file__).resolve().parents[1] / "logs"
    directory.mkdir(parents=True, exist_ok=True)

    root_logger = logging.getLogger()
    root_logger.setLevel(logging.INFO)

    if not _has_handler(root_logger, _FILE_HANDLER_NAME):
        file_handler = TimedRotatingFileHandler(
            directory / "SENTINEL-AI.log",
            when="midnight",
            interval=1,
            backupCount=14,
            encoding="utf-8",
            utc=True,
        )
        file_handler.setLevel(logging.DEBUG)
        file_handler.setFormatter(
            logging.Formatter(
                "%(asctime)s - %(name)s - %(levelname)s - %(message)s",
                datefmt="%Y-%m-%d %H:%M:%S",
            )
        )
        setattr(file_handler, _HANDLER_MARKER, _FILE_HANDLER_NAME)
        root_logger.addHandler(file_handler)

    if not _has_handler(root_logger, _CONSOLE_HANDLER_NAME):
        console_handler = logging.StreamHandler()
        console_handler.setLevel(logging.INFO)
        console_handler.setFormatter(
            logging.Formatter("%(levelname)s: %(message)s")
        )
        setattr(console_handler, _HANDLER_MARKER, _CONSOLE_HANDLER_NAME)
        root_logger.addHandler(console_handler)


def get_logger(name: str) -> logging.Logger:
    configure_logging()
    logger = logging.getLogger(name)
    logger.setLevel(logging.DEBUG)
    return logger


def _has_handler(logger: logging.Logger, handler_name: str) -> bool:
    return any(
        getattr(handler, _HANDLER_MARKER, None) == handler_name
        for handler in logger.handlers
    )
