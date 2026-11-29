/**
 * جستجوی AJAX بدون از دست رفتن کرسر + پولینگ لیست staff
 */
(function () {
  var form = document.getElementById("staff-search-form");
  var input = document.getElementById("staff-search-input");
  var results = document.getElementById("staff-results");
  if (!form || !results) return;

  var timer = null;
  var DELAY = 280;
  var lastLatestId = parseInt(results.getAttribute("data-latest-id") || "0", 10) || 0;
  var pollUrl = results.getAttribute("data-poll-url") || "";
  var pollMs = 8000;

  function buildUrl() {
    return form.action + "?" + new URLSearchParams(new FormData(form)).toString();
  }

  function updateCounts(counts) {
    if (!counts) return;
    Object.keys(counts).forEach(function (key) {
      var el = document.querySelector('[data-count-key="' + key + '"]');
      if (el) el.textContent = "(" + counts[key] + ")";
    });
  }

  function fetchResults(pushHistory) {
    var url = buildUrl();
    var caret = input ? input.selectionStart : null;
    var val = input ? input.value : "";

    fetch(url, {
      headers: { "X-Requested-With": "XMLHttpRequest" },
      credentials: "same-origin",
    })
      .then(function (r) {
        if (!r.ok) throw new Error("bad status");
        return r.text();
      })
      .then(function (html) {
        results.innerHTML = html;
        if (pushHistory && window.history && window.history.replaceState) {
          window.history.replaceState(null, "", url);
        }
        if (input) {
          input.focus();
          try {
            var pos = caret != null ? caret : val.length;
            input.setSelectionRange(pos, pos);
          } catch (e) {}
        }
      })
      .catch(function () {});
  }

  if (input) {
    input.addEventListener("input", function () {
      clearTimeout(timer);
      timer = setTimeout(function () {
        fetchResults(true);
      }, DELAY);
    });
  }

  form.addEventListener("submit", function (e) {
    e.preventDefault();
    clearTimeout(timer);
    fetchResults(true);
  });

  function poll() {
    if (!pollUrl) return;
    fetch(pollUrl, {
      headers: { "X-Requested-With": "XMLHttpRequest", Accept: "application/json" },
      credentials: "same-origin",
    })
      .then(function (r) {
        return r.json();
      })
      .then(function (data) {
        if (data.counts) updateCounts(data.counts);
        var lid = parseInt(data.latest_id || 0, 10) || 0;
        if (lid && lid !== lastLatestId) {
          lastLatestId = lid;
          fetchResults(false);
        }
      })
      .catch(function () {});
  }

  if (pollUrl) {
    setInterval(poll, pollMs);
  }
})();
