import os
import sys

import uvicorn

from .main import create_app

try:
    application = create_app()
except ValueError as exc:
    sys.exit(f"configuration error: {exc}")
uvicorn.run(application, host="0.0.0.0", port=int(os.environ.get("PORT", "8000")))
