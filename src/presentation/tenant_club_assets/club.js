"use strict";

const element = (id) => document.getElementById(id);
const api = new URL("v1/sandbox/tenant-club/", document.baseURI);
const timeZone = "Asia/Tehran";
const number = new Intl.NumberFormat("fa-IR");
const timestamp = new Intl.DateTimeFormat("fa-IR", { dateStyle: "short", timeStyle: "short", timeZone });
const errors = {
  authentication_required: "کلید دسترسی را بررسی کنید.",
  write_permission_required: "این کلید اجازهٔ ثبت ندارد.",
  owner_permission_required: "برای گزارش و پیشنهاد، کلید مالک را وارد کنید.",
  read_permission_required: "این کلید اجازهٔ مشاهدهٔ عضو را ندارد.",
  invalid_mobile: "شماره را با قالب ۰۹ یا ‎+۹۸ وارد کنید.",
  membership_consent_required: "موافقت مشتری برای عضویت را ثبت کنید.",
  club_member_not_found: "عضوی با این شماره پیدا نشد.",
  club_activity_conflict: "شناسهٔ این فعالیت قبلاً استفاده شده است.",
  consent_operation_conflict: "شناسهٔ این عملیات قبلاً برای درخواست دیگری استفاده شده است.",
  invalid_club_report_period: "تاریخ آغاز و پایان را بررسی کنید.",
  invalid_request: "مقادیر واردشده را بررسی کنید.",
  tenant_access_denied: "این کلید برای این فروشگاه یا این نقش اجازه ندارد. کلید فروشنده گزارش نمی‌بیند و کلید مالک عضو و تاریخچه را نمی‌بیند.",
};
const recommendations = {
  insufficient_activity: "برای مقایسه، در هر دو بازه باید فعالیت ثبت شده باشد.",
  fewer_returning_members: "اعضای برگشتی کمتر شده‌اند. پوشش ثبت خرید و مراجعه را بررسی کنید.",
  no_decline_in_returning_members: "تعداد اعضای برگشتی نسبت به بازهٔ قبلی کاهش نداشته است.",
};
const historyLimit = 25;
let member = null;
let enrollmentOperation = null;
let withdrawalOperation = null;
let deletionOperation = null;
let activityRequest = null;
let historyOffset = 0;

function message(id, text, failed = false) {
  const status = element(id);
  status.textContent = text;
  status.dataset.error = String(failed);
}

async function request(path, token, options = {}) {
  if (!token.trim()) throw new Error("کلید دسترسی را وارد کنید.");
  const headers = { Authorization: "Bearer " + token.trim() };
  if (options.body) headers["Content-Type"] = "application/json";
  let response;
  try {
    response = await fetch(new URL(path, api), { ...options, headers, cache: "no-store" });
  } catch {
    throw new Error("ارتباط با بایوس برقرار نشد. دوباره تلاش کنید.");
  }
  if (response.status === 204) return {};
  const data = await response.json().catch(() => null);
  if (!response.ok || data === null) {
    const detail = data?.detail;
    const text = Object.hasOwn(errors, detail) ? errors[detail] : "انجام عملیات ممکن نشد. دوباره تلاش کنید.";
    const failure = new Error(text);
    failure.detail = detail;
    throw failure;
  }
  return data;
}

function clearMember() {
  member = null;
  activityRequest = null;
  historyOffset = 0;
  element("member").hidden = true;
  element("history").replaceChildren();
  element("more-history").hidden = true;
}

function resetSellerContext() {
  enrollmentOperation = null;
  withdrawalOperation = null;
  deletionOperation = null;
  element("consent").checked = false;
  clearMember();
}

element("mobile").addEventListener("input", resetSellerContext);
element("seller-token").addEventListener("input", resetSellerContext);

function show(panel) {
  for (const name of ["seller", "owner"]) {
    element(name).hidden = name !== panel;
    element("show-" + name).setAttribute("aria-pressed", String(name === panel));
  }
}

element("show-seller").addEventListener("click", () => {
  resetOwnerView();
  show("seller");
});
element("show-owner").addEventListener("click", () => show("owner"));

function sellerToken() { return element("seller-token").value; }

async function sellerAction(operation) {
  const controls = element("seller-controls");
  controls.disabled = true;
  message("seller-status", "در حال بررسی…");
  try {
    message("seller-status", await operation());
  } catch (error) {
    message("seller-status", error.message, true);
  } finally {
    controls.disabled = false;
  }
}

async function loadHistory(reset = true) {
  if (reset) {
    historyOffset = 0;
    element("history").replaceChildren();
    element("more-history").hidden = true;
  }
  const entries = await request(
    `members/${member.member_id}/activities?limit=${historyLimit}&offset=${historyOffset}`,
    sellerToken(),
  );
  if (!entries.length && !historyOffset) {
    const row = document.createElement("li");
    row.textContent = "هنوز فعالیتی ثبت نشده است.";
    element("history").appendChild(row);
  }
  for (const entry of entries) {
    const row = document.createElement("li");
    const kind = entry.kind === "purchase" ? "خرید" : "مراجعه";
    row.textContent = kind + " · " + timestamp.format(new Date(entry.recorded_at));
    element("history").appendChild(row);
  }
  historyOffset += entries.length;
  element("more-history").hidden = entries.length < historyLimit;
}

