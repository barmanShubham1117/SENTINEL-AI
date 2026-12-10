import logging

from app.logging_config import configure_logging, get_logger


def test_logging_configuration_is_idempotent_and_writes_daily_file(
    tmp_path,
) -> None:
    root_logger = logging.getLogger()
    original_handlers = root_logger.handlers[:]
    original_level = root_logger.level
    try:
        root_logger.handlers = []
        configure_logging(tmp_path)
        configure_logging(tmp_path)
        get_logger("test.backend.logging").info("test log event")
        for handler in root_logger.handlers:
            handler.flush()

        assert len(root_logger.handlers) == 2
        log_file = tmp_path / "SENTINEL-AI.log"
        assert log_file.exists()
        assert "test log event" in log_file.read_text(encoding="utf-8")
    finally:
        for handler in root_logger.handlers:
            handler.close()
        root_logger.handlers = original_handlers
        root_logger.setLevel(original_level)
