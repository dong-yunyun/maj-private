//! 上行选择解析的**唯一归属**（design-p2 §2.2 F-011 / IF-R16 / D-P2-04）。
//!
//! 分工边界（定死）：
//!   * Python 侧 `validate_choice_shape` 只做帧形状校验 → `PROTOCOL_ERROR`；
//!   * **牌面解析与 `ILLEGAL_ACTION` 的产生全部在本文件**：无法映射 → `Unmappable`
//!     （不调用引擎、不产 `invariant{}`、不推 `seq`）。
//!
//! 本文件同时拥有「引擎 `Action`/`Response` → 线上字符串」的反向映射，保证
//! 文本与选择集只有一套真名。

use riichi_mahjong::core::{Action, Response, TileType};
use serde::{Deserialize, Serialize};

/// 下发到 Python/浏览器的合法选择项（§3.2 `options.choices[]`）。
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct ChoiceWire {
    pub index: u32,
    pub text: String,
    pub label: String,
}

/// 解析失败：全部映射为 `ILLEGAL_ACTION{reason:"unmappable"}`（D-P2-04）。
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum ActParseError {
    /// 两个通道都没给。
    NoChannel,
    /// 文本无法映射为任何合法选择。
    Unmappable { text: String },
    /// 下标越界。
    IndexOutOfRange { index: u32, len: usize },
}

impl ActParseError {
    pub fn detail(&self) -> String {
        match self {
            Self::NoChannel => "neither choice_index nor choice_text provided".to_string(),
            Self::Unmappable { text } => format!("unmappable choice_text={text:?}"),
            Self::IndexOutOfRange { index, len } => {
                format!("choice_index={index} out of range (len={len})")
            }
        }
    }
}

/// IF-R16：`choice_index` 优先，其次 `choice_text`；返回命中的下标。
///
/// 返回下标而非 `Choice`，使「文本 → 选择」的映射与「下标 → 引擎对象」的映射
/// 都收敛在本模块，且不把引擎对象暴露给上层。
pub fn resolve(
    choice_index: Option<u32>,
    choice_text: Option<&str>,
    options: &[ChoiceWire],
) -> Result<usize, ActParseError> {
    if let Some(index) = choice_index {
        let index = index as usize;
        if index < options.len() {
            return Ok(index);
        }
        return Err(ActParseError::IndexOutOfRange { index: index as u32, len: options.len() });
    }

    let Some(raw) = choice_text else {
        return Err(ActParseError::NoChannel);
    };
    let needle = raw.trim();
    options
        .iter()
        .position(|option| option.text == needle)
        .ok_or_else(|| ActParseError::Unmappable { text: raw.to_string() })
}

/// 牌面 → 2 字符名（`1m`/`5p`/`7z`）。
pub fn tile_name(tile: TileType) -> String {
    let index = tile.index();
    let (base, suit) = if index < 9 {
        (0usize, 'm')
    } else if index < 18 {
        (9usize, 'p')
    } else if index < 27 {
        (18usize, 's')
    } else {
        (27usize, 'z')
    };
    format!("{}{}", index - base + 1, suit)
}

/// `Action` → 线上文本（与 `resolve` 互逆）。
pub fn text_for_action(action: &Action) -> String {
    match action {
        Action::Discard(tile) => format!("dahai {}", tile_name(tile.tile_type())),
        Action::Riichi(tile) => format!("riichi {}", tile_name(tile.tile_type())),
        Action::Tsumo => "tsumo".to_string(),
        Action::Ankan(tile) => format!("ankan {}", tile_name(*tile)),
        Action::Kakan { tile, meld_index } => {
            format!("kakan {} {meld_index}", tile_name(tile.tile_type()))
        }
        Action::Kita(tile) => format!("kita {}", tile_name(tile.tile_type())),
        Action::KyuushuKyuuhai => "kyuushu".to_string(),
    }
}

/// `Response` → 线上文本。
pub fn text_for_response(response: &Response) -> String {
    match response {
        Response::Pass => "pass".to_string(),
        Response::Ron => "ron".to_string(),
        Response::Chi { .. } => "chi".to_string(),
        Response::Pon { .. } => "pon".to_string(),
        Response::Minkan { .. } => "minkan".to_string(),
    }
}

/// 线上文本 → 牌名（供批次 2 的完整 `text → Choice` 合成使用）。
pub fn parse_tile(text: &str) -> Option<TileType> {
    let bytes = text.as_bytes();
    if bytes.len() != 2 {
        return None;
    }
    let digit = bytes[0];
    if !digit.is_ascii_digit() {
        return None;
    }
    let value = usize::from(digit - b'0');
    let base = match bytes[1] {
        b'm' => 0usize,
        b'p' => 9,
        b's' => 18,
        b'z' => 27,
        _ => return None,
    };
    // `0m/0p/0s` 表示赤五，映射回普通五。
    let value = if value == 0 { 5 } else { value };
    if base == 27 {
        if !(1..=7).contains(&value) {
            return None;
        }
    } else if !(1..=9).contains(&value) {
        return None;
    }
    TileType::from_index(u8::try_from(base + value - 1).ok()?)
}
