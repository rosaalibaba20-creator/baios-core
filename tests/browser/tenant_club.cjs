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
    const origin = process.env.BAIOS_TEST_BROWSER_ORIGIN;
    const sellerKey = process.env.BAIOS_TEST_SELLER_KEY;
    const ownerKey = process.env.BAIOS_TEST_OWNER_KEY;
    const today = process.env.BAIOS_TEST_TEHRAN_TODAY;
    const yesterday = process.env.BAIOS_TEST_TEHRAN_YESTERDAY;
    const returningMobile = process.env.BAIOS_TEST_RETURNING_MOBILE;
    assert.ok(today && yesterday && returningMobile, "missing D01 rehearsal inputs");

    await page.goto(new URL("/tenant-club", origin).href);
    await page.locator("#seller-token").fill(sellerKey);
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

    // The seller key must not see the owner report or recommendation, and the page says why.
    await page.locator("#show-owner").click();
    const reportButton = page.getByRole("button", { name: "دریافت گزارش" });
    const recommendationButton = page.getByRole("button", { name: "دریافت پیشنهاد" });
    await page.locator("#from-date").fill(today);
    await page.locator("#to-date").fill(today);
    await page.locator("#owner-token").fill(sellerKey);
    const [sellerReport] = await Promise.all([
      page.waitForResponse((response) =>
        new URL(response.url()).pathname === "/v1/sandbox/tenant-club/report"),
      reportButton.click(),
    ]);
    assert.equal(sellerReport.status(), 403);
    await waitFor(denied);

    const [sellerRecommendation] = await Promise.all([
      page.waitForResponse((response) =>
        new URL(response.url()).pathname === "/v1/sandbox/tenant-club/recommendation"),
      recommendationButton.click(),
    ]);
    assert.equal(sellerRecommendation.status(), 403);
    await waitFor(denied);

    // D01 / HMD-13: same-day purchase + visit for a brand-new member gives 1, 1, 1, 0.
    await page.locator("#owner-token").fill(ownerKey);
    await page.locator("#from-date").fill(today);
    await page.locator("#to-date").fill(today);
    const [initialReport] = await Promise.all([
      page.waitForResponse((response) =>
        new URL(response.url()).pathname === "/v1/sandbox/tenant-club/report"),
      reportButton.click(),
    ]);
    assert.equal(initialReport.status(), 200);
    await waitFor("گزارش آماده است.");
    for (const id of ["new-members", "purchases", "visits", "returning-members"]) {
      assert.equal(await page.locator("#" + id).textContent(), id === "returning-members" ? "۰" : "۱", id);
    }

    // The owner key has no member read grant: lookup and history stay shut.
    await page.locator("#show-seller").click();
    assert.equal(await page.locator("#member-name").textContent(), "عضو آزمایشی");
    await page.locator("#first-name").fill("پیش‌نویس");
    await page.locator("#seller-token").fill(ownerKey);
    assert.equal(await page.locator("#member-name").textContent(), "");
    assert.equal(await page.locator("#first-name").inputValue(), "");
    await page.locator("#first-name").fill("نام قبلی");
    await page.locator("#mobile").fill("");
    assert.equal(await page.locator("#first-name").inputValue(), "");
    await page.locator("#mobile").fill("۰۹۰۰۰۰۰۰۰۰۷");
    const [ownerLookup] = await Promise.all([
      page.waitForResponse((response) =>
        new URL(response.url()).pathname === "/v1/sandbox/tenant-club/members/lookup"),
      page.locator("#lookup").click(),
    ]);
    assert.equal(ownerLookup.status(), 403);
    await waitFor(denied);
    assert.equal(await page.locator("#member").isHidden(), true);

    // D01 / HMD-08: a member with activity on the previous Tehran day returns today.
    await page.locator("#seller-token").fill(sellerKey);
    await page.locator("#mobile").fill(returningMobile);
    await page.locator("#lookup").click();
    await waitFor("عضو پیدا شد.");
    assert.equal(await page.locator("#history li").count(), 1);
    await page.locator("#visit").click();
    await waitFor("مراجعه ثبت شد.");
    assert.equal(await page.locator("#history li").count(), 2);

    // Owner report & A1 recommendation (HMD-08 + HMD-14) with live model disabled.
    await page.locator("#show-owner").click();
    await page.locator("#owner-token").fill(ownerKey);
    await page.locator("#from-date").fill(today);
    await page.locator("#to-date").fill(today);
    const [returningReport] = await Promise.all([
      page.waitForResponse((response) =>
        new URL(response.url()).pathname === "/v1/sandbox/tenant-club/report"),
      reportButton.click(),
    ]);
    assert.equal(returningReport.status(), 200);
    await waitFor("گزارش آماده است.");
    assert.equal(await page.locator("#new-members").textContent(), "۱");
    assert.equal(await page.locator("#purchases").textContent(), "۱");
    assert.equal(await page.locator("#visits").textContent(), "۲");
    assert.equal(await page.locator("#returning-members").textContent(), "۱");

    const [recommendation] = await Promise.all([
      page.waitForResponse((response) =>
        new URL(response.url()).pathname === "/v1/sandbox/tenant-club/recommendation"),
      recommendationButton.click(),
    ]);
    assert.equal(recommendation.status(), 200);
    assert.equal(recommendation.headers()["x-ai-source"], "rule_based");
    assert.equal(recommendation.headers()["x-ai-fallback-reason"], "live_model_disabled");
    const recBody = await recommendation.json();
    assert.equal(recBody.reason, "no_decline_in_returning_members");
    assert.equal(recBody.returning_members, 1);
    assert.equal(recBody.previous_returning_members, 0);
    assert.equal(recBody.previous_from_date, yesterday);
    assert.equal(recBody.previous_to_date, yesterday);
    await waitFor("پیشنهاد آماده است.");
    assert.equal(await page.locator("#recommendation").isVisible(), true);
    assert.ok((await page.locator("#recommendation").textContent()).includes("تعداد اعضای برگشتی نسبت به بازهٔ قبلی کاهش نداشته است."));

    // Switching from owner to seller clears owner outcomes and discards stale in-flight reports.
    await page.locator("#show-seller").click();
    await page.locator("#show-owner").click();
    assert.equal(await page.locator("#report").isVisible(), false);
    assert.equal(await page.locator("#recommendation").isVisible(), false);
    assert.equal(await page.locator("#owner-status").textContent(), "");

    let releaseReport;
    let reportStarted;
    const mayReturn = new Promise((resolve) => { releaseReport = resolve; });
    const requested = new Promise((resolve) => { reportStarted = resolve; });
    await page.route((url) => url.pathname === "/v1/sandbox/tenant-club/report", async (route) => {
      reportStarted();
      await mayReturn;
      await route.fulfill({
        json: { new_members: 1, purchases: 1, visits: 2, returning_members: 1 },
      });
    }, { times: 1 });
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
    assert.equal(await page.locator("#recommendation").isVisible(), false);
    assert.equal(await page.locator("#owner-status").textContent(), "");

    // Deletion-request intake: records pending_owner_policy without deleting data or withdrawing consent.
    await page.locator("#show-seller").click();
    await page.locator("#seller-token").fill(sellerKey);
    await page.locator("#mobile").fill("۰۹۰۰۰۰۰۰۰۰۷");
    const [lookupForDeletion] = await Promise.all([
      page.waitForResponse((response) =>
        new URL(response.url()).pathname === "/v1/sandbox/tenant-club/members/lookup"),
      page.locator("#lookup").click(),
    ]);
    assert.equal(lookupForDeletion.status(), 200);
    const memberId = (await lookupForDeletion.json()).member_id;
    await waitFor("عضو پیدا شد.");
    assert.equal(await page.locator("#history li").count(), 2);

    const [deletion] = await Promise.all([
      page.waitForResponse((response) =>
        response.request().method() === "POST" &&
        new URL(response.url()).pathname === `/v1/sandbox/tenant-club/members/${memberId}/deletion-request`),
      page.locator("#request-deletion").click(),
    ]);
    assert.equal(deletion.status(), 202);
    assert.deepEqual(await deletion.json(), { status: "pending_owner_policy" });
    await waitFor("درخواست حذف ثبت شد و در انتظار سیاست مالک است. هیچ داده‌ای حذف نشد و رضایت تغییر نکرد.");
    assert.equal(await page.locator("#member").isVisible(), true);
    assert.equal(await page.locator("#history li").count(), 2);

    // D02 / HMD-09: after withdrawal the member, lookup, and direct history vanish.
    await page.locator("#withdraw-consent").click();
    await waitFor("رضایت لغو شد.");
    assert.equal(await page.locator("#member").isHidden(), true);
    assert.equal(await page.locator("#history li").count(), 0);
    await page.locator("#mobile").fill("۰۹۰۰۰۰۰۰۰۰۷");
    await page.locator("#lookup").click();
    await waitFor("عضوی با این شماره پیدا نشد.");
    const withdrawnHistoryStatus = await page.evaluate(
      async ({ path, token }) => {
        const response = await fetch(path, {
          headers: { Authorization: "Bearer " + token },
          cache: "no-store",
        });
        return response.status;
      },
      {
        path: `/v1/sandbox/tenant-club/members/${memberId}/activities`,
        token: sellerKey,
      },
    );
    assert.equal(withdrawnHistoryStatus, 404);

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
