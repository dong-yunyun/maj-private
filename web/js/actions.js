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

  // ------------------------------------------------------------------
  // WS 客户端（F-036）：真实上行。协议：
  //   下行 welcome{seat,seat_token} / options{window,actions,view} / view{data} / error{code} / end
  //   上行 choose{window,seat_token,action}
  //   `schema_version` 不符（≠1）→ 客户端拒绝解析（V5）。
  // ------------------------------------------------------------------
  var SESSION = {
    socket: null,
    seat: null,
    token: null,
    window: 0,
    connected: false,
    schemaVersion: 1
  };

  function setBanner(text) {
    var banner = document.getElementById("mode-banner");
    if (banner) { banner.textContent = text; }
  }

  function sendChoice(action) {
    if (!action) { return false; }
    if (!SESSION.socket || SESSION.socket.readyState !== 1) {
      setBanner("未连接服务端");
      return false;
    }
    SESSION.socket.send(JSON.stringify({
      type: "choose",
      window: SESSION.window,
      seat_token: SESSION.token,
      action: String(action)
    }));
    return true;
  }

  function sendMode(mode, extra) {
    if (!SESSION.socket || SESSION.socket.readyState !== 1) {
      setBanner("未连接服务端");
      return false;
    }
    var frame = { type: "mode", mode: String(mode) };
    if (extra && typeof extra.follow_seat === "number") { frame.follow_seat = extra.follow_seat; }
    if (extra && extra.confirm === true) { frame.confirm = true; }
    SESSION.socket.send(JSON.stringify(frame));
    return true;
  }

  function replaySeek(seed, step) {
    if (!SESSION.socket || SESSION.socket.readyState !== 1) {
      setBanner("未连接服务端");
      return false;
    }
    SESSION.socket.send(JSON.stringify({
      type: "replay_seek",
      seed: Number(seed || 0),
      step: Number(step || 0)
    }));
    return true;
  }

  function rejectSchema(version) {
    setBanner("协议版本不符（schema_version=" + version + "），请刷新或升级客户端");
    SESSION.connected = false;
    if (SESSION.socket) { SESSION.socket.close(); }
  }

  function dispatch(message) {
    if (!message || typeof message !== "object") { return; }
    if (typeof message.schema_version === "number" && message.schema_version !== SESSION.schemaVersion) {
      rejectSchema(message.schema_version);
      return;
    }
    if (message.type === "welcome") {
      SESSION.seat = message.seat;
      SESSION.token = message.seat_token;
      SESSION.connected = true;
      setBanner("已连接 · 座位 " + message.seat);
      return;
    }
    if (message.type === "options") {
      SESSION.window = message.window;
      if (message.view && global.RimjBoard) { global.RimjBoard.renderView(message.view); }
      buildActions({
        legal_actions: message.actions || [],
        action_labels: message.labels || [],
        can_undo: false,
        hint: message.hint || { shanten: null, waits: [], enabled: false }
      }, sendChoice);
      setBanner("轮到你了 · 窗口 " + message.window);
      return;
    }
    if (message.type === "view") {
      if (message.data && global.RimjBoard) { global.RimjBoard.renderView(message.data); }
      return;
    }
    if (message.type === "mode") {
      if (global.RimjSpectator && global.RimjSpectator.renderMode) {
        global.RimjSpectator.renderMode(message.mode, message.banner);
      } else {
        setBanner(message.banner || "");
      }
      return;
    }
    if (message.type === "hint") {
      setBanner("剩余 " + Math.round((message.remaining_ms || 0) / 1000) + " 秒");
      return;
    }
    if (message.type === "error") {
      setBanner("错误 " + (message.code || "UNKNOWN"));
      return;
    }
    if (message.type === "end") {
      setBanner("对局结束 · " + (message.state || ""));
      var bar = document.getElementById("action-buttons");
      if (bar) { while (bar.firstChild) { bar.removeChild(bar.firstChild); } }
      return;
    }
  }

  function connect(url) {
    var target = url || ("ws://" + (global.location && global.location.host ? global.location.host : "127.0.0.1:8765") + "/");
    var socket = new WebSocket(target);
    SESSION.socket = socket;
    socket.onmessage = function (event) {
      var message;
      try { message = JSON.parse(event.data); } catch (error) { return; }
      dispatch(message);
    };
    socket.onclose = function () {
      SESSION.connected = false;
      setBanner("连接已断开（断线重连沿用原计时）");
    };
    socket.onerror = function () { setBanner("连接异常"); };
    return socket;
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
    needsConfirm: needsConfirm,
    connect: connect,
    sendChoice: sendChoice,
    sendMode: sendMode,
    replaySeek: replaySeek,
    session: SESSION
  };
}(window));
