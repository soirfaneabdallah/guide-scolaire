import os
import unittest
from unittest.mock import patch

from fastapi import HTTPException

from src.api.security import require_internal_service_token


class InternalServiceAuthTests(unittest.IsolatedAsyncioTestCase):
    async def test_missing_internal_secret_fails_closed(self):
        with patch.dict(os.environ, {"IA_SERVICE_INTERNAL_TOKEN": ""}):
            with self.assertRaises(HTTPException) as raised:
                await require_internal_service_token("wrong")
        self.assertEqual(raised.exception.status_code, 503)

    async def test_wrong_token_is_rejected(self):
        secret = "s" * 40
        with patch.dict(os.environ, {"IA_SERVICE_INTERNAL_TOKEN": secret}):
            with self.assertRaises(HTTPException) as raised:
                await require_internal_service_token("x" * 40)
        self.assertEqual(raised.exception.status_code, 401)

    async def test_matching_backend_token_is_accepted(self):
        secret = "s" * 40
        with patch.dict(os.environ, {"IA_SERVICE_INTERNAL_TOKEN": secret}):
            result = await require_internal_service_token(secret)
        self.assertIsNone(result)


if __name__ == "__main__":
    unittest.main()
