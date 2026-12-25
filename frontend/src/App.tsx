import { useState, useEffect, type FormEvent } from "react";
import { createRoot } from "react-dom/client";
import { Button } from "@base-ui/react/button";
import { ArrowRight, ChefHat, Utensils } from "lucide-react";
import "./style.css";
import { Genie } from "./Genie";
import { Preferences, request, empty, type Profile } from "./Preferences";

function App() {
  const [page, setPage] = useState<"loading" | "login" | "signup" | "genie">(
    "loading",
  );
  const [user, setUser] = useState<Profile>(empty);
  const [draft, setDraft] = useState<Profile>(empty);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  function enter(p: Profile) {
    setUser(p);
    setDraft(empty);
    setPage("genie");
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
        enter(p);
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
      await request(page, "POST", {
        email: fields.get("email"),
        password: fields.get("password"),
        profile: page === "signup" ? draft : undefined,
      });
      enter(await request("profile"));
    });
  }
  if (page === "genie")
    return (
      <Genie
        profile={user}
        onProfile={setUser}
        onLogout={() => {
          setUser(empty);
          setDraft(empty);
          setPage("login");
          setError("");
        }}
      />
    );
  return (
    <>
      <header>
        <div className="wrap top">
          <div className="brand">
            <ChefHat size={32} /> Twiggy <i>Genie</i>
          </div>
        </div>
      </header>
      {page === "loading" ? (
        <main className="wrap">Opening Twiggy…</main>
      ) : (
        <main className="wrap enter">
          <section className="hero">
            <div className="kicker">
              <Utensils size={17} /> A taste of your city
            </div>
            <h1>
              What’s for
              <br />
              <em>dinner?</em>
            </h1>
            <p>
              Explore neighbourhood menus, check prices and compare delivery
              estimates.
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
              {page === "login" ? "Welcome back" : "Create your account"}{" "}
            </h2>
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
            {page !== "login" && (
              <Preferences profile={draft} change={setDraft} />
            )}
            {error && <p role="alert">{error}</p>}
            <Button className="primary" type="submit" disabled={busy}>
              {busy
                ? "Working…"
                : page === "login"
                  ? "Sign in"
                  : "Create account"}{" "}
              <ArrowRight size={18} />
            </Button>
            <Button
              className="link"
              type="button"
              disabled={busy}
              onClick={() => {
                setError("");
                setPage(page === "login" ? "signup" : "login");
              }}
            >
              {page === "login"
                ? "New here? Create an account"
                : "Already registered? Sign in"}
            </Button>
          </form>
        </main>
      )}
    </>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
