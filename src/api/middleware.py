import logging
import time
import uuid
from typing import Callable

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

logger = logging.getLogger("api.middleware")


class RequestTracingAndExceptionMiddleware(BaseHTTPMiddleware):
    """Middleware for request ID generation, execution timing, request logging, and global exception handling.

    This component operates fully independent of clinical intake business logic.
    """

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """Dispatches the HTTP request through tracing, timing, logging, and exception handling layers.

        Args:
            request: The incoming FastAPI HTTP request.
            call_next: The next processing route or middleware in the pipeline.

        Returns:
            The HTTP response with request ID and timing headers added.
        """
        # 1. Request ID Generation (read header if sent, else generate a new UUID)
        request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        request.state.request_id = request_id

        # 2. Timing Initialization
        start_time = time.perf_counter()

        logger.info(
            "Request started: method=%s path=%s request_id=%s",
            request.method,
            request.url.path,
            request_id,
        )

        try:
            # Execute downstream handlers
            response = await call_next(request)

            # Calculate execution duration
            process_time_ms = (time.perf_counter() - start_time) * 1000

            # 3. Add custom response headers
            response.headers["X-Request-ID"] = request_id
            response.headers["X-Process-Time-Ms"] = f"{process_time_ms:.2f}"

            # 4. Request Logging
            logger.info(
                "Request completed: method=%s path=%s status_code=%d process_time_ms=%.2f request_id=%s",
                request.method,
                request.url.path,
                response.status_code,
                process_time_ms,
                request_id,
            )
            return response

        except Exception as exc:
            # 5. Global Exception Handling
            process_time_ms = (time.perf_counter() - start_time) * 1000
            logger.error(
                "Request failed with unhandled exception: method=%s path=%s error=%s process_time_ms=%.2f request_id=%s",
                request.method,
                request.url.path,
                str(exc),
                process_time_ms,
                request_id,
                exc_info=True,
            )

            # Return graceful error response to client containing the request ID for tracking
            return JSONResponse(
                status_code=500,
                content={
                    "detail": "An internal server error occurred.",
                    "request_id": request_id,
                },
                headers={
                    "X-Request-ID": request_id,
                    "X-Process-Time-Ms": f"{process_time_ms:.2f}",
                },
            )
