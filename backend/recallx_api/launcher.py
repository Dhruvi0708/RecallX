"""Packaged entry point for the bundled RecallX local API."""

import uvicorn

from recallx_api.main import app


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8765, log_level="warning", access_log=False)