function findMember(enroll) {
  return sellerAction(async () => {
    const payload = { mobile: element("mobile").value };
    if (!payload.mobile.trim()) throw new Error("شمارهٔ موبایل را وارد کنید.");
    if (enroll) {
      payload.consent = element("consent").checked;
      if (!payload.consent) throw new Error(errors.membership_consent_required);
      payload.first_name = element("first-name").value || null;
      payload.policy_version = "sandbox-v1";
      enrollmentOperation ??= crypto.randomUUID();
      payload.operation_id = enrollmentOperation;
    }
    clearMember();
    member = await request(enroll ? "members" : "members/lookup", sellerToken(), {
      method: "POST", body: JSON.stringify(payload),
    });
    enrollmentOperation = null;
    withdrawalOperation = null;
    deletionOperation = null;
    element("first-name").value = "";
    element("consent").checked = false;
    element("member-name").textContent = member.first_name || "عضو باشگاه";
    element("member").hidden = false;
    try {
      await loadHistory();
    } catch (error) {
      if (error.detail === "club_member_not_found") clearMember();
      throw error;
    }
    return enroll ? "عضویت آماده است." : "عضو پیدا شد.";
  });
}

element("withdraw-consent").addEventListener("click", () => sellerAction(async () => {
  if (!member) throw new Error("ابتدا مشتری را پیدا کنید.");
  withdrawalOperation ??= crypto.randomUUID();
  await request(`members/${member.member_id}/consent/withdraw`, sellerToken(), {
    method: "POST", body: JSON.stringify({operation_id: withdrawalOperation}),
  });
  resetSellerContext();
  element("first-name").value = "";
  element("mobile").value = "";
  element("member-name").textContent = "";
  return "رضایت لغو شد.";
}));
element("request-deletion").addEventListener("click", () => sellerAction(async () => {
  if (!member) throw new Error("ابتدا مشتری را پیدا کنید.");
  deletionOperation ??= crypto.randomUUID();
  const result = await request(`members/${member.member_id}/deletion-request`, sellerToken(), {
    method: "POST", body: JSON.stringify({ operation_id: deletionOperation }),
  });
  if (result.status !== "pending_owner_policy") {
    throw new Error("وضعیت درخواست حذف قابل تأیید نبود. دوباره تلاش کنید.");
  }
  deletionOperation = null;
  return "درخواست حذف ثبت شد و در انتظار سیاست مالک است. هیچ داده‌ای حذف نشد و رضایت تغییر نکرد.";
}));
element("lookup").addEventListener("click", () => findMember(false));
element("enroll").addEventListener("click", () => findMember(true));
element("more-history").addEventListener("click", () => sellerAction(async () => {
  await loadHistory(false);
  return "سوابق بارگذاری شد.";
}));

function recordActivity(kind) {
  return sellerAction(async () => {
    if (!member) throw new Error("ابتدا مشتری را پیدا کنید.");
    if (activityRequest && activityRequest.kind !== kind) {
      throw new Error("ابتدا فعالیتی را که ثبت آن ناموفق بود دوباره بفرستید.");
    }
    activityRequest ??= { activity_id: crypto.randomUUID(), kind };
    await request(`members/${member.member_id}/activities`, sellerToken(), {
      method: "POST", body: JSON.stringify(activityRequest),
    });
    activityRequest = null;
    try {
      await loadHistory();
    } catch {
      return "فعالیت ثبت شد. برای دیدن سوابق دوباره عضو را جست‌وجو کنید.";
    }
    return kind === "purchase" ? "خرید ثبت شد." : "مراجعه ثبت شد.";
  });
}

element("visit").addEventListener("click", () => recordActivity("visit"));
element("purchase").addEventListener("click", () => recordActivity("purchase"));

const parts = Object.fromEntries(
  new Intl.DateTimeFormat("en", { timeZone, year: "numeric", month: "2-digit", day: "2-digit" })
    .formatToParts(new Date()).map(({ type, value }) => [type, value]),
);
element("from-date").value = element("to-date").value = `${parts.year}-${parts.month}-${parts.day}`;

let ownerViewVersion = 0;
function resetOwnerView() {
  ownerViewVersion += 1;
  element("report").hidden = true;
  element("recommendation").hidden = true;
  message("owner-status", "");
}
element("owner-controls").addEventListener("input", resetOwnerView);
element("report-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const controls = element("owner-controls");
  if (controls.disabled) return;
  const viewVersion = ownerViewVersion;
  controls.disabled = true;
  element("report").hidden = true;
  element("recommendation").hidden = true;
  const wantsRecommendation = event.submitter?.value === "recommendation";
  message("owner-status", wantsRecommendation ? "در حال دریافت پیشنهاد…" : "در حال دریافت گزارش…");
  try {
    const period = new URLSearchParams({
      from_date: element("from-date").value, to_date: element("to-date").value,
    });
    if (wantsRecommendation) {
      const result = await request("recommendation?" + period, element("owner-token").value);
      if (viewVersion !== ownerViewVersion) return;
      const summary = element("recommendation");
      const reasonText = Object.hasOwn(recommendations, result.reason)
        ? recommendations[result.reason]
        : "پیشنهاد قابل نمایش نیست. بازهٔ گزارش را بررسی کنید.";
      summary.textContent = reasonText +
        ` بازهٔ انتخابی: ${number.format(result.returning_members)} عضو برگشتی. ` +
        `بازهٔ قبلی (${result.previous_from_date} تا ${result.previous_to_date}): ` +
        `${number.format(result.previous_returning_members)} عضو برگشتی.`;
      summary.hidden = false;
      message("owner-status", "پیشنهاد آماده است.");
      return;
    }
    const report = await request("report?" + period, element("owner-token").value);
    if (viewVersion !== ownerViewVersion) return;
    for (const key of ["new_members", "purchases", "visits", "returning_members"]) {
      element(key.replaceAll("_", "-")).textContent = number.format(report[key]);
    }
    element("report").hidden = false;
    message("owner-status", "گزارش آماده است.");
  } catch (error) {
    if (viewVersion === ownerViewVersion) message("owner-status", error.message, true);
  } finally {
    controls.disabled = false;
  }
});
