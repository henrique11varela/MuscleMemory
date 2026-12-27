/* Service worker registration, install prompt, theme toggle, offline indicator and exercise previews. */
(function () {
  "use strict";

  // --- CSRF header for unsafe requests -------------------------------------
  var csrfMeta = document.querySelector('meta[name="csrf-token"]');
  var csrfToken = csrfMeta ? csrfMeta.getAttribute("content") : "";

  if (typeof window.fetch === "function") {
    var baseFetch = window.fetch.bind(window);
    window.fetch = function (input, init) {
      init = init || {};
      var method = init.method || (input && input.method) || "GET";
      if (!/^(GET|HEAD|OPTIONS|TRACE)$/i.test(String(method).toUpperCase()) && csrfToken) {
        var headers = new Headers(init.headers || (input && input.headers) || undefined);
        if (!headers.has("X-CSRF-Token")) headers.set("X-CSRF-Token", csrfToken);
        init.headers = headers;
      }
      return baseFetch(input, init);
    };
  }

  // --- clear cached pages after logout (shared devices) -------------------
  if (document.body && document.body.dataset.clearCaches === "1" &&
      typeof caches !== "undefined" && caches.keys) {
    caches.keys().then(function (names) {
      names.forEach(function (name) {
        if (String(name).indexOf("muscle-memory-") === 0) caches.delete(name);
      });
    }).catch(function () {});
  }

  // --- service worker ------------------------------------------------------
  if ("serviceWorker" in navigator) {
    window.addEventListener("load", function () {
      navigator.serviceWorker.register("/sw.js", { scope: "/" }).catch(function (error) {
        console.warn("service worker registration failed", error);
      });
    });
  }

  // --- install prompt ------------------------------------------------------
  var installButton = document.getElementById("install");
  var deferredPrompt = null;

  window.addEventListener("beforeinstallprompt", function (event) {
    event.preventDefault();
    deferredPrompt = event;
    if (installButton) installButton.hidden = false;
  });

  if (installButton) {
    installButton.addEventListener("click", async function () {
      if (!deferredPrompt) return;
      deferredPrompt.prompt();
      await deferredPrompt.userChoice;
      deferredPrompt = null;
      installButton.hidden = true;
    });
  }

  window.addEventListener("appinstalled", function () {
    if (installButton) installButton.hidden = true;
  });

  // --- theme toggle --------------------------------------------------------
  var root = document.documentElement;
  var themeToggle = document.getElementById("theme-toggle");

  function effectiveTheme() {
    if (root.dataset.theme === "dark" || root.dataset.theme === "light") {
      return root.dataset.theme;
    }
    return window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches
      ? "dark"
      : "light";
  }

  if (themeToggle) {
    themeToggle.addEventListener("click", function () {
      var next = effectiveTheme() === "dark" ? "light" : "dark";
      root.dataset.theme = next;
      try {
        window.localStorage.setItem("muscle-memory-theme", next);
      } catch (error) {
        /* storage unavailable: theme still applies for this page */
      }
    });
  }



  // --- delete confirmation dialog -----------------------------------------
  var confirmDialog = document.getElementById("confirm-dialog");
  var pendingConfirm = null;

  function closeConfirmDialog() {
    if (!confirmDialog) return;
    if (typeof confirmDialog.close === "function") {
      if (confirmDialog.open) confirmDialog.close();
    } else {
      confirmDialog.removeAttribute("open");
    }
  }

  function openConfirmDialog(title, message, onConfirm) {
    if (!confirmDialog) {
      if (window.confirm(message)) onConfirm();
      return;
    }
    var titleEl = confirmDialog.querySelector("[data-confirm-title]");
    var messageEl = confirmDialog.querySelector("[data-confirm-message]");
    if (titleEl) titleEl.textContent = title;
    if (messageEl) messageEl.textContent = message;
    pendingConfirm = onConfirm;
    confirmDialog.returnValue = "";
    if (typeof confirmDialog.showModal === "function") {
      if (!confirmDialog.open) confirmDialog.showModal();
    } else {
      confirmDialog.setAttribute("open", "");
    }
    var cancel = confirmDialog.querySelector("[data-confirm-cancel]");
    if (cancel) cancel.focus();
  }

  if (confirmDialog) {
    var cancelButton = confirmDialog.querySelector("[data-confirm-cancel]");
    var acceptButton = confirmDialog.querySelector("[data-confirm-accept]");
    if (cancelButton) {
      cancelButton.addEventListener("click", function () {
        pendingConfirm = null;
        confirmDialog.returnValue = "cancel";
        closeConfirmDialog();
      });
    }
    if (acceptButton) {
      acceptButton.addEventListener("click", function () {
        confirmDialog.returnValue = "confirm";
        closeConfirmDialog();
      });
    }
    confirmDialog.addEventListener("click", function (event) {
      if (event.target === confirmDialog) {
        pendingConfirm = null;
        confirmDialog.returnValue = "cancel";
        closeConfirmDialog();
      }
    });
    confirmDialog.addEventListener("close", function () {
      var action = pendingConfirm;
      pendingConfirm = null;
      if (action && confirmDialog.returnValue === "confirm") action();
    });
  }

  document.addEventListener("submit", function (event) {
    if (event.defaultPrevented) return;
    var form = event.target;
    if (!form || form.tagName !== "FORM") return;
    var submitter = event.submitter || null;
    var host = submitter && submitter.hasAttribute("data-confirm") ? submitter : form;
    var message = host.getAttribute("data-confirm");
    if (!message) return;
    if (form.dataset.confirmed === "1") {
      delete form.dataset.confirmed;
      return;
    }
    event.preventDefault();
    var title = host.getAttribute("data-confirm-title") || "Are you sure?";
    openConfirmDialog(title, message, function () {
      form.dataset.confirmed = "1";
      if (typeof form.requestSubmit === "function") {
        try {
          form.requestSubmit(submitter);
          return;
        } catch (error) {
          /* fall through to form.submit() */
        }
      }
      form.submit();
    });
  });

  // --- offline indicator (writes are online-only) -------------------------
  var offlineBanner = document.getElementById("offline-banner");

  function updateOfflineBanner() {
    if (offlineBanner) offlineBanner.hidden = !!navigator.onLine;
  }

  window.addEventListener("online", updateOfflineBanner);
  window.addEventListener("offline", updateOfflineBanner);
  updateOfflineBanner();

  document.addEventListener("submit", function (event) {
    if (navigator.onLine) return;
    if (event.defaultPrevented) return;
    var form = event.target;
    if (!form || form.tagName !== "FORM") return;
    if ((form.method || "get").toLowerCase() !== "post") return;
    event.preventDefault();
    window.alert("You are offline: this change needs a connection.");
  });

  // --- exercise quick-preview dialog --------------------------------------
  var dialog = document.getElementById("preview-dialog");
  if (dialog) {
    var titleEl = dialog.querySelector("[data-preview-title]");
    var bodyEl = dialog.querySelector("[data-preview-body]");
    var linkEl = dialog.querySelector("[data-preview-link]");
    var closeButton = dialog.querySelector("[data-preview-close]");

    var makeEl = function (tag, className, text) {
      var node = document.createElement(tag);
      if (className) node.className = className;
      if (text !== undefined && text !== null) node.textContent = text;
      return node;
    };

    var renderPreview = function (entry) {
      if (!bodyEl) return;
      bodyEl.textContent = "";
      if (titleEl) titleEl.textContent = entry.name || "Exercise";

      var media = (entry.media || []).slice(0, 3);
      if (media.length) {
        var mediaWrap = makeEl("div", "preview-media");
        media.forEach(function (item) {
          var img = document.createElement("img");
          img.src = "/" + item.url;
          img.alt = entry.name + (item.frame ? " " + item.frame : "");
          img.loading = "lazy";
          mediaWrap.appendChild(img);
        });
        bodyEl.appendChild(mediaWrap);
      }

      var chips = makeEl("div", "chips");
      if (entry.pattern) chips.appendChild(makeEl("span", "badge accent", entry.pattern.replace(/_/g, " ")));
      if (entry.level) chips.appendChild(makeEl("span", "badge", entry.level));
      if (entry.mechanics) chips.appendChild(makeEl("span", "badge", entry.mechanics));
      if (entry.equipment && entry.equipment.length) {
        chips.appendChild(makeEl("span", "badge", entry.equipment.join(", ").replace(/_/g, " ")));
      } else {
        chips.appendChild(makeEl("span", "badge", "bodyweight"));
      }
      bodyEl.appendChild(chips);

      var cues = entry.cues || [];
      if (cues.length) {
        bodyEl.appendChild(makeEl("h3", "", "How to do it"));
        var list = makeEl("ol", "cues small");
        cues.forEach(function (cue) {
          list.appendChild(makeEl("li", "", cue));
        });
        bodyEl.appendChild(list);
      }

      var mistakes = entry.commonMistakes || [];
      if (mistakes.length) {
        bodyEl.appendChild(makeEl("h3", "", "Common mistakes"));
        var mistakesList = makeEl("ul", "small");
        mistakes.forEach(function (mistake) {
          mistakesList.appendChild(makeEl("li", "", mistake));
        });
        bodyEl.appendChild(mistakesList);
      }

      if (linkEl) linkEl.href = "/exercises/" + encodeURIComponent(entry.id || "");
    };

    document.querySelectorAll("[data-preview-exercise]").forEach(function (button) {
      button.addEventListener("click", function () {
        var id = button.getAttribute("data-preview-exercise");
        var name = button.getAttribute("data-preview-name");
        if (titleEl) titleEl.textContent = name || "Exercise";
        if (bodyEl) bodyEl.textContent = "Loading…";
        if (linkEl) linkEl.href = "/exercises/" + encodeURIComponent(id);
        if (typeof dialog.showModal === "function") {
          if (!dialog.open) dialog.showModal();
        } else {
          dialog.setAttribute("open", "");
        }
        fetch("/api/exercises/" + encodeURIComponent(id))
          .then(function (response) {
            if (!response.ok) throw new Error("not found");
            return response.json();
          })
          .then(renderPreview)
          .catch(function () {
            if (bodyEl) bodyEl.textContent = "Could not load the preview.";
          });
      });
    });

    if (closeButton) {
      closeButton.addEventListener("click", function () {
        if (typeof dialog.close === "function") dialog.close();
        else dialog.removeAttribute("open");
      });
    }
    dialog.addEventListener("click", function (event) {
      if (event.target === dialog && typeof dialog.close === "function") dialog.close();
    });
  }
})();
