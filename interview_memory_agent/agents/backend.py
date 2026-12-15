"""Generation backends: offline deterministic fallback and LazyLLM adapter."""

from __future__ import annotations

import os
from typing import Optional

from ..privacy import require_cloud_consent


class BackendError(RuntimeError):
    pass


class BaseBackend:
    name = "base"

    def generate(self, prompt: str) -> str:
        raise NotImplementedError


class LazyLLMBackend(BaseBackend):
    """Thin adapter around LazyLLM's OnlineChatModule.

    External calls require explicit consent via allow_cloud=True or IMA_ALLOW_CLOUD=1.
    """

    name = "lazyllm"

    def __init__(self, allow_cloud: bool = False, model: Optional[str] = None, source: Optional[str] = None):
        require_cloud_consent(allow_cloud)
        try:
            import lazyllm  # type: ignore
        except ImportError as exc:
            raise BackendError("LazyLLM is not installed. Install it with `pip install lazyllm` or use --backend offline.") from exc
        self._lazyllm = lazyllm
        kwargs = {"stream": False}
        model = model or os.environ.get("IMA_LLM_MODEL")
        source = source or os.environ.get("IMA_LLM_SOURCE")
        if source:
            kwargs["source"] = source
        if model:
            kwargs["model"] = model
        try:
            self.chat = lazyllm.OnlineChatModule(**kwargs)
        except Exception as exc:  # pragma: no cover - depends on external package/config
            raise BackendError(f"Failed to initialize LazyLLM OnlineChatModule: {exc}") from exc

    def generate(self, prompt: str) -> str:
        try:
            return str(self.chat(prompt))
        except Exception as exc:  # pragma: no cover
            raise BackendError(f"LazyLLM generation failed: {exc}") from exc


def create_backend(name: Optional[str] = None, allow_cloud: bool = False,
                   model: Optional[str] = None, source: Optional[str] = None) -> Optional[BaseBackend]:
    """Return a backend, or None for the deterministic offline mode."""
    name = (name or os.environ.get("IMA_BACKEND") or "offline").lower()
    if name in {"offline", "none", "local"}:
        return None
    if name == "lazyllm":
        return LazyLLMBackend(allow_cloud=allow_cloud, model=model, source=source)
    raise ValueError(f"Unsupported backend: {name!r}. Use 'offline' or 'lazyllm'.")
