import { Button } from "@base-ui/react/button";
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
export const empty = {
  city: cities[0],
  diet: "veg",
  allergens: [] as string[],
  budget: null as number | null,
  address: "",
  lat: null as number | null,
  lng: null as number | null,
  preferred_cuisine: null as string | null,
  preferred_spice: null as number | null,
};
export type Profile = typeof empty;
export async function request(path: string, method = "GET", data?: unknown) {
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
export function Preferences({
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
      <fieldset className="taste">
        <legend>Taste preferences</legend>
        <div className="pair">
          <label>
            Favourite cuisine
            <select
              value={p.preferred_cuisine ?? ""}
              onChange={(e) =>
                change({ ...p, preferred_cuisine: e.target.value || null })
              }
            >
              <option value="">No preference</option>
              {[
                "Biryani",
                "Chinese",
                "Desserts",
                "Healthy",
                "North Indian",
                "Seafood",
                "South Indian",
                "Street Food",
              ].map((c) => (
                <option key={c}>{c}</option>
              ))}
            </select>
          </label>
          <label>
            Preferred spice
            <select
              value={p.preferred_spice ?? ""}
              onChange={(e) =>
                change({
                  ...p,
                  preferred_spice:
                    e.target.value === "" ? null : Number(e.target.value),
                })
              }
            >
              <option value="">Any spice</option>
              {[0, 1, 2, 3, 4, 5].map((s) => (
                <option value={s} key={s}>
                  {s} / 5
                </option>
              ))}
            </select>
          </label>
        </div>
        <p>
          Ranks eligible dishes first. You can edit or clear these preferences
          anytime.
        </p>
      </fieldset>
    </>
  );
}
