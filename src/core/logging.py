import logging
import sys


def configure_logging(log_level: str = "INFO", debug: bool = False) -> None:
    """Configures the standard Python logging configuration.

    Sets up console logging to stdout with a clean, standardized format.

    Args:
        log_level: Configurable logging level (e.g., 'DEBUG', 'INFO', 'WARNING').
        debug: If True, overrides the log_level to 'DEBUG'.
    """
    level = (
        logging.DEBUG if debug else getattr(logging, log_level.upper(), logging.INFO)
    )

    log_format = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"

    # Reset any existing handlers on the root logger and configure it
    logging.basicConfig(
        level=level,
        format=log_format,
        handlers=[logging.StreamHandler(sys.stdout)],
        force=True,  # Overwrite any default basicConfig handlers
    )


def get_logger(name: str) -> logging.Logger:
    """Reusable logger factory for retrieving configured Logger instances.

    Args:
        name: The name of the module or component requesting the logger.

    Returns:
        A configured logging.Logger instance.
    """
    return logging.getLogger(name)
