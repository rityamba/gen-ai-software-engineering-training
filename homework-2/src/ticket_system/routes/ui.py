"""The built UI (D10). Nothing is mounted: a mount would match every method of its paths and
change the 405 outcomes and their Allow header (FR-9.2)."""

from pathlib import Path

from fastapi import APIRouter, HTTPException, Request, Response
from starlette.staticfiles import StaticFiles

PAGE_CACHE = "no-cache"
# Vite puts a hash of the content into the names of the assets.
ASSET_CACHE = "public, max-age=31536000, immutable"


def create_router(dist: Path) -> APIRouter:
    """Serve `index.html` and `assets/` of a Vite build."""
    router = APIRouter(include_in_schema=False)
    page = StaticFiles(directory=dist)
    assets = StaticFiles(directory=dist / "assets", check_dir=False)

    async def serve(files: StaticFiles, path: str, request: Request, cache: str) -> Response:
        # No file name contains a NUL; the file system would raise ValueError.
        if "\0" in path:
            raise HTTPException(404)
        response = await files.get_response(path, request.scope)
        response.headers["Cache-Control"] = cache
        return response

    @router.get("/")
    async def get_page(request: Request) -> Response:
        return await serve(page, "index.html", request, PAGE_CACHE)

    @router.get("/assets/{path:path}")
    async def get_asset(path: str, request: Request) -> Response:
        return await serve(assets, path, request, ASSET_CACHE)

    return router
