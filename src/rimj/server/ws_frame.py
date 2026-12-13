"""自研 RFC6455 帧层（F-062 / REQ-402 / FP-017）。

零第三方、只有标准库。覆盖：
  * 握手 `Sec-WebSocket-Accept`（RFC6455 §4.2.2）；
  * **客户端帧必须掩码**，未掩码 → 1002；
  * 分片拼接（`FIN=0` 的 TEXT/BINARY 起头，`opcode=0x0` 续帧，控制帧可交错）；
  * 关闭握手（payload 长度 1 → 1002；0 或 ≥2 合法）；
  * 单帧 >1MB → **1009**；
  * 数据帧为二进制（opcode `0x2`）→ **1003**（本契约只承载 JSON 文本）。
"""

import base64
import hashlib

WS_GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"

OPCODE_CONT = 0x0
OPCODE_TEXT = 0x1
OPCODE_BINARY = 0x2
OPCODE_CLOSE = 0x8
OPCODE_PING = 0x9
OPCODE_PONG = 0xA

DATA_OPCODES = (OPCODE_CONT, OPCODE_TEXT, OPCODE_BINARY)
CONTROL_OPCODES = (OPCODE_CLOSE, OPCODE_PING, OPCODE_PONG)

MAX_PAYLOAD = 1024 * 1024

CLOSE_PROTOCOL_ERROR = 1002
CLOSE_UNSUPPORTED_DATA = 1003
CLOSE_INVALID_UTF8 = 1007
CLOSE_TOO_LARGE = 1009
CLOSE_INTERNAL_ERROR = 1011


class FrameError(Exception):
    """帧层违规：携带应回给对端的关闭码。"""

    def __init__(self, code, detail):
        super().__init__("ws close %d: %s" % (code, detail))
        self.code = code
        self.detail = detail


def accept_key(client_key):
    """`Sec-WebSocket-Accept` = base64(sha1(key + GUID))。"""
    if not isinstance(client_key, str) or not client_key:
        raise FrameError(CLOSE_PROTOCOL_ERROR, "empty Sec-WebSocket-Key")
    digest = hashlib.sha1((client_key + WS_GUID).encode("ascii")).digest()
    return base64.b64encode(digest).decode("ascii")


class Frame:
    __slots__ = ("opcode", "payload", "fin")

    def __init__(self, opcode, payload, fin=True):
        self.opcode = opcode
        self.payload = payload
        self.fin = fin

    def __repr__(self):
        return "Frame(opcode=0x%x, len=%d, fin=%s)" % (self.opcode, len(self.payload), self.fin)

    def __eq__(self, other):
        return (
            isinstance(other, Frame)
            and self.opcode == other.opcode
            and self.payload == other.payload
            and self.fin == other.fin
        )


def encode(opcode, payload, mask=False, fin=True):
    """编码服务端帧（默认不掩码）；`mask=True` 供测试与客户端模拟使用。"""
    if isinstance(payload, str):
        payload = payload.encode("utf-8")
    length = len(payload)
    header = bytearray()
    header.append((0x80 if fin else 0x00) | opcode)

    mask_bit = 0x80 if mask else 0x00
    if length < 126:
        header.append(mask_bit | length)
    elif length < (1 << 16):
        header.append(mask_bit | 126)
        header.extend(length.to_bytes(2, "big"))
    else:
        header.append(mask_bit | 127)
        header.extend(length.to_bytes(8, "big"))

    if not mask:
        return bytes(header) + payload

    key = b"\x01\x02\x03\x04"
    header.extend(key)
    masked = bytes(byte ^ key[index % 4] for index, byte in enumerate(payload))
    return bytes(header) + masked


