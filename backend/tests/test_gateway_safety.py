from app.model_gateway.providers import EchoLLMProvider
from app.model_gateway.schemas import ChatMessage
from app.practice.analyzer import _heuristic
from app.safety.filter import ContentSafety


def test_echo_provider_is_placeholder():
    p = EchoLLMProvider()
    assert p.is_placeholder is True
    r = p.chat([ChatMessage(role="user", content="你好")])
    assert "你好" in r.content
    assert r.is_placeholder is True


def test_safety_blocks_input():
    cs = ContentSafety(sensitive_words={"诈骗"})
    res = cs.check_input("这是不是诈骗")
    assert res.allowed is False
    assert "诈骗" in res.hits
    assert "***" in res.filtered_text


def test_safety_masks_output_but_allows():
    cs = ContentSafety(sensitive_words={"赌博"})
    res = cs.check_output("不要赌博")
    assert res.allowed is True
    assert "***" in res.filtered_text


def test_analyzer_heuristic_detects_value():
    a = _heuristic("这款酒采用传统酱香工艺，口感醇厚，多次获奖", has_objection=False)
    assert a.value_provided > 0.3
    assert a.pushy == 0.0


def test_analyzer_heuristic_detects_pushy():
    a = _heuristic("现在买最后名额了，必须今天定", has_objection=False)
    assert a.pushy > 0.0


def test_provider_forwards_tool_choice(monkeypatch):
    from app.model_gateway import providers as prov

    captured: dict = {}

    class _Resp:
        def raise_for_status(self):
            pass

        def json(self):
            return {"choices": [{"message": {"content": "ok"}}], "usage": {}}

    def _fake_post(url, headers=None, json=None, timeout=None):
        captured["payload"] = json
        return _Resp()

    monkeypatch.setattr(prov.httpx, "post", _fake_post)
    p = prov.HTTPLLMProvider("t", "k", "http://x", "m")
    tool = {"type": "function", "function": {"name": "f"}}
    choice = {"type": "function", "function": {"name": "f"}}

    p.chat([ChatMessage(role="user", content="hi")], tools=[tool], tool_choice=choice)
    assert captured["payload"]["tool_choice"] == choice  # 强制对象被透传

    p.chat([ChatMessage(role="user", content="hi")], tools=[tool])
    assert captured["payload"]["tool_choice"] == "auto"  # 未传时回退 auto
