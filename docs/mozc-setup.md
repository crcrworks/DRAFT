# Mozc ベースの組み込み・ビルド手順

上流 Mozc（`google/mozc`）をローカルの `third_party/mozc`（gitignored）に取得し、差分は `patches/*.patch` で管理します。巨大なソースツリーは `crcrworks/DRAFT` にはコミットしません。

## 検証済み環境（macOS）

- OS / Arch: macOS 27.2.1 (Build 26B131) / `arm64`
- Xcode: 27.3 (Build 27C47)（`/Applications/Xcode.app/Contents/Developer`）
  - 上流手順上、Command Line Tools のみでは不足し、Xcode 本体が必要です。
- Bazelisk: 1.31.0（`brew install bazelisk`）
  - `third_party/mozc/src/.bazeliskrc` により Bazel `9.0.2` が自動取得されます。
- Python: 3.15.2（上流要件は Python 3.12 以上）
- CMake: インストール済み（フルパッケージ `package` で Qt 6.9.1 をビルドする場合にのみ必要）
- ディスク空き容量: 確認時点 380 GiB
  - `third_party/mozc`（shallow clone）: 194 MB
  - Bazel キャッシュ（`~/Library/Caches/bazel`）: 約 1.0 GB（最小ビルド時点）
- ピン留めした上流コミット: `83e3c2bc7dd937cdfaeefc12dffce68a1e4a58bb`（2026-12-25）

## 最小ビルド手順（Qt 不要）

GUI やインストーラ（`Mozc.pkg`）を作らず、変換コアを含むサーバのみをビルドする手順です。

```sh
# 1. 上流 Mozc を third_party/mozc へ shallow clone（初回のみ）
make mozc-fetch

# 2. patches/*.patch を適用（現時点ではパッチなし）
make mozc-patch

# 3. 変換サーババイナリをビルド
make mozc-build-minimal

# 4. （任意）macOS アプリバンドル版サーバをビルド
make mozc-build-server-app
```

### 実測結果（release_build）

| ターゲット | 所要時間 | アクション数 | 成果物 |
| --- | --- | --- | --- |
| `//server:mozc_server` | 158.2s（2m 38s、コールドビルド） | 1,831 | `third_party/mozc/src/bazel-bin/server/mozc_server`（23 MB、Mach-O 64-bit arm64） |
| `//server:mozc_server_macos` | 109.9s（1m 50s、キャッシュあり） | 1,039 | `third_party/mozc/src/bazel-bin/server/mozc_server_macos.zip`（15 MB） |

### 既知の注意点

- **`ANDROID_HOME` が空の Android SDK を指していると失敗する**:
  - `protobuf` の推移依存である `rules_android` が `ANDROID_HOME` を評価し、API が見つからないと `No Android SDK apis found in the Android SDK at /Users/crcr/Library/Android/sdk` で解析段階に失敗します。
  - `Makefile` の `mozc-build-*` ターゲットでは `env -u ANDROID_HOME -u ANDROID_SDK_ROOT` を付けて回避しています。
- **macOS 27.3 SDK での警告**:
  - `-Wnullability-completeness` や `LSSharedFileListInsertItemURL` の deprecation 警告が大量に出ますが、ビルドは正常終了します。

## フルビルド（`Mozc.pkg`、未検証）

IME として macOS に導入するインストーラ（`//mac:package`）を作るには、上流の `docs/build_mozc_in_osx.md` に沿って Qt 6.9.1 の取得・ビルドが追加で必要です。

```sh
cd third_party/mozc/src
python3 build_tools/update_deps.py
python3 build_tools/build_qt.py --release --confirm_license
env -u ANDROID_HOME -u ANDROID_SDK_ROOT bazelisk build package --config release_build
open bazel-bin/mac/Mozc.pkg
```

## パッチ管理と改造ポイント

- `third_party/mozc` での変更は `git -C third_party/mozc diff > patches/0001-description.patch` で保存します（詳細は `patches/README.md`）。
- 主な改造先候補（`third_party/mozc/src/` 配下）:
  1. **文頭（BOS）→助詞の接続コスト調整**: `data/dictionary_oss/connection_single_column.txt`（約 36 MB）
  2. **一発学習なし**: `prediction/`、`rewriter/`
  3. **関西弁辞書**: `data/dictionary_oss/`（またはカスタム辞書ビルドパイプライン）
  4. **Ctrl+F / Ctrl+B 操作**: `data/keymap/`（`kotoeri.tsv`、`atok.tsv`、`ms-ime.tsv` など）
  5. **画面共有モード**: 学習・予測・ユーザー履歴サジェストの一時抑止トグル

## 次にやること

- `make mozc-build-minimal` / `make mozc-patch` の動作確認と、実際の変換結果を CLI から評価する仕組みの検討
- Qt 6.9.1 ビルドを含むフルビルド（`Mozc.pkg`）の検証と macOS での実入力確認
- `data/repro_cases.tsv` のケースを最初のパッチ（BOS→助詞接続コスト・一発学習なし・関西弁辞書）として反映
- CPU 100% 負荷時の入力レイテンシ計測方法の確立
