#!/usr/bin/env python3
"""Groq chat helper using the custom.groq connector's surrogate credential.

The real API key never appears here; the runtime swaps the surrogate for
the real key on requests to api.groq.com only.
"""
import json
import sys
import time
import urllib.request

sys.path.insert(0, "/opt/muse/skills/custom-connector-setup/bin")
from dynamic_credentials import add_surrogate_to_request, read_json_response


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise RuntimeError("redirect refused")


def chat(messages, model="openai/gpt-oss-20b", temperature=0.2, max_tokens=800,
         retries=9):
    payload = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    body = json.dumps(payload).encode()
    last_err = None
    for attempt in range(retries):
        req = urllib.request.Request(
            "https://api.groq.com/openai/v1/chat/completions",
            data=body,
            headers={
                "Content-Type": "application/json",
                "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                              "(KHTML, like Gecko) Chrome/126.0 Safari/537.36",
            },
            method="POST",
        )
        add_surrogate_to_request(req, "custom.groq", allowed_hosts=["api.groq.com"])
        try:
            with urllib.request.build_opener(NoRedirect()).open(req, timeout=120) as resp:
                data = read_json_response(resp)
            return data["choices"][0]["message"]["content"]
        except Exception as e:  # rate limits are common; back off and retry
            last_err = e
            wait = min(90, 10 * (attempt + 1)) + (attempt * 3)
            sys.stderr.write(f"groq call failed ({type(e).__name__}), retry in {wait}s\n")
            time.sleep(wait)
    raise RuntimeError(f"groq call failed after {retries} tries: {last_err}")
