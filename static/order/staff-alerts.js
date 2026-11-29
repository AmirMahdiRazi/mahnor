/**
 * نشانگر * روی سفارش‌ها و تراکنش‌ها وقتی مورد جدید آمده باشد.
 * با localStorage آخرین id دیده‌شده را نگه می‌دارد.
 */
(function () {
  var nav = document.getElementById("staff-main-nav");
  if (!nav) return;

  var url = nav.getAttribute("data-alerts-url");
  var section = nav.getAttribute("data-section") || "";
  var KEY_ORDERS = "staff_seen_order_id";
  var KEY_TX = "staff_seen_tx_id";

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
    var el = nav.querySelector('[data-star="' + name + '"]');
    if (!el) return;
    if (on) el.removeAttribute("hidden");
    else el.setAttribute("hidden", "");
  }

  function apply(data) {
    if (!data) return;
    var orderId = parseInt(data.latest_order_id || 0, 10) || 0;
    var txId = parseInt(data.latest_tx_id || 0, 10) || 0;
    var pendingTx = parseInt(data.pending_tx || 0, 10) || 0;
    var pendingOrders = parseInt(data.pending_orders || 0, 10) || 0;

    // هنگام باز بودن همان بخش، id را دیده‌شده ثبت کن
    if (section === "orders" && orderId) setSeen(KEY_ORDERS, orderId);
    if (section === "transactions" && txId) setSeen(KEY_TX, txId);

    var seenO = getSeen(KEY_ORDERS);
    var seenT = getSeen(KEY_TX);

    var starOrders =
      section !== "orders" && (orderId > seenO || (pendingOrders > 0 && orderId > seenO));
    // اگر هنوز هیچ چیز ندیده و سفارش فعال هست، * نشان بده فقط اگر id > 0 و seen=0 و صفحه orders نیست
    if (section !== "orders") {
      starOrders = orderId > seenO;
    } else {
      starOrders = false;
    }

    var starTx = false;
    if (section !== "transactions") {
      starTx = txId > seenT || pendingTx > 0;
      // اگر pending هست ولی id از قبل دیده شده، باز هم * برای pending
      if (pendingTx > 0) starTx = true;
      // اگر کاربر قبلاً صفحه تراکنش را باز کرده و pending همان‌ها هستند،
      // با دیدن صفحه seen آپدیت می‌شود؛ pending تا صفر نشود * می‌ماند — خوب است.
    }

    showStar("orders", starOrders);
    showStar("transactions", starTx);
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
