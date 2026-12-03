from contextlib import contextmanager
from dataclasses import dataclass, field
from threading import Lock
from typing import Iterator

from sqlalchemy.engine import Engine


@dataclass
class LockEntry:
    lock: Lock = field(default_factory=Lock)
    users: int = 0


_registry_guard = Lock()

_lock_registry: dict[
    tuple[Engine, int],
    LockEntry,
] = {}


@contextmanager
def job_profile_lock(
    engine: Engine,
    job_id: int,
) -> Iterator[None]:

    key = (engine, job_id)

    # Register the caller before waiting for
    # the job-specific lock.

    with _registry_guard:

        entry = _lock_registry.get(key)

        if entry is None:
            entry = LockEntry()
            _lock_registry[key] = entry

        entry.users += 1

    try:

        # Only one request for this job can
        # enter the protected section at a time.

        with entry.lock:

            yield

    finally:

        # Remove unused locks to prevent the
        # registry from growing indefinitely.

        with _registry_guard:

            entry.users -= 1

            if entry.users == 0:

                del _lock_registry[key]