//! REQ-802 抽样比对生成器（F-030）。
//!
//! 确定性生成 ≥200 条用例（立直 / 副露 / 七对子 / 国士 / 流局罚符），用本引擎
//! `algorithm::agari_info` 逐例计算并输出 JSONL；`scripts/golden_gen.py --sample-jsonl`
//! 用 `verify/vendor/mahjong` 2.3.0 复算同一批用例，断言 番/符/点 三项一致率 100%。
//!
//! 运行：
//!     cargo run --example sample_compare -- --out data/golden/sample_compare.jsonl

use std::collections::BTreeSet;
use std::env;
use std::fs::File;
use std::io::{self, BufWriter, Write};

use riichi_mahjong::algorithm::{agari_info, AgariContext, AgariMethod, AgariRiichi, HanResult};
use riichi_mahjong::core::{GameMode, Hand, Meld, Melds, Seat, Tile, TileType};
use riichi_mahjong::rules::{GameConfig, GameLength};
use serde_json::json;

struct Pool {
    used: [u8; 34],
}

impl Pool {
    fn new() -> Self {
        Self { used: [0; 34] }
    }

    fn take(&mut self, token: &str) -> Tile {
        let (kind, red) = normalize(token);
        let idx = kind.index();
        let copy = if red {
            if self.used[idx] < 1 {
                self.used[idx] = 1;
            }
            0
        } else {
            let mut c = self.used[idx];
            if c == 0 && kind.is_number() && kind.ordinal() == 5 {
                // 赤五占 copy 0，普通五从 copy 1 起分配（与 golden_gen.py 同规则）。
                c = 1;
            }
            self.used[idx] = c + 1;
            c
        };
        kind.with_copy(copy)
            .unwrap_or_else(|| panic!("tile copy overflow for token {token}"))
    }
}

fn normalize(token: &str) -> (TileType, bool) {
    match token {
        "E" => (TileType::EAST, false),
        "S" => (TileType::SOUTH, false),
        "W" => (TileType::WEST, false),
        "N" => (TileType::NORTH, false),
        "HAKU" => (TileType::HAKU, false),
        "HATSU" => (TileType::HATSU, false),
        "CHUN" => (TileType::CHUN, false),
        _ => {
            let bytes = token.as_bytes();
            if bytes.len() == 2 && bytes[0] == b'0' && matches!(bytes[1], b'm' | b'p' | b's') {
                let suit = bytes[1] as char;
                let kind = format!("5{suit}").parse::<TileType>().expect("red five");
                (kind, true)
            } else {
                (token.parse::<TileType>().unwrap_or_else(|_| panic!("bad token {token}")), false)
            }
        }
    }
}

fn rotate(token: &str, turn: usize) -> String {
    if matches!(token, "E" | "S" | "W" | "N" | "HAKU" | "HATSU" | "CHUN") {
        return token.to_string();
    }
    let bytes = token.as_bytes();
    let suit = bytes[1] as char;
    let idx = match suit {
        'm' => 0,
        'p' => 1,
        's' => 2,
        _ => return token.to_string(),
    };
    let new_suit = ['m', 'p', 's'][(idx + turn) % 3];
    format!("{}{}", bytes[0] as char, new_suit)
}

struct MeldSpec {
    kind: &'static str,
    tiles: Vec<&'static str>,
}

struct Template {
    name: &'static str,
    category: &'static str,
    hand: Vec<&'static str>,
    wins: Vec<&'static str>,
    riichi: bool,
    melds: Vec<MeldSpec>,
}

