"""Minimal Telegram Bot API client with retries and inline buttons."""
import json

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
            raise type(e)(str(e).replace(self.token, "<token>"), response=e.response) from None
        return r.json().get("result")

    def send(self, chat_id, text: str, buttons: list[list[tuple[str, str]]] | None = None):
        """buttons: rows of (label, callback_data). Data starting with http becomes a link button."""
        params = {"chat_id": chat_id, "text": text[:4096], "disable_web_page_preview": "true"}
        if buttons:
            params["reply_markup"] = json.dumps({"inline_keyboard": [
                [{"text": t, "url": d} if d.startswith("http") else {"text": t, "callback_data": d} for t, d in row]
                for row in buttons]})
        return self.call("sendMessage", **params)

    def edit(self, chat_id, message_id: int, text: str):
        return self.call("editMessageText", chat_id=chat_id, message_id=message_id, text=text[:4096])

    def answer_callback(self, callback_id: str, text: str = ""):
        return self.call("answerCallbackQuery", callback_query_id=callback_id, text=text)

    def updates(self, offset: int | None, timeout: int) -> list[dict]:
        params = {"timeout": timeout, "allowed_updates": json.dumps(["message", "callback_query"])}
        if offset:
            params["offset"] = offset
        return self.call("getUpdates", http_timeout=timeout + 30, **params) or []

    def set_commands(self, commands: list[tuple[str, str]]):
        """Fills the `/` menu in Telegram, so users don't need to remember commands."""
        return self.call("setMyCommands",
                         commands=json.dumps([{"command": c, "description": d} for c, d in commands]))
