from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


CITIES = ("Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune")
Cuisine = Literal[
    "South Indian",
    "North Indian",
    "Chinese",
    "Healthy",
    "Street Food",
    "Biryani",
    "Desserts",
    "Seafood",
]
ALLERGENS = {"peanut", "tree_nut", "gluten", "egg", "soy", "shellfish", "dairy"}
ALIASES = {
    "peanuts": "peanut",
    "moongfali": "peanut",
    "groundnut": "peanut",
    "groundnuts": "peanut",
    "tree_nuts": "tree_nut",
    "milk": "dairy",
    "eggs": "egg",
    "soya": "soy",
}


class Profile(Input):
    city: str
    diet: Literal["veg", "jain", "eggetarian", "nonveg"]
    allergens: list[Annotated[str, Field(max_length=50)]] = Field(max_length=32)
    budget: float | None = Field(default=None, ge=0, le=10000000, strict=True)
    address: str = Field(default="", max_length=300)
    preferred_cuisine: Cuisine | None = None
    preferred_spice: int | None = Field(default=None, strict=True, ge=0, le=5)
    lat: float | None = Field(default=None, ge=-90, le=90)
    lng: float | None = Field(default=None, ge=-180, le=180)

    @field_validator("city")
    @classmethod
    def known_city(cls, v):
        city = v.strip().title()
        if city not in CITIES:
            raise ValueError("Choose a supported city")
        return city

    @field_validator("allergens")
    @classmethod
    def canonical(cls, values):
        keys = {a.strip().lower().replace(" ", "_").replace("-", "_") for a in values}
        normalized = {ALIASES.get(k, k) for k in keys}
        if normalized - ALLERGENS:
            raise ValueError("Unknown allergen. Select a declared category.")
        return sorted(normalized)

    @model_validator(mode="after")
    def coordinates(self):
        if (self.lat is None) != (self.lng is None):
            raise ValueError("Both coordinates are required together")
        return self


class Credentials(Input):
    email: str = Field(
        min_length=3, max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
    )
    password: str = Field(min_length=10, max_length=128)


class Signup(Credentials):
    profile: Profile


class Dish(BaseModel):
    id: str
    restaurant_id: str
    name: str
    price: int
    rating: float
    veg_type: str
    jain_friendly: bool
    spice_level: int
    allergens: list[str]
    prep_minutes: int
    travel_minutes: int
    eta_minutes: int


class Restaurant(BaseModel):
    id: str
    name: str
    city: str
    cuisine: str
    rating: float
    is_open: bool
    price_band: int
    open_hours: str
    travel_minutes: int
    min_price: int | None
    fastest_eta: int | None
    matches: int


class Results(BaseModel):
    restaurants: list[Restaurant]
    location_basis: Literal["city_mean", "coordinates"]


class Menu(BaseModel):
    restaurant: Restaurant
    dishes: list[Dish]
    location_basis: Literal["city_mean", "coordinates"]


class Limits(Input):
    diet: Literal["veg", "jain", "eggetarian", "nonveg"] | None = None
    allergens: list[str] = Field(default_factory=list, max_length=20)
    budget: float | None = Field(default=None, ge=0, le=10000000)
    exclusive: bool = False
    max_eta: int | None = Field(default=None, ge=1, le=1440)

    @field_validator("allergens")
    @classmethod
    def clean(cls, v):
        return Profile.canonical(v)


class Line(Dish):
    quantity: int
    subtotal: int
    restaurant_name: str


class Cart(BaseModel):
    revision: int
    items: list[Line]
    total: int
    budget: float | None
    exclusive: bool
    diet: str
    max_eta: int | None
    eta_minutes: int
    location_basis: str
    issue: str | None = None


class CartResult(BaseModel):
    ok: bool
    message: str
    cart: Cart
    code: str = "ok"


class Preview(CartResult):
    confirmation_id: str | None = None
    expires_at: str | None = None
    requires_extra_confirmation: bool = False
    changes: list[str] = Field(default_factory=list)


class Order(BaseModel):
    order_id: str
    status: Literal[
        "PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED", "CANCELLED"
    ]
    placed_at: str
    total: int
    items: list[Line]
    eta_minutes: int
    cancellable: bool


class OrderResult(BaseModel):
    ok: bool
    message: str
    code: str = "ok"
    order: Order | None = None
    order_id: str | None = None
    status: str | None = None
    second_confirmation_id: str | None = None
    requires_extra_confirmation: bool = False


class Suggestion(Dish):
    restaurant_name: str
    reason: str | None = None


class Matches(Results):
    suggestions: list[Suggestion]
    excluded: Suggestion | None = None