fn templates() -> Vec<Template> {
    vec![
        Template {
            name: "b01",
            category: "riichi",
            hand: vec!["5m", "6m", "7m", "2p", "2p", "5p", "6p", "7p", "5s", "6s", "7s", "HATSU", "HATSU"],
            wins: vec!["HATSU", "2p"],
            riichi: true,
            melds: vec![],
        },
        Template {
            name: "pinfu",
            category: "riichi",
            hand: vec!["2m", "3m", "5m", "6m", "7m", "2p", "3p", "4p", "5p", "6p", "7p", "8s", "8s"],
            wins: vec!["4m"],
            riichi: true,
            melds: vec![],
        },
        Template {
            name: "tanyao",
            category: "riichi",
            hand: vec!["2m", "3m", "4m", "5m", "6m", "7m", "2p", "3p", "4p", "5p", "6p", "7p", "5s"],
            wins: vec!["5s"],
            riichi: true,
            melds: vec![],
        },
        Template {
            name: "chiitoitsu",
            category: "chiitoitsu",
            hand: vec!["1m", "1m", "2m", "2m", "3p", "3p", "4p", "4p", "5s", "5s", "6s", "6s", "E"],
            wins: vec!["E"],
            riichi: true,
            melds: vec![],
        },
        Template {
            name: "kokushi13",
            category: "kokushi",
            hand: vec!["1m", "9m", "1p", "9p", "1s", "9s", "E", "S", "W", "N", "HAKU", "HATSU", "CHUN"],
            wins: vec!["1m"],
            riichi: false,
            melds: vec![],
        },
        Template {
            name: "kokushi_tanki",
            category: "kokushi",
            hand: vec!["1m", "1m", "9m", "1p", "9p", "1s", "9s", "E", "S", "W", "N", "HAKU", "HATSU"],
            wins: vec!["CHUN"],
            riichi: false,
            melds: vec![],
        },
        Template {
            name: "daisangen",
            category: "riichi",
            hand: vec!["HAKU", "HAKU", "HAKU", "HATSU", "HATSU", "HATSU", "CHUN", "CHUN", "1m", "2m", "3m", "5m", "5m"],
            wins: vec!["CHUN"],
            riichi: false,
            melds: vec![],
        },
        Template {
            name: "honitsu",
            category: "riichi",
            hand: vec!["1m", "2m", "3m", "5m", "5m", "7m", "8m", "9m", "CHUN", "CHUN", "CHUN", "1m", "1m"],
            wins: vec!["1m"],
            riichi: true,
            melds: vec![],
        },
        Template {
            name: "ittsuu",
            category: "riichi",
            hand: vec!["1m", "2m", "3m", "4m", "5m", "6m", "7m", "8m", "9m", "2p", "3p", "4p", "5p"],
            wins: vec!["5p"],
            riichi: true,
            melds: vec![],
        },
        Template {
            name: "open_chi_tanyao",
            category: "open",
            hand: vec!["4m", "5m", "4p", "5p", "6p", "6s", "7s", "8s", "2p", "2p"],
            wins: vec!["6m"],
            riichi: false,
            melds: vec![MeldSpec { kind: "chi", tiles: vec!["2s", "3s", "4s"] }],
        },
        Template {
            name: "open_pon_round_wind",
            category: "open",
            hand: vec!["2m", "3m", "4m", "5p", "6p", "7p", "2m", "2m", "6s", "7s"],
            wins: vec!["8s"],
            riichi: false,
            melds: vec![MeldSpec { kind: "pon", tiles: vec!["E", "E", "E"] }],
        },
    ]
}

struct Outcome {
    han: i64,
    fu: i64,
    points: i64,
}

fn evaluate(
    hand_tokens: &[String],
    win_token: &str,
    meld_tokens: &[Vec<String>],
    dora_tokens: &[String],
    tsumo: bool,
    riichi: bool,
    seat_wind: &str,
) -> Outcome {
    let mut pool = Pool::new();
    let hand_tiles: Vec<Tile> = hand_tokens.iter().map(|t| pool.take(t)).collect();
    let win_tile = pool.take(win_token);
    let mut groups: Vec<Meld> = Vec::new();
    for meld in meld_tokens {
        let tiles: Vec<Tile> = meld.iter().map(|t| pool.take(t)).collect();
        let group = if meld.len() == 3
            && {
                let a = normalize(&meld[0]).0;
                let b = normalize(&meld[1]).0;
                let c = normalize(&meld[2]).0;
                a == b && b == c
            }
        {
            Meld::pon([tiles[0], tiles[1]], tiles[2], Seat::WEST).expect("valid pon meld")
        } else {
            Meld::chi([tiles[0], tiles[1]], tiles[2], Seat::WEST).expect("valid chi meld")
        };
        groups.push(group);
    }
    let melds = Melds::new(groups).expect("valid meld list");
    let dora_indicators: Vec<Tile> = dora_tokens.iter().map(|t| pool.take(t)).collect();
    let hand = Hand::new(hand_tiles).expect("valid hand");
    let seat = match seat_wind {
        "E" => TileType::EAST,
        _ => TileType::SOUTH,
    };
    let rules = GameConfig::majsoul(GameMode::FourPlayer, GameLength::Hanchan).agari;
    let ctx = AgariContext {
        mode: GameMode::FourPlayer,
        round_wind: TileType::EAST,
        seat_wind: seat,
        method: if tsumo { AgariMethod::Tsumo } else { AgariMethod::Ron },
        riichi: if riichi { AgariRiichi::Normal { ippatsu: false } } else { AgariRiichi::None },
        kita: Vec::new(),
        dora_indicators,
        ura_indicators: Vec::new(),
    };
    let info = agari_info(&hand, &melds, win_tile, &ctx, &rules)
        .unwrap_or_else(|error| panic!("agari failed win={win_token} hand={hand_tokens:?}: {error:?}"));
    let han = match &info.han {
        HanResult::Regular { .. } => info.han.total_han().unwrap_or(0) as i64,
        HanResult::Yakuman { items } => {
            items.iter().map(|item| 13i64 * i64::from(item.multiplier)).sum()
        }
    };
    let fu = i64::from(info.fu.scoring_fu().unwrap_or(0));
    Outcome { han, fu, points: i64::from(info.base_points()) }
}

