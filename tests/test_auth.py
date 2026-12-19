import os
import secrets
import unittest
from unittest.mock import patch

from fastapi import HTTPException, Request, Response

from src.backend.api import auth


class SessionTests(unittest.TestCase):
    def test_lifecycle(self):
        password = secrets.token_urlsafe()
        credentials = auth.Credentials(username="admin", password=password)
        empty = Request({"type": "http", "headers": []})
        with (
            patch.dict(os.environ, APP_PASSWORD=password),
            patch.object(auth, "_sessions", {}),
        ):
            with self.assertRaises(HTTPException):
                auth.require_user(empty)
            response = Response()
            auth.login(credentials, empty, response)
            token = response.headers["set-cookie"].split(";")[0].encode()
            request = Request({"type": "http", "headers": [(b"cookie", token)]})
            self.assertEqual(auth.require_user(request), "admin")
            with (
                patch.object(auth, "monotonic", return_value=10**12),
                patch.object(auth, "_sessions", auth._sessions.copy()),
                self.assertRaises(HTTPException),
            ):
                auth.require_user(request)
            auth.logout(request, Response())
            with self.assertRaises(HTTPException):
                auth.require_user(request)
