from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


CITIES = ("Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune")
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
