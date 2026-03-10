"""
Pre-check functions: async functions that run before the endpoint.
They receive **kwargs (resolved endpoint dependencies), validate a condition,
and either pass silently or raise an HTTPException.
"""

from fastapi import HTTPException, Request, status

from auth.jwt_authentication import decode_token


async def require_login(**kwargs) -> None:
    """Validate the JWT cookie on every protected request."""
    request: Request | None = next(
        (v for v in kwargs.values() if isinstance(v, Request)), None
    )
    if request is None:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="require_login misconfiguration: endpoint has no Request parameter",
        )

    token = request.cookies.get("access_token")
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
        )

    decode_token(token)  # raises 401 if invalid or expired


PRE_CHECKS: dict = {
    "require_login": require_login,
}
