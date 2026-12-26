const { chromium } = require("../.local/node_modules/playwright");
const assert = require("node:assert/strict");
(async () => {
  const origin = new URL(process.argv[2]).origin;
  const browser = await chromium.launch({ channel: "chrome" });
  try {
    for (const width of [390, 1366]) {
      const page = await browser.newPage({ viewport: { width, height: 844 } });
      page.setDefaultTimeout(28000);
      const button = (name) =>
        page.getByRole("button", { name, exact: typeof name === "string" });
      const snap = async (name) =>
        page.screenshot({
          path:
            ".local/" +
            (origin.includes("vercel") ? "prod" : "dev") +
            name +
            width +
            ".png",
        });
      const ask = page.getByLabel("Ask Genie");
      const wait = async (run) => {
        const [res] = await Promise.all([
          page.waitForResponse((r) => r.url().endsWith("/api/genie")),
          run(),
        ]);
        const events = (await res.text())
          .split("\n")
          .filter((l) => l.startsWith("data: "))
          .map((l) => JSON.parse(l.slice(6)));
        assert(
          !events.some((e) => e.type === "language"),
          "unexpected model call",
        );
        assert(!events.some((e) => e.type === "error"));
        console.log(width, events.at(-1).message);
        await page
          .getByText(events.at(-1).message, { exact: true })
          .last()
          .waitFor();
        return events.at(-1).workspace;
      };
      const click = (name) => wait(() => button(name).click());
      const say = async (t) => {
        await ask.fill(t);
        return wait(() => ask.press("Enter"));
      };
      const profile = async () =>
        await (await page.request.get(origin + "/api/profile")).json();
      try {
        await page.goto(origin);
        await button(/New here/).click();
        await page
          .getByLabel("Email")
          .fill(crypto.randomUUID() + "@example.test");
        await page.getByLabel("Password").fill(crypto.randomUUID());
        await page.getByLabel("City").selectOption("Hyderabad");
        await button("Create account").click();
        await ask.waitFor();
        await say("what can you do?");
        await snap("help");
        await say("Change my city to Bengaluru");
        assert.equal(await page.getByLabel("City").inputValue(), "Bengaluru");
        assert.equal((await profile()).city, "Hyderabad");
        await page.getByLabel("Default budget").fill("600");
        await page.getByLabel("Favourite cuisine").selectOption("South Indian");
        await page.getByLabel("Preferred spice").selectOption("4");
        await page.getByLabel("Address").fill("Test lane 3");
        await button("peanut").click();
        await snap("profile");
        await button("Save preferences").click();
        await page.getByText(/Saved your preferences/).waitFor();
        assert.equal((await profile()).city, "Bengaluru");
        await page.reload();
        await ask.waitFor();
        await page.getByText(/South Indian · Spice 4/).waitFor();
        assert.equal((await profile()).preferred_spice, 4);
        await snap("start");
        await click("Profile");
        assert.equal(
          await page.getByLabel("Address").inputValue(),
          "Test lane 3",
        );
        await button("Discard").click();
        await click("Menu");
        await page.getByLabel("Find food").fill("Sweet Corner");
        await wait(() => page.getByLabel("Find food").press("Enter"));
        await snap("stores");
        if (await page.getByLabel("Find food").isVisible())
          await click(/Sweet Corner 85/);
        await page.getByLabel("Filter menu").fill("D2114");
        await snap("dishes");
        let cart =
          width === 390
            ? await say("add the first one")
            : await click(/Add to cart · D2114/);
        assert.equal(cart.cart.total, 272);
        cart = await say("make it two");
        assert.equal(cart.cart.total, 544);
        await say("clear my cart");
        assert.equal(
          (await (await page.request.get(origin + "/api/cart")).json()).items
            .length,
          1,
        );
        await button("Keep cart").click();
        cart = await say("show my cart");
        assert.equal(cart.cart.total, 544);
        await say("checkout");
        await page
          .getByText(/Test lane 3/)
          .last()
          .waitFor();
        await snap("checkout");
        await button(/How we estimated/).click();
        await page.getByText(/12 min prep/).waitFor();
        assert(
          await page.evaluate(
            () => document.documentElement.scrollWidth <= window.innerWidth,
          ),
        );
        await button(/How we estimated/).click();
        await click(/Confirm order · ₹544/);
        await say("show my orders");
        await snap("history");
        await click("Track order");
        await say("cancel my order");
        await snap("cancel");
        const orders = async () =>
          await (await page.request.get(origin + "/api/orders")).json();
        assert.notEqual((await orders())[0].status, "CANCELLED");
        if (width === 390) await say("confirm cancellation");
        else await click("Confirm cancellation");
        assert.equal((await orders())[0].status, "CANCELLED");
        await say("menu R085");
        await say("add D2114");
        await say("clear my cart");
        cart = await click("Confirm clear cart");
        assert.equal(cart.cart.total, 0);
        await say("log me out");
        await button("Confirm sign out").click();
        await button("Sign in").waitFor();
        console.log(width, "complete");
      } catch (e) {
        await snap("failed");
        console.log((await page.locator("body").innerText()).slice(-530));
        throw e;
      } finally {
        await page.close();
      }
    }
  } finally {
    await browser.close();
  }
})().catch((e) => {
  console.error(e.message);
  process.exitCode = 1;
});
