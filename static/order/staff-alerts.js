/**
 * نشانگر * روی سفارش‌ها، تراکنش‌ها، واریز، برداشت، تبدیل‌ها، درخواست موجودی
 */
(function () {
  var nav = document.getElementById("staff-main-nav");
  if (!nav) return;

  var url = nav.getAttribute("data-alerts-url");
  var section = nav.getAttribute("data-section") || "";
  var ownerSection = nav.getAttribute("data-owner-section") || "";
  var txKind = nav.getAttribute("data-tx-kind") || "";
  var KEY_ORDERS = "staff_seen_order_id";
  var KEY_DEP = "staff_seen_deposit_id";
  var KEY_WD = "staff_seen_withdraw_id";
  var KEY_CV = "staff_seen_convert_id";
  var KEY_G2C = "staff_seen_gold_to_cash_id";
  var KEY_BAL = "staff_seen_balance_request_id";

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
    var cvId = parseInt(data.latest_convert_id || 0, 10) || 0;
    var g2cId = parseInt(data.latest_gold_to_cash_id || 0, 10) || 0;
    var balId = parseInt(data.latest_balance_request_id || 0, 10) || 0;
    var pendingDep = parseInt(data.pending_deposit || 0, 10) || 0;
    var pendingWd = parseInt(data.pending_withdraw || 0, 10) || 0;
    var pendingCv = parseInt(data.pending_convert || 0, 10) || 0;
    var pendingG2c = parseInt(data.pending_gold_to_cash || 0, 10) || 0;
    var pendingBal = parseInt(data.pending_balance_request || 0, 10) || 0;
    var pendingTx = pendingDep + pendingWd + pendingCv + pendingG2c;

    if (section === "orders" && orderId) setSeen(KEY_ORDERS, orderId);
    if (section === "transactions") {
      if (txKind === "deposit" && depId) setSeen(KEY_DEP, depId);
      if (txKind === "withdraw" && wdId) setSeen(KEY_WD, wdId);
      if (txKind === "convert" && cvId) setSeen(KEY_CV, cvId);
      if (txKind === "gold_to_cash" && g2cId) setSeen(KEY_G2C, g2cId);
      if (!txKind && depId) setSeen(KEY_DEP, depId);
    }
    if (ownerSection === "balance_requests" && balId) setSeen(KEY_BAL, balId);

    var seenO = getSeen(KEY_ORDERS);
    var seenD = getSeen(KEY_DEP);
    var seenW = getSeen(KEY_WD);
    var seenC = getSeen(KEY_CV);
    var seenG = getSeen(KEY_G2C);
    var seenB = getSeen(KEY_BAL);

    var starOrders = section !== "orders" && orderId > seenO;

    var starDep =
      !(section === "transactions" && (txKind === "deposit" || !txKind)) &&
      (pendingDep > 0 || depId > seenD);
    var starWd =
      !(section === "transactions" && txKind === "withdraw") &&
      (pendingWd > 0 || wdId > seenW);
    var starCv =
      !(section === "transactions" && txKind === "convert") &&
      (pendingCv > 0 || cvId > seenC);
    var starG2c =
      !(section === "transactions" && txKind === "gold_to_cash") &&
      (pendingG2c > 0 || g2cId > seenG);

    var starTx =
      section !== "transactions" &&
      (pendingTx > 0 ||
        depId > seenD ||
        wdId > seenW ||
        cvId > seenC ||
        g2cId > seenG);

    var starBal =
      ownerSection !== "balance_requests" &&
      (pendingBal > 0 || balId > seenB);

    showStar("orders", starOrders);
    showStar("transactions", starTx);
    showStar("deposit", starDep);
    showStar("withdraw", starWd);
    showStar("convert", starCv);
    showStar("gold_to_cash", starG2c);
    showStar("balance_requests", starBal);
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
