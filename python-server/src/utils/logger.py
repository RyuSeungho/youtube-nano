"""
Structured logging utility for the MCP server.
"""
import logging
import json
import sys
from datetime import datetime
from typing import Any, Dict, Optional
from pathlib import Path


class StructuredLogger:
    """Structured logger that outputs JSON formatted logs."""
    
    def __init__(self, name: str, log_level: str = "INFO"):
        self.logger = logging.getLogger(name)
        self.logger.setLevel(getattr(logging, log_level.upper()))
        
        if not self.logger.handlers:
            # Use stderr for logging to maintain MCP stdio protocol compatibility
            handler = logging.StreamHandler(sys.stderr)
            formatter = logging.Formatter('%(message)s')
            handler.setFormatter(formatter)
            self.logger.addHandler(handler)
    
    def info(self, message: str, extra: Optional[Dict[str, Any]] = None):
        """Log info level message."""
        log_entry = self._create_log_entry("INFO", message, extra)
        self.logger.info(json.dumps(log_entry))
    
    def error(self, message: str, extra: Optional[Dict[str, Any]] = None, exc_info: bool = False):
        """Log error level message."""
        log_entry = self._create_log_entry("ERROR", message, extra)
        self.logger.error(json.dumps(log_entry), exc_info=exc_info)
    
    def warning(self, message: str, extra: Optional[Dict[str, Any]] = None):
        """Log warning level message."""
        log_entry = self._create_log_entry("WARNING", message, extra)
        self.logger.warning(json.dumps(log_entry))
    
    def debug(self, message: str, extra: Optional[Dict[str, Any]] = None):
        """Log debug level message."""
        log_entry = self._create_log_entry("DEBUG", message, extra)
        self.logger.debug(json.dumps(log_entry))
    
    def _create_log_entry(self, level: str, message: str, extra: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Create structured log entry."""
        entry = {
            "timestamp": datetime.utcnow().isoformat(),
            "level": level,
            "message": message,
            "service": "shorts-mcp-server"
        }
        
        if extra:
            entry.update(extra)
        
        return entry


def get_logger(name: str, log_level: str = "INFO") -> StructuredLogger:
    """Get a structured logger instance."""
    return StructuredLogger(name, log_level)