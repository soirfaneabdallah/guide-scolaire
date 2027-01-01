"""Internal-only authentication for backend-to-IA service calls."""

import hmac
import os
from typing import Optional

from fastapi import Header, HTTPException


async def require_internal_service_token(
    x_ia_service_token: Optional[str] = Header(default=None),
) -> None:
    """Reject direct callers and fail closed when the shared secret is absent."""
    expected = os.getenv("IA_SERVICE_INTERNAL_TOKEN", "").strip()
    if len(expected) < 32:
        raise HTTPException(
            status_code=503,
            detail="Le service IA n'est pas configuré pour les appels internes.",
        )
    if not x_ia_service_token or not hmac.compare_digest(x_ia_service_token, expected):
        raise HTTPException(
            status_code=401,
            detail="Authentification interne requise.",
        )
