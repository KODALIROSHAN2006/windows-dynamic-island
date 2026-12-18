"""Single-turn, opt-in Gemini requests. Keep credentials out of URLs and logs."""

import json
import os
import re
import time
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args: Any, **kwargs: Any) -> None:
        return None


def ask(prompt: str) -> str:
    key = os.getenv("GEMINI_API_KEY", "").strip()
    model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()
    if not key:
        return "Set GEMINI_API_KEY and restart Windows Dynamic Island."
    if not re.fullmatch(r"gemini-[a-zA-Z0-9.-]+", model):
        return "Check GEMINI_MODEL and restart."
    if not 0 < len(prompt.strip()) <= 8000:
        return "Enter a question of up to 8,000 characters."
    request = Request(
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
        data=json.dumps({"contents": [{"parts": [{"text": prompt}]}]}).encode(),
        headers={"Content-Type": "application/json", "x-goog-api-key": key},
    )
    opener = build_opener(NoRedirect())
    for attempt in range(2):
        try:
            with opener.open(request, timeout=15) as response:
                data = json.loads(response.read(2_000_000))
            parts = data["candidates"][0]["content"]["parts"]
            result = "\n".join(
                p["text"] for p in parts if "text" in p and not p.get("thought")
            ).strip()
            return result or "No text returned. Try another question."
        except HTTPError as error:
            error.close()
            if error.code not in (429, 500, 502, 503, 504):
                return f"Gemini declined the request (HTTP {error.code}). Check your key and model."
        except (URLError, OSError):
            pass
        except (ValueError, KeyError, IndexError, TypeError, AttributeError):
            return "Gemini returned no usable answer. Try rephrasing."
        if not attempt:
            time.sleep(1)
    return "Gemini is unavailable. Check your connection and quota, then try again."
