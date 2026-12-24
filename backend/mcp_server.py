import os
from contextvars import ContextVar
from typing import Annotated

from mcp.server import MCPServer
from mcp.server.transport_security import TransportSecuritySettings
from pydantic import Field
from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import JSONResponse

from backend import auth, catalogue
from backend.schemas import Menu, Results

mcp = MCPServer("Twiggy Genie")
profile = ContextVar("authenticated_profile")


@mcp.tool()
def search_restaurants(
    cuisine: str | None = None,
    veg: bool | None = None,
    max_price: Annotated[float, Field(ge=0)] | None = None,
    min_rating: Annotated[float, Field(ge=0, le=5)] | None = None,
    max_eta: Annotated[int, Field(ge=0)] | None = None,
    query: str | None = None,
    open_only: bool = True,
) -> Results:
    """Search the user's city. Price in rupees per dish, ETA in minutes, rating by restaurant."""
    return catalogue.search(
        profile.get(), cuisine, veg, max_price, min_rating, max_eta, query, open_only
    )


@mcp.tool()
def get_menu(restaurant_id: str) -> Menu:
    """Read all dish variants and declared allergens at a restaurant in your city."""
    return catalogue.menu(profile.get(), restaurant_id)


public_hosts = [
    os.environ[k]
    for k in ("VERCEL_URL", "VERCEL_PROJECT_PRODUCTION_URL", "PUBLIC_HOST")
    if os.environ.get(k)
]
hosts = (
    public_hosts
    if os.getenv("VERCEL")
    else public_hosts + ["127.0.0.1:*", "localhost:*", "testserver"]
)
origins = ["https://" + h for h in public_hosts]
if not os.getenv("VERCEL"):
    origins.extend(["http://127.0.0.1:*", "http://localhost:*"])

transport = mcp.streamable_http_app(
    stateless_http=True,
    json_response=True,
    max_request_body_size=65536,
    transport_security=TransportSecuritySettings(
        allowed_hosts=hosts, allowed_origins=origins
    ),
)


async def protected_mcp(scope, receive, send):
    """Mounting bypasses FastAPI dependencies. Require a bearer on every HTTP request."""
    if scope["type"] != "http":
        return await transport(scope, receive, send)
    request = Request(scope)
    if request.url.path != "/mcp":
        return await JSONResponse({"detail": "Not found"}, 404)(scope, receive, send)
    user = await run_in_threadpool(auth.lookup, auth.bearer(request))
    if user is None:
        return await JSONResponse(
            {"detail": "Bearer token required"},
            401,
            headers={"WWW-Authenticate": "Bearer"},
        )(scope, receive, send)
    token = profile.set(user["profile"])
    try:
        await transport(scope, receive, send)
    finally:
        profile.reset(token)
