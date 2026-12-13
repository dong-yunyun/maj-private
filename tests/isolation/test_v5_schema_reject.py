"""V5 隔离：schema_version 不符时拒绝解析（REQ-603 / REQ-604）。"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "src"))
sys.path.insert(0, HERE)

from _fixture import sample_view  # noqa: E402
from rimj.contracts.view_schema import (  # noqa: E402
    SCHEMA_VERSION,
    ViewSchemaError,
    assert_schema_version,
    validate_view,
)


def main():
    assert SCHEMA_VERSION == 1
    validate_view(sample_view())  # 合法 v1

    for bad in (0, 2, "1", None):
        view = sample_view()
        view["schema_version"] = bad
        try:
            assert_schema_version(view)
        except ViewSchemaError:
            pass
        else:
            raise AssertionError("schema_version=%r 未被拒绝" % (bad,))
        try:
            validate_view(view)
        except ViewSchemaError:
            pass
        else:
            raise AssertionError("validate_view 接受了 schema_version=%r" % (bad,))

    missing = sample_view()
    del missing["schema_version"]
    try:
        validate_view(missing)
    except ViewSchemaError:
        pass
    else:
        raise AssertionError("缺 schema_version 的视图被接受")

    # 字段集合双向相等：多一个/少一个都必须拒绝。
    extra = sample_view()
    extra["unexpected"] = 1
    try:
        validate_view(extra)
    except ViewSchemaError:
        pass
    else:
        raise AssertionError("多余字段被接受")
    return 0


if __name__ == "__main__":
    sys.exit(main())
