/**
 * نشانگر * روی سفارش‌ها، تراکنش‌ها، واریز و برداشت
 */
(function () {
  var nav = document.getElementById("staff-main-nav");
  if (!nav) return;

  var url = nav.getAttribute("data-alerts-url");
  var section = nav.getAttribute("data-section") || "";
  var txKind = nav.getAttribute("data-tx-kind") || "";
  var KEY_ORDERS = "staff_seen_order_id";
  var KEY_DEP = "staff_seen_deposit_id";
  var KEY_WD = "staff_seen_withdraw_id";

  function getSeen(key) {
    try {
      return parseInt(localStorage.getItem(key) || "0", 10) || 0;
    } catch (e) {
      return 0;
    }
  }

  function setSeen(key, id) {
    try {
      localStorage.setItem(key, String(id || 0));
    } catch (e) {}
  }

  function showStar(name, on) {
    document.querySelectorAll('[data-star="' + name + '"]').forEach(function (el) {
      if (on) el.removeAttribute("hidden");
      else el.setAttribute("hidden", "");
    });
  }

  function apply(data) {
    if (!data) return;

    var orderId = parseInt(data.latest_order_id || 0, 10) || 0;
    var depId = parseInt(data.latest_deposit_id || 0, 10) || 0;
    var wdId = parseInt(data.latest_withdraw_id || 0, 10) || 0;
    var pendingDep = parseInt(data.pending_deposit || 0, 10) || 0;
    var pendingWd = parseInt(data.pending_withdraw || 0, 10) || 0;
    var pendingTx = pendingDep + pendingWd;

    // با باز بودن بخش، دیده شد
    if (section === "orders" && orderId) setSeen(KEY_ORDERS, orderId);
    if (section === "transactions") {
      if (txKind === "deposit" && depId) setSeen(KEY_DEP, depId);
      if (txKind === "withdraw" && wdId) setSeen(KEY_WD, wdId);
      // اگر kind خالی بود (صفحه پیش‌فرض واریز) dep را ببین
      if (!txKind && depId) setSeen(KEY_DEP, depId);
    }

    var seenO = getSeen(KEY_ORDERS);
    var seenD = getSeen(KEY_DEP);
    var seenW = getSeen(KEY_WD);

    var starOrders = section !== "orders" && orderId > seenO;

    // ستاره روی تب واریز / برداشت
    var starDep =
      !(section === "transactions" && (txKind === "deposit" || !txKind)) &&
      (pendingDep > 0 || depId > seenD);
    var starWd =
      !(section === "transactions" && txKind === "withdraw") &&
      (pendingWd > 0 || wdId > seenW);

    // ستاره کلی تراکنش‌ها
    var starTx = section !== "transactions" && (pendingTx > 0 || depId > seenD || wdId > seenW);

    showStar("orders", starOrders);
    showStar("transactions", starTx);
    showStar("deposit", starDep);
    showStar("withdraw", starWd);
  }

  function poll() {
    if (!url) return;
    fetch(url, {
      headers: { "X-Requested-With": "XMLHttpRequest", Accept: "application/json" },
      credentials: "same-origin",
    })
      .then(function (r) {
        return r.json();
      })
      .then(apply)
      .catch(function () {});
  }

  poll();
  setInterval(poll, 8000);
})();
