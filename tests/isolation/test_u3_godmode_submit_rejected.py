"""U3（澄清件 §2 定义）：上帝视角开启后该座位任何提交均被拒且局面不变（REQ-702）。

断言四点（全部可证伪）：
1. 让座**前**该座位令牌可用（否则「让座后才被拒」不成立，测试会退化成恒真）；
2. 让座**后** `verify_token` 抛 `GOD_MODE_SEATED`（不是 `TOKEN_INVALID`——两者语义不同，
   混用会让界面提示错）；
3. 让座不推进局面（`commit_seq` 不变）——提交被拒不得改状态；
4. 让座不可逆：再次 `lock_godmode` 是幂等的，且 `Match` 上**不存在**解锁入口。

会话层与 WS 层的对应关系：本用例在 `Match` 层判定；真实 socket 上的同一行为由
`tests/independent/ws_e2e_checks.py::TC-040` 覆盖（需要引擎进程，属 functional 槽）。
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "src"))

from rimj.config import Config  # noqa: E402
from rimj.contracts.errors import RimjError  # noqa: E402
from rimj.session.match import Match  # noqa: E402


def main():
    config = Config(port=0, seed=1, preset="majsoul",
                    players=["human", "random", "random", "random"],
                    records_dir=".", bridge_bin="unused")
    match = Match(config, client=None, bots={})
    match.state = "running"
    match.commit_seq = 7
    token = match.token_for(0)

    match.verify_token(0, token)  # 让座前必须可用
    match.lock_godmode(0, session_id="u3-isolation")
    assert match.seats[0].godmode is True, "让座后 godmode 标记未置位"

    try:
        match.verify_token(0, token)
    except RimjError as error:
        assert error.code == "GOD_MODE_SEATED", (
            "让座后必须回 GOD_MODE_SEATED，实际 %r（界面会提示错）" % (error.code,))
    else:
        raise AssertionError("让座后该座位令牌仍被接受")

    assert match.commit_seq == 7, "让座不得推进局面: commit_seq=%r" % (match.commit_seq,)

    match.lock_godmode(0)  # 幂等
    assert match.seats[0].godmode is True, "重复让座改变了状态"
    assert not hasattr(match, "unlock_godmode"), (
        "Match 上存在解锁入口（REQ-702 要求本局不可切回座位）")
    # 其余座位不受影响：座位 1 的令牌仍可用。
    match.verify_token(1, match.token_for(1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
