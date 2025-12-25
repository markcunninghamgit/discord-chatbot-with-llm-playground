"""AI backend package.

Provides client implementations for different AI backends.
"""

from .ollama_client import OllamaClient

__all__ = ["OllamaClient"]
