import { useState, useEffect, useRef } from "react";
import { Button } from "@base-ui/react/button";
import { Dialog } from "@base-ui/react/dialog";
import { Collapsible } from "@base-ui/react/collapsible";
import {
  ShieldCheck,
  SlidersHorizontal,
  ChevronDown,
  Wallet,
  Flame,
  ArrowUp,
  MapPin,
  LogOut,
  UserRound,
  LayoutGrid,
  ShoppingBag,
  Clock3,
  ChefHat,
  History,
  Minus,
  Plus,
  X,
  Trash2,
  CheckCircle2,
  Utensils,
  Star,
} from "lucide-react";
import "./genie.css";
import { Actions, type Panel } from "./Actions";
import { request, type Profile } from "./Preferences";

const photos = [
  ["Dosa", "dosa"],
  ["Kadai Paneer", "paneer"],
  ["Vada Pav", "vada-pav"],
  ["Chole Bhature", "chole"],
];
function Photo({ name }: { name: string }) {
  const photo = photos.find(([family]) =>
    name.toLowerCase().includes(family.toLowerCase()),
  );
  if (!photo) return null;
  return (
    <img
      className="dishPhoto"
      loading="lazy"
      alt={photo[0] + ", illustrative photo"}
      src={"/food/" + photo[1] + ".jpg"}
    />
  );
}

