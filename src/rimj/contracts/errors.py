"""错误码表与归属元数据（F-046 / design-p2 §3.7、§3.7.1）。

`OWNER` 记录**每个错误码的唯一产生层**（§3.7.1）；其他层只允许转发与展示，
不得自行生成同名错误码。
"""

ERROR_CODES = (
    "ILLEGAL_ACTION",
    "STALE_WINDOW",
    "TOKEN_INVALID",
    "GOD_MODE_SEATED",
    "REPLAY_NOT_FOUND",
    "REPLAY_MISMATCH",
    "INVARIANT_VIOLATED",
    "RECORD_WRITE_FAILED",
    "BRIDGE_UNAVAILABLE",
    "PORT_IN_USE",
    "PROTOCOL_ERROR",
    "WALL_INVALID",
    "INTERNAL_ERROR",
)

WS_CLOSE_CODES = (1002, 1003, 1007, 1009, 1011)

#: §3.7.1 唯一产生层。
OWNER = {
    "ILLEGAL_ACTION": "bridge",
    "STALE_WINDOW": "session",
    "TOKEN_INVALID": "server",
    "GOD_MODE_SEATED": "session",
    "REPLAY_NOT_FOUND": "records",
    "REPLAY_MISMATCH": "bridge",
    "INVARIANT_VIOLATED": "bridge",
    "RECORD_WRITE_FAILED": "records",
    "BRIDGE_UNAVAILABLE": "bridge",
    "PORT_IN_USE": "server",
    "PROTOCOL_ERROR": "server",
    "WALL_INVALID": "session",
    "INTERNAL_ERROR": "main",
}

#: 引擎 reject 文本 → 错误码（未知一律 INTERNAL_ERROR）。
_REJECT_TO_CODE = {
    "WrongWindow": "STALE_WINDOW",
    "AlreadyLocked": "STALE_WINDOW",
    "IneligibleSeat": "STALE_WINDOW",
    "IllegalChoice": "ILLEGAL_ACTION",
    "WrongChoiceKind": "ILLEGAL_ACTION",
    "Finished": "INTERNAL_ERROR",
    "ExpectedWall": "INTERNAL_ERROR",
    "ExpectedChoice": "INTERNAL_ERROR",
}


class RimjError(Exception):
    """带错误码的业务异常。"""

    def __init__(self, code, detail):
        super().__init__("%s: %s" % (code, detail))
        self.code = code
        self.detail = detail


def code_for(reject):
    """引擎 `reject` 字符串前缀 → 错误码。"""
    if not reject:
        return "INTERNAL_ERROR"
    for prefix, code in _REJECT_TO_CODE.items():
        if reject.startswith(prefix):
            return code
    return "INTERNAL_ERROR"


def error_frame(code, detail, window=0, retry_allowed=False, reason=None):
    """下行 `error` 帧（IF-W04）。"""
    frame = {
        "type": "error",
        "code": code,
        "detail": detail,
        "window": window,
        "retry_allowed": retry_allowed,
    }
    if reason is not None:
        frame["reason"] = reason
    return frame