class FrameDecoder:
    """流式解码：`feed(bytes) -> [Frame]`，控制帧原样返回，数据帧自动拼分片。

    双向复用：服务端方向（`expect_masked=True`，客户端帧必带掩码）与客户端方向
    （`expect_masked=False`，服务端帧不带掩码）都走同一套 `_next_frame`；掩码键按帧头
    真实的 mask 位决定是否消费，不做方向特判。
    """

    def __init__(self, max_payload=MAX_PAYLOAD, expect_masked=True):
        self._buffer = bytearray()
        self._max_payload = max_payload
        self._fragment_opcode = None
        self._fragment = bytearray()
        # 服务端解码客户端帧必须掩码；客户端解码服务端帧则必须**未**掩码。
        self._expect_masked = expect_masked

    def feed(self, data):
        self._buffer.extend(data)
        frames = []
        while True:
            frame = self._next_frame()
            if frame is None:
                return frames
            if frame.opcode in (OPCODE_TEXT, OPCODE_BINARY) and not frame.fin:
                self._fragment_opcode = frame.opcode
                self._fragment = bytearray(frame.payload)
                continue
            if frame.opcode == OPCODE_CONT:
                if self._fragment_opcode is None:
                    raise FrameError(CLOSE_PROTOCOL_ERROR, "continuation without a start frame")
                self._fragment.extend(frame.payload)
                if not frame.fin:
                    continue
                opcode = self._fragment_opcode
                payload = bytes(self._fragment)
                self._fragment_opcode = None
                self._fragment = bytearray()
                frames.append(self._finish_data(opcode, payload))
                continue
            if frame.opcode in CONTROL_OPCODES:
                frames.append(frame)
                continue
            frames.append(self._finish_data(frame.opcode, bytes(frame.payload)))

    def _finish_data(self, opcode, payload):
        if opcode == OPCODE_BINARY:
            # 本契约只承载 JSON 文本：二进制负载一律 1003。
            raise FrameError(CLOSE_UNSUPPORTED_DATA, "binary payload is not accepted")
        try:
            payload.decode("utf-8")
        except UnicodeDecodeError as error:
            raise FrameError(CLOSE_INVALID_UTF8, "invalid utf-8: %r" % (error,))
        return Frame(OPCODE_TEXT, payload, True)

    def _next_frame(self):
        buffer = self._buffer
        if len(buffer) < 2:
            return None

        first = buffer[0]
        second = buffer[1]
        fin = bool(first & 0x80)
        rsv = first & 0x70
        opcode = first & 0x0F
        masked = bool(second & 0x80)
        length = second & 0x7F

        if rsv:
            raise FrameError(CLOSE_PROTOCOL_ERROR, "reserved bits must be zero")
        if opcode not in DATA_OPCODES + CONTROL_OPCODES:
            raise FrameError(CLOSE_PROTOCOL_ERROR, "unknown opcode 0x%x" % (opcode,))
        if self._expect_masked and not masked:
            raise FrameError(CLOSE_PROTOCOL_ERROR, "client frames must be masked")
        if not self._expect_masked and masked:
            raise FrameError(CLOSE_PROTOCOL_ERROR, "server frames must not be masked")

        offset = 2
        if length == 126:
            if len(buffer) < offset + 2:
                return None
            length = int.from_bytes(buffer[offset:offset + 2], "big")
            offset += 2
        elif length == 127:
            if len(buffer) < offset + 8:
                return None
            length = int.from_bytes(buffer[offset:offset + 8], "big")
            offset += 8

        if length > self._max_payload:
            raise FrameError(CLOSE_TOO_LARGE, "payload %d exceeds %d" % (length, self._max_payload))

        if opcode in CONTROL_OPCODES:
            if not fin:
                raise FrameError(CLOSE_PROTOCOL_ERROR, "control frames must not be fragmented")
            if length > 125:
                raise FrameError(CLOSE_PROTOCOL_ERROR, "control payload exceeds 125")
            if opcode == OPCODE_CLOSE and length == 1:
                raise FrameError(CLOSE_PROTOCOL_ERROR, "close payload length 1")

        # 掩码键**只在 masked 时存在**：RFC6455 规定服务端→客户端的帧不带掩码键。
        # 旧实现无条件跳过 4 字节掩码键并按它异或，导致客户端方向永远等不到完整帧
        # （`serve_smoke` 的 6s 超时即此）。这里按帧头真实的 mask 位决定，两个方向共用一套解码。
        mask_key = None
        if masked:
            if len(buffer) < offset + 4:
                return None
            mask_key = buffer[offset:offset + 4]
            offset += 4
        if len(buffer) < offset + length:
            return None

        if mask_key is None:
            payload = bytes(buffer[offset:offset + length])
        else:
            payload = bytes(
                byte ^ mask_key[index % 4]
                for index, byte in enumerate(buffer[offset:offset + length])
            )
        del buffer[:offset + length]
        return Frame(opcode, payload, fin)


def close_payload(code, reason=""):
    """构造关闭帧负载（2 字节大端码 + UTF-8 原因）。"""
    body = int(code).to_bytes(2, "big")
    if reason:
        body += reason.encode("utf-8")
    return body


def parse_close(payload):
    if not payload:
        return None, ""
    code = int.from_bytes(payload[:2], "big")
    try:
        reason = payload[2:].decode("utf-8")
    except UnicodeDecodeError:
        reason = ""
    return code, reason
