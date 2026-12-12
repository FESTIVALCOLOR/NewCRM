"""Личные уведомления Codex о завершении работы над Interior Studio."""

import argparse
from contextlib import closing
from hashlib import sha256
import json
import os
from pathlib import Path
import sqlite3
import sys
import time
from urllib.parse import urlencode
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / ".claude" / "hooks" / "telegram_config.json"
STATE = ROOT / "logs" / "codex-telegram.sqlite3"
BOT = "festival_color_crm_bot"
DIRECT_TTL = 180


def telegram(config, method, **params):
    """Вызывать Bot API без вывода URL, чата и тела ответа в журнал."""
    url = f"https://api.telegram.org/bot{config['bot_token']}/{method}"
    request = Request(url, data=urlencode(params).encode(), method="POST")
    with urlopen(request, timeout=7) as response:
        data = json.load(response)
    if not data.get("ok"):
        raise ValueError("Telegram API")
    return data["result"]


def deliver(text):
    config = json.loads(CONFIG.read_text(encoding="utf-8-sig"))
    chat_id = str(config["chat_id"])
    if not chat_id.isdecimal() or not config["bot_token"]:
        raise ValueError("Нужен настроенный личный чат")
    if telegram(config, "getMe")["username"].lower() != BOT:
        raise ValueError("Другой бот")
    sent = telegram(config, "sendMessage", chat_id=chat_id, text=text, disable_web_page_preview="true")
    if not sent.get("message_id") or str(sent["chat"]["id"]) != chat_id:
        raise ValueError("Нет подтверждения доставки в заданный чат")


def message(topic, done, pending):
    """Только явно заданное резюме. Не пересылать содержимое ответа Codex."""
    lines = ["Codex · FESTIVAL COLOR", topic]
    if done or pending:
        lines.append(f"Выполнено {len(done)} из {len(done) + len(pending)}")
        lines.extend(f"✅ {item}" for item in done)
        lines.extend(f"⏳ {item}" for item in pending)
    lines.append("Проект interior_studio")
    return "\n".join(lines)[:1800]


def notify(session, text, turn=None):
    """Прямой вызов заменяет ближайший Stop только в том же диалоге."""
    if not session:
        raise ValueError("Нет идентификатора сессии")
    key = sha256(session.encode()).hexdigest()
    STATE.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(STATE, timeout=16)) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS sent (session TEXT, event TEXT, ts INTEGER, PRIMARY KEY(session, event))")
        db.execute("BEGIN IMMEDIATE")
        now = int(time.time())
        db.execute("DELETE FROM sent WHERE ts < ?", (now - 86400,))
        if turn:
            event = sha256(turn.encode()).hexdigest()
            if db.execute("SELECT 1 FROM sent WHERE session=? AND event=?", (key, event)).fetchone():
                return
            direct = db.execute("SELECT ts FROM sent WHERE session=? AND event='direct'", (key,)).fetchone()
            if not direct or now - direct[0] > DIRECT_TTL:
                deliver(text)
            db.execute("DELETE FROM sent WHERE session=? AND event='direct'", (key,))
        else:
            event = "direct"
            deliver(text)
        db.execute("INSERT OR REPLACE INTO sent VALUES (?, ?, ?)", (key, event, int(time.time())))


def stop(payload):
    if payload.get("hook_event_name") != "Stop" or not payload.get("turn_id") or payload.get("stop_hook_active"):
        return
    if not Path(payload["cwd"]).resolve().is_relative_to(ROOT) or not CONFIG.is_file():
        return
    notify(payload["session_id"], message("Ответ готов. Подробности в Codex.", [], []), payload["turn_id"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    send = sub.add_parser("send")
    send.add_argument("--topic", required=True)
    send.add_argument("--done", action="append", default=[])
    send.add_argument("--pending", action="append", default=[])
    sub.add_parser("stop")
    args = parser.parse_args()
    try:
        if args.action == "stop":
            stop(json.load(sys.stdin.buffer))
            print("{}")
        else:
            session = os.getenv("CODEX_THREAD_ID") or os.getenv("CODEX_SESSION_ID") or "manual"
            notify(session, message(args.topic, args.done, args.pending))
            print("Telegram подтвердил отправку.")
    except Exception as exc:
        # В исключении транспорта может быть URL с ключом бота.
        if args.action == "stop":
            print(json.dumps({"systemMessage": "Codex не получил подтверждения отправки в Telegram."}))
            return 0
        print(f"Telegram не подтвердил отправку ({type(exc).__name__}).", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
