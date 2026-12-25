import os
from contextvars import ContextVar
from typing import Annotated, Literal

from mcp.server import MCPServer
from mcp.server.transport_security import TransportSecuritySettings
from pydantic import Field
from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import JSONResponse

from backend import auth, catalogue, commerce, orders
from backend.schemas import CartResult, Limits, Matches, Menu, OrderResult, Preview

mcp = MCPServer("Twiggy Genie")
identity = ContextVar("authenticated_user")


@mcp.tool()
def search_restaurants(
    cuisine: str | None = None,
    veg: bool | None = None,
    max_price: Annotated[float, Field(ge=0)] | None = None,
    min_rating: Annotated[float, Field(ge=0, le=5)] | None = None,
    max_eta: Annotated[int, Field(ge=0)] | None = None,
    query: str | None = None,
    open_only: bool = True,
    constraints: Limits | None = None,
    min_spice: Annotated[int, Field(ge=0, le=5)] | None = None,
    max_spice: Annotated[int, Field(ge=0, le=5)] | None = None,
    restaurant_id: str | None = None,
    quantity: Annotated[int, Field(ge=1, le=100)] = 1,
) -> Matches:
    """Search the user's city. Price in rupees per dish, ETA in minutes, rating by restaurant."""
    return catalogue.search(
        identity.get()["profile"],
        cuisine,
        veg,
        max_price,
        min_rating,
        max_eta,
        query,
        open_only,
        identity.get(),
        constraints,
        min_spice,
        max_spice,
        restaurant_id,
        quantity,
    )


@mcp.tool()
def get_menu(restaurant_id: str) -> Menu:
    """Read all dish variants and declared allergens at a restaurant in your city."""
    return catalogue.menu(identity.get()["profile"], restaurant_id)


@mcp.tool()
def add_to_cart(
    dish_id: str,
    quantity: Annotated[int, Field(ge=1, le=100, strict=True)] = 1,
    operation: Literal["add", "set", "remove", "replace", "clear"] = "add",
    replace_dish_id: str | None = None,
    expected_revision: int | None = None,
    constraints: Limits | None = None,
    request_id: Annotated[str, Field(max_length=100)] | None = None,
    expected_version: int | None = None,
) -> CartResult:
    """Add, set, remove or replace a dish, preserving quantity on swaps. For clear, supply a current dish_id and expected_revision after user review."""
    return commerce.edit(
        identity.get()["id"],
        dish_id,
        quantity,
        operation,
        replace_dish_id,
        expected_revision,
        constraints,
        request_id,
        expected_version,
    )


@mcp.tool()
def view_cart() -> CartResult:
    """Return the authenticated user's current cart, total and revision."""
    return commerce.view(identity.get()["id"])


@mcp.tool()
def preview_order(
    expected_revision: int | None = None, expected_version: int | None = None
) -> Preview:
    """Validate and preview the exact cart. Show it to the user and obtain fresh consent."""
    return commerce.preview(identity.get()["id"], expected_revision, expected_version)


@mcp.tool()
def place_order(
    confirmation_id: str, second_confirmation_id: str | None = None
) -> OrderResult:
    """Call only after explicit consent to this preview. Above ₹2000 ask again before sending both IDs."""
    return orders.place(identity.get()["id"], confirmation_id, second_confirmation_id)


@mcp.tool()
def track_order(order_id: str) -> OrderResult:
    """Read an owned simulated delivery."""
    return orders.track(identity.get()["id"], order_id)


@mcp.tool()
def cancel_order(order_id: str) -> OrderResult:
    """Cancel an owned order before delivery, permanently."""
    return orders.track(identity.get()["id"], order_id, cancel=True)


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
    token = identity.set(user)
    try:
        await transport(scope, receive, send)
    finally:
        identity.reset(token)
