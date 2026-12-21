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
    await page.locator("#mobile").fill("۰۹۰۰۰۰۰۰۰۰۸");
    const consent = page.locator("#consent");
    await consent.check();
    await page.locator("#mobile").fill("۰۹۰۰۰۰۰۰۰۰۷");
    assert.equal(await consent.isChecked(), false, "changing mobile clears prior consent");
    await consent.check();
    await page.locator("#seller-token").fill("");
    assert.equal(await consent.isChecked(), false, "changing seller credentials clears prior consent");
    await page.locator("#seller-token").fill(process.env.BAIOS_TEST_SELLER_KEY);
    await page.locator("#first-name").fill("عضو آزمایشی");
    const enrollments = [];
    page.on("request", (request) => {
      if (request.method() === "POST" && new URL(request.url()).pathname === "/v1/customer-club/members") {
        enrollments.push(request.postDataJSON());
      }
    });
    await page.locator("#enroll").click();
    await waitFor("موافقت مشتری برای عضویت را ثبت کنید.");
    await consent.check();
    const isEnrollment = (response) => response.request().method() === "POST" &&
      new URL(response.url()).pathname === "/v1/customer-club/members";
    const [firstEnrollment] = await Promise.all([
      page.waitForResponse(isEnrollment),
      page.locator("#enroll").click(),
    ]);
    assert.equal(firstEnrollment.status(), 200);
    const firstMember = await firstEnrollment.json();
    await waitFor("عضویت آماده است.");
    assert.deepEqual(enrollments.map(({ mobile, consent }) => ({ mobile, consent })), [
      { mobile: "۰۹۰۰۰۰۰۰۰۰۷", consent: true },
    ]);

    assert.equal(enrollments[0].policy_version, "sandbox-v1");
    assert.match(enrollments[0].operation_id, /^[0-9a-f-]{36}$/);
    await page.locator("#mobile").fill("+989000000007");
    await consent.check();
    const [duplicateEnrollment] = await Promise.all([
      page.waitForResponse(isEnrollment),
      page.locator("#enroll").click(),
    ]);
    assert.equal(duplicateEnrollment.status(), 200);
    assert.equal((await duplicateEnrollment.json()).member_id, firstMember.member_id);
    await waitFor("عضویت آماده است.");
    assert.equal(enrollments.length, 2);
    assert.notEqual(enrollments[0].operation_id, enrollments[1].operation_id);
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
    await page.locator("#visit").click();
    await waitFor("مراجعه ثبت شد.");
    assert.equal(await page.locator("#history li").count(), 2);

    await page.locator("#show-owner").click();
    const reportButton = page.getByRole("button", { name: "دریافت گزارش" });
    await page.locator("#owner-token").fill(process.env.BAIOS_TEST_SELLER_KEY);
    const [sellerReport] = await Promise.all([
      page.waitForResponse((response) => new URL(response.url()).pathname === "/v1/customer-club/report"),
      reportButton.click(),
    ]);
    assert.equal(sellerReport.status(), 403);
    await waitFor("گزارش به کلید مالک نیاز دارد.");
    await page.locator("#owner-token").fill(process.env.BAIOS_TEST_OWNER_KEY);
    await reportButton.click();
    await waitFor("گزارش آماده است.");
    for (const id of ["new-members", "purchases", "visits", "returning-members"]) {
      assert.equal(await page.locator("#" + id).textContent(), id === "returning-members" ? "۰" : "۱", id);
    }
    await page.getByRole("button", { name: "دریافت پیشنهاد" }).click();
    await waitFor("پیشنهاد آماده است.");
    assert.match(await page.locator("#recommendation").textContent(), /در هر دو بازه باید فعالیت ثبت شده باشد/);
    await page.locator("#show-seller").click();
    await page.locator("#withdraw-consent").click();
    await waitFor("رضایت لغو شد.");
    assert.equal(await page.locator("#member").isHidden(), true);
    assert.equal(await page.locator("#history li").count(), 0);
    assert.equal(await page.locator("#member-name").textContent(), "");
    assert.equal(await page.locator("#mobile").inputValue(), "");
    await page.locator("#mobile").fill("+989000000007");
    await page.locator("#lookup").click();
    await waitFor("عضوی با این شماره پیدا نشد.");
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
