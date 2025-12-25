"""Backward-compatible shim for the OpenWebUI client.

`src/ai/openwebui_client.py` is the canonical implementation. This module
re-exports the class for callers that still import the old path.
"""

from .ai.openwebui_client import OpenWebUIClient

__all__ = ["OpenWebUIClient"]
