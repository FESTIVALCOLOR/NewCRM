"""Проверка уведомлений Codex без подключения к Telegram."""

import json

import pytest

from scripts import codex_telegram as bot


@pytest.fixture
def sent(tmp_path, monkeypatch):
    config = tmp_path / "local.json"
    config.write_text(json.dumps({"bot_token": "example", "chat_id": 42}), encoding="utf8")
    monkeypatch.setattr(bot, "CONFIG", config)
    monkeypatch.setattr(bot, "STATE", tmp_path / "state.db")
    outgoing = []

    def fake_api(cfg, method, **params):
        if method == "getMe":
            return {"username": bot.BOT}
        assert method == "sendMessage"
        assert params["chat_id"] == "42"
        outgoing.append(params["text"])
        return {"message_id": 1, "chat": {"id": 42}}

    monkeypatch.setattr(bot, "telegram", fake_api)
    return outgoing


def event(session="one", turn="t1"):
    return {"hook_event_name": "Stop", "cwd": str(bot.ROOT / "mobile"), "session_id": session, "turn_id": turn}


def test_direct_then_stop_only_once(sent):
    text = bot.message("Форма", ["Готово"], ["Проверка"])
    bot.notify("one", text)
    bot.stop(event())
    bot.stop(event())
    assert sent == [text]
    assert "Выполнено 1 из 2" in text
    bot.stop(event(turn="t2"))
    assert len(sent) == 2


def test_scope_and_privacy(sent, tmp_path):
    bot.notify("one", "Задача")
    bot.stop(event(session="two") | {"last_assistant_message": "частный текст", "transcript_path": "содержимое чата"})
    bot.stop(event() | {"hook_event_name": "SubagentStop"})
    bot.stop(event() | {"cwd": str(tmp_path.parent.parent.anchor)})
    bot.stop(event() | {"stop_hook_active": True})
    assert len(sent) == 2
    assert "частный" not in sent[1] and "содержимое чата" not in sent[1]


def test_no_marker_after_failure(sent, monkeypatch):
    with monkeypatch.context() as m:
        m.setattr(bot, "telegram", lambda *args: {"username": "another_bot"})
        with pytest.raises(ValueError):
            bot.notify("one", "Задача")
    bot.stop(event())
    assert len(sent) == 1


def test_direct_marker_expires(sent, monkeypatch):
    bot.notify("one", "Задача")
    later = bot.time.time() + bot.DIRECT_TTL + 1
    monkeypatch.setattr(bot.time, "time", lambda: later)
    bot.stop(event())
    assert len(sent) == 2
