/* Active-workout helpers: timers, rest feedback, set autosave and calculators. */
(function () {
  "use strict";

  // --- elapsed timer -------------------------------------------------------
  var elapsed = document.getElementById("elapsed");
  if (elapsed) {
    var startedAt = new Date(elapsed.dataset.startedAt).getTime();
    var renderElapsed = function () {
      var seconds = Math.max(0, Math.floor((Date.now() - startedAt) / 1000));
      var mins = String(Math.floor(seconds / 60)).padStart(2, "0");
      var secs = String(seconds % 60).padStart(2, "0");
      elapsed.textContent = mins + ":" + secs;
    };
    renderElapsed();
    window.setInterval(renderElapsed, 1000);
  }

  // --- rest timer ----------------------------------------------------------
  var restBox = document.getElementById("rest-timer");
  var remainingEl = document.getElementById("rest-remaining");
  var progressEl = document.getElementById("rest-progress-bar");
  var pauseButton = document.getElementById("rest-pause");
  var restKey = "muscle-memory-rest";
  var restEnd = 0;
  var restTotal = 0;
  var restPaused = false;
  var restRemaining = 0;
  var restInterval = null;

  function saveRest() {
    try {
      window.localStorage.setItem(restKey, JSON.stringify({
        end: restEnd, total: restTotal, paused: restPaused, remaining: restRemaining,
      }));
    } catch (error) { /* storage unavailable */ }
  }

  function restBeep() {
    if (!restBox || restBox.dataset.sound !== "1") return;
    try {
      var AudioCtx = window.AudioContext || window.webkitAudioContext;
      if (!AudioCtx) return;
      var ctx = new AudioCtx();
      var osc = ctx.createOscillator();
      var gain = ctx.createGain();
      osc.frequency.value = 880;
      osc.connect(gain);
      gain.connect(ctx.destination);
      gain.gain.setValueAtTime(0.0001, ctx.currentTime);
      gain.gain.exponentialRampToValueAtTime(0.2, ctx.currentTime + 0.02);
      gain.gain.exponentialRampToValueAtTime(0.0001, ctx.currentTime + 0.5);
      osc.start();
      osc.stop(ctx.currentTime + 0.55);
    } catch (error) { /* audio unavailable */ }
    if (restBox.dataset.vibration === "1" && navigator.vibrate) {
      try { navigator.vibrate([180, 80, 180]); } catch (error) { /* ignore */ }
    }
  }

  function tickRest() {
    if (!remainingEl) return;
    var left;
    if (restPaused) {
      left = Math.max(0, Math.ceil(restRemaining / 1000));
    } else {
      left = Math.max(0, Math.ceil((restEnd - Date.now()) / 1000));
    }
    remainingEl.textContent = String(left);
    if (progressEl) {
      var pct = restTotal > 0
        ? Math.max(0, Math.min(100, ((restPaused ? restRemaining : restEnd - Date.now()) /
            (restTotal * 1000)) * 100)) : 0;
      progressEl.style.width = pct.toFixed(1) + "%";
    }
    if (left <= 0) {
      var wasRunning = !restPaused;
      clearRest();
      if (wasRunning) restBeep();
    }
  }

  function clearRest() {
    restEnd = 0;
    restTotal = 0;
    restPaused = false;
    restRemaining = 0;
    try { window.localStorage.removeItem(restKey); } catch (error) { /* ignore */ }
    if (restInterval) {
      window.clearInterval(restInterval);
      restInterval = null;
    }
    if (progressEl) progressEl.style.width = "0%";
    if (restBox) restBox.hidden = true;
  }

  function startRest(seconds) {
    if (!restBox) return;
    restTotal = Math.max(1, Number(seconds) || 90);
    restEnd = Date.now() + restTotal * 1000;
    restPaused = false;
    restRemaining = 0;
    restBox.hidden = false;
    if (pauseButton) pauseButton.textContent = "Pause";
    saveRest();
    tickRest();
    if (!restInterval) restInterval = window.setInterval(tickRest, 500);
  }

  if (restBox) {
    try {
      var saved = JSON.parse(window.localStorage.getItem(restKey) || "null");
      if (saved && (saved.paused ? saved.remaining > 0 : saved.end > Date.now())) {
        restEnd = saved.end || 0;
        restTotal = saved.total || 90;
        restPaused = !!saved.paused;
        restRemaining = saved.remaining || 0;
        restBox.hidden = false;
        if (pauseButton) pauseButton.textContent = restPaused ? "Resume" : "Pause";
        tickRest();
        restInterval = window.setInterval(tickRest, 500);
      }
    } catch (error) { /* ignore malformed storage */ }
    var addButton = document.getElementById("rest-add");
    if (addButton) {
      addButton.addEventListener("click", function () {
        if (!restEnd) return;
        if (restPaused) {
          restRemaining += 15000;
        } else {
          restEnd += 15000;
        }
        restTotal += 15;
        saveRest();
        tickRest();
      });
    }
    var skipButton = document.getElementById("rest-skip");
    if (skipButton) skipButton.addEventListener("click", clearRest);
    if (pauseButton) {
      pauseButton.addEventListener("click", function () {
        if (!restEnd && !restPaused) return;
        if (restPaused) {
          restEnd = Date.now() + restRemaining;
          restPaused = false;
          pauseButton.textContent = "Pause";
        } else {
          restRemaining = Math.max(0, restEnd - Date.now());
          restPaused = true;
          pauseButton.textContent = "Resume";
        }
        saveRest();
        tickRest();
      });
    }
  }

  // --- set autosave (with offline queue) -----------------------------------
  function numberOrNull(value) {
    if (value === null || value === undefined) return null;
    var text = String(value).trim();
    if (text === "") return null;
    return Number(text);
  }

  function buildPayload(form) {
    var payload = {};
    ["weight", "reps", "rpe", "duration_seconds", "distance_m"].forEach(function (name) {
      if (form.elements[name]) payload[name] = numberOrNull(form.elements[name].value);
    });
    if (form.elements.completed) payload.completed = !!form.elements.completed.checked;
    if (form.elements.set_type) payload.set_type = form.elements.set_type.value;
    return payload;
  }

  document.querySelectorAll("form.js-set-form").forEach(function (form) {
    form.addEventListener("submit", async function (event) {
      if (event.submitter && event.submitter.hasAttribute("formaction")) return;
      event.preventDefault();
      var row = form.closest("[data-set-id]");
      if (!row) return;
      var setId = row.dataset.setId;
      var payload = buildPayload(form);
      var url = "/api/workout-sets/" + setId;
      try {
        var csrfMeta = document.querySelector('meta[name="csrf-token"]');
        var headers = { "Content-Type": "application/json" };
        if (csrfMeta) headers["X-CSRF-Token"] = csrfMeta.getAttribute("content");
        var response = await fetch(url, {
          method: "PATCH",
          headers: headers,
          body: JSON.stringify(payload),
        });
        var data = await response.json().catch(function () { return {}; });
        if (!response.ok) {
          window.alert(data.error || "Could not save that set.");
          return;
        }
      } catch (error) {
        window.alert("Network error: the set was not saved. Check your connection.");
        return;
      }
      if (payload.completed) {
        row.classList.add("done");
        if (restBox && restBox.dataset.autoStart === "1") {
          var card = form.closest(".workout-exercise");
          startRest(card ? Number(card.dataset.rest || restBox.dataset.rest) : restBox.dataset.rest);
        }
      } else {
        row.classList.remove("done");
      }
    });
  });

  // --- calculators ---------------------------------------------------------
  function plateMath(target, bar, plates) {
    if (!(target >= bar) || !bar) return null;
    var perSide = Math.round(((target - bar) / 2) * 100) / 100;
    var remaining = perSide;
    var chosen = [];
    plates.slice().sort(function (a, b) { return b - a; }).forEach(function (plate) {
      var count = 0;
      while (remaining + 1e-9 >= plate && count < 10) {
        chosen.push(plate);
        remaining = Math.round((remaining - plate) * 100) / 100;
        count += 1;
      }
    });
    var loaded = bar + 2 * chosen.reduce(function (a, b) { return a + b; }, 0);
    return { perSide: perSide, plates: chosen, loaded: Math.round(loaded * 100) / 100,
             remainder: Math.round((target - loaded) * 100) / 100 };
  }

  function formatNumber(value) {
    return Number.isInteger(value) ? String(value) : String(Math.round(value * 100) / 100);
  }

  var calcPanel = document.querySelector(".calculator-panel");
  if (calcPanel) {
    var barWeight = Number(calcPanel.dataset.barWeight || 20);
    var plates = (calcPanel.dataset.plates || "25,20,15,10,5,2.5,1.25")
      .split(",").map(Number).filter(function (n) { return n > 0; });
    var plateButton = document.getElementById("calc-plate-run");
    if (plateButton) {
      plateButton.addEventListener("click", function () {
        var target = Number(document.getElementById("calc-plate-weight").value || 0);
        var out = document.getElementById("calc-plate-result");
        if (!target || target < barWeight) {
          out.textContent = "Target must be at least the bar weight (" + formatNumber(barWeight) + ").";
          return;
        }
        var result = plateMath(target, barWeight, plates);
        var perSide = result.plates.length ? result.plates.map(formatNumber).join(" + ") : "bar only";
        out.textContent = "Per side: " + perSide + " → " + formatNumber(result.loaded) + " loaded" +
          (result.remainder ? " (" + formatNumber(result.remainder) + " short)" : " ✓");
      });
    }
    var oneRmButton = document.getElementById("calc-1rm-run");
    if (oneRmButton) {
      oneRmButton.addEventListener("click", function () {
        var weight = Number(document.getElementById("calc-1rm-weight").value || 0);
        var reps = Number(document.getElementById("calc-1rm-reps").value || 0);
        var out = document.getElementById("calc-1rm-result");
        if (weight <= 0 || reps < 1) {
          out.textContent = "Enter a weight and reps.";
          return;
        }
        var epley = weight * (1 + reps / 30);
        var brzycki = reps < 37 ? weight * 36 / (37 - reps) : weight;
        var rows = [50, 60, 70, 80, 90].map(function (pct) {
          return pct + "% " + formatNumber(Math.round(epley * pct / 100 * 10) / 10);
        });
        out.textContent = "Epley " + formatNumber(Math.round(epley * 10) / 10) + " · Brzycki " +
          formatNumber(Math.round(brzycki * 10) / 10) + " · " + rows.join(", ");
      });
    }
  }
})();
