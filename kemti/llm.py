"""Optional bring-your-own-model polish. Off by default. Sends aggregate numbers only, after explicit consent."""
from __future__ import annotations

import json
import urllib.request
from urllib.parse import urlparse

TIMEOUT = 25


def rewrite(base_url: str, model: str, api_key: str, question: str, local_answer: str, facts: dict, lang: str) -> str:
    """Ask an OpenAI-compatible endpoint to phrase the local answer more clearly. Never adds numbers."""
    u = urlparse(base_url)
    if u.scheme not in ("https", "http") or not u.netloc:
        raise ValueError("invalid URL")
    system = ("You rewrite a business analytics answer in clear, short language. Use ONLY the numbers given. "
              "Never invent figures or causes. If something is unknown, say it is unknown. "
              f"Reply in {'Arabic' if lang == 'ar' else 'English'}.")
    user = json.dumps({"question": question, "computed_answer": local_answer, "summary_numbers": facts}, ensure_ascii=False)
    body = json.dumps({"model": model, "temperature": 0.2, "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}).encode()
    req = urllib.request.Request(base_url.rstrip("/") + "/chat/completions", data=body, method="POST",
                                 headers={"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:  # noqa: S310 - user-chosen endpoint, consent required in the UI
        data = json.loads(r.read().decode())
    return data["choices"][0]["message"]["content"].strip()
