from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import DataError

from . import (
    account,
    cart,
    catalogue,
    genie,
    groups,
    identity,
    mcp_server,
    oauth,
    orders,
    preferences,
    push,
    review,
)
from .hosting import ReleaseConnections, RewriteQuery
from .operations import Diagnostics

app = FastAPI(title="Twiggy Genie", version="1.0.0", lifespan=mcp_server.lifespan)
app.add_middleware(RewriteQuery)
app.add_middleware(Diagnostics)
app.add_middleware(ReleaseConnections)
app.include_router(identity.router)
app.include_router(account.router)
app.include_router(oauth.router)
app.include_router(push.router)


app.include_router(catalogue.router)
app.include_router(cart.router)
app.include_router(review.router)
app.include_router(orders.router)
app.include_router(genie.router)
app.include_router(preferences.router)
app.include_router(groups.router)
app.router.routes.append(mcp_server.route)


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


# FastAPI's default validation errors can include the submitted password.


@app.exception_handler(RequestValidationError)
async def invalid_request(request, exc):
    return JSONResponse(
        status_code=422,
        content={
            "detail": "Check the submitted fields",
            "fields": [error["loc"] for error in exc.errors()],
        },
    )


@app.get("/api/tools")
def tool_reference():
    """Public schema reference. Execution still requires bearer authentication."""
    return [
        tool.model_dump(mode="json", exclude_none=True) for tool in mcp_server.schemas()
    ]


@app.exception_handler(DataError)
async def unstorable(request, exc):
    """Text the database cannot hold, such as a NUL character, is bad input."""
    return JSONResponse(
        status_code=422, content={"detail": "Check the submitted fields"}
    )


@app.exception_handler(Exception)
async def unavailable(request, exc):
    # Keep unexpected diagnostics in server logs, outside the browser response.
    return JSONResponse(
        status_code=500,
        content={"detail": "Unable to complete the request."},
        headers={"Cache-Control": "no-store"},
    )
