import logging, sys
from typing import Optional


def setup_logger(
        name: str,
        level: int = logging.INFO,
        format_string: Optional[str] = None
) -> logging.Logger:
    """Создаёт и настраивает логгер для текущего модуля."""
    if format_string is None:
        format_string = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'

    logger = logging.getLogger(name)

    if logger.handlers:
        return logger

    logger.setLevel(level)

    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(level)

    formatter = logging.Formatter(format_string)
    console_handler.setFormatter(formatter)

    logger.addHandler(console_handler)
    logger.propagate = False

    return logger
