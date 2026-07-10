import os
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager


@contextmanager
def bytes_to_tempfile(data: bytes, suffix: str) -> Iterator[str]:
    fd, path = tempfile.mkstemp(suffix=suffix)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        yield path
    finally:
        if os.path.exists(path):
            os.unlink(path)
