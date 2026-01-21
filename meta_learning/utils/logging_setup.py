"""Logging setup for the meta-learning system."""

import logging
import sys
from pathlib import Path
from typing import Optional

from ..config import get_config


def setup_logging(log_file: Optional[str] = None, log_level: Optional[str] = None) -> None:
    """Set up logging configuration for the meta-learning system."""
    
    config = get_config()
    
    # Use provided values or fall back to config
    log_file = log_file or config.log_file
    log_level = log_level or config.log_level
    
    # Create logs directory if it doesn't exist
    if log_file:
        log_path = Path(log_file)
        log_path.parent.mkdir(parents=True, exist_ok=True)
    
    # Configure logging format
    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # Set up root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(getattr(logging, log_level.upper()))
    
    # Clear existing handlers
    root_logger.handlers.clear()
    
    # Console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)
    root_logger.addHandler(console_handler)
    
    # File handler (if specified)
    if log_file:
        file_handler = logging.FileHandler(log_file)
        file_handler.setFormatter(formatter)
        root_logger.addHandler(file_handler)
    
    # Set up specific loggers for meta-learning components
    meta_logger = logging.getLogger("meta_learning")
    meta_logger.setLevel(getattr(logging, log_level.upper()))
    
    # Log the setup completion
    meta_logger.info("Meta-learning logging system initialized")
    meta_logger.info(f"Log level: {log_level}")
    if log_file:
        meta_logger.info(f"Log file: {log_file}")