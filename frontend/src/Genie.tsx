import { useState, useEffect, useRef } from "react";
import { Button } from "@base-ui/react/button";
import { Dialog } from "@base-ui/react/dialog";
import {
  ArrowUp,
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

type Dish = {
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
  version: number;
  cart: Cart;
  chat_enabled: boolean;
  choices: Dish[];
  excluded: Dish | null;
  latest: string | null;
  preview: null | {
    expires: string;
    changes: string[];
    second: boolean;
    high: boolean;
  };
};
type Order = {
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
type Payload = {
  action?: string;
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
  picked,
  clear,
  city,
  menu,
}: {
  picked: string | null;
  clear: () => void;
  city: string;
  menu: () => void;
}) {
  const [ws, setWs] = useState<State | null>(null);
  const [rows, setRows] = useState<Entry[]>([]);
  const [input, setInput] = useState("");
  const [history, setHistory] = useState<Order[]>([]);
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
    void refresh().then((s) => {
      if (s && picked) {
        clear();
        void send("Add " + picked, { action: "add", dish_id: picked }, s);
      }
    });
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
    if (rows.at(-1)?.greeting || rows.at(-1)?.chat) {
      conversationReply.current?.scrollIntoView({ block: "nearest" });
      return;
    }
    if (rows.length || ws?.preview)
      end.current?.scrollIntoView({ block: "end" });
  }, [rows, order?.order_id, busy, ws?.preview]);
  function change(fn: (row: Entry) => Entry) {
    setRows((old) => [...old.slice(0, -1), fn(old[old.length - 1])]);
  }
  async function send(label: string, p: Payload = {}, state = ws) {
    if (!state || lock.current) return;
    lock.current = true;
    setBusy(true);
    setInput("");
    setSheet(false);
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
    setRows((old) => [
      ...old.slice(-19),
      { question: label, answer: "", trace: [] },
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
                e.status === "basic"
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
              trace: [...r.trace.filter((t) => t.name !== e.name), e],
            }));
          if (e.type === "order") setOrder(e.order);
          if (e.type === "result") {
            complete = true;
            update(e.workspace);
            change((r) => ({
              ...r,
              answer: e.message,
              greeting: e.greeting,
              language: r.language?.endsWith("…")
                ? "Groq · unavailable"
                : r.language,
            }));
            if (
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
    <main className="wrap genie">
      <section className="conversation">
        <div className="split chatTop">
          <div className="kicker">
            <ChefHat size={19} />
            {city} · Genie
          </div>
          <Dialog.Root
            onOpenChange={async (open) => {
              if (open) {
                try {
                  setHistory(await load<Order[]>("orders"));
                } catch {
                  setError("Unable to load history.");
                }
              }
            }}
          >
            <Dialog.Trigger className="link">
              <History size={16} /> Orders
            </Dialog.Trigger>
            <Dialog.Portal>
              <Dialog.Backdrop className="shade" />
              <Dialog.Popup className="drawer">
                <div className="split">
                  <Dialog.Title>Order history</Dialog.Title>
                  <Dialog.Close aria-label="Close">
                    <X />
                  </Dialog.Close>
                </div>
                {!history.length ? (
                  <p>No orders to show.</p>
                ) : (
                  history.map((o) => (
                    <Dialog.Close
                      key={o.order_id}
                      className="historyLine"
                      onClick={() =>
                        send("Track order", {
                          action: "track",
                          order_id: o.order_id,
                        })
                      }
                    >
                      {o.items[0].name} · ₹{o.total} · {display(o.status)} ·{" "}
                      {o.order_id.slice(0, 8)}
                    </Dialog.Close>
                  ))
                )}
              </Dialog.Popup>
            </Dialog.Portal>
          </Dialog.Root>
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
                  ? "Tell me your food preferences, ask a question, or just chat."
                  : "Tell me your budget, diet and how soon you need it."}
              </p>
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
                {["Spicy veg under ₹300", "Find paneer", "Jain food"].map(
                  (text) => (
                    <Button
                      key={text}
                      disabled={busy}
                      onClick={() => send(text)}
                    >
                      {text}
                    </Button>
                  ),
                )}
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
                  {r.trace.map((t) => (
                    <div key={t.name}>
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
          {!busy &&
            choices.length > 0 &&
            !rows.at(-1)?.chat &&
            (!cart.items.length ||
              (!preview &&
                rows.at(-1)?.answer.includes("matching options"))) && (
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
                              })
                            }
                          >
                            {swap
                              ? "Swap " +
                                cart.items[0].id +
                                " · ₹" +
                                cart.items[0].quantity * d.price
                              : "Add · ₹" + d.price}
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
          {!busy && cart.items.length > 0 && (
            <article className="card preview">
              <small>
                {preview ? "Why this order?" : "Current cart · checkout paused"}
              </small>
              {cart.items.map((d) => (
                <div key={d.id} className="review">
                  <Photo name={d.name} />
                  <strong>
                    {d.quantity} × {d.name} · ₹{d.subtotal}
                  </strong>
                  <p>
                    {d.restaurant_name} · {d.id} · Spice {d.spice_level}/5
                  </p>
                  <p>
                    {d.veg_type} · Declared allergens ·{" "}
                    {d.allergens.join(", ") || "None listed"}
                  </p>
                  <p>
                    Estimated {d.eta_minutes} min · {d.prep_minutes} prep +{" "}
                    {d.travel_minutes} travel
                  </p>
                </div>
              ))}
              <p>
                {cart.issue || "Matches " + cart.diet + " diet"} ·{" "}
                {cart.location_basis === "city_mean"
                  ? "City estimate"
                  : "Address coordinates"}{" "}
                · Cross-contact unknown
              </p>
              {excluded && (
                <p className="why">
                  Skipped {excluded.name} ({excluded.id}, ₹{excluded.price}).{" "}
                  {excluded.reason}
                </p>
              )}
              {preview && <p>{preview.changes.join(" · ")}</p>}
              <div className="split charge">
                <b>₹{cart.total}</b>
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
                  onClick={() => send("Refresh preview", { action: "preview" })}
                >
                  Refresh preview
                </Button>
              )}
            </article>
          )}
          {order && (!cart.items.length || order.cancellable) && (
            <OrderCard
              order={order}
              busy={busy}
              cancel={() =>
                send("Cancel order", {
                  action: "cancel",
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
  );
}
