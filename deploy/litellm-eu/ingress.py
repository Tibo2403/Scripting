"""Point d'entrée HTTP. Aucun champ libre dans le journal."""
import json
import time
import uuid
from datetime import datetime, timezone

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from starlette.requests import ClientDisconnect

from policy import Denied, prepare, protected

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)


@app.post("/v1/chat/completions")
async def chat(request: Request) -> JSONResponse:
    event = uuid.uuid4().hex
    started = time.monotonic()
    model, reason, status = None, "unavailable", 503
    result = None
    try:
        auth = request.headers.get("authorization", "")
        if not auth.startswith("Bearer sk-") or len(auth) > 512:
            status, reason = 401, "auth"
        else:
            raw = bytearray()
            async for chunk in request.stream():
                if len(raw) + len(chunk) > 65536:
                    raise Denied("size")
                raw.extend(chunk)
            payload = prepare(json.loads(raw), request.headers.get("content-language", "fr"))
            model = payload["model"]
            async with httpx.AsyncClient(timeout=100, trust_env=False) as client:
                response = await client.post("http://litellm-proxy:4000/v1/chat/completions",
                                             headers={"Authorization": auth}, json=payload)
            if response.status_code == 200:
                data = response.json()
                content = data["choices"][0]["message"]["content"]
                if not isinstance(content, str):
                    raise TypeError
                if protected(content):
                    raise Denied("sensitive_output")
                result = {"id": event, "object": "chat.completion", "model": model,
                          "choices": [{"index": 0, "message": {"role": "assistant", "content": content},
                                       "finish_reason": data["choices"][0]["finish_reason"]}]}
                status, reason = 200, "ok"
            elif 400 <= response.status_code < 500:
                status, reason = response.status_code, "proxy_denied"
    except Denied as exc:
        status, reason = 400, str(exc)
    except (json.JSONDecodeError, UnicodeError, RecursionError):
        status, reason = 400, "invalid_json"
    except (httpx.HTTPError, ClientDisconnect, KeyError, IndexError, TypeError):
        status, reason = 503, "unavailable"
    print(json.dumps({"time": datetime.now(timezone.utc).isoformat(), "id": event, "model": model,
                      "policy": "eu-1", "status": status, "decision": reason,
                      "ms": round((time.monotonic() - started) * 1000)}), flush=True)
    return JSONResponse(result or {"error": reason, "id": event}, status_code=status)
