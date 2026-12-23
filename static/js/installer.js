/* Non-privacy-invasive, spoof-resilient OS detector, fallback switcher & accessible tooltips.
 * Uses ONLY standard platform/UA signals (zero canvas, WebGL, font, cookie, or tracking APIs). */
(function () {
  "use strict";

  var card = document.getElementById("install-card");
  if (!card) {
    return;
  }

  var origin = (card.getAttribute("data-origin") || window.location.origin).replace(/\/+$/, "");

  var COMMANDS = {
    windows: {
      label: "Windows (PowerShell)",
      defaultMethod: "powershell",
      methods: [
        {
          id: "powershell",
          label: "PowerShell (built-in, no curl/wget)",
          cmd: "irm " + origin + "/install.ps1 | iex",
          note: "Runs in built-in Windows 10/11 PowerShell 5.1 or PowerShell 7 with zero curl or wget required."
        },
        {
          id: "python",
          label: "python (no curl/wget)",
          cmd: "python -c \"import urllib.request; exec(urllib.request.urlopen('" + origin + "/install.py').read())\"",
          note: "Uses Python 3 standard library only if PowerShell scripts are restricted by policy."
        }
      ]
    },
    linux: {
      label: "Linux",
      defaultMethod: "curl",
      methods: [
        {
          id: "curl",
          label: "curl (default)",
          cmd: "curl -fsSL " + origin + "/install | bash",
          note: "Clean single command. The installer auto-detects NVIDIA/AMD GPUs and verifies SHA-256 checksums."
        },
        {
          id: "wget",
          label: "wget (no curl)",
          cmd: "wget -qO- " + origin + "/install | bash",
          note: "For minimal Linux installs with wget instead of curl."
        },
        {
          id: "python",
          label: "python3 (no curl/wget)",
          cmd: "python3 -c \"import urllib.request; exec(urllib.request.urlopen('" + origin + "/install.py').read())\"",
          note: "Zero curl/wget required: uses Python 3 standard library only."
        }
      ]
    },
    macos: {
      label: "macOS (Apple Silicon)",
      defaultMethod: "curl",
      methods: [
        {
          id: "curl",
          label: "curl (built into macOS)",
          cmd: "curl -fsSL " + origin + "/install | bash",
          note: "macOS ships /usr/bin/curl out of the box. Installs without Homebrew or admin rights."
        },
        {
          id: "python",
          label: "python3 (fallback)",
          cmd: "python3 -c \"import urllib.request; exec(urllib.request.urlopen('" + origin + "/install.py').read())\"",
          note: "Fallback using Python 3 standard library only."
        }
      ]
    }
  };

  function classifyToken(raw) {
    if (!raw || typeof raw !== "string") {
      return null;
    }
    var s = raw.toLowerCase();
    if (s.indexOf("win") !== -1) { return "windows"; }
    if (s.indexOf("mac") !== -1 || s.indexOf("darwin") !== -1) { return "macos"; }
    if (s.indexOf("android") !== -1 || s.indexOf("iphone") !== -1 || s.indexOf("ipad") !== -1) { return "mobile"; }
    if (s.indexOf("linux") !== -1 || s.indexOf("x11") !== -1) { return "linux"; }
    return null;
  }

  /* Cross-check multiple non-invasive signals to detect UA spoofing cleanly. */
  function detectPlatform() {
    var signals = [];
    var uadPlat = (navigator.userAgentData && navigator.userAgentData.platform) ? navigator.userAgentData.platform : "";
    var uadOs = classifyToken(uadPlat);
    if (uadOs) { signals.push(uadOs); }

    var navPlat = classifyToken(navigator.platform || "");
    if (navPlat) { signals.push(navPlat); }

    var uaOs = classifyToken(navigator.userAgent || "");
    if (uaOs) { signals.push(uaOs); }

    var unique = [];
    for (var i = 0; i < signals.length; i++) {
      if (unique.indexOf(signals[i]) === -1) {
        unique.push(signals[i]);
      }
    }

    var conflict = unique.length > 1;
    /* Priority: Client Hints userAgentData.platform > navigator.platform > navigator.userAgent */
    var chosen = uadOs || navPlat || uaOs || "linux";
    if (chosen === "mobile") {
      chosen = "linux";
      conflict = true;
    }
    return { os: chosen, conflict: conflict };
  }

  var cmdEl = document.getElementById("install-command");
  var noteEl = document.getElementById("cmd-note");
  var detectedLabel = document.getElementById("os-detected-label");
  var spoofWarn = document.getElementById("os-spoof-warning");
  var methodButtonsWrap = document.getElementById("method-buttons");
  var copyBtn = document.getElementById("copy-cmd-btn");
  var osButtons = document.querySelectorAll(".os-btn");

  var state = { os: "linux", method: "curl" };

  function renderMethods() {
    var spec = COMMANDS[state.os];
    methodButtonsWrap.textContent = "";
    for (var i = 0; i < spec.methods.length; i++) {
      var m = spec.methods[i];
      var btn = document.createElement("button");
      btn.type = "button";
      btn.className = "method-btn" + (m.id === state.method ? " is-active" : "");
      btn.setAttribute("data-method", m.id);
      btn.setAttribute("aria-pressed", m.id === state.method ? "true" : "false");
      btn.textContent = m.label;
      btn.addEventListener("click", (function (methodId) {
        return function () {
          state.method = methodId;
          render();
        };
      })(m.id));
      methodButtonsWrap.appendChild(btn);
    }
  }

  function render() {
    var spec = COMMANDS[state.os] || COMMANDS.linux;
    var active = spec.methods[0];
    for (var i = 0; i < spec.methods.length; i++) {
      if (spec.methods[i].id === state.method) {
        active = spec.methods[i];
        break;
      }
    }
    state.method = active.id;
    cmdEl.textContent = active.cmd;
    noteEl.textContent = active.note;

    for (var j = 0; j < osButtons.length; j++) {
      var b = osButtons[j];
      var isSel = b.getAttribute("data-os") === state.os;
      b.classList.toggle("is-active", isSel);
      b.setAttribute("aria-pressed", isSel ? "true" : "false");
    }
    renderMethods();
  }

  for (var k = 0; k < osButtons.length; k++) {
    osButtons[k].addEventListener("click", function () {
      var nextOs = this.getAttribute("data-os");
      if (COMMANDS[nextOs]) {
        state.os = nextOs;
        state.method = COMMANDS[nextOs].defaultMethod;
        render();
      }
    });
  }

  if (copyBtn) {
    copyBtn.addEventListener("click", function () {
      var text = cmdEl.textContent || "";
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(function () {
          copyBtn.textContent = "Copied!";
          window.setTimeout(function () { copyBtn.textContent = "Copy"; }, 1800);
        }).catch(function () {
          copyBtn.textContent = "Select & Copy";
        });
      } else {
        copyBtn.textContent = "Select & Copy";
      }
    });
  }

  /* Tap-to-toggle support for touch devices on <abbr class="tip"> */
  var tips = document.querySelectorAll("abbr.tip");
  for (var t = 0; t < tips.length; t++) {
    tips[t].addEventListener("click", function (ev) {
      ev.stopPropagation();
      var wasOpen = this.classList.contains("is-open");
      for (var x = 0; x < tips.length; x++) { tips[x].classList.remove("is-open"); }
      if (!wasOpen) { this.classList.add("is-open"); }
    });
  }
  document.addEventListener("click", function () {
    for (var x = 0; x < tips.length; x++) { tips[x].classList.remove("is-open"); }
  });

  var detected = detectPlatform();
  state.os = detected.os;
  state.method = COMMANDS[detected.os].defaultMethod;
  if (detectedLabel) {
    detectedLabel.textContent = COMMANDS[detected.os].label;
  }
  if (spoofWarn && detected.conflict) {
    spoofWarn.hidden = false;
  }
  render();
})();
