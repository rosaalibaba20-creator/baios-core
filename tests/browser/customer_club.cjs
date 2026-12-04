"use strict";

const assert = require("node:assert/strict");
const { chromium } = require("playwright");

async function run() {
  const browser = await chromium.launch({
    executablePath: process.env.BAIOS_TEST_CHROMIUM || undefined,
  });
  try {
    const page = await browser.newPage({ viewport: { width: 390, height: 800 } });
    const errors = [];
    page.on("pageerror", (error) => errors.push(error.message));
    const waitFor = (text) => page.getByText(text, { exact: true }).waitFor();

    await page.goto(new URL("/customer-club", process.env.BAIOS_TEST_BROWSER_ORIGIN).href);
    await page.locator("#seller-token").fill(process.env.BAIOS_TEST_SELLER_KEY);
    await page.locator("#mobile").fill("۰۹۰۰۰۰۰۰۰۰۷");
    await page.locator("#first-name").fill("عضو آزمایشی");
    await page.locator("#enroll").click();
    await waitFor("موافقت مشتری برای عضویت را ثبت کنید.");
    await page.locator("#consent").check();
    await page.locator("#enroll").click();
    await waitFor("عضویت آماده است.");

    await page.locator("#mobile").fill("09000000007");
    await page.locator("#lookup").click();
    await waitFor("عضو پیدا شد.");
    assert.equal(await page.locator("#member-name").textContent(), "عضو آزمایشی");
    await page.locator("#purchase").click();
    await waitFor("خرید ثبت شد.");

    await page.locator("#mobile").fill("+989000000007");
    await page.locator("#lookup").click();
    await waitFor("عضو پیدا شد.");
    assert.equal(await page.locator("#member-name").textContent(), "عضو آزمایشی");
    // Commit the visit in PostgreSQL, but discard its HTTP response at the browser.
    const activityEndpoint = (url) =>
      url.pathname.startsWith("/v1/customer-club/members/") && url.pathname.endsWith("/activities");
    const visitAttempts = [];
    await page.route(activityEndpoint, async (route) => {
      if (route.request().method() !== "POST") {
        await route.continue();
        return;
      }
      visitAttempts.push(route.request().postDataJSON());
      if (visitAttempts.length === 1) {
        const response = await route.fetch();
        assert.equal(response.status(), 200);
        assert.equal((await response.json()).activity_id, visitAttempts[0].activity_id);
        await route.abort();
        return;
      }
      await route.continue();
    });

    await page.locator("#visit").click();
    await waitFor("ارتباط با بایوس برقرار نشد. دوباره تلاش کنید.");
    await page.locator("#purchase").click();
    await waitFor("ابتدا فعالیتی را که ثبت آن ناموفق بود دوباره بفرستید.");
    assert.equal(visitAttempts.length, 1);
    await page.locator("#visit").click();
    await waitFor("مراجعه ثبت شد.");
    await page.unroute(activityEndpoint);
    assert.equal(visitAttempts.length, 2);
    assert.equal(visitAttempts[0].kind, "visit");
    assert.deepEqual(visitAttempts[1], visitAttempts[0]);
    assert.equal(await page.locator("#history li").count(), 2);

    await page.locator("#show-owner").click();
    await page.locator("#owner-token").fill(process.env.BAIOS_TEST_OWNER_KEY);
    await page.getByRole("button", { name: "دریافت گزارش" }).click();
    await waitFor("گزارش آماده است.");
    for (const id of ["new-members", "purchases", "visits", "returning-members"]) {
      assert.equal(await page.locator("#" + id).textContent(), "۱", id);
    }
    await page.locator("#show-seller").click();
    await page.locator("#show-owner").click();
    assert.equal(await page.locator("#report").isVisible(), false);
    assert.equal(await page.locator("#owner-status").textContent(), "");

    // Delay a synthetic report until the operator changes panels and returns.
    let releaseReport;
    let reportStarted;
    const mayReturn = new Promise((resolve) => { releaseReport = resolve; });
    const requested = new Promise((resolve) => { reportStarted = resolve; });
    await page.route((url) => url.pathname === "/v1/customer-club/report", async (route) => {
      reportStarted();
      await mayReturn;
      await route.fulfill({
        json: { new_members: 1, purchases: 1, visits: 1, returning_members: 1 },
      });
    }, { times: 1 });
    const reportButton = page.getByRole("button", { name: "دریافت گزارش" });
    await reportButton.click();
    try {
      await page.getByText("در حال دریافت گزارش…", { exact: true }).waitFor();
      await requested;
      await page.locator("#show-seller").click();
      await page.locator("#show-owner").click();
    } finally {
      releaseReport();
    }
    await page.waitForFunction(() => !document.getElementById("owner-controls").disabled);
    assert.equal(await page.locator("#report").isVisible(), false);
    assert.equal(await page.locator("#owner-status").textContent(), "");

    await page.getByRole("button", { name: "دریافت پیشنهاد" }).click();
    await waitFor("پیشنهاد آماده است.");
    const recommendation = page.locator("#recommendation");
    assert.match(await recommendation.textContent(), /در هر دو بازه باید فعالیت ثبت شده باشد/);

    const setDay = async (day) => {
      await page.locator("#from-date").fill(day);
      await page.locator("#to-date").fill(day);
      await recommendation.waitFor({ state: "hidden" });
    };
    const requestRecommendation = async () => {
      await page.getByRole("button", { name: "دریافت پیشنهاد" }).click();
      await waitFor("پیشنهاد آماده است.");
      return recommendation.textContent();
    };

    await setDay("2025-01-15");
    let result = await requestRecommendation();
    assert.match(result, /اعضای برگشتی کمتر شده‌اند/);
    assert.match(result, /بازهٔ انتخابی: ۰ عضو برگشتی/);
    assert.match(result, /2025-01-14 تا 2025-01-14\): ۱ عضو برگشتی/);

    await setDay("2025-01-16");
    result = await requestRecommendation();
    assert.match(result, /نسبت به بازهٔ قبلی کاهش نداشته است/);
    assert.match(result, /بازهٔ انتخابی: ۱ عضو برگشتی/);
    assert.match(result, /2025-01-15 تا 2025-01-15\): ۰ عضو برگشتی/);

    await page.locator("#owner-token").fill(process.env.BAIOS_TEST_SELLER_KEY);
    await recommendation.waitFor({ state: "hidden" });
    const forbiddenResponse = page.waitForResponse((response) =>
      new URL(response.url()).pathname === "/v1/customer-club/recommendation" && response.status() === 403
    );
    await page.getByRole("button", { name: "دریافت پیشنهاد" }).click();
    await forbiddenResponse;
    await waitFor("برای گزارش و پیشنهاد، کلید مالک را وارد کنید.");
    await recommendation.waitFor({ state: "hidden" });
    assert.deepEqual(errors, []);
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true);
    console.log("Customer Club browser rehearsal passed");
  } finally {
    await browser.close();
  }
}

run().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
