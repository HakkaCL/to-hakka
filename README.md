# to-hakka

[![PyPI](https://img.shields.io/pypi/v/to-hakka)](https://pypi.org/project/to-hakka/)
[![npm](https://img.shields.io/npm/v/to-hakka)](https://www.npmjs.com/package/to-hakka)
[![crates.io](https://img.shields.io/crates/v/to-hakka)](https://crates.io/crates/to-hakka)
[![CI](https://github.com/HakkaCL/to-hakka/actions/workflows/ci.yml/badge.svg)](https://github.com/HakkaCL/to-hakka/actions/workflows/ci.yml)

**客家話漢字轉拼音工具程式庫｜Hakka Character-to-Romanization Library**

本倉庫為單一 Monorepo，提供 Python、JavaScript/TypeScript 與 Rust 三端零依賴套件，採用**標準惠陽腔**與**擴展客家語拼音方案**（簡稱**擴展客拼**，H++）：

| 生態 | 套件名 | 目錄 |
|---|---|---|
| **Python (PyPI)** | [`to-hakka`](https://pypi.org/project/to-hakka/)（`import to_hakka` + CLI `to-hakka`） | [`python/`](python/) |
| **JavaScript / TypeScript (npm)** | [`to-hakka`](https://www.npmjs.com/package/to-hakka)（ESM + `.d.ts` + CLI `to-hakka`） | [`js/`](js/) |
| **Rust (crates.io)** | [`to-hakka`](https://crates.io/crates/to-hakka)（純標準庫 Crate） | [`rust/`](rust/) |

> 若需全 229 個客家方言點查字查詞、跨點比較、多方案音韻互轉與連讀變調引擎，請見姊妹倉庫 [`HakkaCL/hakka`](https://github.com/HakkaCL/hakka)。

---

## 快速安裝

```bash
# Python（含 CLI）
pip install to-hakka

# JavaScript / TypeScript（含 CLI，或以 npx to-hakka 直接試用）
npm install to-hakka

# Rust
cargo add to-hakka
```

---

## 標準惠陽腔音系概要

詳見 [docs/huiyang-standard.md](docs/huiyang-standard.md)：

- **六調**：`1` 陰平（44）、`2` 陽平（11）、`3` 上聲（31）、`5` 去聲（53）、`7` 陰入（1）、`8` 陽入（5）
- **聲母（17，含零聲母）**：`b p m f v / d t n l / g k ng h / z c s / ∅`（泥來分立）
- **核心韻類**：三四等保留 `ien`/`ied`（天 `tien1`、月 `ngied8`）、遇合三知章組讀 `u`（豬 `zu1`、書 `su1`）、流攝讀 `eu`（頭 `teu2`、狗 `geu3`、歐 `eu1`）、古濁去歸去聲 `5`（病 `piang5`、飯 `fan5`）
- **內置詞庫**：9,608 運行時單字（含 `v` 異體／`p` 推導來源標記）、28,184 詞（28,475 條目，含現代文白差集與簡體別名）、2,327 組清洗簡繁對照；詞頻加權 Viterbi DP 切分消歧，精簡 TSV 共約 560 KB、JS `huiyang.json` 647 KB
- **輕量接口**：`get_hakka_tokens()`（詞界與 `word/char/variant/predicted/custom/oov` 溯源）、`get_ruby_html()`、`nl_fuzzy`（單向 `n- → l-`）、完整 H++ 與嚴式 IPA（`narrow=True`）、CLI `--stdin` / `--format ruby|toneless` / `--tokens`

---

## 快速上手

### Python

```python
import to_hakka

to_hakka.get_hakka("𠊎係客家人")         # 'ngai2 he5 hag7 ga1 ngin2'
to_hakka.get_hakka("日头月光")           # 'ngid7 teu2 ngied8 gong1'（簡繁一致）
to_hakka.get_hakka_text("日頭，食飯！")   # '日(ngid7)頭(teu2)，食(sid8)飯(fan5)！'
to_hakka.get_hakka_list("食飯")          # [('食', 'sid8'), ('飯', 'fan5')]
to_hakka.get_hakka_candidates("食")      # [('食', ['sid8', 'ci5'])]

to_hakka.get_ipa("天人", tone_style="value")  # 'tʰien⁴⁴ ŋin¹¹'
to_hakka.get_ipa("天人", tone_style="chao")   # 'tʰien˦˦ ŋin˩˩'

# 自訂詞典覆寫
custom = to_hakka.customize({"唔係": "m2 he5", "客家話": "hag7 ga1 fa5"})
custom.get_hakka("唔係客家話")            # 'm2 he5 hag7 ga1 fa5'
```

### JavaScript / TypeScript

```js
import { getHakka, getHakkaText, getHakkaList, getIpa, customize } from "to-hakka";

getHakka("𠊎係客家人");              // 'ngai2 he5 hag7 ga1 ngin2'
getHakkaText("日頭，食飯！");        // '日(ngid7)頭(teu2)，食(sid8)飯(fan5)！'
getIpa("天人", "value");            // 'tʰien⁴⁴ ŋin¹¹'
customize({ 唔係: "m2 he5", 客家話: "hag7 ga1 fa5" }).getHakka("唔係客家話"); // 'm2 he5 hag7 ga1 fa5'
```

### Rust

```rust
use to_hakka::{get_hakka, get_hakka_text, get_ipa, ToneStyle};

assert_eq!(get_hakka("𠊎係客家人"), "ngai2 he5 hag7 ga1 ngin2");
assert_eq!(get_hakka_text("日頭"), "日(ngid7)頭(teu2)");
assert_eq!(get_ipa("天人", ToneStyle::Value), "tʰien⁴⁴ ŋin¹¹");
```

### CLI

```bash
to-hakka "𠊎係客家人，今日食飯！"
to-hakka "𠊎係客家人，今日食飯！" --inline
to-hakka "天人" --format ipa-value
```

---

## 詞庫與測試向量重建

```bash
python3 scripts/build_huiyang_lexicon.py                  # Clean-Room 全量重建（讀取 upstream/nl_n_onset_chars.txt）
python3 scripts/build_huiyang_lexicon.py --standard-only  # 僅自 Layer-1 原表匯出 data/standard/ 10 欄／7 欄標準 TSV
python3 scripts/build_huiyang_lexicon.py --refresh-nl-cache  # 連同 MCPDict 與《廣韻》重算泥來快取
python3 scripts/export_spec_vectors.py
python3 scripts/eval_g2p_benchmark.py                     # 60 句凍結基準與連續語料覆蓋率評測
```

> `data/huiyang_{chars,words}.tsv` 維持精簡兩欄格式供 Python／JS／Rust 零膨脹內嵌；`data/standard/惠陽標準_{chars,words}.tsv` 為帶表頭、與 `Hakka-Char-Tables`／`Hakka-Word-Tables` 同構的 10 欄／7 欄標準表（含 `字形`、`UCODE`、`聲母／韻母／聲調`、`音標`、`字數`、`類型`、`來源`、`註釋`），供 `rime-hakka` 等下游編譯器統一讀取。

---

## 授權

- **程式碼**：[MIT License](LICENSE)
- **內置字詞表資料**：[CC BY 4.0](LICENSE-DATA)
- **上游資料來源與授權**：詳見 [NOTICE.md](NOTICE.md)
