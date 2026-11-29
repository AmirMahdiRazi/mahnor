(function () {
  var menuBtn = document.getElementById("menu-btn");
  var nav = document.getElementById("site-nav");

  function closeMenu() {
    if (!nav || !menuBtn) return;
    nav.classList.remove("is-open");
    menuBtn.setAttribute("aria-expanded", "false");
  }

  if (menuBtn && nav) {
    menuBtn.addEventListener("click", function () {
      var open = nav.classList.toggle("is-open");
      menuBtn.setAttribute("aria-expanded", open ? "true" : "false");
    });
    nav.addEventListener("click", function (event) {
      if (event.target.closest("a")) closeMenu();
    });
    document.addEventListener("keydown", function (event) {
      if (event.key === "Escape") closeMenu();
    });
  }

  var links = Array.prototype.slice.call(document.querySelectorAll("[data-nav]"));
  if ("IntersectionObserver" in window) {
    var observer = new IntersectionObserver(
      function (entries) {
        entries.forEach(function (entry) {
          if (!entry.isIntersecting) return;
          links.forEach(function (link) {
            link.classList.toggle("is-active", link.getAttribute("data-nav") === entry.target.id);
          });
        });
      },
      { rootMargin: "-45% 0px -45% 0px", threshold: 0.15 },
    );
    ["home", "products", "prices", "about", "contact"].forEach(function (id) {
      var node = document.getElementById(id);
      if (node) observer.observe(node);
    });
  }

  document.querySelectorAll("[data-toggle-pass]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var input = document.getElementById(btn.getAttribute("data-toggle-pass"));
      if (!input) return;
      var show = input.getAttribute("type") === "password";
      input.setAttribute("type", show ? "text" : "password");
      btn.setAttribute("aria-label", show ? "پنهان کردن رمز" : "نمایش رمز");
    });
  });

  function showPanel(id) {
    ["auth-login", "auth-register", "auth-done"].forEach(function (panelId) {
      var panel = document.getElementById(panelId);
      if (!panel) return;
      if (panelId === id) panel.removeAttribute("hidden");
      else panel.setAttribute("hidden", "");
    });
  }

  document.querySelectorAll("[data-auth]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      showPanel(btn.getAttribute("data-auth"));
    });
  });

  function fieldError(form, name, message) {
    var box = form.querySelector('[data-field="' + name + '"]');
    var slot = form.querySelector('[data-error="' + name + '"]');
    if (box) box.classList.toggle("is-invalid", Boolean(message));
    if (slot) slot.textContent = message || "";
  }

  function bindAuth(formId, mode) {
    var form = document.getElementById(formId);
    if (!form) return;
    form.addEventListener("submit", function (event) {
      event.preventDefault();
      var phone = (form.querySelector('[name="phone"]').value || "").trim();
      var password = (form.querySelector('[name="password"]').value || "").trim();
      var nameInput = form.querySelector('[name="name"]');
      var person = nameInput ? nameInput.value.trim() : "";
      var ok = true;
      if (!/^09\d{9}$/.test(phone)) {
        fieldError(form, "phone", "شماره را با ۰۹ و ۱۱ رقم وارد کنید.");
        ok = false;
      } else fieldError(form, "phone", "");
      if (password.length < 6) {
        fieldError(form, "password", "رمز باید دست‌کم ۶ نویسه باشد.");
        ok = false;
      } else fieldError(form, "password", "");
      if (mode === "register" && person.length < 2) {
        fieldError(form, "name", "نام را کامل‌تر بنویسید.");
        ok = false;
      } else if (mode === "register") fieldError(form, "name", "");
      if (!ok) return;
      var hello = document.getElementById("welcome-name");
      if (hello) hello.textContent = mode === "register" ? person : "مهمان مه‌نور";
      showPanel("auth-done");
    });
  }

  bindAuth("login-form", "login");
  bindAuth("register-form", "register");

  var note = document.getElementById("auth-note");
  document.querySelectorAll("[data-note]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      if (!note) return;
      note.hidden = false;
      note.textContent = btn.getAttribute("data-note");
    });
  });

  var savedKey = "mahnor-saved";
  function readSaved() {
    try {
      var parsed = JSON.parse(localStorage.getItem(savedKey) || "[]");
      return Array.isArray(parsed) ? parsed : [];
    } catch (error) {
      return [];
    }
  }
  function paintHearts(ids) {
    document.querySelectorAll(".heart").forEach(function (btn) {
      var on = ids.indexOf(btn.getAttribute("data-id")) !== -1;
      btn.setAttribute("aria-pressed", on ? "true" : "false");
    });
  }
  var saved = readSaved();
  paintHearts(saved);
  document.querySelectorAll(".heart").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var id = btn.getAttribute("data-id");
      var next = readSaved().filter(function (item) {
        return item !== id;
      });
      if (btn.getAttribute("aria-pressed") !== "true") next.push(id);
      localStorage.setItem(savedKey, JSON.stringify(next));
      paintHearts(next);
    });
  });

  function applyFilter(cat) {
    document.querySelectorAll(".filter").forEach(function (btn) {
      var on = btn.getAttribute("data-filter") === cat;
      btn.classList.toggle("is-on", on);
      btn.setAttribute("aria-pressed", on ? "true" : "false");
    });
    document.querySelectorAll(".product").forEach(function (card) {
      var show = cat === "all" || card.getAttribute("data-cat") === cat;
      card.classList.toggle("is-hidden", !show);
    });
  }

  document.querySelectorAll(".filter").forEach(function (btn) {
    btn.addEventListener("click", function () {
      applyFilter(btn.getAttribute("data-filter"));
    });
  });

  document.querySelectorAll("[data-open]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      applyFilter(btn.getAttribute("data-open"));
      var target = document.getElementById("products");
      if (target) target.scrollIntoView({ behavior: "smooth", block: "start" });
    });
  });

  var contact = document.getElementById("contact-form");
  if (contact) {
    contact.addEventListener("submit", function (event) {
      event.preventDefault();
      var person = contact.querySelector('[name="name"]').value.trim();
      var phone = contact.querySelector('[name="phone"]').value.trim();
      var message = contact.querySelector('[name="message"]').value.trim();
      var ok = true;
      if (person.length < 2) {
        fieldError(contact, "name", "نام لازم است.");
        ok = false;
      } else fieldError(contact, "name", "");
      if (!/^0\d{10}$/.test(phone)) {
        fieldError(contact, "phone", "شماره تماس معتبر نیست.");
        ok = false;
      } else fieldError(contact, "phone", "");
      if (message.length < 8) {
        fieldError(contact, "message", "پیام را کمی کامل‌تر بنویسید.");
        ok = false;
      } else fieldError(contact, "message", "");
      if (!ok) return;
      var done = document.getElementById("contact-done");
      var title = document.getElementById("contact-hello");
      if (title) title.textContent = "ممنون، " + person;
      contact.setAttribute("hidden", "");
      if (done) done.removeAttribute("hidden");
    });
  }

  /* قیمت طلا فقط وقتی بلوک قیمت در صفحه باشد (صفحهٔ home) */
  var hasPriceBlock =
    document.getElementById("prices") ||
    document.getElementById("price-updated") ||
    document.querySelector("[data-price]");
  if (!hasPriceBlock) {
    return;
  }

  var priceUrl = "/gold/prices/";
  var PRICE_ERROR = "سامانه قیمت طلا دچار مشکل شده است.";
  var PRODUCT_PRICE_UNKNOWN = "نامشخص";

  function formatToman(value) {
    return new Intl.NumberFormat("fa-IR").format(value);
  }

  function paintChange(node, change) {
    if (!node) return;
    if (change === null || change === undefined) {
      node.textContent = "";
      node.classList.remove("is-up", "is-down");
      return;
    }
    var up = Number(change) >= 0;
    node.classList.toggle("is-up", up);
    node.classList.toggle("is-down", !up);
    var formatted = new Intl.NumberFormat("fa-IR", {
      maximumFractionDigits: 2,
      minimumFractionDigits: 2,
    }).format(Math.abs(Number(change)));
    node.textContent = (up ? "▲ +" : "▼ −") + formatted + "٪";
  }

  function formatPriceUpdatedAt(date) {
    var datePart = new Intl.DateTimeFormat("fa-IR", {
      year: "numeric",
      month: "2-digit",
      day: "2-digit",
    }).format(date);
    var timePart = new Intl.DateTimeFormat("fa-IR", {
      hour: "2-digit",
      minute: "2-digit",
      second: "2-digit",
      hour12: false,
    }).format(date);
    return "آخرین به‌روزرسانی: " + datePart + " — " + timePart;
  }

  function updateProductPrices(gold18PerGram) {
    var perGram = Number(gold18PerGram);
    if (!perGram || perGram <= 0) return;

    document.querySelectorAll(".product[data-weight][data-wage]").forEach(function (card) {
      var weight = parseFloat(card.getAttribute("data-weight"));
      var wage = parseFloat(card.getAttribute("data-wage"));
      if (isNaN(weight) || isNaN(wage)) return;

      var total = Math.round(weight * perGram + wage);
      var node = card.querySelector("[data-product-price]");
      if (node) {
        node.textContent = formatToman(total) + " تومان";
      }
    });
  }

  function clearProductPrices() {
    document.querySelectorAll("[data-product-price]").forEach(function (node) {
      node.textContent = PRODUCT_PRICE_UNKNOWN;
    });
  }

  function showPriceError(message) {
    var msg = message || PRICE_ERROR;
    ["gold_18", "coin_emami", "coin_azadi"].forEach(function (key) {
      var valueNode = document.querySelector('[data-price="' + key + '"]');
      if (valueNode) valueNode.textContent = "—";
      paintChange(document.querySelector('[data-change="' + key + '"]'), null);
    });
    clearProductPrices();
    var updated = document.getElementById("price-updated");
    if (updated) {
      updated.textContent = msg;
      updated.classList.add("is-error");
    }
  }

  function paintPrices(data) {
    ["gold_18", "coin_emami", "coin_azadi"].forEach(function (key) {
      var item = data[key];
      if (!item) return;
      var valueNode = document.querySelector('[data-price="' + key + '"]');
      if (valueNode) valueNode.textContent = formatToman(item.value);
      paintChange(document.querySelector('[data-change="' + key + '"]'), item.change);
    });

    var gold18 = data.gold_18 && data.gold_18.value;
    if (gold18 != null) {
      updateProductPrices(gold18);
    }

    var updated = document.getElementById("price-updated");
    if (updated) {
      updated.classList.remove("is-error");
      var raw = data.created_at || data.updated_at || null;
      if (raw) {
        var dt = new Date(raw);
        if (!isNaN(dt.getTime())) {
          updated.textContent = formatPriceUpdatedAt(dt);
          return;
        }
      }
      updated.textContent = "آخرین به‌روزرسانی: —";
    }
  }

  function loadPrices() {
    fetch(priceUrl, {
      headers: { Accept: "application/json" },
      cache: "no-store",
    })
      .then(function (response) {
        return response.json().then(function (body) {
          return { ok: response.ok, status: response.status, body: body };
        });
      })
      .then(function (result) {
        if (!result.ok) {
          var detail =
            (result.body && result.body.detail) || PRICE_ERROR;
          showPriceError(detail);
          return;
        }
        paintPrices(result.body);
      })
      .catch(function () {
        showPriceError(PRICE_ERROR);
      });
  }

  loadPrices();
  window.setInterval(loadPrices, 30000);
})();
