/* 牌桌渲染（REQ-602/REQ-605）：只吃 PlayerViewV1 的 22 字段，不引用任何引擎内部对象。 */

(function (global) {
  "use strict";

  var TILE_CLASS = /^([1-9])([mpsz])$/;
  var WIND_LABELS = { "1z": "東", "2z": "南", "3z": "西", "4z": "北" };
  var RELATIVE_NAMES = ["自己", "下家", "对家", "上家"];

  function windLabel(token) {
    if (token === null || token === undefined || token === "") { return "-"; }
    return WIND_LABELS[String(token)] || String(token);
  }

  function relativeName(seat, mine) {
    var offset = (Number(seat) - Number(mine) + 4) % 4;
    return RELATIVE_NAMES[offset] || ("座位 " + seat);
  }

  function turnName(seat, mine) {
    var offset = (Number(seat) - Number(mine) + 4) % 4;
    if (offset === 0) { return "你"; }
    return RELATIVE_NAMES[offset] || ("座位 " + seat);
  }

  function scoreText(view, seat) {
    var value = (view.scores || [])[seat];
    return typeof value === "number" ? String(value) : "-";
  }

  function tileElement(token, options) {
    options = options || {};
    var element = document.createElement("span");
    element.className = "tile";
    if (token === "?" || options.masked) {
      element.className += " masked";
      element.textContent = "";
      if (typeof options.index === "number") {
        element.dataset.index = String(options.index);
      }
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
    if (token !== undefined && token !== null && token !== "") {
      element.dataset.token = String(token);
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

  function flagElement(className, text) {
    var flag = document.createElement("span");
    flag.className = "flag " + className;
    flag.textContent = text;
    return flag;
  }

  /**
   * 渲染一个他家座位：相对位置名 + 点数 + 公开副露 + 立直/一发标记。
   * 数据全部来自 22 字段（scores / melds_public / riichi_flags / ippatsu_flags）。
   */
  function renderOpponent(node, seat, view, masked) {
    if (!node || !view) { return; }
    clear(node);
    var riichi = (view.riichi_flags || [])[seat] === true;
    var ippatsu = (view.ippatsu_flags || [])[seat] === true;
    node.classList.toggle("riichi", riichi);

    var head = document.createElement("div");
    head.className = "opponent-head";
    var label = document.createElement("span");
    label.className = "opponent-label";
    label.textContent = "座位 " + seat + " · " + relativeName(seat, view.seat)
      + (masked ? "（手牌已遮蔽）" : "");
    head.appendChild(label);

    var score = document.createElement("span");
    score.className = "opponent-score";
    score.textContent = scoreText(view, seat);
    head.appendChild(score);

    if (riichi) {
      head.appendChild(flagElement("flag-riichi", "立直"));
    }
    if (ippatsu) {
      head.appendChild(flagElement("flag-ippatsu", "一发"));
    }
    node.appendChild(head);

    var melds = (view.melds_public || []).filter(function (meld) {
      return meld && Number(meld.seat) === Number(seat);
    });
    var meldHost = document.createElement("div");
    meldHost.className = "melds";
    renderMelds(meldHost, melds);
    node.appendChild(meldHost);
  }

  function renderTopbar(view) {
    var round = document.getElementById("round-info");
    if (round) {
      var roundNo = view.round_no === null || view.round_no === undefined ? "-" : view.round_no;
      round.textContent = windLabel(view.round_wind) + roundNo + "局 "
        + (view.honba || 0) + "本場 · 自風 " + windLabel(view.seat_wind)
        + " · 供托 " + (view.kyotaku || 0);
    }
    var scores = document.getElementById("score-board");
    if (scores) {
      scores.textContent = (view.scores || []).join(" / ");
    }
    var wall = document.getElementById("wall-remaining");
    if (wall) {
      var remaining = view.wall_remaining === null || view.wall_remaining === undefined
        ? "-" : view.wall_remaining;
      wall.textContent = "余 " + remaining;
    }
    var dora = document.getElementById("dora-box");
    if (dora) {
      clear(dora);
      var doraLabel = document.createElement("span");
      doraLabel.className = "dora-label";
      doraLabel.textContent = "宝牌";
      dora.appendChild(doraLabel);
      (view.dora_indicators || []).forEach(function (token) {
        dora.appendChild(tileElement(token, {}));
      });
    }
  }

  /**
   * 渲染一帧视图。`view` 为 PlayerViewV1（22 字段），`opponents` 为观战遮蔽信息（可选）。
   */
  function renderView(view, opponents) {
    if (!view) { return; }
    renderTopbar(view);
    renderTiles(document.getElementById("hand-tiles"), view.hand || [], {});
    renderTiles(document.getElementById("drawn-tile"), view.drawn ? [view.drawn] : [], {});
    renderTiles(document.getElementById("discard-field"), view.discards || [], {});
    renderMelds(document.getElementById("my-melds"), view.melds || []);

    var myInfo = document.getElementById("my-seat-info");
    if (myInfo) {
      myInfo.textContent = "自風 " + windLabel(view.seat_wind)
        + " · 点数 " + scoreText(view, view.seat);
    }

    var maskedSeats = {};
    (opponents || []).forEach(function (opponent) {
      if (opponent && opponent.masked === true) { maskedSeats[opponent.seat] = true; }
    });
    for (var seat = 0; seat < 4; seat += 1) {
      if (seat === view.seat) { continue; }
      renderOpponent(
        document.getElementById("opponent-" + seat),
        seat,
        view,
        maskedSeats[seat] === true
      );
    }

    var marker = document.getElementById("turn-marker");
    if (marker) {
      marker.textContent = view.turn === null || view.turn === undefined
        ? "" : "轮到：" + turnName(view.turn, view.seat);
    }
    // 底部时间轴的 `[n/N]` 计数归 spectator.js 渲染，这里不碰。
  }

  global.RimjBoard = {
    tileElement: tileElement,
    renderView: renderView,
    renderTiles: renderTiles,
    renderMelds: renderMelds,
    windLabel: windLabel
  };
}(window));
