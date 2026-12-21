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
    const denied = "این کلید برای این فروشگاه یا این نقش اجازه ندارد. کلید فروشنده گزارش نمی‌بیند و کلید مالک عضو و تاریخچه را نمی‌بیند.";

    await page.goto(new URL("/tenant-club", process.env.BAIOS_TEST_BROWSER_ORIGIN).href);
    await page.locator("#seller-token").fill(process.env.BAIOS_TEST_SELLER_KEY);
    await page.locator("#mobile").fill("۰۹۰۰۰۰۰۰۰۰۷");
    await page.locator("#first-name").fill("عضو آزمایشی");
    const isEnrollment = (response) => response.request().method() === "POST" &&
      new URL(response.url()).pathname === "/v1/sandbox/tenant-club/members";
    await page.locator("#enroll").click();
    await waitFor("موافقت مشتری برای عضویت را ثبت کنید.");
    await page.locator("#consent").check();
    const [enrollment] = await Promise.all([
      page.waitForResponse(isEnrollment),
      page.locator("#enroll").click(),
    ]);
    assert.equal(enrollment.status(), 200);
    await waitFor("عضویت آماده است.");

    await page.locator("#purchase").click();
    await waitFor("خرید ثبت شد.");
    await page.locator("#visit").click();
    await waitFor("مراجعه ثبت شد.");
    assert.equal(await page.locator("#history li").count(), 2);

    // The seller key must not see the owner report, and the page says why.
    await page.locator("#show-owner").click();
    const reportButton = page.getByRole("button", { name: "دریافت گزارش" });
    await page.locator("#owner-token").fill(process.env.BAIOS_TEST_SELLER_KEY);
    const [sellerReport] = await Promise.all([
      page.waitForResponse((response) =>
        new URL(response.url()).pathname === "/v1/sandbox/tenant-club/report"),
      reportButton.click(),
    ]);
    assert.equal(sellerReport.status(), 403);
    await waitFor(denied);
    await page.locator("#owner-token").fill(process.env.BAIOS_TEST_OWNER_KEY);
    await reportButton.click();
    await waitFor("گزارش آماده است.");
    for (const id of ["new-members", "purchases", "visits", "returning-members"]) {
      assert.equal(await page.locator("#" + id).textContent(), id === "returning-members" ? "۰" : "۱", id);
    }

    // The owner key has no member read grant: lookup and history stay shut.
    await page.locator("#show-seller").click();
    await page.locator("#seller-token").fill(process.env.BAIOS_TEST_OWNER_KEY);
    await page.locator("#mobile").fill("۰۹۰۰۰۰۰۰۰۰۷");
    const [ownerLookup] = await Promise.all([
      page.waitForResponse((response) =>
        new URL(response.url()).pathname === "/v1/sandbox/tenant-club/members/lookup"),
      page.locator("#lookup").click(),
    ]);
    assert.equal(ownerLookup.status(), 403);
    await waitFor(denied);
    assert.equal(await page.locator("#member").isHidden(), true);

    // D02 in the browser: after withdrawal the member and history vanish.
    await page.locator("#seller-token").fill(process.env.BAIOS_TEST_SELLER_KEY);
    await page.locator("#mobile").fill("۰۹۰۰۰۰۰۰۰۰۷");
    await page.locator("#lookup").click();
    await waitFor("عضو پیدا شد.");
    assert.equal(await page.locator("#history li").count(), 2);
    await page.locator("#withdraw-consent").click();
    await waitFor("رضایت لغو شد.");
    assert.equal(await page.locator("#member").isHidden(), true);
    assert.equal(await page.locator("#history li").count(), 0);
    await page.locator("#mobile").fill("۰۹۰۰۰۰۰۰۰۰۷");
    await page.locator("#lookup").click();
    await waitFor("عضوی با این شماره پیدا نشد.");
    assert.deepEqual(errors, []);
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true);
    console.log("Tenant Club browser rehearsal passed");
  } finally {
    await browser.close();
  }
}

run().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
