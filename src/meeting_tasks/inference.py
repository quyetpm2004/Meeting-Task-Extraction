import json
import time
import urllib.error
import urllib.request
from dataclasses import dataclass

from meeting_tasks.schema import ExtractionOut


@dataclass
class ChatResult:
    text: str
    completion_tokens: int
    seconds: float


def output_schema() -> dict:
    schema = ExtractionOut.model_json_schema()
    task_schema = schema["$defs"]["TaskOut"]
    task_schema["required"] = list(task_schema["properties"])
    for option in task_schema["properties"]["description"]["anyOf"]:
        option.pop("maxLength", None)
    return schema


def chat_via_server(
    server_url: str, prompt: str, max_tokens: int = 2048, timeout: float = 600
) -> ChatResult:
    body = json.dumps(
        {
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0,
            "max_tokens": max_tokens,
            "chat_template_kwargs": {"enable_thinking": False},
            "response_format": {
                "type": "json_schema",
                "json_schema": {
                    "name": "meeting_tasks",
                    "strict": True,
                    "schema": output_schema(),
                },
            },
        }
    ).encode("utf-8")
    request = urllib.request.Request(
        server_url.rstrip("/") + "/v1/chat/completions",
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    started = time.perf_counter()
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
        raise RuntimeError(f"Không gọi được server {server_url}: {error}") from error
    elapsed = max(time.perf_counter() - started, 1e-9)

    return ChatResult(
        text=payload["choices"][0]["message"]["content"],
        completion_tokens=int(payload.get("usage", {}).get("completion_tokens", 0)),
        seconds=elapsed,
    )
