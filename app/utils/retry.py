import httpx
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential_jitter,
)
from tenacity.asyncio import AsyncRetrying

__all__ = ["http_retry_decorator", "HTTP_RETRY_KWARGS", "AsyncRetrying"]

HTTP_RETRY_KWARGS = dict(
    reraise=True,
    stop=stop_after_attempt(4),
    wait=wait_exponential_jitter(initial=1, max=30),
    retry=retry_if_exception_type(
        (httpx.TimeoutException, httpx.ConnectError, httpx.RemoteProtocolError),
    ),
)

http_retry_decorator = retry(**HTTP_RETRY_KWARGS)
