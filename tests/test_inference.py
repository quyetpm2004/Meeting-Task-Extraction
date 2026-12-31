import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from meeting_tasks.inference import ChatResult, chat_via_server
from meeting_tasks.schema import TaskOut

RECEIVED: list[dict] = []


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        length = int(self.headers["Content-Length"])
        RECEIVED.append({"path": self.path, "body": json.loads(self.rfile.read(length))})
        status = 500 if RECEIVED[-1]["body"]["messages"][0]["content"] == "lỗi" else 200
        payload = json.dumps(
            {
                "choices": [{"message": {"content": '{"tasks": []}'}}],
                "usage": {"completion_tokens": 7},
            }
        ).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, *args):
        pass


@pytest.fixture
def server_url():
    RECEIVED.clear()
    server = HTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()
    server.server_close()


def test_chat_via_server_sends_expected_request_and_parses_result(server_url):
    result = chat_via_server(server_url, "câu hỏi", max_tokens=256)
    assert isinstance(result, ChatResult)
    assert result.text == '{"tasks": []}'
    assert result.completion_tokens == 7
    assert result.seconds > 0
    request = RECEIVED[0]
    assert request["path"] == "/v1/chat/completions"
    assert request["body"]["messages"] == [{"role": "user", "content": "câu hỏi"}]
    assert request["body"]["temperature"] == 0
    assert request["body"]["max_tokens"] == 256
    assert request["body"]["chat_template_kwargs"] == {"enable_thinking": False}


def test_chat_via_server_raises_on_http_error(server_url):
    with pytest.raises(RuntimeError):
        chat_via_server(server_url, "lỗi")


def test_chat_via_server_raises_when_unreachable():
    with pytest.raises(RuntimeError):
        chat_via_server("http://127.0.0.1:9", "x", timeout=2)


def sent_task_schema(server_url: str) -> dict:
    chat_via_server(server_url, "câu hỏi")
    response_format = RECEIVED[0]["body"]["response_format"]
    assert response_format["type"] == "json_schema"
    return response_format["json_schema"]["schema"]["$defs"]["TaskOut"]


def test_chat_via_server_constrains_output_to_task_list(server_url):
    chat_via_server(server_url, "câu hỏi")
    response_format = RECEIVED[0]["body"].get("response_format")
    assert response_format is not None
    assert response_format["type"] == "json_schema"
    schema = response_format["json_schema"]["schema"]
    assert schema["required"] == ["tasks"]
    assert schema["properties"]["tasks"]["items"] == {"$ref": "#/$defs/TaskOut"}


def test_sent_schema_requires_every_task_field_in_training_order(server_url):
    task_schema = sent_task_schema(server_url)
    assert list(task_schema["properties"]) == list(TaskOut.model_fields)
    assert task_schema["required"] == list(TaskOut.model_fields)


def test_sent_schema_has_no_length_limit_on_description(server_url):
    description = sent_task_schema(server_url)["properties"]["description"]
    assert {option["type"] for option in description["anyOf"]} == {"string", "null"}
    assert all("maxLength" not in option for option in description["anyOf"])
