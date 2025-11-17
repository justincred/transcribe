"""
Logging configuration with structured JSON logging for production.
"""
import logging
import sys
from typing import Optional
from pythonjsonlogger import jsonlogger
import colorlog


def setup_logging(
    log_level: str = "INFO",
    use_json: bool = False,
    logger_name: Optional[str] = None
) -> logging.Logger:
    """
    Set up application logging with color output for development
    or JSON output for production.

    Args:
        log_level: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        use_json: Whether to use JSON formatting (for production)
        logger_name: Optional logger name, defaults to root logger

    Returns:
        Configured logger instance
    """
    logger = logging.getLogger(logger_name)
    logger.setLevel(log_level.upper())

    # Remove existing handlers
    logger.handlers = []

    # Create console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(log_level.upper())

    if use_json:
        # JSON formatter for production
        formatter = jsonlogger.JsonFormatter(
            '%(asctime)s %(name)s %(levelname)s %(message)s %(pathname)s %(lineno)d'
        )
    else:
        # Color formatter for development
        formatter = colorlog.ColoredFormatter(
            '%(log_color)s%(asctime)s [%(levelname)-8s] %(name)s:%(lineno)d - %(message)s%(reset)s',
            datefmt='%Y-%m-%d %H:%M:%S',
            log_colors={
                'DEBUG': 'cyan',
                'INFO': 'green',
                'WARNING': 'yellow',
                'ERROR': 'red',
                'CRITICAL': 'red,bg_white',
            }
        )

    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    return logger


def get_logger(name: str, log_level: Optional[str] = None) -> logging.Logger:
    """
    Get a logger instance with the specified name.

    Args:
        name: Logger name (typically __name__)
        log_level: Optional log level override

    Returns:
        Logger instance
    """
    logger = logging.getLogger(name)

    if log_level:
        logger.setLevel(log_level.upper())

    return logger


# Create default application logger
app_logger = setup_logging(
    log_level="INFO",
    use_json=False,
    logger_name="transcribe_app"
)
