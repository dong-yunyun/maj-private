/* 观战条与时间轴（REQ-606）：三模式标识、上帝视角显式确认、复盘 ◀◀ ◀ [n/N] ▶ ▶▶。 */

(function (global) {
  "use strict";

  var MODE_LABELS = { follow: "跟随", god: "上帝视角", replay: "复盘" };
  var state = { mode: "follow", followSeat: 0, step: 0, total: 0, readonly: false };

  function renderMode(mode, banner) {
    state.mode = mode;
    var badge = document.getElementById("mode-badge");
    if (badge) { badge.textContent = MODE_LABELS[mode] || mode; }
    var text = document.getElementById("mode-banner");
    if (text) { text.textContent = banner || ""; }
    state.readonly = mode === "replay";
  }

  function renderTimeline(step, total) {
    state.step = step;
    state.total = total;
    var counter = document.getElementById("step-counter");
    if (counter) { counter.textContent = "[" + step + "/" + total + "]"; }
    var first = document.getElementById("seek-first");
    var prev = document.getElementById("seek-prev");
    var next = document.getElementById("seek-next");
    var last = document.getElementById("seek-last");
    if (first) { first.disabled = step <= 0; }
    if (prev) { prev.disabled = step <= 0; }
    if (next) { next.disabled = step >= total; }
    if (last) { last.disabled = step >= total; }
  }

  /** 上帝视角必须显式确认（IF-W10 `confirm`），确认文案不可省略。 */
  function requestGodMode(onConfirm) {
    var dialog = document.getElementById("confirm-dialog");
    var text = document.getElementById("confirm-text");
    var ok = document.getElementById("confirm-ok");
    var cancel = document.getElementById("confirm-cancel");
    var message = "开启上帝视角后，本座位将永久让座（本局不可切回）。确认开启？";
    if (!dialog || !ok || !cancel) {
      onConfirm();
      return;
    }
    if (text) { text.textContent = message; }
    dialog.hidden = false;
    ok.onclick = function () {
      dialog.hidden = true;
      renderMode("god", "上帝视角 · 全可见（已让座）");
      onConfirm();
    };
    cancel.onclick = function () { dialog.hidden = true; };
  }

  function seek(delta, onSeek) {
    var target = state.step + delta;
    if (target < 0) { target = 0; }
    if (target > state.total) { target = state.total; }
    renderTimeline(target, state.total);
    if (onSeek) { onSeek(target); }
  }

  function bind(options) {
    options = options || {};
    var follow = document.getElementById("mode-follow");
    var god = document.getElementById("mode-god");
    var replay = document.getElementById("mode-replay");

    if (follow) {
      follow.onclick = function () {
        renderMode("follow", "跟随视角 · 座位 " + state.followSeat + "（他家手牌已遮蔽）");
        if (options.onMode) { options.onMode("follow", null); }
      };
    }
    if (god) {
      god.onclick = function () {
        requestGodMode(function () {
          if (options.onMode) { options.onMode("god", { confirm: true }); }
        });
      };
    }
    if (replay) {
      replay.onclick = function () {
        renderMode("replay", "复盘视角 · 只读");
        if (options.onMode) { options.onMode("replay", null); }
      };
    }

    var first = document.getElementById("seek-first");
    var prev = document.getElementById("seek-prev");
    var next = document.getElementById("seek-next");
    var last = document.getElementById("seek-last");
    if (first) { first.onclick = function () { renderTimeline(0, state.total); if (options.onSeek) { options.onSeek(0); } }; }
    if (prev) { prev.onclick = function () { seek(-1, options.onSeek); }; }
    if (next) { next.onclick = function () { seek(1, options.onSeek); }; }
    if (last) { last.onclick = function () { renderTimeline(state.total, state.total); if (options.onSeek) { options.onSeek(state.total); } }; }

    var toggle = document.getElementById("hint-toggle");
    if (toggle) {
      toggle.onclick = function () {
        var panel = document.getElementById("hint-text");
        if (!panel) { return; }
        var hidden = panel.style.visibility === "hidden";
        panel.style.visibility = hidden ? "visible" : "hidden";
        toggle.textContent = hidden ? "隐藏提示" : "显示提示";
      };
    }
  }

  global.RimjSpectator = {
    renderMode: renderMode,
    renderTimeline: renderTimeline,
    requestGodMode: requestGodMode,
    seek: seek,
    bind: bind,
    MODE_LABELS: MODE_LABELS
  };
}(window));
