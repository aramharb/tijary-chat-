"""Starts the API server: python run.py (port from PORT, default 3000).

Keys come from the environment; server/.env fills in what the shell or host
didn't set. Only this file loads it, so tests never see real keys.

One process with threads (waitress): the limits are kept in memory, and the search model
is too big to be loaded twice. The port opens once the server is ready to answer.
"""
import logging
import os
import signal
import sys
from pathlib import Path

import waitress

from app.config import Config, load_env_file
from app.main import create_app

THREADS = 16  # requests answered at once; Cloud Run's "concurrency" has the same number
# A chat request of the app is far below 100 KB. Larger ones would fill the memory.
MAX_BODY_BYTES = 1024 * 1024

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
load_env_file(Path(__file__).resolve().parent / ".env")
app = create_app(Config.from_env())


def main() -> None:
    port = int(os.environ.get("PORT", "3000"))
    # A host stops the server with SIGTERM, which the first process of a container ignores
    # unless it is handled.
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    logging.getLogger("legal_chatbot").info("ready on port %d", port)
    # waitress sends each piece of an answer at once and logs no request and no address.
    waitress.serve(
        app,
        host="0.0.0.0",
        port=port,
        threads=THREADS,
        max_request_body_size=MAX_BODY_BYTES,
        # X-Forwarded-For reaches the app, which decides whether to trust it (ratelimit.py).
        clear_untrusted_proxy_headers=False,
        ident=None,
        _quiet=True,
    )


if __name__ == "__main__":
    main()
