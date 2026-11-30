"""Application factory."""

from fastapi import FastAPI

from ticket_system.config import Config, load_config
from ticket_system.errors import register_error_handlers
from ticket_system.limits import BodyLimitMiddleware
from ticket_system.logs import configure_logging
from ticket_system.openapi import use_error_contract
from ticket_system.routes import health, imports, tickets, ui
from ticket_system.services.importer import ImportService
from ticket_system.services.tickets import Clock, TicketService, utc_now
from ticket_system.store import TicketStore


def create_app(config: Config | None = None, clock: Clock = utc_now) -> FastAPI:
    """Build an independent application with its own store. Does not listen on a port."""
    config = config or load_config()
    configure_logging(config.log_level)

    # No redirects: /tickets/ is an unknown route, not the list (FR-9.2).
    app = FastAPI(title="Customer Support Tickets API", version="0.1.0", redirect_slashes=False)
    app.state.tickets = TicketService(TicketStore(), clock)
    app.state.importer = ImportService(app.state.tickets)
    app.add_middleware(BodyLimitMiddleware)
    register_error_handlers(app)
    use_error_contract(app)
    app.include_router(health.router)
    app.include_router(imports.router)
    app.include_router(tickets.router)
    # Without a build the API still works.
    if config.frontend_dist and (config.frontend_dist / "index.html").is_file():
        app.include_router(ui.create_router(config.frontend_dist))
    return app
