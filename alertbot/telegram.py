"""Minimal Telegram Bot API client with retries and inline buttons."""
import json
from urllib.parse import quote

import requests

from . import net

API = "https://api.telegram.org/bot{token}/{method}"


class Telegram:
    def __init__(self, token: str):
        self.token = token

    def call(self, method: str, http_timeout: int = 60, **params):
        try:
            r = net.call(lambda: requests.post(API.format(token=self.token, method=method), data=params,
                                               timeout=http_timeout))
            r.raise_for_status()
        except requests.RequestException as e:              # the URL in the error holds the token: keep it out of logs
            msg = str(e)
            for t in (self.token, quote(self.token, safe=":")):
                msg = msg.replace(t, "<token>")
            if "api.telegram.org/bot" in msg:           # never log anything that could still hold the token
                msg = msg.split("api.telegram.org/bot")[0] + "api.telegram.org/bot<token>/" + method
            raise type(e)(msg, response=e.response) from None
        return r.json().get("result")

    def send(self, chat_id, text: str, buttons: list[list[tuple[str, str]]] | None = None,
             keyboard: list[list[str]] | None = None):
        """buttons: rows of (label, callback_data). Data starting with http becomes a link button.
        keyboard: rows of labels shown under the chat. Telegram allows one kind per message; buttons win."""
        params = {"chat_id": chat_id, "text": text[:4096], "disable_web_page_preview": "true"}
        if buttons:
            params["reply_markup"] = json.dumps({"inline_keyboard": [
                [{"text": t, "url": d} if d.startswith("http") else {"text": t, "callback_data": d} for t, d in row]
                for row in buttons]})
        elif keyboard:
            params["reply_markup"] = json.dumps({"keyboard": [[{"text": t} for t in row] for row in keyboard],
                                                 "resize_keyboard": True, "is_persistent": True})
        return self.call("sendMessage", **params)

    def edit(self, chat_id, message_id: int, text: str):
        return self.call("editMessageText", chat_id=chat_id, message_id=message_id, text=text[:4096])

    def answer_callback(self, callback_id: str, text: str = ""):
        return self.call("answerCallbackQuery", callback_query_id=callback_id, text=text)

    def updates(self, offset: int | None, timeout: int) -> list[dict]:
        params = {"timeout": timeout, "allowed_updates": json.dumps(["message", "callback_query", "my_chat_member"])}
        if offset:
            params["offset"] = offset
        return self.call("getUpdates", http_timeout=timeout + 30, **params) or []

    def is_admin(self, chat_id, user_id) -> bool:
        """True if this user is an owner or admin of the group."""
        member = self.call("getChatMember", chat_id=chat_id, user_id=user_id) or {}
        return member.get("status") in ("creator", "administrator")

    def set_commands(self, commands: list[tuple[str, str]], lang: str = ""):
        """Fills the `/` menu in Telegram, so users don't need to remember commands."""
        extra = {"language_code": lang} if lang else {}     # shown to people whose Telegram is in this language
        return self.call("setMyCommands", **extra,
                         commands=json.dumps([{"command": c, "description": d} for c, d in commands]))
