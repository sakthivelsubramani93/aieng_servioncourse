"""One place to turn HTTP/network failures into ProviderError."""
from __future__ import annotations

import requests

from .errors import ProviderError


def post_json(url: str, *, json: dict, headers: dict | None = None, timeout: float = 120) -> dict:
    try:
        r = requests.post(url, json=json, headers=headers or {}, timeout=timeout)
    except (requests.ConnectionError, requests.Timeout) as e:
        raise ProviderError(f"Network error calling {url}: {e}", retryable=True) from e
    except requests.RequestException as e:
        raise ProviderError(f"Request failed: {e}", retryable=False) from e

    if r.status_code >= 400:
        retryable = r.status_code in (408, 409, 429) or r.status_code >= 500
        raise ProviderError(f"HTTP {r.status_code} from {url}: {r.text[:300]}",
                            retryable=retryable, status=r.status_code)
    try:
        return r.json()
    except ValueError as e:
        raise ProviderError(f"Non-JSON HTTP response from {url}", retryable=True) from e
