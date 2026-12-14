"""参数与默认值（F-042 / FP-016）。

单命令启动：`python -X utf8 -m rimj.main --port 8765 --seed 20261214 --preset majsoul
--players human,random,random,random`
"""

import os

DEFAULT_PORT = 8765
DEFAULT_SEED = 20261214
DEFAULT_PRESET = "majsoul"
DEFAULT_PLAYERS = "human,random,random,random"
VALID_PRESETS = ("majsoul",)
VALID_BOT_KINDS = ("human", "random", "heuristic", "external")


class ConfigError(Exception):
    """退出码 2 的配置错误。"""


class Config:
    def __init__(self, port, seed, preset, players, records_dir, bridge_bin):
        self.port = port
        self.seed = seed
        self.preset = preset
        self.players = players
        self.records_dir = records_dir
        self.bridge_bin = bridge_bin


def default_records_dir():
    repo_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    return os.path.join(repo_root, "data", "records")


def default_bridge_bin():
    """桥接可执行文件：优先环境变量，其次 TMP 构建目录下的 release/debug。"""
    from_env = os.environ.get("RIMJ_BRIDGE_BIN")
    if from_env:
        return from_env
    target_dir = os.environ.get("CARGO_TARGET_DIR")
    if target_dir:
        for profile in ("release", "debug"):
            candidate = os.path.join(target_dir, profile, "riichi-bridge.exe")
            if os.path.exists(candidate):
                return candidate
            candidate = os.path.join(target_dir, profile, "riichi-bridge")
            if os.path.exists(candidate):
                return candidate
    return "riichi-bridge"


def parse_argv(argv):
    values = {
        "--port": DEFAULT_PORT,
        "--seed": DEFAULT_SEED,
        "--preset": DEFAULT_PRESET,
        "--players": DEFAULT_PLAYERS,
    }
    index = 0
    while index < len(argv):
        token = argv[index]
        if token not in values:
            raise ConfigError("unknown argument %r" % (token,))
        if index + 1 >= len(argv):
            raise ConfigError("missing value for %r" % (token,))
        values[token] = argv[index + 1]
        index += 2

    try:
        port = int(values["--port"])
    except (TypeError, ValueError):
        raise ConfigError("--port must be an integer")
    try:
        seed = int(values["--seed"])
    except (TypeError, ValueError):
        raise ConfigError("--seed must be an integer")
    preset = str(values["--preset"])
    if preset not in VALID_PRESETS:
        raise ConfigError("--preset must be one of %r" % (VALID_PRESETS,))

    players = [item.strip() for item in str(values["--players"]).split(",") if item.strip()]
    if len(players) != 4:
        raise ConfigError("--players must list exactly 4 seats")
    for kind in players:
        if kind not in VALID_BOT_KINDS:
            raise ConfigError("unknown player kind %r" % (kind,))

    return Config(
        port=port,
        seed=seed,
        preset=preset,
        players=players,
        records_dir=default_records_dir(),
        bridge_bin=default_bridge_bin(),
    )


def validate(config):
    if not 1 <= config.port <= 65535:
        raise ConfigError("--port out of range: %d" % (config.port,))
    if config.seed < 0:
        raise ConfigError("--seed must be non-negative")
    return config
