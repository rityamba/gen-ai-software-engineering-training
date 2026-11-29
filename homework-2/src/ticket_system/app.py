"""Application factory."""

from fastapi import FastAPI

from ticket_system.config import Config, load_config
from ticket_system.errors import register_error_handlers
from ticket_system.logs import configure_logging
from ticket_system.routes import health


def create_app(config: Config | None = None) -> FastAPI:
    """Build an independent application. Does not listen on a port."""
    config = config or load_config()
    configure_logging(config.log_level)

    app = FastAPI(title="Customer Support Tickets API", version="0.1.0")
    register_error_handlers(app)
    app.include_router(health.router)
    return app
