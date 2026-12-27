from fastapi import HTTPException
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send


class DatasetUploadLimitMiddleware:
    def __init__(self, app: ASGIApp, max_body_bytes: int) -> None:
        self.app = app
        self.max_body_bytes = max_body_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if (
            scope["type"] != "http"
            or scope.get("method") != "POST"
            or scope.get("path", "").rstrip("/") != "/api/v1/datasets"
        ):
            await self.app(scope, receive, send)
            return

        detail = {
            "code": "request_too_large",
            "message": f"Upload request exceeds {self.max_body_bytes} bytes",
        }
        for name, value in scope.get("headers", []):
            if name.lower() == b"content-length":
                try:
                    declared = int(value)
                    if declared < 0:
                        raise ValueError
                except ValueError:
                    response = JSONResponse(
                        status_code=400,
                        content={
                            "detail": {
                                "code": "invalid_content_length",
                                "message": "Invalid Content-Length",
                            }
                        },
                    )
                    await response(scope, receive, send)
                    return
                if declared > self.max_body_bytes:
                    await JSONResponse(status_code=413, content={"detail": detail})(
                        scope, receive, send
                    )
                    return

        received = 0

        async def limited_receive():
            nonlocal received
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > self.max_body_bytes:
                    raise HTTPException(status_code=413, detail=detail)
            return message

        await self.app(scope, limited_receive, send)
