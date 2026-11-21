import asyncio
import os

import uvicorn


def main() -> None:
    port = int(os.environ.get("BROWSER_SERVICE_PORT", "8100"))
    config = uvicorn.Config("browser_service.app:app", host="127.0.0.1", port=port)
    asyncio.run(uvicorn.Server(config).serve())


if __name__ == "__main__":
    main()
