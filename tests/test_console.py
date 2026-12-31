import sys

from meeting_tasks.console import use_utf8_output


class FakeStream:
    def __init__(self):
        self.encoding = None

    def reconfigure(self, encoding):
        self.encoding = encoding


class PlainStream:
    pass


def test_use_utf8_output_reconfigures_streams(monkeypatch):
    out, err = FakeStream(), FakeStream()
    monkeypatch.setattr(sys, "stdout", out)
    monkeypatch.setattr(sys, "stderr", err)
    use_utf8_output()
    assert out.encoding == "utf-8"
    assert err.encoding == "utf-8"


def test_use_utf8_output_ignores_streams_without_reconfigure(monkeypatch):
    monkeypatch.setattr(sys, "stdout", PlainStream())
    monkeypatch.setattr(sys, "stderr", PlainStream())
    use_utf8_output()
