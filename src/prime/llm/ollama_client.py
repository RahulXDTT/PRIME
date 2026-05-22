import json
import os
import requests
from typing import Generator, List, Dict, Any, Optional

from prime.core.logging import get_logger

log = get_logger("ollama")

DEFAULT_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
DEFAULT_MODEL = os.getenv("PRIME_MODEL", "qwen2.5:3b")


class OllamaError(RuntimeError):
    pass


def ollama_chat(
    messages: List[Dict[str, str]],
    model: Optional[str] = None,
    base_url: Optional[str] = None,
    timeout: int = 120,
    response_format: Optional[str] = None,
) -> str:
    """
    Non-streaming chat. Waits for the full response.
    messages: [{"role": "system"|"user"|"assistant", "content": "..."}]
    returns: assistant response content (string)
    """
    model = model or DEFAULT_MODEL
    base_url = (base_url or DEFAULT_BASE_URL).rstrip("/")

    url = f"{base_url}/api/chat"
    payload: Dict[str, Any] = {
        "model": model,
        "messages": messages,
        "stream": False,
    }
    if response_format:
        payload["format"] = response_format

    try:
        r = requests.post(url, json=payload, timeout=timeout)
        r.raise_for_status()
        data = r.json()
    except requests.RequestException as e:
        log.error("Ollama request failed: %s", e)
        raise OllamaError(f"Ollama request failed: {e}") from e
    except ValueError as e:
        log.error("Ollama returned invalid JSON")
        raise OllamaError("Ollama returned invalid JSON.") from e

    msg = data.get("message", {})
    content = msg.get("content")
    if not isinstance(content, str) or not content.strip():
        raise OllamaError(f"Ollama response missing content. Raw: {data}")

    return content


def ollama_chat_stream(
    messages: List[Dict[str, str]],
    model: Optional[str] = None,
    base_url: Optional[str] = None,
    timeout: int = 120,
    response_format: Optional[str] = None,
) -> Generator[str, None, None]:
    """
    Streaming chat. Yields token chunks as they arrive from Ollama.
    messages: [{"role": "system"|"user"|"assistant", "content": "..."}]
    yields: text chunks (strings)
    """
    model = model or DEFAULT_MODEL
    base_url = (base_url or DEFAULT_BASE_URL).rstrip("/")

    url = f"{base_url}/api/chat"
    payload: Dict[str, Any] = {
        "model": model,
        "messages": messages,
        "stream": True,
    }
    if response_format:
        payload["format"] = response_format

    try:
        r = requests.post(url, json=payload, timeout=timeout, stream=True)
        r.raise_for_status()
    except requests.RequestException as e:
        raise OllamaError(f"Ollama request failed: {e}") from e

    try:
        for line in r.iter_lines(decode_unicode=True):
            if not line:
                continue
            chunk = json.loads(line)
            token = chunk.get("message", {}).get("content", "")
            if token:
                yield token
            if chunk.get("done", False):
                break
    except (ValueError, KeyError) as e:
        raise OllamaError(f"Error parsing Ollama stream: {e}") from e
    finally:
        r.close()
