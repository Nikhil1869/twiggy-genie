import { useState, useEffect, type FormEvent } from "react";
import { createRoot } from "react-dom/client";
import { Button } from "@base-ui/react/button";
import {
  ArrowRight,
  ArrowLeft,
  ChefHat,
  Clock3,
  LogOut,
  MapPin,
  Search,
  Star,
  UserRound,
  Utensils,
  Leaf,
} from "lucide-react";
import "./style.css";
import { Genie } from "./Genie";

const cities = ["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune"];
const allergies = [
  "peanut",
  "tree_nut",
  "gluten",
  "dairy",
  "egg",
  "soy",
  "shellfish",
];
const empty = {
  city: cities[0],
  diet: "veg",
  allergens: [] as string[],
  budget: null as number | null,
  address: "",
  lat: null as number | null,
  lng: null as number | null,
};
type Profile = typeof empty;
type Restaurant = {
  id: string;
  name: string;
  cuisine: string;
  rating: number;
  min_price: number;
  fastest_eta: number;
};
type Dish = {
  id: string;
  name: string;
  price: number;
  veg_type: string;
  allergens: string[];
  eta_minutes: number;
  spice_level: number;
};
type Menu = { restaurant: Restaurant; dishes: Dish[] };
async function request(path: string, method = "GET", data?: unknown) {
  const res = await fetch("/api/" + path, {
    method,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });
  if (!res.ok) {
    const reason = await res.json().catch(() => ({}));
    throw new Error(reason.detail || "Unable to reach Twiggy. Try again.");
  }
  return res.json();
}
function Preferences({
  profile: p,
  change,
}: {
  profile: Profile;
  change: (p: Profile) => void;
}) {
  return (
    <>
      <div className="pair">
        <label>
          City
          <select
            value={p.city}
            onChange={(e) =>
              change({
                ...p,
                city: e.target.value,
                address: "",
                lat: null,
                lng: null,
              })
            }
          >
            {cities.map((city) => (
              <option key={city}>{city}</option>
            ))}
          </select>
        </label>
        <label>
          Diet
          <select
            value={p.diet}
            onChange={(e) => change({ ...p, diet: e.target.value })}
          >
            {["veg", "jain", "eggetarian", "nonveg"].map((v) => (
              <option key={v} value={v}>
                {
                  {
                    veg: "Vegetarian",
                    nonveg: "Non-vegetarian",
                    jain: "Jain",
                    eggetarian: "Eggetarian",
                  }[v]
                }
              </option>
            ))}
          </select>
        </label>
      </div>
      <label>
        Address (optional)
        <input
          value={p.address}
          maxLength={300}
          onChange={(e) =>
            change({ ...p, address: e.target.value, lat: null, lng: null })
          }
          placeholder="Use a sample address"
        />
      </label>
      <label>
        Default budget (₹)
        <input
          type="number"
          min="0"
          max="10000000"
          step="0.01"
          placeholder="Optional"
          value={p.budget ?? ""}
          onChange={(e) =>
            change({
              ...p,
              budget: e.target.value === "" ? null : Number(e.target.value),
            })
          }
        />
      </label>
      <fieldset>
        <legend>Allergens to avoid</legend>
        <div className="chips">
          {allergies.map((a) => (
            <Button
              key={a}
              type="button"
              aria-pressed={p.allergens.includes(a)}
              onClick={() =>
                change({
                  ...p,
                  allergens: p.allergens.includes(a)
                    ? p.allergens.filter((x) => x !== a)
                    : [...p.allergens, a],
                })
              }
            >
              {a.replace("_", " ")}
            </Button>
          ))}
        </div>
      </fieldset>
    </>
  );
}