export type Dish = {
  id: string;
  name: string;
  price: number;
  restaurant_name: string;
  restaurant_id: string;
  allergens: string[];
  rating: number;
  prep_minutes: number;
  travel_minutes: number;
  eta_minutes: number;
  spice_level: number;
  veg_type: string;
  reason?: string;
};
type Line = Dish & { quantity: number; subtotal: number };
type Cart = {
  revision: number;
  items: Line[];
  total: number;
  budget: number | null;
  exclusive: boolean;
  issue: string | null;
  diet: string;
  location_basis: string;
  eta_minutes: number;
};
type State = {
  profile_revision: number;
  version: number;
  cart: Cart;
  chat_enabled: boolean;
  choices: Dish[];
  choice_quantity: number;
  avoiding: string[];
  excluded: Dish | null;
  latest: string | null;
  preview: null | {
    expires: string;
    changes: string[];
    second: boolean;
    high: boolean;
  };
};
export type Order = {
  order_id: string;
  items: Line[];
  total: number;
  status: string;
  cancellable: boolean;
  placed_at: string;
};
type Trace = { name: string; status: string; message?: string; ms?: number };
type Entry = {
  question: string;
  answer: string;
  greeting?: boolean;
  chat?: boolean;
  trace: Trace[];
  language?: string;
};
export type Payload = {
  action?: string;
  restaurant_id?: string;
  query?: string;
  text?: string;
  quantity?: number;
  dish_id?: string;
  order_id?: string;
};
const stages = [
  "PLACED",
  "ACCEPTED",
  "PREPARING",
  "OUT_FOR_DELIVERY",
  "DELIVERED",
];
const display = (s: string) => s.toLowerCase().replaceAll("_", " ");
async function load<T>(path: string): Promise<T> {
  const res = await fetch("/api/" + path, { cache: "no-store" });
  if (!res.ok)
    throw Error(
      res.status === 401
        ? "Session expired. Sign in again."
        : "Unable to refresh. Check your connection.",
    );
  return res.json();
}
function Bag({
  cart,
  busy,
  send,
  menu,
}: {
  cart: Cart;
  busy: boolean;
  send: (label: string, p: Payload) => void;
  menu: () => void;
}) {
  return (
    <div className="bag">
      <h2>
        <ShoppingBag size={20} /> Your cart
      </h2>
      {!cart.items.length ? (
        <div className="emptyCart">
          <Utensils size={28} />
          <p>Pick a dish to get started.</p>
          <Button className="link" onClick={menu}>
            Browse menus
          </Button>
        </div>
      ) : (
        cart.items.map((i) => (
          <div className="line" key={i.id}>
            <strong>{i.name}</strong>
            <p>
              {i.id} · ₹{i.price} each
            </p>
            <div className="split">
              <div className="quantity">
                <Button
                  aria-label={"Decrease " + i.id}
                  disabled={busy || i.quantity <= 1}
                  onClick={() =>
                    send("One less " + i.name, {
                      action: "set",
                      dish_id: i.id,
                      quantity: i.quantity - 1,
                    })
                  }
                >
                  <Minus size={15} />
                </Button>
                {i.quantity}
                <Button
                  aria-label={"Increase " + i.id}
                  disabled={busy || i.quantity >= 100}
                  onClick={() =>
                    send("One more " + i.name, {
                      action: "set",
                      dish_id: i.id,
                      quantity: i.quantity + 1,
                    })
                  }
                >
                  <Plus size={15} />
                </Button>
                <Button
                  aria-label={"Remove " + i.id}
                  disabled={busy}
                  onClick={() =>
                    send("Remove " + i.name, {
                      action: "remove",
                      dish_id: i.id,
                    })
                  }
                >
                  <Trash2 size={16} />
                </Button>
              </div>
              <b>₹{i.subtotal}</b>
            </div>
          </div>
        ))
      )}
      <div className="split charge">
        Total <b>₹{cart.total}</b>
      </div>
      <div className="split">
        Budget{" "}
        <b>
          {cart.budget === null
            ? "No cap"
            : (cart.exclusive ? "Under " : "Up to ") + "₹" + cart.budget}
        </b>
      </div>
      {cart.items.length > 0 && (
        <div className="quick bagActions">
          <Button
            disabled={busy}
            onClick={() => send("Review my order", { action: "preview" })}
          >
            Review order
          </Button>
          <Button
            disabled={busy}
            onClick={() => send("Clear my cart", { action: "review_clear" })}
          >
            Clear cart
          </Button>
        </div>
      )}
      {cart.issue && <p role="alert">{cart.issue}</p>}
    </div>
  );
}
function OrderCard({
  order,
  cancel,
  busy,
}: {
  order: Order;
  cancel: () => void;
  busy: boolean;
}) {
  return (
    <article className="card timeline">
      <small>Simulated delivery · {order.order_id.slice(0, 8)}</small>
      <h3>
        {order.items.map((i) => i.quantity + " × " + i.name).join(", ")} · ₹
        {order.total}
      </h3>
      {order.status === "CANCELLED" ? (
        <strong>Cancelled</strong>
      ) : (
        <ol>
          {stages.map((s, n) => (
            <li
              key={s}
              className={n <= stages.indexOf(order.status) ? "reached" : ""}
              aria-current={s === order.status ? "step" : undefined}
            >
              <CheckCircle2 size={15} />
              {display(s)}
            </li>
          ))}
        </ol>
      )}
      {order.cancellable && (
        <Button disabled={busy} onClick={cancel} className="link cancel">
          Cancel order
        </Button>
      )}
    </article>
  );
}
export function Genie({
  profile,
  onProfile,
  onLogout,
}: {
  profile: Profile;
  onProfile: (p: Profile) => void;
  onLogout: () => void;
}) {
  const city = profile.city;
  const [panel, setPanel] = useState<Panel | null>(null);
  const [showTracked, setShowTracked] = useState(false);
  const activePanel = useRef<HTMLDivElement>(null);
  const profileForm = useRef<HTMLFormElement>(null);
  const [ws, setWs] = useState<State | null>(null);
  const [rows, setRows] = useState<Entry[]>([]);
  const [input, setInput] = useState("");

  const [order, setOrder] = useState<Order | null>(null);
  const [error, setError] = useState("");
  const [tracking, setTracking] = useState("");
  const [busy, setBusy] = useState(false);
  const [sheet, setSheet] = useState(false);
  const [expired, setExpired] = useState(false);
  const lock = useRef(false),
    conversationReply = useRef<HTMLParagraphElement>(null),
    end = useRef<HTMLDivElement>(null);
  const update = (s: State) =>
    setWs((old) => (old && old.version > s.version ? old : s));
  async function refresh() {
    try {
      const s = await load<State>("workspace");
      update(s);
      setError("");
      if (s.latest) {
        const past = await load<Order[]>("orders");
        setOrder(past.find((o) => o.order_id === s.latest) ?? null);
      }
      return s;
    } catch (e) {
      setError((e as Error).message);
    }
  }
  useEffect(() => {
    void refresh();
  }, []);
  useEffect(() => {
    const until = ws?.preview?.expires;
    setExpired(false);
    if (!until) return;
    const id = setTimeout(
      () => setExpired(true),
      Math.max(0, Date.parse(until) - Date.now()),
    );
    return () => clearTimeout(id);
  }, [ws?.preview?.expires]);
  useEffect(() => {
    if (!order?.cancellable) {
      setTracking("");
      return;
    }
    const source = new EventSource("/api/orders/" + order.order_id + "/events");
    source.onopen = () => setTracking("");
    source.onerror = () => setTracking("Reconnecting to tracking…");
    source.onmessage = (e) => {
      const ev = JSON.parse(e.data);
      if (ev.type === "order")
        setOrder((old) =>
          old?.cancellable && old.order_id === ev.order.order_id
            ? ev.order
            : old,
        );
      if (ev.type === "error") setTracking(ev.message);
    };
    return () => source.close();
  }, [order?.order_id, order?.cancellable]);
  useEffect(() => {
    if (panel && !busy) {
      activePanel.current?.scrollIntoView({ block: "start" });
      return;
    }
    if (rows.at(-1)?.greeting || rows.at(-1)?.chat) {
      conversationReply.current?.scrollIntoView({ block: "nearest" });
      return;
    }
    if (rows.length || ws?.preview)
      end.current?.scrollIntoView({ block: "end" });
  }, [rows, order?.order_id, busy, ws?.preview, panel]);
  function change(fn: (row: Entry) => Entry) {
    setRows((old) => [...old.slice(0, -1), fn(old[old.length - 1])]);
  }
  async function send(label: string, p: Payload = {}, state = ws) {
    if (!state || lock.current) return;
    if (!p.action && panel) {
      const cmd = label
        .toLowerCase()
        .trim()
        .replace(/[.!]+$/, "");
      const pick = cmd.match(
        /^(?:add|order|pick|choose|i'll take) (?:the )?(?:option )?(first|second|third|1|2|3)(?: option| dish| one)?(?: to (?:my )?cart)?$/,
      );
      if (panel.kind_name === "menu" && pick) {
        const index =
          ["first", "second", "third", "1", "2", "3"].indexOf(pick[1]) % 3;
        // Follow the actual filtered menu order shown to the customer.
        const dish =
          activePanel.current?.querySelectorAll<HTMLElement>("[data-dish]")[
            index
          ]?.dataset.dish;
        if (!dish) {
          setInput("");
          note(
            label,
            "I can’t see that option in this menu. Please choose a visible dish.",
          );
          return;
        }
        p = { action: "add", dish_id: dish };
      }
      if (
        panel.kind_name === "profile" &&
        ["save preferences", "save profile", "save changes"].includes(cmd)
      ) {
        setInput("");
        profileForm.current?.requestSubmit();
        return;
      }
      if (panel.kind_name === "cancel" && cmd === "confirm cancellation")
        p = { action: "cancel", order_id: panel.order.order_id };
      if (panel.kind_name === "clear" && cmd === "confirm clear cart")
        p = { action: "clear" };
      if (panel.kind_name === "logout" && cmd === "confirm sign out") {
        setInput("");
        void account();
        return;
      }
      if (
        ["cancel", "clear", "logout", "profile"].includes(panel.kind_name) &&
        ["yes", "haan", "confirm", "ok"].includes(cmd)
      ) {
        setInput("");
        note(
          label,
          "Please use the specific confirmation shown below so I know which change you approve.",
        );
        activePanel.current?.scrollIntoView({ block: "start" });
        return;
      }
      if (
        [
          "no",
          "nahi",
          "discard",
          "close",
          "never mind",
          "keep cart",
          "keep order",
        ].includes(cmd)
      ) {
        setInput("");
        setPanel(null);
        note(label, "Closed without making changes.");
        return;
      }
    }
    lock.current = true;
    setBusy(true);
    setInput("");
    setSheet(false);
    setPanel(null);
    setShowTracked(false);
    setError("");
    // Include only consecutive conversation, never tool results or checkout data.
    const recent = [];
    for (const row of rows.slice(-2).reverse()) {
      if (!row.chat || !row.answer) break;
      recent.unshift({
        question: Array.from(row.question).slice(0, 160).join(""),
        answer: Array.from(row.answer).slice(0, 240).join(""),
      });
    }
    const privateRequest =
      !p.action && /\b(address|passcode|password|otp|api key)\b/i.test(label);
    setRows((old) => [
      ...old.slice(-19),
      {
        question: privateRequest ? "Private account request" : label,
        answer: "",
        trace: [],
      },
    ]);
    try {
      const response = await fetch("/api/genie", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          version: state.version,
          revision: state.cart.revision,
          ...p,
          ...(!p.action
            ? {
                text: label,
                greeted: rows.some((r) => r.greeting),
                recent_chat: recent,
              }
            : {}),
        }),
      });
      if (!response.ok || !response.body) throw Error("Service unavailable");
      let receivedOrder = false;
      let receivedPanel: Panel | null = null;
      const reader = response.body
        .pipeThrough(new TextDecoderStream())
        .getReader();
      let buffer = "",
        complete = false;
      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += value;
        const lines = buffer.split("\n");
        buffer = lines.pop()!;
        for (const line of lines) {
          if (!line.startsWith("data: ")) continue;
          const e = JSON.parse(line.slice(6));
          if (e.type === "language")
            change((r) => ({
              ...r,
              chat: e.chat === true,
              language:
                e.status === "catalogue"
                  ? "Catalogue · matched locally"
                  : e.status === "basic"
                    ? "Basic search"
                    : e.status === "done"
                      ? e.chat
                        ? "Groq · chat"
                        : "Groq · interpreted"
                      : "Groq · reading…",
            }));
          if (e.type === "tool")
            change((r) => ({
              ...r,
              trace: [
                ...r.trace.filter(
                  (t) => !(t.name === e.name && t.status === "running"),
                ),
                e,
              ],
            }));
          if (e.type === "order") {
            receivedOrder = true;
            setShowTracked(true);
            setOrder(e.order);
          }
          if (e.type === "panel") receivedPanel = e;
          if (e.type === "result") {
            complete = true;
            update(e.workspace);
            if (receivedPanel) {
              if (receivedPanel.kind_name === "profile") {
                onProfile(await load<Profile>("profile"));
                const address = label.match(
                  /^(?:set|change|update) (?:my )?(?:delivery )?address (?:to|is) (.+)$/i,
                );
                if (address && address[1].length <= 300)
                  receivedPanel.patch = {
                    ...receivedPanel.patch,
                    address: address[1],
                    lat: null,
                    lng: null,
                  };
              }
              setPanel(receivedPanel);
            } else if (
              state.profile_revision !== e.workspace.profile_revision
            ) {
              onProfile(await load<Profile>("profile"));
            }
            change((r) => ({
              ...r,
              answer: e.message,
              greeting: e.greeting,
              language: r.language?.endsWith("…")
                ? "Groq · unavailable"
                : r.language,
            }));
            if (
              !receivedOrder &&
              e.workspace.latest &&
              e.workspace.latest !== order?.order_id &&
              !e.workspace.preview
            ) {
              const past = await load<Order[]>("orders");
              setOrder(
                past.find((o) => o.order_id === e.workspace.latest) ?? null,
              );
            }
          }
        }
      }
      if (!complete) throw Error("Disconnected");
    } catch {
      change((r) => ({
        ...r,
        answer:
          "Connection interrupted. Check order history before trying again.",
      }));
      await refresh();
    } finally {
      lock.current = false;
      setBusy(false);
    }
  }
  function note(question: string, answer: string) {
    setRows((old) => [...old.slice(-19), { question, answer, trace: [] }]);
  }
  async function account(draft?: Profile) {
    if (lock.current || !ws) return;
    lock.current = true;
    setBusy(true);
    setError("");
    try {
      if (!draft) {
        await request("logout", "POST");
        onLogout();
        return;
      }
      const saved = await request(
        "profile?expected_revision=" + ws.profile_revision,
        "PUT",
        draft,
      );
      onProfile(saved);
      note(
        "Save preferences",
        "Saved your preferences for " +
          saved.city +
          ". I’ll use them when I check your next order.",
      );
      await refresh();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setPanel(null);
      setBusy(false);
      lock.current = false;
    }
  }
  function menu() {
    void send("Browse menus", { action: "browse" });
  }
  if (!ws)
    return (
      <main className="wrap chatLoading">
        {error || "Opening your cart…"}
        {error && <Button onClick={() => refresh()}>Reconnect</Button>}
      </main>
    );
  const { cart, preview, choices, excluded } = ws;
  const bag = <Bag cart={cart} busy={busy} send={send} menu={menu} />;
  return (
    <>
      <header>
        <div className="wrap top">
          <div className="brand">
            <ChefHat size={32} /> Twiggy <i>Genie</i>
          </div>
          <nav>
            <span>
              <MapPin size={16} />
              {city}
            </span>
            <Button disabled={busy} onClick={menu}>
              Menu
            </Button>
            <Button
              disabled={busy}
              onClick={() => send("My profile", { action: "profile" })}
            >
              <UserRound size={16} /> Profile
            </Button>
            <Button
              aria-label="Log out"
              disabled={busy}
              onClick={() => send("Sign out", { action: "logout" })}
            >
              <LogOut size={17} />
            </Button>
          </nav>
        </div>
      </header>
      <main className="wrap genie">
        <section className="conversation">
          <div className="split chatTop">
            <div className="kicker">
              <ChefHat size={19} />
              {city} · Genie
            </div>
            <div className="split">
              <Button
                className="link"
                disabled={busy}
                onClick={() => send("What can you do?", { action: "help" })}
              >
                <LayoutGrid size={16} /> Actions
              </Button>
              <Button
                className="link"
                disabled={busy}
                onClick={() => send("My orders", { action: "history" })}
              >
                <History size={16} /> Orders
              </Button>
            </div>
          </div>
          <div className="feed" aria-live="polite">
            {!rows.length && !cart.items.length && !order && (
              <div className="greeting">
                <h1>
                  What are you
                  <br />
                  <em>craving?</em>
                </h1>
                <p>
                  {ws.chat_enabled
                    ? "I can find food, update your profile and track orders right here."
                    : "Tell me your budget, diet and how soon you need it."}
                </p>
                <Button
                  className="tasteLine"
                  disabled={busy}
                  onClick={() => send("My preferences", { action: "profile" })}
                >
                  <SlidersHorizontal size={16} />
                  <span>
                    {[
                      profile.diet,
                      profile.preferred_cuisine,
                      profile.preferred_spice != null
                        ? "Spice " + profile.preferred_spice + "/5"
                        : null,
                      profile.budget != null
                        ? "₹" + profile.budget + " max"
                        : null,
                      profile.allergens.length
                        ? "Avoid " + profile.allergens.map(display).join(", ")
                        : null,
                    ]
                      .filter(Boolean)
                      .join(" · ")}
                  </span>
                  <span>Edit</span>
                </Button>
                <div className="ideas">
                  {photos.map(([name]) => (
                    <Button
                      key={name}
                      disabled={busy}
                      onClick={() => send("Find " + name)}
                    >
                      <Photo name={name} />
                      {name}
                    </Button>
                  ))}
                </div>
                <div className="quick">
                  {[
                    "Spicy veg under ₹300",
                    "Mujhe dosa dikhao",
                    "Jain food",
                  ].map((text) => (
                    <Button
                      key={text}
                      disabled={busy}
                      onClick={() => send(text)}
                    >
                      {text}
                    </Button>
                  ))}
                </div>
              </div>
            )}
            {rows.map((r, n) => (
              <div key={n} className="exchange">
                <div className="bubble">{r.question}</div>
                {r.language && <small>{r.language}</small>}
                {!!r.trace.length && (
                  <details className="trace" open={!r.answer}>
                    <summary>
                      {r.trace.length} tool{" "}
                      {r.trace.length === 1 ? "call" : "calls"} ·{" "}
                      {r.trace.map((t) => t.name).join(" → ")}
                    </summary>
                    {r.trace.map((t, i) => (
                      <div key={i}>
                        <b>{t.name}</b> · {t.status}
                        {t.ms !== undefined ? " · " + t.ms + " ms" : ""}
                        <p>{t.message}</p>
                      </div>
                    ))}
                  </details>
                )}
                <p
                  className="reply"
                  ref={
                    (r.greeting || r.chat) && n === rows.length - 1
                      ? conversationReply
                      : null
                  }
                >
                  {r.answer || "Checking…"}
                </p>
              </div>
            ))}
            {!busy && panel && (
              <div ref={activePanel} className="panelAnchor">
                <Actions
                  profileForm={profileForm}
                  panel={panel}
                  profile={profile}
                  send={send}
                  save={account}
                  logout={() => account()}
                  close={() => {
                    setPanel(null);
                    note("Close", "Closed without making changes.");
                  }}
                />
              </div>
            )}
            {!busy &&
              !panel &&
              choices.length > 0 &&
              !rows.at(-1)?.chat &&
              (!cart.items.length ||
                (!preview &&
                  rows
                    .at(-1)
                    ?.answer.includes("Which one would you like?"))) && (
                <div className="choices">
                  {choices
                    .filter((d) => !cart.items.some((i) => i.id === d.id))
                    .filter(
                      (d) =>
                        cart.items.length < 2 ||
                        d.restaurant_id === cart.items[0].restaurant_id,
                    )
                    .slice(0, cart.items.length ? 1 : 3)
                    .map((d) => {
                      const swap =
                        cart.items.length === 1 &&
                        (cart.items[0].restaurant_id !== d.restaurant_id ||
                          rows
                            .at(-1)
                            ?.question.toLowerCase()
                            .includes("alternatives"));
                      return (
                        <article className="card choice" key={d.id}>
                          <Photo name={d.name} />
                          <small>
                            {d.restaurant_name} · {d.id}
                          </small>
                          <h3>{d.name}</h3>
                          <div className="meta">
                            <span>
                              <Star size={15} />
                              {d.rating}
                            </span>
                            <span>
                              <Clock3 size={15} />
                              {d.eta_minutes} min
                            </span>
                            Spice {d.spice_level}/5
                            <Button
                              className="link"
                              onClick={() =>
                                send((swap ? "Swap for " : "Add ") + d.name, {
                                  action: swap ? "replace" : "add",
                                  dish_id: d.id,
                                  quantity: ws.choice_quantity,
                                })
                              }
                            >
                              {swap
                                ? "Swap " +
                                  cart.items[0].id +
                                  " · ₹" +
                                  cart.items[0].quantity * d.price
                                : "Add " +
                                  (ws.choice_quantity > 1
                                    ? ws.choice_quantity + " × "
                                    : "") +
                                  "· ₹" +
                                  d.price * ws.choice_quantity}
                            </Button>
                          </div>
                          <p>
                            {d.veg_type} · Allergens ·{" "}
                            {d.allergens.join(", ") || "None declared"}
                          </p>
                        </article>
                      );
                    })}
                </div>
              )}
            {!busy && !panel && !showTracked && cart.items.length > 0 && (
              <article className="card preview">
                <div className="reviewHead">
                  {preview
                    ? "Why this order?"
                    : "Current cart · checkout paused"}
                  {preview && (
                    <span>
                      <ShieldCheck size={15} /> Checked
                    </span>
                  )}
                </div>
                <div className="split deliveryCheck">
                  <p>
                    <MapPin size={15} /> {city}
                    {profile.address
                      ? " · " + profile.address
                      : " · City estimate"}
                  </p>
                  <Button
                    className="link"
                    onClick={() =>
                      send("Review delivery address", { action: "profile" })
                    }
                  >
                    Edit
                  </Button>
                </div>
                {cart.items.map((d) => (
                  <div key={d.id} className="review">
                    <Photo name={d.name} />
                    <strong>
                      {d.quantity} × {d.name} · ₹{d.subtotal}
                    </strong>
                    <p>
                      {d.restaurant_name} · {d.id} · ₹{d.price} each
                    </p>
                    <p>
                      {d.veg_type} · Declared allergens ·{" "}
                      {d.allergens.join(", ") || "None listed"}
                    </p>
                    <div className="dishStats">
                      <span>
                        <Clock3 size={14} />
                        {d.eta_minutes} min est.
                      </span>
                      <span>
                        <Flame size={14} />
                        Spice {d.spice_level}/5
                      </span>
                      <span>
                        <Star size={14} />
                        {d.rating}
                      </span>
                    </div>
                  </div>
                ))}
                <p className="fit">
                  {cart.issue ||
                    "Matches " +
                      cart.diet +
                      " diet" +
                      (ws.avoiding.length
                        ? " · Avoiding " + ws.avoiding.map(display).join(", ")
                        : "")}
                  . Cross-contact unknown.
                </p>
                {excluded && (
                  <p className="why">
                    Skipped {excluded.name} ({excluded.id}, ₹{excluded.price}).{" "}
                    {excluded.reason}
                  </p>
                )}
                {preview && (
                  <p className="changes">{preview.changes.join(" · ")}</p>
                )}
                <Collapsible.Root className="breakdown">
                  <Collapsible.Trigger className="link">
                    <Clock3 size={15} />
                    How we estimated {cart.eta_minutes} min
                    <ChevronDown size={15} />
                  </Collapsible.Trigger>
                  <Collapsible.Panel>
                    {cart.items.map((d) => (
                      <p key={d.id}>
                        {d.id} · {d.prep_minutes} min prep + {d.travel_minutes}{" "}
                        min travel
                      </p>
                    ))}
                    <p>
                      Longest prep plus travel at 20 km/h using{" "}
                      {cart.location_basis === "city_mean"
                        ? "the city centre estimate (average restaurant coordinates)"
                        : "your saved coordinates"}
                      . Actual delivery times may vary.
                    </p>
                  </Collapsible.Panel>
                </Collapsible.Root>
                <div className="split charge">
                  <b>
                    <Wallet size={17} /> ₹{cart.total}
                  </b>
                  {cart.budget !== null &&
                    (cart.exclusive ? "Under " : "Up to ") + "₹" + cart.budget}
                </div>
                {preview?.high && (
                  <p role="alert">
                    {preview.second
                      ? "Second approval required. Confirm the total again."
                      : "Above ₹2,000. Two approvals required."}
                  </p>
                )}
                {error ? (
                  <Button onClick={() => refresh()}>Reconnect</Button>
                ) : preview && !expired ? (
                  <Button
                    className="primary"
                    onClick={() =>
                      send(preview.second ? "Confirm again" : "Confirm order", {
                        action: "confirm",
                      })
                    }
                  >
                    {preview.second ? "Confirm again" : "Confirm order"} · ₹
                    {cart.total}
                  </Button>
                ) : (
                  <Button
                    className="primary"
                    disabled={!!cart.issue}
                    onClick={() =>
                      send("Refresh preview", { action: "preview" })
                    }
                  >
                    Refresh preview
                  </Button>
                )}
              </article>
            )}
            {!panel &&
              order &&
              (showTracked || !cart.items.length || order.cancellable) && (
                <OrderCard
                  order={order}
                  busy={busy}
                  cancel={() =>
                    send("Cancel order", {
                      action: "review_cancel",
                      order_id: order.order_id,
                    })
                  }
                />
              )}
            {tracking && <p role="status">{tracking}</p>}
            {error && <p role="alert">{error}</p>}
            <div ref={end} />
          </div>
          <div className="composer">
            <Dialog.Root open={sheet} onOpenChange={setSheet}>
              <Dialog.Trigger className="mobileBag">
                <ShoppingBag size={16} /> View cart · ₹{cart.total}
              </Dialog.Trigger>
              <Dialog.Portal>
                <Dialog.Backdrop className="shade" />
                <Dialog.Popup className="drawer">
                  <Dialog.Title className="sr-only">Your cart</Dialog.Title>
                  <Dialog.Close className="closeBag" aria-label="Close">
                    <X />
                  </Dialog.Close>
                  {bag}
                </Dialog.Popup>
              </Dialog.Portal>
            </Dialog.Root>
            <div className="quick">
              {cart.items.length > 0 && (
                <Button
                  disabled={busy}
                  onClick={() => send("My cart", { action: "view" })}
                >
                  My cart
                </Button>
              )}
              {cart.items.length === 1 && (
                <Button
                  disabled={busy}
                  onClick={() => send("Make it milder", { action: "milder" })}
                >
                  Make it milder
                </Button>
              )}
              <Button
                disabled={busy}
                onClick={() =>
                  send("Show alternatives", { action: "alternatives" })
                }
              >
                Show alternatives
              </Button>
              {!cart.items.length && (
                <Button
                  disabled={busy}
                  onClick={() => send("Start fresh", { action: "reset" })}
                >
                  Start fresh
                </Button>
              )}
            </div>
            <form
              onSubmit={(e) => {
                e.preventDefault();
                if (input.trim()) void send(input.trim());
              }}
            >
              <input
                maxLength={480}
                aria-label="Ask Genie"
                placeholder={
                  ws.chat_enabled
                    ? "Ask anything or find food…"
                    : "Search for food…"
                }
                value={input}
                onChange={(e) => setInput(e.target.value)}
              />
              <Button
                type="submit"
                className="primary"
                disabled={!input.trim() || busy}
                aria-label="Send"
              >
                <ArrowUp size={20} />
              </Button>
            </form>
            <p>
              {ws.chat_enabled
                ? "Groq · English & Hinglish"
                : "Basic search & commands · Groq unavailable"}{" "}
              · Simulated orders ·{" "}
              <a
                className="credits"
                href="/food/credits.txt"
                target="_blank"
                rel="noreferrer"
              >
                Photos
              </a>
            </p>
          </div>
        </section>
        <aside className="card desktopBag">{bag}</aside>
      </main>
    </>
  );
}
