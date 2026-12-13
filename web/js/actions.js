/* 动作栏与交互（REQ-603/REQ-604）：只吃 UIModel，can_undo 恒 false。 */

(function (global) {
  "use strict";

  var CONFIRM_REQUIRED = ["立直", "自摸", "荣和"];
  var pendingConfirm = null;

  function needsConfirm(label) {
    for (var index = 0; index < CONFIRM_REQUIRED.length; index += 1) {
      if (String(label).indexOf(CONFIRM_REQUIRED[index]) === 0) {
        return true;
      }
    }
    return false;
  }

  function confirmDialog(text, onOk) {
    var dialog = document.getElementById("confirm-dialog");
    var label = document.getElementById("confirm-text");
    var ok = document.getElementById("confirm-ok");
    var cancel = document.getElementById("confirm-cancel");
    if (!dialog || !ok || !cancel) {
      onOk();
      return;
    }
    label.textContent = text;
    dialog.hidden = false;
    pendingConfirm = onOk;
    ok.onclick = function () {
      dialog.hidden = true;
      var callback = pendingConfirm;
      pendingConfirm = null;
      if (callback) { callback(); }
    };
    cancel.onclick = function () {
      dialog.hidden = true;
      pendingConfirm = null;
    };
  }

  function choose(action, label, onChoose) {
    if (!onChoose) { return; }
    if (needsConfirm(label)) {
      confirmDialog("确认" + label + "？", function () { onChoose(action); });
      return;
    }
    onChoose(action);
  }

  /** 由 UIModel 生成动作按钮；`can_undo` 恒 false，故不生成撤销按钮。 */
  function buildActions(model, onChoose) {
    var bar = document.getElementById("action-buttons");
    if (!bar) { return; }
    while (bar.firstChild) { bar.removeChild(bar.firstChild); }

    var actions = (model && model.legal_actions) || [];
    var labels = (model && model.action_labels) || [];
    actions.forEach(function (action, index) {
      var button = document.createElement("button");
      button.type = "button";
      button.className = "action";
      button.dataset.action = action;
      button.textContent = labels[index] || action;
      button.onclick = function () { choose(action, button.textContent, onChoose); };
      bar.appendChild(button);
    });

    if (model && model.hint && model.hint.enabled) {
      var hint = document.getElementById("hint-text");
      if (hint) {
        hint.textContent = "向听 " + (model.hint.shanten === null ? "?" : model.hint.shanten)
          + " 待牌 " + ((model.hint.waits || []).join(" "));
      }
    }
    // can_undo 恒 false：刻意不提供撤销入口（REQ 范围外禁止悔棋）。
  }

  function digitToIndex(key) {
    var value = parseInt(key, 10);
    if (isNaN(value) || value < 1 || value > 9) { return -1; }
    return value - 1;
  }

  /** 快捷键：1~9 选牌、r 立直、Enter 确认、Space 摸切/跳过。 */
  function handleKey(event, context) {
    if (!event || !event.key) { return false; }
    context = context || {};
    var key = event.key;

    var index = digitToIndex(key);
    if (index >= 0) {
      if (context.onSelectTile) { context.onSelectTile(index); }
      return true;
    }
    if (key === "r" || key === "R") {
      if (context.onRiichi) { context.onRiichi(); }
      return true;
    }
    if (key === "Enter") {
      if (context.onConfirm) { context.onConfirm(); }
      return true;
    }
    if (key === " " || key === "Spacebar") {
      if (context.onTsumogiri) { context.onTsumogiri(); }
      return true;
    }
    return false;
  }

  function bindKeys(context) {
    document.addEventListener("keydown", function (event) {
      handleKey(event, context);
    });
  }

  global.RimjActions = {
    buildActions: buildActions,
    handleKey: handleKey,
    bindKeys: bindKeys,
    needsConfirm: needsConfirm
  };
}(window));
