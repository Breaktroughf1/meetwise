"""Private object storage (Supabase Storage REST, service role).

Paths always start with {user_id}/{meeting_id}/ (BR-03).
"""

from collections.abc import AsyncIterator
from typing import Protocol

import httpx

from app.core.config import Settings, get_settings


class StorageError(Exception):
    pass


class Storage(Protocol):
    async def upload(self, path: str, data: bytes, content_type: str) -> None: ...
    async def download(self, path: str) -> bytes: ...
    async def size(self, path: str) -> int: ...
    async def download_range(self, path: str, start: int, end: int) -> bytes: ...
    def stream(self, path: str) -> AsyncIterator[bytes]: ...
    async def delete(self, paths: list[str]) -> None: ...
    async def create_upload_url(self, path: str) -> str: ...


# Storage API's signed upload URLs are valid for 2 hours and accept exactly one upload.
UPLOAD_URL_TTL_S = 2 * 60 * 60


class SupabaseStorage:
    def __init__(self, settings: Settings) -> None:
        self._base = settings.storage_base_url
        self._bucket = settings.storage_bucket
        key = settings.supabase_service_role_key.get_secret_value()
        self._headers = {"Authorization": f"Bearer {key}", "apikey": key}

    def _client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(headers=self._headers, timeout=httpx.Timeout(60, connect=10))

    async def upload(self, path: str, data: bytes, content_type: str) -> None:
        async with self._client() as client:
            res = await client.post(
                f"{self._base}/object/{self._bucket}/{path}",
                content=data,
                headers={"Content-Type": content_type, "x-upsert": "false"},
            )
        if res.status_code >= 300:
            raise StorageError(f"upload failed: HTTP {res.status_code}")

    async def download(self, path: str) -> bytes:
        async with self._client() as client:
            res = await client.get(f"{self._base}/object/{self._bucket}/{path}")
        if res.status_code >= 300:
            raise StorageError(f"download failed: HTTP {res.status_code}")
        return res.content

    async def size(self, path: str) -> int:
        """Object size in bytes (HEAD), so media requests never read the whole file."""
        async with self._client() as client:
            res = await client.head(f"{self._base}/object/{self._bucket}/{path}")
        length = res.headers.get("content-length", "")
        if res.status_code >= 300 or not length.isdigit():
            raise StorageError(f"size failed: HTTP {res.status_code}")
        return int(length)

    async def download_range(self, path: str, start: int, end: int) -> bytes:
        """Bytes start..end (inclusive) of the object, read with an HTTP Range request."""
        async with self._client() as client:
            res = await client.get(
                f"{self._base}/object/{self._bucket}/{path}",
                headers={"Range": f"bytes={start}-{end}"},
            )
        if res.status_code == 200:  # range ignored: slice the full body
            return res.content[start : end + 1]
        if res.status_code != 206:
            raise StorageError(f"range download failed: HTTP {res.status_code}")
        return res.content

    async def stream(self, path: str) -> AsyncIterator[bytes]:
        """The object in chunks, for whole-file responses without holding it in memory."""
        async with (
            self._client() as client,
            client.stream("GET", f"{self._base}/object/{self._bucket}/{path}") as res,
        ):
            if res.status_code >= 300:
                raise StorageError(f"download failed: HTTP {res.status_code}")
            async for chunk in res.aiter_bytes(256 * 1024):
                yield chunk

    async def delete(self, paths: list[str]) -> None:
        if not paths:
            return
        async with self._client() as client:
            res = await client.request(
                "DELETE", f"{self._base}/object/{self._bucket}", json={"prefixes": paths}
            )
        if res.status_code >= 300:
            raise StorageError(f"delete failed: HTTP {res.status_code}")

    async def create_upload_url(self, path: str) -> str:
        """DD-02: a one-time signed upload URL for `path`, relative to the storage base
        (e.g. "/object/upload/sign/<bucket>/<path>?token=…"); the browser PUTs the file to it."""
        async with self._client() as client:
            res = await client.post(f"{self._base}/object/upload/sign/{self._bucket}/{path}")
        if res.status_code >= 300:
            raise StorageError(f"upload URL failed: HTTP {res.status_code}")
        url = str(res.json().get("url", ""))
        if not url.startswith(f"/object/upload/sign/{self._bucket}/{path}?"):
            raise StorageError("unexpected upload URL")
        return url


class MemoryStorage:
    """In-process storage for tests and offline demos."""

    def __init__(self) -> None:
        self.objects: dict[str, tuple[bytes, str]] = {}
        self.upload_urls: list[str] = []
        self.range_reads: list[tuple[str, int, int]] = []

    async def upload(self, path: str, data: bytes, content_type: str) -> None:
        if path in self.objects:
            raise StorageError("exists")
        self.objects[path] = (data, content_type)

    async def download(self, path: str) -> bytes:
        if path not in self.objects:
            raise StorageError("missing")
        return self.objects[path][0]

    def _object(self, path: str) -> bytes:
        if path not in self.objects:
            raise StorageError("missing")
        return self.objects[path][0]

    async def size(self, path: str) -> int:
        return len(self._object(path))

    async def download_range(self, path: str, start: int, end: int) -> bytes:
        self.range_reads.append((path, start, end))
        return self._object(path)[start : end + 1]

    async def stream(self, path: str) -> AsyncIterator[bytes]:
        data = self._object(path)
        for i in range(0, len(data), 256 * 1024):
            yield data[i : i + 256 * 1024]

    async def delete(self, paths: list[str]) -> None:
        for p in paths:
            self.objects.pop(p, None)

    async def create_upload_url(self, path: str) -> str:
        self.upload_urls.append(path)
        return f"/object/upload/sign/meeting-audio/{path}?token=memory"


def owned_path(user_id: object, meeting_id: object, file_path: str | None) -> str | None:
    """Return file_path only if it lives under {user_id}/{meeting_id}/ (BR-03, audit SA-01).

    Defence in depth next to the DB constraint: the service-role worker must never read or
    delete an object outside the meeting owner's folder.
    """
    if not file_path:
        return None
    prefix = f"{user_id}/{meeting_id}/"
    rest = file_path[len(prefix) :] if file_path.startswith(prefix) else ""
    if not rest or rest.startswith("/") or ".." in rest or "//" in rest or "\\" in rest:
        raise StorageError("file path outside the owner's folder")
    return file_path


def get_storage() -> Storage:
    return SupabaseStorage(get_settings())