function App() {
  const [page, setPage] = useState<
    "loading" | "login" | "signup" | "browse" | "profile" | "genie"
  >("loading");
  const [user, setUser] = useState<Profile>(empty);
  const [draft, setDraft] = useState<Profile>(empty);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [query, setQuery] = useState("");
  const [stores, setStores] = useState<Restaurant[]>([]);
  const [menu, setMenu] = useState<Menu | null>(null);
  const [picked, setPicked] = useState<string | null>(null);
  function reset() {
    setStores([]);
    setQuery("");
    setMenu(null);
    setError("");
  }
  async function browse(p: Profile) {
    reset();
    setUser(p);
    setPage("genie");
    setPicked(null);
  }
  async function catalogue() {
    reset();
    setPage("browse");
    const response = await request("restaurants");
    setStores(response.restaurants);
  }
  async function run(action: () => Promise<void>) {
    setBusy(true);
    setError("");
    try {
      await action();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  useEffect(() => {
    void run(async () => {
      try {
        const p = await request("profile");
        await browse(p);
      } catch (e) {
        setPage("login");
        if ((e as Error).message !== "Sign in required") throw e;
      }
    });
  }, []);
  function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const fields = new FormData(e.currentTarget);
    void run(async () => {
      if (page === "browse") {
        const response = await request(
          "restaurants?query=" + encodeURIComponent(query),
        );
        setStores(response.restaurants);
        return;
      }
      if (page === "profile") {
        await browse(await request("profile", "PUT", draft));
        return;
      }
      await request(page, "POST", {
        email: fields.get("email"),
        password: fields.get("password"),
        profile: page === "signup" ? draft : undefined,
      });
      await browse(await request("profile"));
    });
  }
  const signedIn = page === "browse" || page === "profile" || page === "genie";
  return (
    <>
      <header>
        <div className="wrap top">
          <div className="brand">
            <ChefHat size={32} /> Twiggy <i>Genie</i>
          </div>
          {signedIn && (
            <nav>
              <span>
                <MapPin size={16} />
                {user.city}
              </span>
              <Button
                disabled={busy}
                onClick={() => {
                  setPicked(null);
                  if (page === "genie") void run(catalogue);
                  else setPage("genie");
                }}
              >
                {page === "genie" ? "Menu" : "Genie"}
              </Button>
              <Button
                disabled={busy}
                onClick={() => {
                  setError("");
                  setDraft(user);
                  setPage("profile");
                }}
              >
                <UserRound size={16} /> Profile
              </Button>
              <Button
                aria-label="Log out"
                disabled={busy}
                onClick={() =>
                  run(async () => {
                    await request("logout", "POST");
                    reset();
                    setUser(empty);
                    setDraft(empty);
                    setPage("login");
                  })
                }
              >
                <LogOut size={17} />
              </Button>
            </nav>
          )}
        </div>
      </header>
      {page === "loading" ? (
        <main className="wrap">Opening Twiggy…</main>
      ) : page === "genie" ? (
        <Genie
          picked={picked}
          clear={() => setPicked(null)}
          city={user.city}
          menu={() => run(catalogue)}
        />
      ) : page !== "browse" ? (
        <main className="wrap enter">
          <section className="hero">
            <div className="kicker">
              <Utensils size={17} />{" "}
              {page === "profile" ? "Your preferences" : "A taste of your city"}
            </div>
            <h1>
              {page === "profile" ? "Make it" : "What’s for"}
              <br />
              <em>{page === "profile" ? "yours." : "dinner?"}</em>
            </h1>
            <p>
              {page === "profile"
                ? "Update the details that guide your search."
                : "Explore neighbourhood menus, check prices and compare delivery estimates."}
            </p>
            <div className="stats">
              <div>
                <b>6</b>cities
              </div>
              <div>
                <b>120</b>restaurants
              </div>
              <div>
                <b>3,000</b>dishes
              </div>
            </div>
          </section>
          <form className="card auth" key={page} onSubmit={submit}>
            <h2>
              {page === "login"
                ? "Welcome back"
                : page === "signup"
                  ? "Create your account"
                  : "Edit profile"}
            </h2>
            {page !== "profile" && (
              <>
                <label>
                  Email
                  <input
                    type="email"
                    name="email"
                    required
                    autoComplete="email"
                    placeholder="name@example.com"
                  />
                </label>
                <label>
                  Password
                  <input
                    type="password"
                    name="password"
                    required
                    autoComplete={
                      page === "login" ? "current-password" : "new-password"
                    }
                    minLength={10}
                    maxLength={128}
                    placeholder="At least 10 characters"
                  />
                </label>
              </>
            )}
            {page !== "login" && (
              <Preferences profile={draft} change={setDraft} />
            )}
            {error && <p role="alert">{error}</p>}
            <Button className="primary" type="submit" disabled={busy}>
              {busy
                ? "Working…"
                : page === "login"
                  ? "Sign in"
                  : page === "signup"
                    ? "Create account"
                    : "Save preferences"}{" "}
              <ArrowRight size={18} />
            </Button>
            <Button
              className="link"
              type="button"
              disabled={busy}
              onClick={() => {
                setError("");
                setPage(
                  page === "login"
                    ? "signup"
                    : page === "signup"
                      ? "login"
                      : "genie",
                );
              }}
            >
              {page === "login"
                ? "New here? Create an account"
                : page === "signup"
                  ? "Already registered? Sign in"
                  : "Cancel"}
            </Button>
          </form>
        </main>
      ) : (
        <main className="wrap catalogue">
          {menu ? (
            <>
              <Button className="link" onClick={() => setMenu(null)}>
                <ArrowLeft size={18} /> All results
              </Button>
              <h1>{menu.restaurant.name}</h1>
              <p>
                Full menu · Check declared allergens before choosing.
                Cross-contact information is unavailable.
              </p>
              <div className="gridlist">
                {menu.dishes.map((d) => (
                  <article key={d.id} className="card">
                    <small>
                      {d.id} · {d.veg_type} · Spice {d.spice_level}/5
                    </small>
                    <h3>{d.name}</h3>
                    <p>
                      Allergens · {d.allergens.join(", ") || "None declared"}
                    </p>
                    <div className="meta">
                      <b>₹{d.price}</b>
                      <span>
                        <Clock3 size={16} />
                        {d.eta_minutes} min
                      </span>
                    </div>
                    <Button
                      className="link addDish"
                      onClick={() => {
                        setPicked(d.id);
                        setPage("genie");
                      }}
                    >
                      Add to cart · {d.id}
                    </Button>
                  </article>
                ))}
              </div>
            </>
          ) : (
            <>
              <div className="kicker">
                <Leaf size={17} /> Open restaurants
              </div>
              <h1>
                Explore <em>{user.city}</em>
              </h1>
              <form className="search" onSubmit={submit}>
                <input
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                  aria-label="Find food"
                  placeholder="Dish, cuisine or restaurant"
                />
                <Button type="submit" className="primary" disabled={busy}>
                  <Search size={18} /> Search
                </Button>
              </form>
              {error && <p role="alert">{error}</p>}
              {busy ? (
                <p role="status">Checking menus…</p>
              ) : !stores.length ? (
                <p>No matches. Try another dish or clear your search.</p>
              ) : (
                <div className="gridlist">
                  {stores.map((r) => (
                    <Button
                      className="card store"
                      key={r.id}
                      disabled={busy}
                      onClick={() =>
                        run(async () =>
                          setMenu(
                            await request("restaurants/" + r.id + "/menu"),
                          ),
                        )
                      }
                    >
                      <small>
                        {r.cuisine} · {r.id}
                      </small>
                      <h3>{r.name}</h3>
                      <div className="meta">
                        <span>
                          <Star size={15} />
                          {r.rating}
                        </span>
                        <span>
                          <Clock3 size={15} />
                          From {r.fastest_eta} min
                        </span>
                        <b>From ₹{r.min_price}</b>
                      </div>
                    </Button>
                  ))}
                </div>
              )}
            </>
          )}
          <p className="foot">
            Estimated times use{" "}
            {user.lat === null
              ? "the city’s average restaurant location"
              : "provided coordinates"}{" "}
            and travel at 20 km/h. This is a simulated catalogue.
          </p>
        </main>
      )}
    </>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
