"""Local entrypoint.

On Windows, use this instead of `uvicorn app.main:app` directly when
VECTOR_STORE_PROVIDER=pgvector: psycopg's async pool requires a
selector-based event loop, but uvicorn's own Windows default loop factory
(uvicorn/loops/asyncio.py) forces ProactorEventLoop and passes it straight
to asyncio.run(loop_factory=...) -- that overrides any event loop *policy*
set beforehand, so `asyncio.set_event_loop_policy(...)` alone doesn't work
here. Overriding Config.get_loop_factory() is the actual fix.

Note: --reload spawns a fresh subprocess on Windows that gets its own
default loop factory, so reload is intentionally not used here. If you
don't need pgvector, `uvicorn app.main:app --reload` works fine.
"""

import asyncio
import os
import sys

import uvicorn

from app.main import app


class SelectorLoopConfig(uvicorn.Config):
    def get_loop_factory(self):
        if sys.platform == "win32":
            return asyncio.SelectorEventLoop
        return super().get_loop_factory()


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8010"))
    config = SelectorLoopConfig(app, host="127.0.0.1", port=port)
    server = uvicorn.Server(config)
    server.run()