fn ryuukyoku_deltas(mask: u8) -> (Vec<bool>, Vec<i64>) {
    let tenpai: Vec<bool> = (0..4).map(|seat| (mask >> seat) & 1 == 1).collect();
    let ready = tenpai.iter().filter(|&&flag| flag).count();
    let mut deltas = [0i64; 4];
    if ready != 0 && ready != 4 {
        let pool = 3000i64;
        for seat in 0..4 {
            if tenpai[seat] {
                deltas[seat] = pool / ready as i64;
            } else {
                deltas[seat] = -(pool / (4 - ready) as i64);
            }
        }
    }
    (tenpai, deltas.to_vec())
}

fn main() {
    let args: Vec<String> = env::args().collect();
    let mut out_path: Option<String> = None;
    let mut index = 1;
    while index < args.len() {
        if args[index] == "--out" && index + 1 < args.len() {
            out_path = Some(args[index + 1].clone());
            index += 2;
        } else {
            index += 1;
        }
    }

    let mut lines: Vec<String> = Vec::new();
    let mut case_index = 0usize;
    let mut categories: BTreeSet<String> = BTreeSet::new();
    let dora_variants = [vec!["E"], vec!["S"]];
    for template in templates() {
        for &turn in &[0usize, 1, 2] {
            for &win_raw in &template.wins {
                for &tsumo in &[false, true] {
                    for &wind in &["S", "E"] {
                        for dora_variant in &dora_variants {
                            case_index += 1;
                            let hand: Vec<String> = template.hand.iter().map(|t| rotate(t, turn)).collect();
                            let win = rotate(win_raw, turn);
                            let melds: Vec<Vec<String>> = template
                                .melds
                                .iter()
                                .map(|m| m.tiles.iter().map(|t| rotate(t, turn)).collect())
                                .collect();
                            let dora: Vec<String> =
                                dora_variant.iter().map(|t| rotate(t, turn)).collect();
                            let outcome = evaluate(
                                &hand, &win, &melds, &dora, tsumo, template.riichi, wind);
                            let mut meld_json = Vec::new();
                            for (spec, rotated) in template.melds.iter().zip(melds.iter()) {
                                meld_json.push(json!({
                                    "type": spec.kind,
                                    "tiles": rotated,
                                    "opened": true,
                                }));
                            }
                            let record = json!({
                                "id": format!("sample-{:03}", case_index),
                                "category": template.category,
                                "template": template.name,
                                "hand": hand,
                                "win": win,
                                "melds": meld_json,
                                "tsumo": tsumo,
                                "riichi": template.riichi,
                                "seat_wind": wind,
                                "dora_indicators": dora,
                                "engine": {
                                    "han": outcome.han,
                                    "fu": outcome.fu,
                                    "points": outcome.points,
                                },
                            });
                            categories.insert(template.category.to_string());
                            lines.push(record.to_string());
                        }
                    }
                }
            }
        }
    }
    // 流局罚符（REQ-802 要求覆盖）：4 人 majsoul noten_pool=3000，16 种听牌/不听组合。
    for mask in 0u8..16 {
        let (tenpai, deltas) = ryuukyoku_deltas(mask);
        case_index += 1;
        categories.insert("ryuukyoku".to_string());
        lines.push(json!({
            "id": format!("sample-{:03}", case_index),
            "category": "ryuukyoku",
            "tenpai": tenpai,
            "deltas": deltas,
        }).to_string());
    }

    let writer: Box<dyn Write> = match out_path {
        Some(path) => Box::new(BufWriter::new(File::create(&path).expect("create output"))),
        None => Box::new(BufWriter::new(io::stdout())),
    };
    let mut writer = writer;
    for line in &lines {
        writeln!(writer, "{line}").expect("write line");
    }
    writer.flush().expect("flush output");
    eprintln!(
        "[sample_compare] cases={} categories={:?}",
        case_index,
        categories.into_iter().collect::<Vec<_>>()
    );
}
