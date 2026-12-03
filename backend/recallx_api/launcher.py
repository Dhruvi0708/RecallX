"""Packaged entry point for the bundled RecallX local API."""

import os
import uvicorn

from recallx_api.main import app


if __name__ == "__main__":
    port = int(os.environ.get("RECALLX_API_PORT", "8765"))
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning", access_log=False)
