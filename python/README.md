# to-hakka (Python)

客家話漢字轉拼音 Python 工具（標準惠陽腔，[`HakkaCL/to-hakka`](https://github.com/HakkaCL/to-hakka) Monorepo 之 Python 套件，零第三方執行期依賴）。

- **標準腔調**：標準惠陽腔（六調 `44/11/31/53/1/5`、泥來分立 `n`/`l`、保留 `ien/ied`、遇三 `u`、流攝 `eu`、濁去歸去聲 `5`）
- **記音方案**：擴展客家語拼音方案（簡稱擴展客拼，H++）與國際音標（IPA 調類／五度調值／趙元任調號）
- **功能**：簡繁無縫輸入、詞級正向最大匹配多音字消歧、候選異讀查詢、`customize()` 自訂詞典覆寫與命令行工具 `to-hakka`。

## 安裝

```bash
pip install to-hakka
```

## 快速上手

```python
import to_hakka

to_hakka.get_hakka("𠊎係客家人")              # 'ngai2 he5 hag7 ga1 ngin2'
to_hakka.get_hakka("日头月光")                # 'ngid7 teu2 ngied8 gong1'（簡繁一致）
to_hakka.get_hakka_text("日頭，食飯！")        # '日(ngid7)頭(teu2)，食(sid8)飯(fan5)！'
to_hakka.get_ipa("天人", tone_style="value")  # 'tʰien⁴⁴ ŋin¹¹'
```

## CLI

```bash
to-hakka "𠊎係客家人，今日食飯！"
to-hakka "𠊎係客家人，今日食飯！" --inline
to-hakka "天人" --format ipa-value
```
