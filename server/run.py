"""Starts the API server: python run.py (port from PORT, default 3000).

Keys come from the environment; server/.env fills in what the shell or host
didn't set. Only this file loads it, so tests never see real keys.
"""
import logging
import os
from pathlib import Path

from app.config import Config, load_env_file
from app.main import create_app

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
load_env_file(Path(__file__).resolve().parent / ".env")
app = create_app(Config.from_env())

if __name__ == "__main__":
    # load_dotenv=False: Flask must not pick up some other .env from the working directory.
    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", "3000")),
        debug=False,
        threaded=True,
        load_dotenv=False,
    )
