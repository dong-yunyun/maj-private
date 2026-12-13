"""V4b 隔离：上帝视角让座不可逆（REQ-702 / design-p2 §7.3 / §9）。"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "src"))
sys.path.insert(0, HERE)

from _fixture import sample_view  # noqa: E402
from rimj.config import Config  # noqa: E402
from rimj.contracts.errors import RimjError  # noqa: E402
from rimj.session.match import Match  # noqa: E402
from rimj.view import spectator  # noqa: E402


def main():
    view = spectator.god(sample_view(), seated_seats=[0])
    assert view["mode"] == "god" and view["requires_confirm"] is True
    assert view["seated_seats"] == [0]
    assert "不可切回" in view["banner"], "上帝视角横幅必须写明不可逆: %r" % (view["banner"],)

    config = Config(port=0, seed=7, preset="majsoul",
                    players=["human", "random", "random", "random"],
                    records_dir=".", bridge_bin="unused")
    match = Match(config, client=None, bots={})
    token = match.token_for(0)
    match.verify_token(0, token)  # 让座前合法
    before = match.commit_seq
    match.lock_godmode(0, session_id="isolation-test")
    assert match.seats[0].godmode is True
    try:
        match.verify_token(0, token)
    except RimjError as error:
        assert error.code == "GOD_MODE_SEATED", "让座后必须拒绝提交: %r" % (error.code,)
    else:
        raise AssertionError("让座后仍接受了座位令牌")
    assert match.commit_seq == before, "让座不得推进局面"
    match.lock_godmode(0)  # 幂等且不可逆
    assert match.seats[0].godmode is True
    return 0


if __name__ == "__main__":
    sys.exit(main())
