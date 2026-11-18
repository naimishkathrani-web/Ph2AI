import os

import uvicorn


uvicorn.run(
    "motabhai.server:app",
    host="0.0.0.0",
    port=int(os.getenv("PORT", "8080")),
    workers=1,
    access_log=False,
)
