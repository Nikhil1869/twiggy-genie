import { useState } from "react";
import { Button } from "@base-ui/react/button";
import {
  ChevronRight,
  CircleUserRound,
  History,
  ShoppingBag,
  Utensils,
  X,
  ListChecks,
  MapPin,
} from "lucide-react";
import { Preferences, type Profile } from "./Preferences";
import type { Dish, Order, Payload } from "./Genie";

type Store = {
  id: string;
  name: string;
  cuisine: string;
  rating: number;
  min_price: number;
  fastest_eta: number;
  is_open: boolean;
};
type Patch = Partial<Profile> & { add?: string; remove?: string };
export type Panel =
  | { kind_name: "browse"; stores: Store[]; query: string }
  | { kind_name: "menu"; restaurant: Store; dishes: Dish[] }
  | { kind_name: "profile"; patch: Patch }
  | { kind_name: "history"; orders: Order[] }
  | { kind_name: "cancel"; order: Order }
  | { kind_name: "clear" | "logout" | "help" };

type Props = {
  profileForm: React.RefObject<HTMLFormElement | null>;
  panel: Panel;
  profile: Profile;
  close: () => void;
  save: (profile: Profile) => void;
  logout: () => void;
  send: (label: string, p: Payload) => void;
};

function proposed(current: Profile, patch: Patch) {
  const { add, remove, ...fields } = patch;
  const draft = { ...current, ...fields };
  if (draft.city !== current.city) {
    draft.address = "";
    draft.lat = null;
    draft.lng = null;
  }
  if (add) draft.allergens = [...new Set([...draft.allergens, add])];
  if (remove) draft.allergens = draft.allergens.filter((a) => a !== remove);
  return draft;
}

