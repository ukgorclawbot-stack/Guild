"""Stub entrypoint for the gRPC service layer."""

from typing import Any

from loguru import logger


def serve_grpc(hub: Any, port: int) -> None:
    """Log gRPC startup intent until the full server is implemented."""
    logger.info(f"gRPC service stub initialized on port {port}")
