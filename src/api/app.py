from __future__ import annotations

from fastapi import FastAPI
from fastapi.openapi.docs import get_redoc_html, get_swagger_ui_html
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse

from src.api.routes import router
from src.common.resources import resource_path


API_FAVICON_URL = "/favicon.ico"
API_FAVICON_RESOURCE = "assets/icons/clinical_image_anonymizer.ico"


def create_app() -> FastAPI:
    """Create the FastAPI application and branded browser documentation."""
    app = FastAPI(
        title="Clinical Image Anonymizer API",
        version="1.0.0",
        description=(
            "Local-first REST API for clinical image anonymization. "
            "Research prototype, not for diagnosis or clinical decision-making."
        ),
        docs_url=None,
        redoc_url=None,
    )
    app.include_router(router)

    @app.get("/", include_in_schema=False)
    def api_root() -> RedirectResponse:
        """Open the interactive API documentation from the API root."""
        return RedirectResponse(url="/docs")

    @app.get(API_FAVICON_URL, include_in_schema=False)
    def api_favicon() -> FileResponse:
        """Serve the same icon used by the graphical application."""
        return FileResponse(
            path=resource_path(API_FAVICON_RESOURCE),
            media_type="image/x-icon",
        )

    @app.get("/docs", include_in_schema=False)
    def swagger_documentation() -> HTMLResponse:
        """Serve Swagger UI with the project favicon."""
        return get_swagger_ui_html(
            openapi_url=app.openapi_url,
            title=f"{app.title} - Swagger UI",
            swagger_favicon_url=API_FAVICON_URL,
        )

    @app.get("/redoc", include_in_schema=False)
    def redoc_documentation() -> HTMLResponse:
        """Serve ReDoc with the project favicon."""
        return get_redoc_html(
            openapi_url=app.openapi_url,
            title=f"{app.title} - ReDoc",
            redoc_favicon_url=API_FAVICON_URL,
        )

    return app


app = create_app()
