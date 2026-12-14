"""WS 连接 ↔ Match 实时驱动（F-063 / IF-P35~P36 / FP-017、FP-020）。

职责：把一个已完成握手的连接绑到席位或观战身份，转发行帧，并做**单连接异常隔离**：
任一连接抛异常只关该连接，Match 与其他座位继续。

为便于确定性测试，本模块不持 socket：连接抽象成 `Connection`（注入 `send`/`close`），
帧层在 `ws_frame`，路由在 `router`。真实 socket 接入时只需把 `send` 绑到帧编码。
"""

import json

from rimj.contracts.errors import RimjError
from rimj.server import ws_frame
from rimj.view import spectator

#: 超员拒绝（第 5 个玩家连接且无观战位）。
CODE_ROOM_FULL = "ROOM_FULL"


class Connection:
    __slots__ = ("conn_id", "send", "close", "seat", "spectator", "closed")

    def __init__(self, conn_id, send, close):
        self.conn_id = conn_id
        self.send = send
        self.close = close
        self.seat = None
        self.spectator = False
        self.closed = False

    def __repr__(self):
        return "Connection(id=%d, seat=%r, spectator=%r, closed=%r)" % (
            self.conn_id, self.seat, self.spectator, self.closed,
        )


class WsServer:
    """单连接一席位；超员走观战位，观战位满则拒绝。"""

    def __init__(self, match, max_players=4, max_spectators=8):
        self.match = match
        self.max_players = max_players
        self.max_spectators = max_spectators
        self.connections = {}
        self._next_id = 1
        self.isolated_errors = []

    # ---- 连接生命周期 ---------------------------------------------
    def attach(self, send, close, requested_seat=None):
        """握手成功后调用：分配座位或观战身份。"""
        taken = {conn.seat for conn in self.connections.values() if conn.seat is not None}
        seat = None
        if requested_seat is not None and requested_seat not in taken and 0 <= requested_seat < self.max_players:
            seat = requested_seat
        else:
            for candidate in range(self.max_players):
                if candidate not in taken:
                    seat = candidate
                    break

        spectator = seat is None
        if spectator and sum(1 for c in self.connections.values() if c.spectator) >= self.max_spectators:
            raise RimjError(CODE_ROOM_FULL, "no seat and spectator slots are full")

        conn = Connection(self._next_id, send, close)
        self._next_id += 1
        conn.seat = seat
        conn.spectator = spectator
        self.connections[conn.conn_id] = conn
        return conn

    def detach(self, conn):
        conn.closed = True
        self.connections.pop(conn.conn_id, None)
        if conn.seat is not None and not conn.spectator:
            try:
                self.match.disconnect(conn.seat)
            except Exception as error:  # 断开处理失败也不得拖垮服务
                self._record_isolation(conn, "disconnect", error)

    def _record_isolation(self, conn, stage, error):
        self.isolated_errors.append(
            {"conn": conn.conn_id, "stage": stage, "error": repr(error)}
        )

    # ---- 下行 -----------------------------------------------------
    def send_frame(self, conn, payload):
        """发送一帧；单连接失败只关该连接。"""
        try:
            conn.send(json.dumps(payload, ensure_ascii=False, separators=(",", ":")))
            return True
        except Exception as error:
            self._record_isolation(conn, "send", error)
            self._close_quietly(conn)
            return False

    def _close_quietly(self, conn):
        conn.closed = True
        self.connections.pop(conn.conn_id, None)
        try:
            conn.close(ws_frame.close_payload(1011, "connection failed"))
        except Exception as error:
            self._record_isolation(conn, "close", error)

    def broadcast(self, seats, payload):
        """按座位广播；任一连接失败不影响其他连接。"""
        delivered = 0
        for conn in list(self.connections.values()):
            if conn.spectator or conn.seat in seats:
                if self.send_frame(conn, payload):
                    delivered += 1
        return delivered

    # ---- 上行 -----------------------------------------------------
    def on_text(self, conn, text):
        """处理一个上行帧；异常被隔离在本连接内。"""
        try:
            try:
                frame = json.loads(text)
            except ValueError as error:
                raise RimjError("PROTOCOL_ERROR", "malformed frame: %r" % (error,))
            if not isinstance(frame, dict):
                raise RimjError("PROTOCOL_ERROR", "frame must be an object")
            kind = frame.get("type")
            if kind == "choose":
                return self._on_choose(conn, frame)
            if kind == "reconnect":
                return self._on_reconnect(conn, frame)
            if kind == "mode":
                return self._on_mode(conn, frame)
            # 未知 type 忽略而不崩溃。
            return None
        except RimjError as error:
            self.send_frame(conn, {
                "type": "error",
                "code": error.code,
                "detail": error.detail,
                "window": 0,
                "retry_allowed": error.code in ("ILLEGAL_ACTION", "STALE_WINDOW"),
            })
            return None
        except Exception as error:
            # 兜底：连接级异常不外溢。
            self._record_isolation(conn, "on_text", error)
            self._close_quietly(conn)
            return None

    def _on_choose(self, conn, frame):
        if conn.spectator:
            raise RimjError("PROTOCOL_ERROR", "spectator connections cannot submit")
        if conn.seat is None:
            raise RimjError("TOKEN_INVALID", "connection has no seat")
        token = frame.get("seat_token")
        window = frame.get("window")
        action = frame.get("action")
        choice_index = frame.get("choice_index")
        receipt = self.match.submit_choice(conn.seat, window, token, action, choice_index)
        if receipt is None:
            return None
        if receipt.get("delivered"):
            # 事件驱动路径：动作已交给会话线程，`view` 由会话线程在提交后推送。
            self.send_frame(conn, {"type": "ack", "window": int(window or 0)})
            return receipt
        self.send_frame(conn, {"type": "view", "commit_seq": getattr(self.match, "commit_seq", 0),
                               "data": receipt.get("view")})
        return receipt

    def _on_reconnect(self, conn, frame):
        if conn.seat is None:
            raise RimjError("TOKEN_INVALID", "connection has no seat")
        result = self.match.reconnect(conn.seat, frame.get("seat_token"))
        self.send_frame(conn, {"type": "view", "commit_seq": getattr(self.match, "commit_seq", 0),
                               "data": result.get("view")})
        return result

    def _on_mode(self, conn, frame):
        """上行 `mode`（IF-W10）→ 下行 `mode{type,mode,follow_seat,banner}`（IF-W09）。"""
        mode = frame.get("mode")
        if mode not in ("follow", "god", "replay"):
            raise RimjError("PROTOCOL_ERROR", "unknown mode %r" % (mode,))
        if mode == "follow":
            follow_seat = frame.get("follow_seat")
            if not isinstance(follow_seat, int):
                follow_seat = conn.seat if conn.seat is not None else 0
            payload = spectator.follow({}, follow_seat)
        elif mode == "god":
            if frame.get("confirm") is not True:
                raise RimjError("PROTOCOL_ERROR", "god mode requires confirm=true")
            payload = spectator.god({})
            if conn.seat is not None and not conn.spectator:
                # REQ-702：开启上帝视角即永久让座（不可逆，无解锁入口）。
                self.match.lock_godmode(conn.seat, session_id="ws-mode")
        else:
            payload = spectator.replay({})
        reply = {
            "type": "mode",
            "mode": payload["mode"],
            "follow_seat": payload.get("follow_seat"),
            "banner": payload["banner"],
        }
        self.send_frame(conn, reply)
        return reply
