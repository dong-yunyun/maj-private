"""不变量相关模块（MOD-009）。

注意职责边界（ESC-003）：本包只做 **REQ-803 的 I1~I5 可见版交叉校验** 与指纹计算，
不产出、不覆盖、不判断 `invariant{}`（那唯一属于 Rust `engine-bridge/src/invariants.rs`）。
"""
