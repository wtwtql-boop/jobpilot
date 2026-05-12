"""进程内文件暂存（演示场景，不持久化）。

- 用 dict + uuid4 生成 fileId，简单 LRU 上限避免内存膨胀。
- 进程重启数据失效；多 worker 部署时彼此不共享（演示场景可接受）。
"""
from __future__ import annotations

import threading
import uuid
from collections import OrderedDict
from dataclasses import dataclass

from backend.config import settings


@dataclass
class StoredFile:
    file_id: str
    name: str
    mime: str
    size: int
    data: bytes


class _FileStore:
    def __init__(self, max_files: int) -> None:
        self._max = max_files
        self._store: OrderedDict[str, StoredFile] = OrderedDict()
        self._lock = threading.Lock()

    def put(self, data: bytes, name: str, mime: str) -> StoredFile:
        file_id = "file_" + uuid.uuid4().hex[:12]
        sf = StoredFile(
            file_id=file_id, name=name, mime=mime, size=len(data), data=data
        )
        with self._lock:
            self._store[file_id] = sf
            self._store.move_to_end(file_id)
            while len(self._store) > self._max:
                self._store.popitem(last=False)
        return sf

    def get(self, file_id: str) -> StoredFile | None:
        with self._lock:
            sf = self._store.get(file_id)
            if sf is not None:
                self._store.move_to_end(file_id)
            return sf

    def delete(self, file_id: str) -> None:
        with self._lock:
            self._store.pop(file_id, None)


store = _FileStore(max_files=settings.upload_max_files)
