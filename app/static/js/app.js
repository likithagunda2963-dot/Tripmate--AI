/* TripMate AI — Interactive Client Script
 * Zero API keys or secrets are ever stored or accessed on the client.
 */

(function () {
  "use strict";

  // Mobile menu toggle
  const menuBtn = document.getElementById("menuToggle");
  const navLinks = document.getElementById("navLinks");
  if (menuBtn && navLinks) {
    menuBtn.addEventListener("click", () => {
      navLinks.classList.toggle("open");
    });
  }

  // Planner form helpers
  const plannerForm = document.getElementById("plannerForm");
  if (plannerForm) {
    const startInput = document.getElementById("start_date");
    const endInput = document.getElementById("end_date");
    const dirtyFields = new Set();

    ["start_date", "end_date", "travelers", "budget"].forEach((id) => {
      const el = document.getElementById(id);
      if (el) {
        el.addEventListener("input", () => dirtyFields.add(id));
        el.addEventListener("change", () => dirtyFields.add(id));
      }
    });

    if (startInput && !startInput.value) {
      const sd = new Date();
      sd.setDate(sd.getDate() + 14);
      startInput.value = sd.toISOString().split("T")[0];
    }
    if (endInput && !endInput.value) {
      const ed = new Date();
      ed.setDate(ed.getDate() + 18);
      endInput.value = ed.toISOString().split("T")[0];
    }

    // Example prompt chips
    document.querySelectorAll("[data-example-prompt]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const nl = document.getElementById("natural_language_query");
        if (nl) nl.value = btn.dataset.examplePrompt || "";
        if (btn.dataset.origin) setVal("origin", btn.dataset.origin);
        if (btn.dataset.destination) setVal("destination", btn.dataset.destination);
        if (btn.dataset.travelers) {
          setVal("travelers", btn.dataset.travelers);
          dirtyFields.add("travelers");
        }
        if (btn.dataset.budget) {
          setVal("budget", btn.dataset.budget);
          dirtyFields.add("budget");
        }
        if (btn.dataset.style) {
          selectStyle(btn.dataset.style);
          dirtyFields.add("travel_style");
        }
        if (btn.dataset.days && startInput && endInput && startInput.value) {
          const sd = new Date(startInput.value);
          sd.setDate(sd.getDate() + Math.max(0, parseInt(btn.dataset.days, 10) - 1));
          endInput.value = sd.toISOString().split("T")[0];
          dirtyFields.add("start_date");
          dirtyFields.add("end_date");
        }
        if (btn.dataset.interests) {
          const wanted = btn.dataset.interests.split(",").map((s) => s.trim().toLowerCase());
          document.querySelectorAll(".interest-chip").forEach((c) => {
            c.classList.toggle("selected", wanted.includes((c.dataset.interest || "").toLowerCase()));
          });
          dirtyFields.add("interests");
        }
      });
    });

    // Style pills
    document.querySelectorAll(".style-pill").forEach((pill) => {
      pill.addEventListener("click", () => {
        selectStyle(pill.dataset.style);
        dirtyFields.add("travel_style");
      });
    });

    // Interest toggle chips
    document.querySelectorAll(".interest-chip").forEach((chip) => {
      chip.addEventListener("click", () => {
        chip.classList.toggle("selected");
        dirtyFields.add("interests");
      });
    });

    plannerForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const errBox = document.getElementById("plannerError");
      if (errBox) errBox.style.display = "none";

      const nlQuery = getVal("natural_language_query");
      const destination = getVal("destination");
      const useDefaults = !nlQuery; // If user used NL box only, let Travel Request Agent extract untouched fields

      const selectedStyle = document.querySelector(".style-pill.selected")?.dataset.style || "";
      const selectedInterests = Array.from(document.querySelectorAll(".interest-chip.selected")).map(
        (c) => c.dataset.interest
      );

      const payload = {
        natural_language_query: nlQuery,
        origin: getVal("origin"),
        destination,
        start_date: useDefaults || dirtyFields.has("start_date") ? getVal("start_date") : "",
        end_date: useDefaults || dirtyFields.has("end_date") ? getVal("end_date") : "",
        travelers:
          (useDefaults || dirtyFields.has("travelers")) && getVal("travelers")
            ? parseInt(getVal("travelers"), 10)
            : null,
        budget: getVal("budget") ? parseFloat(getVal("budget")) : null,
        travel_style: useDefaults || dirtyFields.has("travel_style") ? selectedStyle || null : null,
        interests: useDefaults || dirtyFields.has("interests") ? selectedInterests : [],
        additional_requirements: getVal("additional_requirements"),
      };

      if (!payload.natural_language_query && !payload.destination) {
        showPlannerError("Please enter a valid destination or describe your trip in the natural-language box.");
        return;
      }

      if (payload.start_date && payload.end_date && payload.end_date < payload.start_date) {
        showPlannerError("Please enter valid travel dates — the return date cannot precede departure.");
        return;
      }

      const overlay = document.getElementById("progressOverlay");
      const animPromise = runAgentProgressAnimation(overlay);

      try {
        const resp = await fetch("/api/plan-trip", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        });
        const data = await parseResponseSafely(resp);
        if (!resp.ok) {
          hideOverlay(overlay);
          showPlannerError(
            data.message ||
              data.detail ||
              `Server error (${resp.status}). Please check your inputs or server logs and try again.`
          );
          return;
        }
        if (!data.thread_id) {
          hideOverlay(overlay);
          showPlannerError("The server responded without a trip session ID. Please try again.");
          return;
        }
        await animPromise;
        completeAllProgressSteps();
        setTimeout(() => {
          window.location.href = `/results/${encodeURIComponent(data.thread_id)}`;
        }, 380);
      } catch (err) {
        hideOverlay(overlay);
        showPlannerError(
          "Could not reach the TripMate AI backend. Please verify the server is running and try again."
        );
      }
    });
  }

  // Results page interactions
  const dayTabs = document.querySelectorAll(".day-tab");
  if (dayTabs.length) {
    dayTabs.forEach((tab) => {
      tab.addEventListener("click", () => {
        dayTabs.forEach((t) => t.classList.remove("active"));
        tab.classList.add("active");
        const target = tab.dataset.dayTarget;
        document.querySelectorAll(".day-card").forEach((card) => {
          card.style.display = target === "all" || card.dataset.dayNumber === target ? "block" : "none";
        });
      });
    });
  }

  // Interactive Flight Selection highlight
  document.querySelectorAll(".flight-card").forEach((card) => {
    card.addEventListener("click", () => {
      document.querySelectorAll(".flight-card").forEach((c) => {
        c.classList.remove("selected-option");
        const pill = c.querySelector(".select-flight-pill");
        if (pill) {
          pill.textContent = "Select";
          pill.classList.remove("badge-emerald");
          pill.classList.add("badge-sky");
        }
      });
      card.classList.add("selected-option");
      const activePill = card.querySelector(".select-flight-pill");
      if (activePill) {
        activePill.textContent = "✓ Selected";
        activePill.classList.remove("badge-sky");
        activePill.classList.add("badge-emerald");
      }
    });
  });

  // Copy thread_id helper
  const copyBtn = document.getElementById("copyThreadBtn");
  if (copyBtn) {
    copyBtn.addEventListener("click", async () => {
      const tid = copyBtn.dataset.threadId || "";
      try {
        await navigator.clipboard.writeText(tid);
        const old = copyBtn.textContent;
        copyBtn.textContent = "✓ Copied!";
        setTimeout(() => (copyBtn.textContent = old), 1600);
      } catch (e) {
        /* ignore clipboard restrictions */
      }
    });
  }

  // Continue planning form
  const continueForm = document.getElementById("continueForm");
  if (continueForm) {
    document.querySelectorAll("[data-refine-prompt]").forEach((chip) => {
      chip.addEventListener("click", () => {
        const input = document.getElementById("continueMessage");
        if (input) input.value = chip.dataset.refinePrompt || "";
        if (chip.dataset.refineStyle) {
          const sel = document.getElementById("continueStyle");
          if (sel) sel.value = chip.dataset.refineStyle;
        }
        if (chip.dataset.refineBudget) {
          const b = document.getElementById("continueBudget");
          if (b) b.value = chip.dataset.refineBudget;
        }
      });
    });

    continueForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const threadId = continueForm.dataset.threadId;
      const errBox = document.getElementById("continueError");
      if (errBox) errBox.style.display = "none";

      const msg = getVal("continueMessage");
      if (!msg || msg.length < 3) {
        if (errBox) {
          errBox.textContent = "Please enter how you'd like to refine your trip.";
          errBox.style.display = "flex";
        }
        return;
      }

      const payload = {
        message: msg,
        budget: getVal("continueBudget") ? parseFloat(getVal("continueBudget")) : null,
        travel_style: getVal("continueStyle") || null,
        travelers: getVal("continueTravelers") ? parseInt(getVal("continueTravelers"), 10) : null,
      };

      const overlay = document.getElementById("progressOverlay");
      const animPromise = runAgentProgressAnimation(overlay);

      try {
        const resp = await fetch(`/api/trip/${encodeURIComponent(threadId)}/continue`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        });
        const data = await parseResponseSafely(resp);
        if (!resp.ok) {
          hideOverlay(overlay);
          if (errBox) {
            errBox.textContent =
              data.message ||
              data.detail ||
              `Could not update trip (HTTP ${resp.status}). Please try again.`;
            errBox.style.display = "flex";
          }
          return;
        }
        await animPromise;
        completeAllProgressSteps();
        setTimeout(() => {
          window.location.href = `/results/${encodeURIComponent(data.thread_id)}`;
        }, 350);
      } catch (err) {
        hideOverlay(overlay);
        if (errBox) {
          errBox.textContent = "Connection error while updating your trip. Please verify the server is running.";
          errBox.style.display = "flex";
        }
      }
    });
  }

  // Delete saved trips
  document.querySelectorAll("[data-delete-trip]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const tid = btn.dataset.deleteTrip;
      if (!tid || !confirm("Delete this saved trip session?")) return;
      try {
        const resp = await fetch(`/api/trip/${encodeURIComponent(tid)}`, { method: "DELETE" });
        if (resp.ok) {
          const card = document.getElementById(`trip-card-${tid}`);
          if (card) card.remove();
        }
      } catch (e) {
        alert("Unable to delete trip right now.");
      }
    });
  });

  // Render Budget Doughnut Chart using Chart.js if present
  const budgetCanvas = document.getElementById("budgetChart");
  if (budgetCanvas && window.BUDGET_CHART_DATA) {
    const items = window.BUDGET_CHART_DATA;
    if (typeof window.Chart !== "undefined") {
      new window.Chart(budgetCanvas, {
        type: "doughnut",
        data: {
          labels: items.map((i) => i.label),
          datasets: [
            {
              data: items.map((i) => i.amount),
              backgroundColor: items.map((i) => i.color),
              borderColor: "rgba(5, 10, 24, 0.9)",
              borderWidth: 3,
              hoverOffset: 8,
            },
          ],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          cutout: "68%",
          plugins: {
            legend: { display: false },
            tooltip: {
              backgroundColor: "rgba(10, 18, 40, 0.95)",
              titleColor: "#f8fafc",
              bodyColor: "#bae6fd",
              borderColor: "rgba(56, 189, 248, 0.35)",
              borderWidth: 1,
              padding: 12,
              callbacks: {
                label: (ctx) => {
                  const val = Math.round(ctx.raw).toLocaleString("en-IN");
                  return ` ₹${val}`;
                },
              },
            },
          },
        },
      });
    } else {
      // Clean CSS conic-gradient fallback if Chart.js CDN is offline
      let stop = 0;
      const total = items.reduce((sum, i) => sum + i.amount, 0) || 1;
      const segments = items.map((i) => {
        const start = stop;
        stop += (i.amount / total) * 100;
        return `${i.color} ${start.toFixed(1)}% ${stop.toFixed(1)}%`;
      });
      budgetCanvas.parentElement.style.background = `conic-gradient(${segments.join(", ")})`;
      budgetCanvas.parentElement.style.borderRadius = "50%";
      budgetCanvas.style.display = "none";
      const center = budgetCanvas.parentElement.querySelector(".chart-center");
      if (center) {
        center.style.background = "#0a1228";
        center.style.inset = "16%";
        center.style.borderRadius = "50%";
      }
    }
  }

  // Helpers
  async function parseResponseSafely(resp) {
    const contentType = resp.headers.get("content-type") || "";
    if (contentType.includes("application/json")) {
      try {
        return await resp.json();
      } catch (e) {
        return {};
      }
    }
    try {
      const text = await resp.text();
      return text ? { message: text.slice(0, 220) } : {};
    } catch (e) {
      return {};
    }
  }
  function getVal(id) {
    const el = document.getElementById(id);
    return el ? el.value.trim() : "";
  }
  function setVal(id, val) {
    const el = document.getElementById(id);
    if (el) el.value = val;
  }
  function selectStyle(styleName) {
    document.querySelectorAll(".style-pill").forEach((p) => {
      p.classList.toggle("selected", p.dataset.style === styleName);
    });
  }
  function showPlannerError(message) {
    const errBox = document.getElementById("plannerError");
    if (!errBox) return;
    errBox.innerHTML = `<span>⚠️</span><span>${escapeHtml(message)}</span>`;
    errBox.style.display = "flex";
    errBox.scrollIntoView({ behavior: "smooth", block: "center" });
  }
  function escapeHtml(str) {
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;");
  }

  function runAgentProgressAnimation(overlay) {
    if (!overlay) return Promise.resolve();
    overlay.classList.add("active");
    const steps = Array.from(overlay.querySelectorAll(".agent-progress-item"));
    const bar = overlay.querySelector(".progress-bar-fill");
    steps.forEach((s) => {
      s.classList.remove("active", "done");
      const ic = s.querySelector(".step-icon");
      if (ic) ic.textContent = ic.dataset.num || "•";
    });
    if (bar) bar.style.width = "6%";

    return new Promise((resolve) => {
      let i = 0;
      function tick() {
        if (i > 0 && steps[i - 1]) {
          steps[i - 1].classList.remove("active");
          steps[i - 1].classList.add("done");
          const ic = steps[i - 1].querySelector(".step-icon");
          if (ic) ic.textContent = "✓";
        }
        if (i < steps.length) {
          steps[i].classList.add("active");
          if (bar) bar.style.width = `${Math.round(((i + 0.65) / steps.length) * 94)}%`;
          i++;
          setTimeout(tick, 340);
        } else {
          if (bar) bar.style.width = "96%";
          resolve();
        }
      }
      tick();
    });
  }

  function completeAllProgressSteps() {
    const overlay = document.getElementById("progressOverlay");
    if (!overlay) return;
    overlay.querySelectorAll(".agent-progress-item").forEach((s) => {
      s.classList.remove("active");
      s.classList.add("done");
      const ic = s.querySelector(".step-icon");
      if (ic) ic.textContent = "✓";
    });
    const bar = overlay.querySelector(".progress-bar-fill");
    if (bar) bar.style.width = "100%";
  }

  function hideOverlay(overlay) {
    if (overlay) overlay.classList.remove("active");
  }
})();
