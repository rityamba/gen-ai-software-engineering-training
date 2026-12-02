"""Request size limits (FR-6.6).

Multipart bodies are read before an endpoint runs, so only middleware can stop an upload.
"""

from contextlib import suppress

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

MAX_FILE_BYTES = 5 * 1024 * 1024
MULTIPART_FRAMING_BYTES = 64 * 1024
MAX_BODY_BYTES = MAX_FILE_BYTES + MULTIPART_FRAMING_BYTES

TOO_LARGE = "Too large: the limit is 5 MB"


class BodyTooLargeError(Exception):
    """Stops the application from reading the rest of the body."""


class BodyLimitMiddleware:
    """Answer 413 to a body over the limit, whether or not its length is declared."""

    def __init__(self, app: ASGIApp, max_bytes: int = MAX_BODY_BYTES) -> None:
        self._app = app
        self._max_bytes = max_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return

        response = JSONResponse({"error": TOO_LARGE}, status_code=413)
        if self._declared_length(scope) > self._max_bytes:
            await response(scope, receive, send)
            return

        seen = 0
        too_large = False

        async def limited_receive() -> Message:
            nonlocal seen, too_large
            message = await receive()
            seen += len(message.get("body", b""))
            if seen > self._max_bytes:
                too_large = True
                raise BodyTooLargeError
            return message

        async def guarded_send(message: Message) -> None:
            # FastAPI turns an exception raised while reading the body into its own 400.
            if not too_large:
                await send(message)

        with suppress(BodyTooLargeError):
            await self._app(scope, limited_receive, guarded_send)
        if too_large:
            await response(scope, receive, send)

    @staticmethod
    def _declared_length(scope: Scope) -> int:
        for name, value in scope["headers"]:
            if name == b"content-length" and value.isdigit():
                return int(value)
        return 0
