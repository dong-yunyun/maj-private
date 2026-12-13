/* 牌桌渲染（REQ-602/REQ-605）：只吃 PlayerViewV1 的 22 字段，不引用任何引擎内部对象。 */

(function (global) {
  "use strict";

  var TILE_CLASS = /^([1-9])([mpsz])$/;

  function tileElement(token, options) {
    options = options || {};
    var element = document.createElement("span");
    element.className = "tile";
    if (token === "?" || options.masked) {
      element.className += " masked";
      element.textContent = "";
      return element;
    }
    var match = TILE_CLASS.exec(String(token || ""));
    if (match) {
      element.className += " " + match[2] + match[1];
    } else {
      element.textContent = String(token || "");
    }
    if (options.aka) {
      element.className += " aka";
    }
    if (typeof options.index === "number") {
      element.dataset.index = String(options.index);
    }
    return element;
  }

  function clear(node) {
    while (node && node.firstChild) {
      node.removeChild(node.firstChild);
    }
  }

  function renderTiles(container, tokens, options) {
    if (!container) { return; }
    clear(container);
    (tokens || []).forEach(function (token, index) {
      var item = tileElement(token, Object.assign({}, options, { index: index }));
      container.appendChild(item);
    });
  }

  function renderMelds(container, melds) {
    if (!container) { return; }
    clear(container);
    (melds || []).forEach(function (meld) {
      var group = document.createElement("span");
      group.className = "meld";
      group.dataset.kind = meld.kind || "unknown";
      (meld.tiles || []).forEach(function (token) {
        group.appendChild(tileElement(token, {}));
      });
      container.appendChild(group);
    });
  }

  function renderOpponent(node, seat, masked) {
    if (!node) { return; }
    clear(node);
    var label = document.createElement("span");
    label.className = "opponent-label";
    label.textContent = "座位 " + seat + (masked ? "（手牌已遮蔽）" : "");
    node.appendChild(label);
  }

  function renderTopbar(view) {
    var round = document.getElementById("round-info");
    if (round) {
      round.textContent = (view.round_wind || "-") + (view.round_no || "-") + "局 "
        + (view.honba || 0) + "本场";
    }
    var scores = document.getElementById("score-board");
    if (scores) {
      scores.textContent = (view.scores || []).join(" / ");
    }
    var wall = document.getElementById("wall-remaining");
    if (wall) {
      wall.textContent = "余 " + (view.wall_remaining === null ? "-" : view.wall_remaining);
    }
    var dora = document.getElementById("dora-box");
    if (dora) {
      dora.textContent = "宝牌 " + ((view.dora_indicators || []).join(" "));
    }
  }

  /**
   * 渲染一帧视图。`view` 为 PlayerViewV1（22 字段），`opponents` 为观战遮蔽信息。
   */
  function renderView(view, opponents) {
    if (!view) { return; }
    renderTopbar(view);
    renderTiles(document.getElementById("hand-tiles"), view.hand || [], {});
    renderTiles(document.getElementById("drawn-tile"), view.drawn ? [view.drawn] : [], {});
    renderTiles(document.getElementById("discard-field"), view.discards || [], {});
    renderMelds(document.getElementById("my-melds"), view.melds || []);
    renderTiles(document.getElementById("dora-box"), view.dora_indicators || [], {});

    (opponents || []).forEach(function (opponent) {
      renderOpponent(
        document.getElementById("opponent-" + opponent.seat),
        opponent.seat,
        opponent.masked === true
      );
    });

    var marker = document.getElementById("turn-marker");
    if (marker) {
      marker.textContent = view.turn === null ? "" : "行动：" + view.turn;
    }
    var counter = document.getElementById("step-counter");
    if (counter && view.turn !== undefined) {
      counter.textContent = "[" + (view.turn === null ? 0 : view.turn) + "/" + (view.wall_remaining || 0) + "]";
    }
  }

  global.RimjBoard = {
    tileElement: tileElement,
    renderView: renderView,
    renderTiles: renderTiles,
    renderMelds: renderMelds
  };
}(window));
