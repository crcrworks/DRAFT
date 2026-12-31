# Mozc パッチ管理

上流 Mozc（`third_party/mozc`、gitignored）への変更は、このディレクトリに `*.patch` として連番で配置します。

## 命名規則

- `0001-bos-particle-cost.patch`
- `0002-disable-one-shot-learning.patch`
- `0003-kansai-dictionary.patch`

## パッチ適用・作成フロー

```sh
# 適用（make mozc-fetch 後）
make mozc-patch

# 変更からパッチを作成（third_party/mozc 内で編集したあと）
git -C third_party/mozc diff > patches/0001-description.patch
```

辞書データやキーマップ TSV など差分で扱うものも、原則 `third_party/mozc` に直接コミットせず `patches/` または生成スクリプト経由で適用します。