export function Actions({
  panel,
  profile,
  send,
  save,
  close,
  logout,
  profileForm,
}: Props) {
  const [query, setQuery] = useState(
    panel.kind_name === "browse" ? panel.query : "",
  );
  const [draft, setDraft] = useState(() =>
    panel.kind_name === "profile" ? proposed(profile, panel.patch) : profile,
  );
  const title = {
    browse: "Open restaurants",
    menu: "Menu",
    profile: "Your preferences",
    history: "Order history",
    clear: "Clear cart?",
    cancel: "Cancel this order?",
    logout: "Sign out?",
    help: "How can I help?",
  }[panel.kind_name];
  const browse = () => send("Show restaurants", { action: "browse" });
  const actionList = [
    { icon: Utensils, label: "Browse menus", action: "browse" },
    { icon: ShoppingBag, label: "Show my cart", action: "view" },
    { icon: ListChecks, label: "Review my order", action: "preview" },
    { icon: History, label: "My orders", action: "history" },
    { icon: MapPin, label: "Delivery address", action: "profile" },
    { icon: CircleUserRound, label: "My preferences", action: "profile" },
  ];
  return (
    <section className="card chatActions" aria-label={title}>
      <div className="split">
        <h2>{panel.kind_name === "menu" ? panel.restaurant.name : title}</h2>
        <Button onClick={close} aria-label="Close action">
          <X size={18} />
        </Button>
      </div>
      {panel.kind_name === "help" && (
        <>
          <div className="shortcuts">
            {actionList.map(({ icon: Icon, label, action }) => (
              <Button key={label} onClick={() => send(label, { action })}>
                <Icon size={17} />
                {label}
              </Button>
            ))}
          </div>
          <p>
            Try “Show me veg food under ₹300”, “Add the first one”, “Make it
            two” or “Remove D2114”. I’ll show you the total before ordering.
          </p>
          <p>
            Ask me to change your city, edit your diet, track or cancel an
            order, clear the cart or sign out. I’ll show you changes for review.
          </p>
        </>
      )}
      {panel.kind_name === "browse" && (
        <>
          <form
            className="search"
            onSubmit={(e) => {
              e.preventDefault();
              send(query.trim() ? "Find " + query : "Browse menus", {
                action: "browse",
                query: query.trim(),
              });
            }}
          >
            <input
              aria-label="Find food"
              maxLength={100}
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Dish, cuisine or restaurant"
            />
            <Button className="primary" type="submit">
              Search
            </Button>
          </form>
          <small>
            {panel.stores.length} open · {profile.city} · estimated times
          </small>
          <div className="actionList">
            {panel.stores.map((s) => (
              <Button
                key={s.id}
                className="actionRow"
                onClick={() =>
                  send("Menu · " + s.name, {
                    action: "menu",
                    restaurant_id: s.id,
                  })
                }
              >
                <div>
                  <strong>{s.name}</strong>
                  <p>
                    {s.id} · {s.cuisine} · ★ {s.rating}
                  </p>
                  <p>
                    From ₹{s.min_price} · {s.fastest_eta} min
                  </p>
                </div>
                <ChevronRight size={18} />
              </Button>
            ))}
          </div>
        </>
      )}
      {panel.kind_name === "menu" && (
        <>
          <Button className="link" onClick={browse}>
            ← All restaurants
          </Button>
          <input
            aria-label="Filter menu"
            placeholder="Find a dish in this menu"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
          <small>
            {panel.restaurant.id} ·{" "}
            {panel.restaurant.is_open
              ? "All dishes · check declared allergens"
              : "Closed"}
          </small>
          <div className="actionList">
            {panel.dishes
              .filter((d) =>
                (d.name + " " + d.id)
                  .toLowerCase()
                  .includes(query.trim().toLowerCase()),
              )
              .map((d) => (
                <div className="actionRow" key={d.id}>
                  <div>
                    <strong>
                      {d.name} · ₹{d.price}
                    </strong>
                    <p>
                      {d.id} · {d.veg_type} · Spice {d.spice_level}/5 · ~
                      {d.eta_minutes} min
                    </p>
                    <p>
                      Allergens · {d.allergens.join(", ") || "None declared"}
                    </p>
                  </div>
                  <Button
                    className="smallAdd"
                    data-dish={d.id}
                    disabled={!panel.restaurant.is_open}
                    aria-label={"Add to cart · " + d.id}
                    onClick={() =>
                      send("Add " + d.name, { action: "add", dish_id: d.id })
                    }
                  >
                    + Add
                  </Button>
                </div>
              ))}
          </div>
        </>
      )}
      {panel.kind_name === "profile" && (
        <form
          className="prefPanel"
          ref={profileForm}
          onSubmit={(e) => {
            e.preventDefault();
            save(draft);
          }}
        >
          <Preferences profile={draft} change={setDraft} />
          {draft.city !== profile.city && (
            <p className="why">
              Changing city clears the previous address. Remove items from the
              old city before ordering again.
            </p>
          )}
          <p>
            Use a sample address. Changes apply only after saving. Any cart will
            be checked again.
          </p>
          <div className="quick">
            <Button className="primary" type="submit">
              Save preferences
            </Button>
            <Button type="button" onClick={close}>
              Discard
            </Button>
          </div>
        </form>
      )}
      {panel.kind_name === "history" && (
        <div className="actionList">
          {panel.orders.length === 0 ? (
            <Button className="link" onClick={browse}>
              Browse menus
            </Button>
          ) : (
            panel.orders.map((o) => (
              <div className="actionRow" key={o.order_id}>
                <div>
                  <strong>
                    {o.items.map((i) => i.quantity + " × " + i.name).join(", ")}{" "}
                    · ₹{o.total}
                  </strong>
                  <p>
                    {o.status.toLowerCase().replaceAll("_", " ")} ·{" "}
                    {o.order_id.slice(0, 8)} ·{" "}
                    {new Date(o.placed_at).toLocaleDateString("en-IN")}
                  </p>
                  <div className="quick">
                    <Button
                      onClick={() =>
                        send("Track " + o.order_id.slice(0, 8), {
                          action: "track",
                          order_id: o.order_id,
                        })
                      }
                    >
                      Track order
                    </Button>
                    {o.cancellable && (
                      <Button
                        onClick={() =>
                          send("Review cancellation", {
                            action: "review_cancel",
                            order_id: o.order_id,
                          })
                        }
                      >
                        Cancel order
                      </Button>
                    )}
                  </div>
                </div>
              </div>
            ))
          )}
        </div>
      )}
      {panel.kind_name === "cancel" && (
        <>
          <p>
            {panel.order.items
              .map((i) => i.quantity + " × " + i.name)
              .join(", ")}{" "}
            · ₹{panel.order.total} · {panel.order.order_id.slice(0, 8)}
          </p>
          <div className="quick">
            <Button onClick={close}>Keep order</Button>
            <Button
              className="danger"
              onClick={() =>
                send("Confirm cancellation", {
                  action: "cancel",
                  order_id: panel.order.order_id,
                })
              }
            >
              Confirm cancellation
            </Button>
          </div>
        </>
      )}
      {panel.kind_name === "clear" && (
        <div className="quick">
          <Button onClick={close}>Keep cart</Button>
          <Button
            className="danger"
            onClick={() => send("Confirm clear cart", { action: "clear" })}
          >
            Confirm clear cart
          </Button>
        </div>
      )}
      {panel.kind_name === "logout" && (
        <div className="quick">
          <Button onClick={close}>Stay signed in</Button>
          <Button className="danger" onClick={logout}>
            Confirm sign out
          </Button>
        </div>
      )}
    </section>
  );
}
