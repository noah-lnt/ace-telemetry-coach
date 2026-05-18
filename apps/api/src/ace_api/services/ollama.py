"""Thin client for the local Ollama server (OpenAI-compatible /api/chat endpoint).

Docs: https://github.com/ollama/ollama/blob/main/docs/api.md
"""

from __future__ import annotations

import json as _json
import logging
import time
from collections.abc import AsyncIterator
from typing import Any

import httpx

from ..config import get_settings
from ..schemas import OllamaModel

log = logging.getLogger("ace_api.ollama")


class OllamaError(RuntimeError):
    pass


class OllamaClient:
    def __init__(self, base_url: str | None = None, timeout: float | None = None):
        s = get_settings()
        self.base_url = (base_url or s.ollama_base_url).rstrip("/")
        self.timeout = timeout or s.ollama_timeout_seconds

    async def health(self) -> bool:
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                r = await client.get(f"{self.base_url}/api/tags")
                return r.status_code == 200
        except httpx.HTTPError:
            return False

    async def list_models(self) -> list[OllamaModel]:
        async with httpx.AsyncClient(timeout=10.0) as client:
            r = await client.get(f"{self.base_url}/api/tags")
            r.raise_for_status()
            data = r.json()

        out: list[OllamaModel] = []
        for m in data.get("models", []):
            details = m.get("details") or {}
            out.append(
                OllamaModel(
                    name=m.get("name", ""),
                    size_bytes=m.get("size"),
                    modified_at=m.get("modified_at"),
                    parameter_size=details.get("parameter_size"),
                    quantization=details.get("quantization_level"),
                )
            )
        return out

    async def chat(
        self,
        *,
        model: str,
        messages: list[dict[str, str]],
        options: dict[str, Any] | None = None,
    ) -> tuple[str, int]:
        """Chat completion. Returns (response_text, duration_ms).

        Uses streaming under the hood so we can log progress every few seconds
        — crucial when running 32B models that easily take minutes. The full
        response is accumulated and returned as a single string.
        """
        prompt_chars = sum(len(m.get("content", "")) for m in messages)
        log.info(
            "Ollama chat start  model=%s  messages=%d  prompt_chars=%d  timeout=%ss",
            model, len(messages), prompt_chars, self.timeout,
        )

        payload = {
            "model": model,
            "messages": messages,
            "stream": True,
            "options": options or {},
        }
        t0 = time.perf_counter()
        last_log = t0
        chunks: list[str] = []

        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                async with client.stream(
                    "POST", f"{self.base_url}/api/chat", json=payload
                ) as r:
                    if r.status_code != 200:
                        body = await r.aread()
                        snippet = body.decode("utf-8", errors="replace")[:500]
                        raise OllamaError(
                            f"Ollama HTTP {r.status_code}: {snippet}"
                        )
                    async for line in r.aiter_lines():
                        if not line:
                            continue
                        try:
                            chunk = _json.loads(line)
                        except _json.JSONDecodeError:
                            continue
                        msg = chunk.get("message") or {}
                        piece = msg.get("content")
                        if piece:
                            chunks.append(piece)
                        now = time.perf_counter()
                        if now - last_log >= 5.0:
                            log.info(
                                "Ollama chat ... elapsed=%ds  chars=%d",
                                int(now - t0), sum(len(c) for c in chunks),
                            )
                            last_log = now
                        if chunk.get("done"):
                            break
        except httpx.TimeoutException as exc:
            elapsed = int((time.perf_counter() - t0))
            raise OllamaError(
                f"Ollama timeout after {elapsed}s (limit={self.timeout}s, "
                f"got {sum(len(c) for c in chunks)} chars). "
                f"Increase OLLAMA_TIMEOUT_SECONDS or use a smaller model."
            ) from exc
        except httpx.HTTPError as exc:
            raise OllamaError(f"Ollama HTTP error: {type(exc).__name__}: {exc}") from exc

        duration_ms = int((time.perf_counter() - t0) * 1000)
        content = "".join(chunks)
        if not content:
            raise OllamaError("Empty response from Ollama (stream ended with no content)")

        log.info(
            "Ollama chat done   duration_ms=%d  response_chars=%d",
            duration_ms, len(content),
        )
        return content, duration_ms

    async def stream_chat(
        self,
        *,
        model: str,
        messages: list[dict[str, str]],
        options: dict[str, Any] | None = None,
    ) -> AsyncIterator[str]:
        """Streaming chat — yields chunks of assistant text."""
        payload = {
            "model": model,
            "messages": messages,
            "stream": True,
            "options": options or {},
        }
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            async with client.stream("POST", f"{self.base_url}/api/chat", json=payload) as r:
                if r.status_code != 200:
                    body = await r.aread()
                    raise OllamaError(f"Ollama error {r.status_code}: {body!r}")
                async for line in r.aiter_lines():
                    if not line:
                        continue
                    try:
                        chunk = _json.loads(line)
                    except _json.JSONDecodeError:
                        continue
                    msg = chunk.get("message") or {}
                    piece = msg.get("content")
                    if piece:
                        yield piece
                    if chunk.get("done"):
                        return
