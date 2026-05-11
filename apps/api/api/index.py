# Vercel serverless entrypoint.
#
# Vercel auto-discovers `api/*.py` files and treats the exported `app` symbol
# as the ASGI handler. The mapping of incoming requests to this file is wired
# by `vercel.json` at the repository root. Do not add logic here — keep this
# file as a thin re-export of the FastAPI app defined in `bryggeriet_api.main`.
from bryggeriet_api.main import app

__all__ = ["app"]
