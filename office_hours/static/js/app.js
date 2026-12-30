/* Office Hours portal — every screen wired to the platform APIs. */
(function () {
  "use strict";

  var TOKEN_KEY = "oh_tokens";
  var page = document.body.dataset.page || "";

  /* ------------------------------------------------------------------ core */

  function storeTokens(pair) {
    if (pair && pair.access) {
      localStorage.setItem(TOKEN_KEY, JSON.stringify({ access: pair.access, refresh: pair.refresh }));
    }
  }
  function accessToken() {
    try { return (JSON.parse(localStorage.getItem(TOKEN_KEY)) || {}).access || ""; }
    catch (e) { return ""; }
  }
  function refreshToken() {
    try { return (JSON.parse(localStorage.getItem(TOKEN_KEY)) || {}).refresh || ""; }
    catch (e) { return ""; }
  }
  function clearTokens() { localStorage.removeItem(TOKEN_KEY); }

  async function api(path, options) {
    options = options || {};
    var headers = { "Content-Type": "application/json", "X-CSRFToken": window.CSRF_TOKEN || "" };
    if (accessToken()) headers["Authorization"] = "Bearer " + accessToken();
    var response = await fetch(path, {
      method: options.method || (options.body ? "POST" : "GET"),
      headers: headers,
      body: options.body ? JSON.stringify(options.body) : undefined,
      credentials: "same-origin"
    });
    if (response.status === 401 && !options.noRedirect) {
      clearTokens();
      if (page !== "login" && page !== "register" && page !== "landing") {
        window.location.href = "/login";
      }
    }
    var data = {};
    try { data = await response.json(); } catch (e) { data = {}; }
    if (!response.ok) {
      var message = data.detail || data.error || ("Request failed (" + response.status + ")");
      var error = new Error(message);
      error.status = response.status;
      error.payload = data;
      throw error;
    }
    return data;
  }

  function toast(message, kind) {
    var region = document.querySelector("[data-toasts]");
    if (!region) return;
    var el = document.createElement("div");
    el.className = "toast" + (kind ? " is-" + kind : "");
    el.textContent = message;
    region.appendChild(el);
    setTimeout(function () { el.remove(); }, 4200);
  }

  function escapeHtml(value) {
    var entities = {
      "&": "\u0026amp;", "<": "\u0026lt;", ">": "\u0026gt;",
      '"': "\u0026quot;", "'": "\u0026#39;"
    };
    return String(value == null ? "" : value).replace(/[&<>"']/g, function (ch) {
      return entities[ch];
    });
  }

  function setLoading(button, loading) {
    if (!button) return;
    if (loading) {
      button.dataset.label = button.textContent;
      button.classList.add("is-loading");
      button.disabled = true;
      button.innerHTML = '<span class="spinner" aria-hidden="true"></span>' + escapeHtml(button.dataset.label);
    } else {
      button.classList.remove("is-loading");
      button.disabled = false;
      if (button.dataset.label) button.textContent = button.dataset.label;
    }
  }

  async function copyText(text) {
    try {
      await navigator.clipboard.writeText(text);
      toast("Copied to clipboard", "success");
    } catch (e) {
      var area = document.createElement("textarea");
      area.value = text;
      document.body.appendChild(area);
      area.select();
      document.execCommand("copy");
      area.remove();
      toast("Copied to clipboard", "success");
    }
  }

  function substitute(template, variables) {
    return String(template || "").replace(/\{\{\s*([a-zA-Z0-9_]+)\s*\}\}/g, function (_m, key) {
      return variables[key] != null ? String(variables[key]) : "";
    });
  }

  var BADGE_CLASS = {
    queued: "badge-info", accepted: "badge-success", delivered: "badge-success",
    failed: "badge-danger", blocked_24h_window: "badge-warning", duplicate_suppressed: "badge-neutral",
    review: "badge-info", held: "badge-warning", dismissed: "badge-neutral", takeover: "badge-warning",
    unknown: "badge-warning", cancelled: "badge-neutral", sent: "badge-success", not_sent: "badge-neutral",
    pending: "badge-warning", connected: "badge-success", error: "badge-danger"
  };
  function badge(label, value) {
    var key = String(value || "").toLowerCase();
    return '<span class="badge ' + (BADGE_CLASS[key] || "badge-neutral") + '">' + escapeHtml(label) + "</span>";
  }

  /* ---------------------------------------------------- approval banner */

  function initApprovalBanner() {
    if (!(window.APP_STATE && window.APP_STATE.authenticated && !window.APP_STATE.approved)) return;
    var banner = document.createElement("div");
    banner.className = "approval-banner";
    banner.innerHTML =
      '<div class="container" style="display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap">' +
        '<span><strong>Your account is pending approval.</strong> You can explore the dashboard, but actions are disabled until an administrator approves you. This page checks again every 5 seconds.</span>' +
        '<a class="btn btn-small btn-secondary" href="/pending">Check status</a>' +
      '</div>';
    var header = document.querySelector(".site-header");
    if (header) header.insertAdjacentElement("afterend", banner);
    else document.body.prepend(banner);
    document.body.classList.add("is-pending");
    // Disable interactive controls (keep navigation and sign-out working).
    document.querySelectorAll("button, input, select, textarea").forEach(function (el) {
      if (el.closest("[data-logout]")) return;
      if (el.closest(".site-header")) return;
      if (el.type === "button" && el.dataset.navToggle) return;
      el.disabled = true;
    });
    document.querySelectorAll("form").forEach(function (form) {
      form.addEventListener("submit", function (event) {
        event.preventDefault();
        toast("Account pending administrator approval", "error");
      }, true);
    });
  }
  initApprovalBanner();

  /* --------------------------------------------------------------- chrome */

  var navToggle = document.querySelector("[data-nav-toggle]");
  if (navToggle) {
    navToggle.addEventListener("click", function () {
      var menu = document.getElementById("nav-menu");
      var open = menu.classList.toggle("is-open");
      navToggle.setAttribute("aria-expanded", open ? "true" : "false");
    });
  }
  document.querySelectorAll("[data-logout]").forEach(function (button) {
    button.addEventListener("click", function () {
      clearTokens();
      window.location.href = "/login";
    });
  });

  /* ----------------------------------------------------------------- auth */

  function validateEmail(value) { return /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(value); }

  function fieldError(form, name, message) {
    var field = form.querySelector('[name="' + name + '"]');
    if (!field) return;
    var wrap = field.closest(".field");
    if (!wrap) return;
    wrap.classList.toggle("has-error", Boolean(message));
    var slot = wrap.querySelector(".field-error");
    if (slot) slot.textContent = message || "";
  }

  function initAuthForm(kind) {
    var form = document.querySelector("[data-auth-form]");
    if (!form) return;
    var alertSlot = document.querySelector("[data-form-alert]");
    form.addEventListener("submit", async function (event) {
      event.preventDefault();
      if (alertSlot) alertSlot.innerHTML = "";
      var email = form.elements["email"].value.trim();
      var password = form.elements["password"].value;
      var valid = true;
      fieldError(form, "email", "");
      fieldError(form, "password", "");
      if (!validateEmail(email)) { fieldError(form, "email", "Enter a valid email address"); valid = false; }
      if (kind === "register" && password.length < 10) {
        fieldError(form, "password", "Use at least 10 characters"); valid = false;
      } else if (!password) {
        fieldError(form, "password", "Password is required"); valid = false;
      }
      if (kind === "register" && form.elements["name"].value.trim().length === 0) {
        fieldError(form, "name", "Tell us what to call you"); valid = false;
      }
      if (!valid) return;
      var button = form.querySelector("button[type=submit]");
      setLoading(button, true);
      try {
        var payload = { email: email, password: password };
        if (kind === "register") payload.name = form.elements["name"].value.trim();
        var result = await api("/api/auth/" + (kind === "register" ? "register" : "login"), {
          body: payload, noRedirect: true
        });
        storeTokens(result);
        window.location.href = kind === "register" ? "/dashboard" : "/dashboard";
      } catch (error) {
        if (alertSlot) {
          alertSlot.innerHTML = '<div class="alert alert-error">' + escapeHtml(error.message) + "</div>";
        } else {
          toast(error.message, "error");
        }
        setLoading(button, false);
      }
    });
  }
  if (page === "login") initAuthForm("login");
  if (page === "register") initAuthForm("register");

  /* ------------------------------------------------------------- packages */

  async function initPackages() {
    var grid = document.querySelector("[data-packages]");
    if (!grid) return;
    grid.innerHTML = '<p class="muted">Loading packages…</p>';
    try {
      var data = await api("/api/packages");
      var activeCode = data.active ? data.active.package.code : null;
      grid.innerHTML = data.packages.map(function (pkg) {
        var featured = pkg.code === "pro";
        return (
          '<article class="card card-hover price-card' + (featured ? " is-featured" : "") + '">' +
          (featured ? '<span class="price-badge">Most popular</span>' : "") +
          "<h3>" + escapeHtml(pkg.name) + "</h3>" +
          '<p class="muted">' + escapeHtml(pkg.tagline) + "</p>" +
          '<div class="price-amount">' + escapeHtml(pkg.price_label || "Free") + "</div>" +
          '<ul class="feature-list">' + pkg.features.map(function (f) {
            return "<li>" + escapeHtml(f) + "</li>";
          }).join("") + "</ul>" +
          '<button class="btn ' + (activeCode === pkg.code ? "btn-secondary" : "btn-primary") + ' btn-block" ' +
          'data-select-package="' + escapeHtml(pkg.code) + '">' +
          (activeCode === pkg.code ? "Current package" : "Select package") + "</button>" +
          "</article>"
        );
      }).join("");
      grid.querySelectorAll("[data-select-package]").forEach(function (button) {
        button.addEventListener("click", async function () {
          setLoading(button, true);
          try {
            await api("/api/packages/activate", { body: { code: button.dataset.selectPackage } });
            toast("Package activated", "success");
            window.location.href = "/onboarding";
          } catch (error) {
            toast(error.message, "error");
            setLoading(button, false);
          }
        });
      });
    } catch (error) {
      grid.innerHTML = '<div class="alert alert-error">' + escapeHtml(error.message) + "</div>";
    }
  }
  if (page === "packages") initPackages();

  /* ------------------------------------------------------------ onboarding */

  function initOnboarding() {
    var root = document.querySelector("[data-onboarding]");
    if (!root) return;

    root.querySelectorAll("[data-wizard-tab]").forEach(function (tab) {
      tab.addEventListener("click", function () {
        root.querySelectorAll("[data-wizard-tab]").forEach(function (t) {
          t.classList.toggle("is-active", t === tab);
          t.setAttribute("aria-selected", t === tab ? "true" : "false");
        });
        root.querySelectorAll("[data-wizard-panel]").forEach(function (panel) {
          panel.hidden = panel.dataset.wizardPanel !== tab.dataset.wizardTab;
        });
      });
    });

    root.querySelectorAll("[data-reveal]").forEach(function (button) {
      button.addEventListener("click", function () {
        var input = document.getElementById(button.dataset.reveal);
        var showing = input.type === "text";
        input.type = showing ? "password" : "text";
        button.textContent = showing ? "Show" : "Hide";
      });
    });

    root.querySelectorAll("[data-copy]").forEach(function (button) {
      button.addEventListener("click", function () {
        var target = document.querySelector(button.dataset.copy);
        copyText(target ? target.textContent.trim() : button.dataset.copyValue || "");
      });
    });

    var callbackSlot = root.querySelector("[data-callback-url]");
    if (callbackSlot) {
      var base = window.location.origin;
      callbackSlot.textContent = base + "/api/webhooks/whatsapp/{phone_number_id}";
      var gmailSlot = root.querySelector("[data-callback-url-gmail]");
      if (gmailSlot) gmailSlot.textContent = base + "/api/webhooks/gmail";
    }

    root.querySelectorAll("[data-credential-form]").forEach(function (form) {
      var statusBadge = form.querySelector("[data-conn-status]");
      var scriptPanel = root.querySelector('[data-script-panel="' + form.dataset.credentialForm + '"]');
      var scriptCode = scriptPanel ? scriptPanel.querySelector("[data-script-code]") : null;
      var saveButton = form.querySelector("[data-save-credentials]");
      var testButton = form.querySelector("[data-test-connection]");

      function setStatus(state, label) {
        if (!statusBadge) return;
        statusBadge.outerHTML = badge(label, state).replace('class="badge', 'data-conn-status class="badge');
        statusBadge = form.querySelector("[data-conn-status]");
      }

      form.addEventListener("submit", async function (event) {
        event.preventDefault();
        setLoading(saveButton, true);
        var credentials = {};
        form.querySelectorAll("[data-cred-field]").forEach(function (input) {
          if (input.value.trim()) credentials[input.dataset.credField] = input.value.trim();
        });
        try {
          var result = await api("/api/connections/create", {
            body: {
              channel: form.dataset.credentialForm,
              account_id: form.querySelector("[data-account-ref]").value.trim(),
              credentials: credentials
            }
          });
          setStatus("connected", result.connection.connection_status);
          if (scriptPanel && result.automation_script) {
            scriptCode.textContent = JSON.stringify(result.automation_script, null, 2);
            scriptPanel.hidden = false;
          }
          toast("Credentials saved. Automation script generated.", "success");
        } catch (error) {
          setStatus("error", "error");
          toast(error.message, "error");
        }
        setLoading(saveButton, false);
      });

      if (testButton) {
        testButton.addEventListener("click", async function () {
          setLoading(testButton, true);
          try {
            var connections = await api("/api/connections");
            var channel = form.dataset.credentialForm;
            var ref = form.querySelector("[data-account-ref]").value.trim();
            var match = connections.connections.filter(function (c) {
              return c.channel === channel && c.account_id === ref;
            })[0];
            if (!match) throw new Error("Save credentials before testing the connection");
            var result = await api("/api/connections/" + match.id + "/test", { body: {} });
            setStatus(result.status, result.status);
            toast(result.detail || "Connection validated", "success");
          } catch (error) {
            setStatus("error", "error");
            toast(error.message, "error");
          }
          setLoading(testButton, false);
        });
      }
    });

    api("/api/connections").then(function (data) {
      data.connections.forEach(function (connection) {
        var form = root.querySelector('[data-credential-form="' + connection.channel + '"]');
        if (!form) return;
        var statusSlot = form.querySelector("[data-conn-status]");
        if (statusSlot) {
          statusSlot.outerHTML = badge(connection.connection_status, connection.connection_status)
            .replace('class="badge', 'data-conn-status class="badge');
        }
        var scriptPanel = root.querySelector('[data-script-panel="' + connection.channel + '"]');
        if (scriptPanel && connection.automation_script && connection.automation_script.webhook) {
          scriptPanel.hidden = false;
          scriptPanel.querySelector("[data-script-code]").textContent =
            JSON.stringify(connection.automation_script, null, 2);
        }
      });
    }).catch(function () { /* surfaced by the forms */ });
  }
  if (page === "onboarding") initOnboarding();

  /* ------------------------------------------------------------- dashboard */

  function connectionCard(connection) {
    var statusState = connection.is_connected ? connection.connection_status : "error";
    var autopilotOn = connection.mode === "auto_send";
    return (
      '<article class="card conn-card" data-conn-card="' + connection.id + '">' +
        '<div class="conn-head">' +
          '<div class="conn-title">' + escapeHtml(connection.channel === "whatsapp" ? "WhatsApp Business" : "Gmail") + "</div>" +
          badge(statusState, statusState) +
        "</div>" +
        '<div class="muted" style="font-size:0.88rem">Account ref: ' + escapeHtml(connection.account_id) + "</div>" +
        '<div class="conn-controls">' +
          '<label class="switch" title="Autopilot: the AI sends eligible replies automatically. Off = every reply waits for your review.">' +
            '<input type="checkbox" data-autopilot ' + (autopilotOn ? "checked" : "") + '>' +
            '<span class="switch-track"></span>' +
            '<span>' + (autopilotOn ? "Autopilot: ON" : "Autopilot: OFF (review)") + "</span>" +
          "</label>" +
          '<label class="switch" title="Pause this channel: no outbound replies are sent while this is checked.">' +
            '<input type="checkbox" data-pause ' + (connection.is_paused ? "checked" : "") + '>' +
            '<span class="switch-track"></span>' +
            '<span>' + (connection.is_paused ? "Paused" : "Sending active") + "</span>" +
          "</label>" +
        "</div>" +
      "</article>"
    );
  }

  function initDashboard() {
    var root = document.querySelector("[data-dashboard]");
    if (!root) return;
    var bar = root.querySelector("[data-overview-bar]");
    var statPending = root.querySelector("[data-stat-pending]");
    var statQueued = root.querySelector("[data-stat-queued]");
    var statDelivered = root.querySelector("[data-stat-delivered]");
    var statHeld = root.querySelector("[data-stat-held]");
    var log = root.querySelector("[data-audit-log]");
    var recent = root.querySelector("[data-recent-history]");

    async function refresh() {
      try {
        var data = await api("/api/connections");
        bar.innerHTML = data.connections.length
          ? data.connections.map(connectionCard).join("")
          : '<div class="card"><h3>No channels connected</h3><p class="muted">Start the guided onboarding to connect WhatsApp Business and Gmail.</p><a class="btn btn-primary" href="/onboarding">Start onboarding</a></div>';
        bar.querySelectorAll("[data-conn-card]").forEach(function (card) {
          var id = card.dataset.connCard;
          var autopilot = card.querySelector("[data-autopilot]");
          if (autopilot) {
            autopilot.addEventListener("change", async function () {
              var mode = autopilot.checked ? "auto_send" : "review";
              try {
                await api("/api/connections/" + id + "/mode", { body: { mode: mode } });
                toast(autopilot.checked
                  ? "Autopilot ON — the AI now sends eligible replies automatically"
                  : "Autopilot OFF — replies wait for your review", "success");
              } catch (error) { toast(error.message, "error"); }
              refresh();
            });
          }
          var pause = card.querySelector("[data-pause]");
          if (pause) {
            pause.addEventListener("change", async function () {
              try {
                await api("/api/connections/" + id + "/pause", { body: { paused: pause.checked } });
                toast(pause.checked ? "Channel paused — no replies will be sent" : "Channel resumed", "success");
              } catch (error) { toast(error.message, "error"); }
              refresh();
            });
          }
        });
      } catch (error) {
        bar.innerHTML = '<div class="alert alert-error">' + escapeHtml(error.message) + "</div>";
      }

      try {
        var inbox = await api("/api/inbox");
        var counts = { review: 0, queued: 0, delivered: 0, held: 0 };
        inbox.items.forEach(function (item) {
          if (item.badge === "review") counts.review++;
          else if (item.badge === "queued") counts.queued++;
          else if (item.badge === "delivered" || item.badge === "accepted") counts.delivered++;
          else if (item.badge === "held" || item.badge === "blocked_24h_window") counts.held++;
        });
        statPending.textContent = counts.review;
        statQueued.textContent = counts.queued;
        statDelivered.textContent = counts.delivered;
        statHeld.textContent = counts.held;
      } catch (error) { /* non-fatal */ }

      try {
        var audit = await api("/api/audit");
        log.innerHTML = audit.events.length
          ? audit.events.slice(0, 12).map(function (event) {
              return (
                '<div class="log-row"><span class="log-action">' + escapeHtml(event.action) + "</span>" +
                '<span class="muted">' + escapeHtml(event.detail || event.delivery_state || "") + "</span>" +
                '<span class="muted">' + escapeHtml(event.created_at.slice(0, 16).replace("T", " ")) + "</span></div>"
              );
            }).join("")
          : '<p class="muted">No activity yet.</p>';
      } catch (error) { /* non-fatal */ }

      try {
        var history = await api("/api/history");
        if (recent) {
          recent.innerHTML = history.items.length
            ? history.items.slice(0, 40).map(historyRow).join("")
            : '<p class="muted">No messages captured yet. Click Refresh & scan inbox, or send a real email to the connected mailbox.</p>';
        }
      } catch (error) { /* non-fatal */ }
    }

    var scanButton = root.querySelector("[data-scan-inbox]");
    if (scanButton) {
      scanButton.addEventListener("click", async function () {
        setLoading(scanButton, true);
        try {
          var result = await api("/api/inbox/scan", { body: {} });
          toast("Scanned " + result.scanned + " message(s), " + result.ingested + " new", "success");
          await refresh();
        } catch (error) { toast(error.message, "error"); }
        setLoading(scanButton, false);
      });
    }

    refresh();
  }
  if (page === "dashboard") initDashboard();

  /* ----------------------------------------------------------------- inbox */

  function initInbox() {
    var root = document.querySelector("[data-inbox]");
    if (!root) return;
    var list = root.querySelector("[data-inbox-list]");
    var detail = root.querySelector("[data-inbox-detail]");
    var items = [];
    var selectedId = null;
    var currentBundle = null;
    var currentVars = {};

    function renderList(filter) {
      var visible = items.filter(function (item) {
        return !filter || filter === "all" || item.channel === filter;
      });
      list.innerHTML = visible.length ? visible.map(function (item) {
        var replyText = item.reply || "";
        var isNew = item.inbound_id in freshIds;
        return (
          '<button class="msg-item' + (item.inbound_id === selectedId ? " is-active" : "") + (isNew ? " is-new" : "") + '" data-item="' + item.inbound_id + '" type="button">' +
            '<div class="msg-top"><span class="msg-sender">' + escapeHtml(item.sender) + "</span>" +
            badge(item.badge.replace(/_/g, " "), item.badge) + "</div>" +
            '<div class="msg-body">' + escapeHtml(item.body) + "</div>" +
            (replyText
              ? '<div class="msg-reply">Replied: ' + escapeHtml(replyText.slice(0, 110)) + "</div>"
              : '<div class="msg-reply muted">No reply yet</div>') +
            '<div class="muted" style="font-size:0.78rem">' + escapeHtml(item.channel) + " · " + escapeHtml(item.received_at.slice(0, 16).replace("T", " ")) +
            (item.sent_at ? " · replied " + escapeHtml(item.sent_at.slice(11, 16)) : "") + "</div>" +
          "</button>"
        );
      }).join("") : '<div class="panel-body muted">No messages yet — new mail appears here automatically.</div>';
      list.querySelectorAll("[data-item]").forEach(function (button) {
        button.addEventListener("click", function () {
          selectItem(Number(button.dataset.item));
        });
      });
    }

    function previewText() {
      if (!currentBundle) return "";
      var option = currentBundle.selected_option || currentBundle.recommended_option || "neutral";
      return substitute(currentBundle.options[option] || "", currentVars);
    }

    function renderDetail() {
      var item = items.filter(function (i) { return i.inbound_id === selectedId; })[0];
      if (!item) {
        detail.innerHTML = '<div class="panel-body muted">Select a message to review its drafts.</div>';
        return;
      }
      currentBundle = item.bundle;
      currentVars = Object.assign({}, (currentBundle && currentBundle.variables) || {});
      if (currentBundle && currentBundle.selected_option) {
        currentVars = Object.assign(currentVars, currentBundle.modified_variables || {});
      }
      var options = currentBundle ? currentBundle.options : null;
      var recommended = currentBundle ? currentBundle.recommended_option : "";
      detail.innerHTML =
        '<div class="panel-header"><div><h3 style="margin:0">' + escapeHtml(item.sender) + "</h3>" +
          '<div class="muted" style="font-size:0.84rem">' + escapeHtml(item.channel) + " · " + escapeHtml(item.conversation_id) + " · " + escapeHtml(item.received_at.slice(0, 16).replace("T", " ")) + "</div></div>" +
          badge(item.badge.replace(/_/g, " "), item.badge) + "</div>" +
        '<div class="panel-body">' +
          '<p class="live-preview" style="margin-bottom:18px">' + escapeHtml(item.body) + "</p>" +
          (options
            ? '<h4>Three reply options</h4><div class="option-grid">' +
                ["accept", "reject", "neutral"].map(function (kind) {
                  var isRecommended = kind === recommended;
                  return (
                    '<button type="button" class="option-card' + (kind === (currentBundle.selected_option || recommended) ? " is-selected" : "") + '" data-option="' + kind + '">' +
                      '<div class="option-head"><strong>' + kind.charAt(0).toUpperCase() + kind.slice(1) + "</strong>" +
                      (isRecommended ? badge("recommended", "success") : "") + "</div>" +
                      '<div class="option-text">' + escapeHtml(options[kind]) + "</div>" +
                      (isRecommended ? '<div class="option-reason">' + escapeHtml(currentBundle.reason || "") + "</div>" : "") +
                    "</button>"
                  );
                }).join("") + "</div>"
            : '<div class="alert alert-info">No draft generated yet.</div><button class="btn btn-primary" data-generate>Generate 3 options</button>') +
          '<h4 style="margin-top:22px">Editable variables</h4>' +
          '<div class="var-row">' +
            ["name", "date", "time", "reason"].map(function (key) {
              return (
                '<div class="field"><label for="var-' + key + '">' + key.charAt(0).toUpperCase() + key.slice(1) + "</label>" +
                '<input class="input" id="var-' + key + '" data-var="' + key + '" value="' + escapeHtml(currentVars[key] || "") + '"></div>'
              );
            }).join("") +
          "</div>" +
          '<h4 style="margin-top:18px">Live preview</h4>' +
          '<div class="live-preview" data-live-preview>' + escapeHtml(previewText()) + "</div>" +
          '<div class="action-bar">' +
            '<button class="btn btn-primary" data-approve-send>Approve & send</button>' +
            '<button class="btn btn-secondary" data-save-selection>Save revision</button>' +
            '<button class="btn btn-ghost" data-dismiss>Dismiss</button>' +
            '<button class="btn btn-danger" data-takeover>Human takeover</button>' +
          "</div>" +
          (item.reason ? '<p class="form-note" style="margin-top:12px">Hold reason: ' + escapeHtml(item.reason) + "</p>" : "") +
        "</div>";

      detail.querySelectorAll("[data-option]").forEach(function (card) {
        card.addEventListener("click", function () {
          currentBundle.selected_option = card.dataset.option;
          detailDirty = true;
          detail.querySelectorAll("[data-option]").forEach(function (c) {
            c.classList.toggle("is-selected", c === card);
          });
          detail.querySelector("[data-live-preview]").textContent = previewText();
        });
      });
      detail.querySelectorAll("[data-var]").forEach(function (input) {
        input.addEventListener("input", function () {
          currentVars[input.dataset.var] = input.value;
          detailDirty = true;
          detail.querySelector("[data-live-preview]").textContent = previewText();
        });
      });
      var generate = detail.querySelector("[data-generate]");
      if (generate) generate.addEventListener("click", function () { generateBundle(item.inbound_id, true); });
      var saveButton = detail.querySelector("[data-save-selection]");
      saveButton.addEventListener("click", function () { saveSelection(item, saveButton, false); });
      var approveButton = detail.querySelector("[data-approve-send]");
      approveButton.addEventListener("click", function () { saveSelection(item, approveButton, true); });
      detail.querySelector("[data-dismiss]").addEventListener("click", function () {
        postAction(item, "/api/review/" + item.inbound_id + "/dismiss", "Dismissed");
      });
      detail.querySelector("[data-takeover]").addEventListener("click", function () {
        postAction(item, "/api/review/" + item.inbound_id + "/takeover", "Human takeover recorded");
      });
    }

    async function generateBundle(inboundId, force) {
      try {
        var bundle = await api("/api/inbox/" + inboundId + "/generate", { body: { force: Boolean(force) } });
        items = items.map(function (item) {
          if (item.inbound_id === inboundId) item.bundle = bundle;
          return item;
        });
        renderDetail();
        toast("Three options generated", "success");
      } catch (error) { toast(error.message, "error"); }
    }

    async function saveSelection(item, button, thenSend) {
      setLoading(button, true);
      try {
        var chosen = (currentBundle && (currentBundle.selected_option || currentBundle.recommended_option)) || "neutral";
        var result = await api("/api/inbox/" + item.inbound_id + "/select", {
          body: { option: chosen, variables: currentVars }
        });
        item.revision = result.revision;
        item.final_body = result.final_body;
        if (thenSend) {
          await api("/api/review/" + item.inbound_id + "/approve", {
            body: { revision: result.revision }
          });
          var sent = await api("/api/dispatch/" + item.inbound_id, {
            body: { revision: result.revision }
          });
          item.badge = sent.delivery === "accepted" ? "queued" : sent.delivery;
          toast("Reply approved and submitted", "success");
        } else {
          toast("Revision saved", "success");
        }
        await refresh();
        renderDetail();
      } catch (error) {
        toast(error.message, "error");
      }
      setLoading(button, false);
    }

    async function postAction(item, url, successMessage) {
      try {
        await api(url, { body: {} });
        toast(successMessage, "success");
        await refresh();
        renderDetail();
      } catch (error) { toast(error.message, "error"); }
    }

    function selectItem(id) {
      selectedId = id;
      renderList(root.querySelector("[data-inbox-filter]").value);
      renderDetail();
    }

    var freshIds = {};
    var detailDirty = false;
    var seenIds = null;

    async function refresh(isPoll) {
      try {
        var data = await api("/api/inbox");
        var previous = items;
        items = data.items;
        var now = Date.now();
        if (seenIds === null) {
          seenIds = {};
          items.forEach(function (i) { seenIds[i.inbound_id] = true; });
        } else {
          items.forEach(function (i) {
            if (!(i.inbound_id in seenIds)) {
              seenIds[i.inbound_id] = true;
              freshIds[i.inbound_id] = now;
            }
          });
        }
        Object.keys(freshIds).forEach(function (id) {
          if (now - freshIds[id] > 20000) delete freshIds[id];
        });
        if (!selectedId && items.length) selectedId = items[0].inbound_id;
        renderList(root.querySelector("[data-inbox-filter]").value);
        var current = items.filter(function (i) { return i.inbound_id === selectedId; })[0];
        var before = previous.filter(function (i) { return i.inbound_id === selectedId; })[0];
        var changed = JSON.stringify(current) !== JSON.stringify(before);
        if (!isPoll || changed || !before) {
          if (!detailDirty || changed === false) {
            renderDetail();
            detailDirty = false;
          }
        }
        var live = root.querySelector("[data-live-status]");
        if (live) {
          live.textContent = "Live · updated " + new Date().toLocaleTimeString();
        }
      } catch (error) {
        if (!isPoll) {
          list.innerHTML = '<div class="panel-body">' + escapeHtml(error.message) + "</div>";
        }
      }
    }

    root.querySelector("[data-inbox-filter]").addEventListener("change", function (event) {
      renderList(event.target.value);
    });
    refresh(false);
    setInterval(function () { refresh(true); }, 5000);
  }
  if (page === "inbox") initInbox();

  /* -------------------------------------------------------------- settings */

  function initSettings() {
    var root = document.querySelector("[data-settings]");
    if (!root) return;
    var behaviorForm = root.querySelector("[data-behavior-form]");
    var sectionForm = root.querySelector("[data-section-form]");
    var sectionList = root.querySelector("[data-section-list]");
    var accountSummary = root.querySelector("[data-account-summary]");

    api("/api/ai-behavior").then(function (data) {
      behaviorForm.elements["persona"].value = data.persona || "";
      behaviorForm.elements["tone"].value = data.tone || "";
      behaviorForm.elements["knowledge_base_text"].value = data.knowledge_base_text || "";
      behaviorForm.elements["senders"].value = (data.allowlist.senders || []).join(", ");
      behaviorForm.elements["topics"].value = (data.allowlist.topics || []).join(", ");
      behaviorForm.elements["exception_rules"].value = (data.exception_rules || []).join(", ");
      var providerSlot = document.querySelector("[data-ai-provider]");
      if (providerSlot) {
        providerSlot.textContent = data.ai_provider || "deterministic";
        providerSlot.classList.toggle("badge-success", (data.ai_provider || "").indexOf("deterministic") === -1);
        providerSlot.classList.toggle("badge-neutral", (data.ai_provider || "").indexOf("deterministic") === 0);
      }
      var modelSlot = document.querySelector("[data-ai-model]");
      if (modelSlot) modelSlot.textContent = data.ai_model || "";
    }).catch(function (error) { toast(error.message, "error"); });

    behaviorForm.addEventListener("submit", async function (event) {
      event.preventDefault();
      var button = behaviorForm.querySelector("button[type=submit]");
      setLoading(button, true);
      try {
        await api("/api/ai-behavior/save", {
          body: {
            persona: behaviorForm.elements["persona"].value,
            tone: behaviorForm.elements["tone"].value,
            knowledge_base_text: behaviorForm.elements["knowledge_base_text"].value,
            allowlist: {
              senders: behaviorForm.elements["senders"].value.split(",").map(function (s) { return s.trim(); }).filter(Boolean),
              topics: behaviorForm.elements["topics"].value.split(",").map(function (s) { return s.trim(); }).filter(Boolean)
            },
            exception_rules: behaviorForm.elements["exception_rules"].value.split(",").map(function (s) { return s.trim(); }).filter(Boolean)
          }
        });
        toast("AI behavior saved", "success");
      } catch (error) { toast(error.message, "error"); }
      setLoading(button, false);
    });

    async function refreshSections() {
      try {
        var data = await api("/api/sections");
        sectionList.innerHTML = data.sections.length ? data.sections.map(function (section) {
          return (
            '<div class="log-row"><span class="log-action">' + escapeHtml(section.title) + "</span>" +
            '<span class="pill">' + escapeHtml(section.topic) + "</span>" +
            '<span>' + badge(section.state, section.state === "published" ? "connected" : "pending") + "</span>" +
            "<span>" +
              (section.state === "draft"
                ? '<button class="btn btn-small btn-secondary" data-publish="' + section.id + '">Publish</button> '
                : "") +
              (section.state === "published"
                ? '<button class="btn btn-small btn-ghost" data-retire="' + section.id + '">Retire</button>'
                : "") +
            "</span></div>"
          );
        }).join("") : '<p class="muted">No knowledge sections yet.</p>';
        sectionList.querySelectorAll("[data-publish], [data-retire]").forEach(function (button) {
          button.addEventListener("click", async function () {
            var action = button.dataset.publish ? "publish" : "retire";
            var id = button.dataset.publish || button.dataset.retire;
            try {
              await api("/api/sections/" + id + "/transition", { body: { action: action } });
              toast("Section " + action + "d", "success");
              refreshSections();
            } catch (error) { toast(error.message, "error"); }
          });
        });
      } catch (error) { toast(error.message, "error"); }
    }
    refreshSections();

    sectionForm.addEventListener("submit", async function (event) {
      event.preventDefault();
      var button = sectionForm.querySelector("button[type=submit]");
      setLoading(button, true);
      try {
        await api("/api/sections/save", {
          body: {
            topic: sectionForm.elements["topic"].value,
            title: sectionForm.elements["title"].value,
            body: sectionForm.elements["body"].value
          }
        });
        toast("Section saved", "success");
        sectionForm.reset();
        refreshSections();
      } catch (error) { toast(error.message, "error"); }
      setLoading(button, false);
    });

    Promise.all([api("/api/auth/me"), api("/api/packages")]).then(function (results) {
      var user = results[0].user;
      var packages = results[1];
      accountSummary.innerHTML =
        '<div class="log-row"><span class="log-action">' + escapeHtml(user.email) + "</span>" +
        '<span class="pill">' + escapeHtml(user.role) + "</span></div>" +
        '<div class="log-row"><span>Package</span><span class="pill">' +
        escapeHtml(packages.active ? packages.active.package.name : "None selected") + "</span></div>" +
        '<div class="log-row"><span>Member since</span><span class="muted">' + escapeHtml(user.created_at.slice(0, 10)) + "</span></div>";
    }).catch(function (error) { toast(error.message, "error"); });
  }
  if (page === "settings") initSettings();

  /* --------------------------------------------------------------- history */

  var HISTORY_DECISIONS = {
    auto_sent: ["auto-replied", "badge-success"],
    sent: ["replied", "badge-success"],
    review: ["awaiting review", "badge-info"],
    held: ["held", "badge-warning"],
    suppressed: ["suppressed", "badge-neutral"],
    dismissed: ["dismissed", "badge-neutral"],
    takeover: ["human takeover", "badge-warning"]
  };

  function historyRow(item) {
    var meta = HISTORY_DECISIONS[item.decision] || [item.decision, "badge-neutral"];
    var sent = item.sent_at ? item.sent_at.slice(0, 16).replace("T", " ") : "";
    return (
      '<div class="log-row" style="flex-direction:column;align-items:stretch;gap:8px">' +
        '<div style="display:flex;justify-content:space-between;gap:10px;flex-wrap:wrap">' +
          '<span class="log-action">' + escapeHtml(item.sender) + "</span>" +
          "<span>" + badge(meta[0], item.decision === "auto_sent" || item.decision === "sent" ? "connected" : item.decision) +
          (item.hold_reason ? ' <span class="pill">' + escapeHtml(item.hold_reason.replace(/_/g, " ")) + "</span>" : "") + "</span>" +
          '<span class="muted">' + escapeHtml(item.channel) + " · " + escapeHtml(item.received_at.slice(0, 16).replace("T", " ")) +
          (sent ? " · replied " + escapeHtml(sent) : "") + "</span>" +
        "</div>" +
        '<div class="muted" style="font-size:0.88rem">In: ' + escapeHtml(item.body.slice(0, 160)) + "</div>" +
        (item.reply
          ? '<div class="live-preview" style="font-size:0.86rem;min-height:0">Out (' +
            escapeHtml(item.option || "draft") + (item.generator ? ", " + escapeHtml(item.generator) : "") + "): " +
            escapeHtml(item.reply.slice(0, 240)) + "</div>"
          : "") +
        (item.ai_reason ? '<div class="muted" style="font-size:0.8rem">AI reasoning: ' + escapeHtml(item.ai_reason) + "</div>" : "") +
      "</div>"
    );
  }

  function initHistory() {
    var root = document.querySelector("[data-history]");
    if (!root) return;
    var list = root.querySelector("[data-history-list]");
    var count = root.querySelector("[data-history-count]");
    var items = [];
    var filter = "all";

    function render() {
      var visible = items.filter(function (item) {
        if (filter === "all") return true;
        if (filter === "sent") return item.decision === "sent" || item.decision === "auto_sent";
        return item.decision === filter;
      });
      count.textContent = visible.length + " of " + items.length;
      list.innerHTML = visible.length
        ? visible.map(historyRow).join("")
        : '<p class="muted">Nothing matches this filter yet.</p>';
    }

    api("/api/history").then(function (data) {
      items = data.items;
      render();
    }).catch(function (error) {
      list.innerHTML = '<div class="alert alert-error">' + escapeHtml(error.message) + "</div>";
    });

    root.querySelectorAll("[data-history-filter]").forEach(function (button) {
      button.addEventListener("click", function () {
        filter = button.dataset.historyFilter;
        root.querySelectorAll("[data-history-filter]").forEach(function (b) {
          b.classList.toggle("btn-secondary", b === button);
          b.classList.toggle("btn-ghost", b !== button);
        });
        render();
      });
    });
  }
  if (page === "history") initHistory();

  function initRecentHistory() {
    var slot = document.querySelector("[data-recent-history]");
    if (!slot) return;
    api("/api/history").then(function (data) {
      slot.innerHTML = data.items.length
        ? data.items.slice(0, 6).map(historyRow).join("")
        : '<p class="muted">No messages captured yet. The poller checks the mailbox every 2 minutes.</p>';
    }).catch(function (error) {
      slot.innerHTML = '<div class="alert alert-error">' + escapeHtml(error.message) + "</div>";
    });
  }
  if (page === "dashboard") initRecentHistory();

  /* ----------------------------------------------------------------- cms */

  function initCms() {
    var root = document.querySelector("[data-cms]");
    if (!root) return;
    var list = root.querySelector("[data-cms-users]");
    var count = root.querySelector("[data-cms-count]");

    var masterToggle = root.querySelector("[data-autopilot-master]");
    var masterLabel = root.querySelector("[data-autopilot-label]");
    async function refreshMaster() {
      try {
        var data = await api("/api/cms/autopilot-master");
        if (masterToggle) masterToggle.checked = data.enabled;
        if (masterLabel) masterLabel.textContent = data.enabled ? "Autopilot on" : "Autopilot off";
      } catch (error) {
        if (masterLabel) masterLabel.textContent = "unavailable";
      }
    }
    if (masterToggle) {
      masterToggle.addEventListener("change", async function () {
        try {
          var data = await api("/api/cms/autopilot-master/toggle", { body: { enabled: masterToggle.checked } });
          masterToggle.checked = data.enabled;
          if (masterLabel) masterLabel.textContent = data.enabled ? "Autopilot on" : "Autopilot off";
          toast(data.enabled ? "Autopilot enabled globally" : "Autopilot disabled globally", "success");
        } catch (error) { toast(error.message, "error"); }
      });
    }
    refreshMaster();

    async function refresh() {
      try {
        var data = await api("/api/cms/users");
        count.textContent = data.users.length + " users";
        list.innerHTML = data.users.map(function (user) {
          var isAdmin = user.role === "admin";
          var actions = "";
          if (user.id !== null && !isAdmin) {
            actions = user.approved
              ? '<button class="btn btn-small btn-danger" data-revoke="' + user.id + '">Revoke</button>'
              : '<button class="btn btn-small btn-success" data-approve="' + user.id + '">Approve</button>';
          }
          return (
            '<div class="log-row">' +
              '<span class="log-action">' + escapeHtml(user.email) + "</span>" +
              '<span class="pill">' + escapeHtml(user.role) + "</span>" +
              badge(user.approved ? "approved" : "pending", user.approved ? "connected" : "pending") +
              '<span class="muted">' + escapeHtml(user.created_at.slice(0, 10)) + "</span>" +
              actions +
            "</div>"
          );
        }).join("");
        list.querySelectorAll("[data-approve]").forEach(function (button) {
          button.addEventListener("click", async function () {
            setLoading(button, true);
            try {
              await api("/api/cms/users/" + button.dataset.approve + "/approve", { body: {} });
              toast("User approved", "success");
              refresh();
            } catch (error) { toast(error.message, "error"); }
            setLoading(button, false);
          });
        });
        list.querySelectorAll("[data-revoke]").forEach(function (button) {
          button.addEventListener("click", async function () {
            setLoading(button, true);
            try {
              await api("/api/cms/users/" + button.dataset.revoke + "/revoke", { body: {} });
              toast("Access revoked", "success");
              refresh();
            } catch (error) { toast(error.message, "error"); }
            setLoading(button, false);
          });
        });
      } catch (error) {
        list.innerHTML = '<div class="alert alert-error">' + escapeHtml(error.message) + "</div>";
      }
    }
    refresh();
  }
  if (page === "cms") initCms();

  /* Auto-refresh the pending page so it redirects once approved. */
  if (page === "pending") {
    var pendingCheck = setInterval(async function () {
      try {
        var data = await api("/api/auth/me", { noRedirect: true });
        if (data.user && data.user.approved) {
          clearInterval(pendingCheck);
          window.location.href = "/dashboard";
        }
      } catch (e) { /* not approved yet */ }
    }, 5000);
  }

  /* ---------------------------------------------------------------- landing */

  if (page === "landing") {
    document.querySelectorAll("[data-pricing-select]").forEach(function (button) {
      button.addEventListener("click", function () {
        var code = button.dataset.pricingSelect;
        if (window.APP_STATE && window.APP_STATE.authenticated) {
          window.location.href = "/packages?code=" + encodeURIComponent(code);
        } else {
          window.location.href = "/register?plan=" + encodeURIComponent(code);
        }
      });
    });
  }
})();
