"""The Mentat Admin todo API (the admin's todo plugin, admin/ in the Mentat repo).

The recurring-duty calls:

    GET  /tasks?ball=<handle>&status=open&due_before=YYYY-MM-DD   -> [task]
    GET  /tasks/<id>                                              -> task (+children...)
    POST /tasks/<id>/complete  {expected_rev}     a repeating task rolls forward
    POST /tasks/<id>/comments  {body, expected_rev}

The work-store calls (tasks, cases, backlog items, /changes) go through the
generic get/send below; the paths live in the cli_* modules that use them.

Header `X-Mentat-Token`; a custom User-Agent is mandatory (Cloudflare answers
the default Python-urllib one with 403). 409 carries {error, current}.
Every failure is a TodoApiError with the HTTP status (None = unreachable).
"""
from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

from anytime_engine import __version__ as ENGINE_VERSION

TIMEOUT_S = 10
USER_AGENT = f"mentat-anytime-todo/{ENGINE_VERSION}"


class TodoApiError(Exception):
    def __init__(self, message: str, status: int | None = None, body: Any = None):
        super().__init__(message)
        self.status = status
        self.body = body


class Client:
    def __init__(self, api: str, token: str):
        self.api = api.rstrip("/")
        self._token = token

    def _call(self, method: str, path: str, body: dict[str, Any] | None = None) -> Any:
        return self._request(method, path, body)[0]

    def _request(self, method: str, path: str,
                 body: dict[str, Any] | None = None) -> tuple[Any, dict[str, str]]:
        """The parsed body and the response headers (names lower-cased)."""
        data = json.dumps(body).encode() if body is not None else None
        headers = {"X-Mentat-Token": self._token, "Accept": "application/json",
                   "User-Agent": USER_AGENT}
        if data is not None:
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(self.api + path, data=data, method=method, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT_S) as resp:
                return json.load(resp), {k.lower(): v for k, v in resp.headers.items()}
        except urllib.error.HTTPError as e:
            try:
                err = json.loads(e.read() or b"null")
            except (ValueError, OSError):   # an unreadable error body is still this error
                err = None
            msg = err.get("error") if isinstance(err, dict) else None
            raise TodoApiError(f"todo API refused {method} {path.split('?')[0]}: HTTP {e.code}"
                               + (f" ({msg})" if msg else ""), e.code, err) from None
        except (urllib.error.URLError, OSError, ValueError) as e:
            raise TodoApiError(f"todo API unreachable: {e}") from None

    def due(self, handle: str, before: str) -> list[dict[str, Any]]:
        q = urllib.parse.urlencode({"ball": handle, "status": "open", "due_before": before})
        rows = self._call("GET", "/tasks?" + q)
        if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
            raise TodoApiError("todo API answered /tasks with something other than a list")
        return rows

    def get(self, task_id: str) -> dict[str, Any]:
        row = self._call("GET", "/tasks/" + urllib.parse.quote(task_id, safe=""))
        if not isinstance(row, dict):
            raise TodoApiError("todo API answered /tasks/<id> with something other than a task")
        return row

    def complete(self, task_id: str, rev: int) -> dict[str, Any]:
        return self._call("POST", f"/tasks/{urllib.parse.quote(task_id, safe='')}/complete",
                          {"expected_rev": rev})

    def comment(self, task_id: str, body: str, rev: int) -> dict[str, Any]:
        return self._call("POST", f"/tasks/{urllib.parse.quote(task_id, safe='')}/comments",
                          {"body": body, "expected_rev": rev})

    def get_json(self, path: str, query: dict[str, Any] | None = None) -> Any:
        q = {k: v for k, v in (query or {}).items() if v is not None}
        return self._call("GET", path + ("?" + urllib.parse.urlencode(q) if q else ""))

    def get_with_headers(self, path: str, query: dict[str, Any] | None = None) -> tuple[Any, dict[str, str]]:
        """get_json plus the response headers (lower-cased names); caps.py reads
        `x-todo-features` from it."""
        q = {k: v for k, v in (query or {}).items() if v is not None}
        return self._request("GET", path + ("?" + urllib.parse.urlencode(q) if q else ""))

    def send(self, method: str, path: str, body: dict[str, Any]) -> Any:
        return self._call(method, path, {k: v for k, v in body.items() if v is not None})


def seg(value: str) -> str:
    """One path segment (an id or a key like WEB-12), quoted."""
    return urllib.parse.quote(str(value), safe="")
