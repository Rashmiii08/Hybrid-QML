"""Serve the built frontend and API from one Uvicorn worker."""

from contextlib import ExitStack
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

from starlette.applications import Starlette
from starlette.datastructures import Headers
from starlette.middleware import Middleware
from starlette.responses import PlainTextResponse
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles
import uvicorn

from pcos.private_artifacts import ArtifactError, load_private_runs


class PublicHTTPS:
    """Use the configured HTTPS origin behind a managed TLS proxy."""

    def __init__(self, app, origin: str):
        self.app = app
        url = urlsplit(origin)
        if (url.scheme != "https" or not url.hostname or url.username is not None
                or url.path not in {"", "/"} or url.query or url.fragment):
            raise ValueError("Set QUREVA_PUBLIC_ORIGIN to the public HTTPS origin.")
        self.host = url.netloc.lower()

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and scope["path"] != "/healthz":
            if Headers(scope=scope).get("host", "").lower() != self.host:
                response = PlainTextResponse("Invalid host", status_code=400)
                return await response(scope, receive, send)
            # Render terminates TLS before forwarding to the container.
            scope = {**scope, "scheme": "https"}
        return await self.app(scope, receive, send)


def web_application(frontend: Path, public_origin: str = ""):
    if not (frontend / "index.html").is_file():
        raise ValueError("The frontend build is missing. Run npm run build in web first.")
    from pcos.api import app as api

    middleware = [Middleware(PublicHTTPS, origin=public_origin)] if public_origin else []
    return Starlette(routes=[
        Route("/healthz", api),
        Route("/api", api),
        Route("/api/{path:path}", api),
        Route("/openapi.json", api),
        Route("/docs", api),
        Route("/docs/oauth2-redirect", api),
        Route("/redoc", api),
        Mount("/", StaticFiles(directory=frontend, html=True), name="frontend"),
    ], middleware=middleware)


def main():
    try:
        port = int(os.getenv("PORT", "10000"))
        if not 1 <= port <= 65535:
            raise ValueError
    except ValueError:
        raise SystemExit("PORT must be an integer between 1 and 65535.") from None

    with ExitStack() as resources:
        try:
            url, checksum = os.getenv("QUREVA_ARTIFACT_URL"), os.getenv("QUREVA_ARTIFACT_SHA256")
            token = os.getenv("QUREVA_ARTIFACT_TOKEN")
            if url or checksum or token:
                if not (url and checksum):
                    raise ArtifactError("Set both QUREVA_ARTIFACT_URL and QUREVA_ARTIFACT_SHA256.")
                workspace = Path(resources.enter_context(TemporaryDirectory(prefix="qureva-private-")))
                os.environ["QUREVA_RUNS_DIR"] = str(load_private_runs(workspace, url, checksum, token))
            origin = os.getenv("QUREVA_PUBLIC_ORIGIN") or os.getenv("RENDER_EXTERNAL_URL", "")
            application = web_application(Path("web/dist"), origin)
        except (ArtifactError, ValueError) as error:
            raise SystemExit(str(error)) from None

        uvicorn.run(
            application, host="0.0.0.0", port=port, workers=1,
            proxy_headers=False, limit_concurrency=24, access_log=False,
        )


if __name__ == "__main__":
    main()
