from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Query
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from backend import auth, catalogue, genie
from backend.mcp_server import mcp, protected_mcp
from backend.schemas import Menu, Results


@asynccontextmanager
async def lifespan(app):
    async with mcp.session_manager.run():
        yield


app = FastAPI(lifespan=lifespan, redirect_slashes=False, docs_url=None, redoc_url=None)
app.include_router(auth.router)
app.include_router(genie.router)


@app.middleware("http")
async def no_cache(request, call_next):
    response = await call_next(request)
    response.headers["Cache-Control"] = "private, no-store"
    return response


@app.exception_handler(RequestValidationError)
async def invalid_request(request, exc):
    # Pydantic errors may otherwise echo passwords and personal input.
    return JSONResponse(
        {"detail": "Invalid request", "fields": [e["loc"] for e in exc.errors()]}, 422
    )


@app.exception_handler(SQLAlchemyError)
async def unavailable(request, exc):
    return JSONResponse({"detail": "Database temporarily unavailable"}, 503)


@app.get("/api/restaurants")
def restaurants(
    user: auth.CurrentUser,
    cuisine: str | None = None,
    veg: bool | None = None,
    max_price: float | None = Query(None, ge=0),
    min_rating: float | None = Query(None, ge=0, le=5),
    max_eta: int | None = Query(None, ge=0),
    query: str | None = None,
    open_only: bool = True,
) -> Results:
    return catalogue.search(
        user["profile"], cuisine, veg, max_price, min_rating, max_eta, query, open_only
    )


@app.get("/api/restaurants/{restaurant_id}/menu")
def menu(restaurant_id: str, user: auth.CurrentUser) -> Menu:
    try:
        return catalogue.menu(user["profile"], restaurant_id)
    except ValueError as exc:
        raise HTTPException(404, str(exc)) from None


# The SDK owns /mcp. This must follow the API routes.
app.mount("/", protected_mcp)
