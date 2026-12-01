"""Provider contract and a local-only Ollama structured-output adapter."""

import json
import os
import time
from dataclasses import dataclass
from threading import Event
from typing import Any, Protocol
from urllib.parse import urlparse

import httpx

from backend.authoring.models import Usage


class AuthoringError(Exception):
    def __init__(self, code: str, message: str, *, retryable: bool = False) -> None:
        self.code, self.message, self.retryable = code, message, retryable
        super().__init__(message)


@dataclass(frozen=True)
class Reply:
    text: str
    usage: Usage
    complete: bool = True


class Provider(Protocol):
    identity: str
    model: str
    name: str
    live: bool
    input_usd_per_million: float
    output_usd_per_million: float

    def generate(
        self,
        system: str,
        prompt: str,
        schema: dict[str, Any],
        *,
        seed: int,
        max_tokens: int,
        timeout: float,
        cancel: Event,
    ) -> Reply: ...


class OllamaProvider:
    name = "ollama"
    live = True
    input_usd_per_million = 0.0
    output_usd_per_million = 0.0

    def __init__(
        self,
        model: str = "mistral:latest",
        endpoint: str = "http://127.0.0.1:11434",
        *,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        try:
            parsed = urlparse(endpoint)
            port = parsed.port
        except ValueError as exc:
            raise AuthoringError("CONFIGURATION", "Ollama has an invalid local endpoint.") from exc
        if (
            (port is not None and not 1 <= port <= 65535)
            or parsed.scheme != "http"
            or parsed.hostname not in {"127.0.0.1", "localhost", "::1"}
            or parsed.username
            or parsed.password
            or parsed.path not in {"", "/"}
            or parsed.query
            or parsed.fragment
        ):
            raise AuthoringError("CONFIGURATION", "Ollama must use a local loopback HTTP address.")
        self.endpoint, self.model = endpoint.rstrip("/"), model
        self.transport = transport
        try:
            with self.client(5) as client:
                result = client.get(self.endpoint + "/api/tags")
                result.raise_for_status()
                matches = [m for m in result.json()["models"] if m["name"] == model]
                if not matches:
                    raise AuthoringError(
                        "MODEL_MISSING", "The configured Ollama model is not installed."
                    )
                self.identity = self.endpoint + ":" + model + ":" + matches[0]["digest"]
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
            raise AuthoringError(
                "PROVIDER_UNAVAILABLE",
                "Start Ollama with the configured model, then retry.",
                retryable=True,
            ) from exc

    def client(self, timeout: float) -> httpx.Client:
        return httpx.Client(
            timeout=httpx.Timeout(timeout, connect=min(5, timeout)),
            trust_env=False,
            follow_redirects=False,
            transport=self.transport,
        )

    def generate(
        self,
        system: str,
        prompt: str,
        schema: dict[str, Any],
        *,
        seed: int,
        max_tokens: int,
        timeout: float,
        cancel: Event,
    ) -> Reply:
        deadline = time.monotonic() + timeout
        fragments: list[str] = []
        size = 0
        body = {
            "model": self.model,
            "system": system,
            "prompt": prompt,
            "format": schema,
            "stream": True,
            "think": False,
            "keep_alive": "10m",
            "options": {"temperature": 0, "seed": seed, "num_predict": max_tokens, "num_ctx": 8192},
        }
        try:
            with (
                self.client(timeout) as client,
                client.stream("POST", self.endpoint + "/api/generate", json=body) as response,
            ):
                if response.status_code != 200:
                    retryable = response.status_code in {429, 500, 502, 503, 504}
                    raise AuthoringError(
                        "PROVIDER_HTTP",
                        f"Local model request failed (HTTP {response.status_code}).",
                        retryable=retryable,
                    )
                for line in response.iter_lines():
                    if cancel.is_set():
                        raise AuthoringError("CANCELLED", "Generation cancelled.")
                    if time.monotonic() > deadline:
                        raise AuthoringError(
                            "TIMEOUT", "The model exceeded the request time limit.", retryable=True
                        )
                    size += len(line.encode("utf-8"))
                    if size > 1_000_000:
                        raise AuthoringError(
                            "RESPONSE_TOO_LARGE", "The model response exceeded the size limit."
                        )
                    if not line:
                        continue
                    chunk = json.loads(line)
                    if not isinstance(chunk, dict):
                        raise ValueError("Expected a response object")
                    if chunk.get("error"):
                        raise AuthoringError(
                            "PROVIDER_RESPONSE", "Ollama could not finish this generation."
                        )
                    fragments.append(chunk.get("response", ""))
                    if chunk.get("done"):
                        usage = Usage(
                            input_tokens=chunk["prompt_eval_count"],
                            output_tokens=chunk["eval_count"],
                        )
                        return Reply("".join(fragments), usage, chunk.get("done_reason") == "stop")
        except httpx.TimeoutException as exc:
            raise AuthoringError(
                "TIMEOUT",
                "The local model timed out; retry or choose a smaller model.",
                retryable=True,
            ) from exc
        except httpx.HTTPError as exc:
            raise AuthoringError(
                "PROVIDER_UNAVAILABLE", "The connection to Ollama was interrupted.", retryable=True
            ) from exc
        except (ValueError, KeyError, TypeError) as exc:
            raise AuthoringError(
                "INVALID_PROVIDER_RESPONSE", "Ollama returned an invalid response."
            ) from exc
        raise AuthoringError(
            "INCOMPLETE_RESPONSE", "The model response ended before completion.", retryable=True
        )


def provider_from_environment() -> Provider:
    if os.environ.get("AUTOCINEMA_PROVIDER", "ollama") != "ollama":
        raise AuthoringError("CONFIGURATION", "This build supports the local Ollama provider.")
    return OllamaProvider(
        os.environ.get("AUTOCINEMA_MODEL", "mistral:latest"),
        os.environ.get("AUTOCINEMA_OLLAMA_URL", "http://127.0.0.1:11434"),
    )
