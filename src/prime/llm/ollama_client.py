import os
import requests
from typing import List, Dict, Any, Optional

DEFAULT_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
DEFAULT_MODEL = os.getenv("PRIME_MODEL", "qwen2.5:3b")


class OllamaError(RuntimeError):
    pass


def ollama_chat(
    messages: List[Dict[str, str]],
    model: Optional[str] = None,
    base_url: Optional[str] = None,
    timeout: int = 120,
) -> str:
    """
    messages: [{"role": "system"|"user"|"assistant", "content": "..."}]
    returns: assistant response content (string)

    Uses Ollama local endpoint:
      POST {base_url}/api/chat
    """
    model = model or DEFAULT_MODEL
    base_url = (base_url or DEFAULT_BASE_URL).rstrip("/")

    url = f"{base_url}/api/chat"
    payload: Dict[str, Any] = {
        "model": model,
        "messages": messages,
        "stream": False,
    }

    try:
        r = requests.post(url, json=payload, timeout=timeout)
        r.raise_for_status()
        data = r.json()
    except requests.RequestException as e:
        raise OllamaError(f"Ollama request failed: {e}") from e
    except ValueError as e:
        raise OllamaError("Ollama returned invalid JSON.") from e

    # Expected format: {"message": {"role":"assistant","content":"..."} , ...}
    msg = data.get("message", {})
    content = msg.get("content")
    if not isinstance(content, str) or not content.strip():
        raise OllamaError(f"Ollama response missing content. Raw: {data}")

    return content
