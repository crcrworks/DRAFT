# Mozc ベースの組み込み・ビルド手順

上流 Mozc（`google/mozc`）をローカルの `third_party/mozc`（gitignored）に取得し、差分は `patches/*.patch` で管理します。巨大なソースツリーは `crcrworks/DRAFT` にはコミットしません。

## 検証済み環境（macOS）

- OS / Arch: macOS 27.2.1 (Build 26B131) / `arm64`
- Xcode: 27.3 (Build 27C47)（`/Applications/Xcode.app/Contents/Developer`）
  - 上流手順上、Command Line Tools のみでは不足し、Xcode 本体が必要です。
- Bazelisk: 1.31.0（`brew install bazelisk`）
  - `third_party/mozc/src/.bazeliskrc` により Bazel `9.0.2` が自動取得されます。
- Python: 3.15.2（上流要件は Python 3.12 以上）
- CMake: 4.5.0（フルパッケージ `package` で Qt 6.9.1 をビルドする場合に必要）
- ディスク空き容量: 確認時点 377 GiB
  - `third_party/mozc`（shallow clone）: 194 MB
  - `third_party/mozc/src/third_party_cache`: 48 MB（`qtbase-everywhere-src-6.9.1.tar.xz`、`ninja-mac.zip`）
  - `third_party/mozc/src/third_party/qt`: 83 MB / `qt_src`: 160 MB / `ninja`: 812 KB
  - Bazel キャッシュ（`~/Library/Caches/bazel`）: 約 2.4 GB（フルビルド時点）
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

## フルビルド（`Mozc.pkg` / `Mozc.app`、検証済み）

IME として macOS に導入するインストーラ（`//mac:package`）とアプリバンドルを含む `package_files.zip` をビルドする手順です。

```sh
# 1. Qt 6.9.1 と Ninja を取得（--nondk で約 975 MB の Android NDK をスキップ）
make mozc-deps

# 2. Qt 6.9.1 を静的・release ビルド（初回のみ）
make mozc-build-qt

# 3. フルパッケージ（//mac:package）をビルド
make mozc-build
```

### 実測結果（フルビルド、release_build）

| ステップ | コマンド / ターゲット | 所要時間 | 成果物・サイズ |
| --- | --- | --- | --- |
| 依存取得 | `update_deps.py --nondk` | 11.6s | `third_party_cache/`（48 MB）、`third_party/ninja`（812 KB） |
| Qt ビルド | `build_qt.py --release --confirm_license` | 6m 12.9s | `third_party/qt`（83 MB） |
| フルパッケージ | `//mac:package`（`--config release_build`） | 80.5s（1m 21s、1,744 actions / 1,899 cache hit） | `third_party/mozc/src/bazel-bin/mac/Mozc.pkg`（40 MB）、`package_files.zip`（40 MB） |

ビルドされた `Mozc.app` の確認内容:

- `CFBundleIdentifier`: `org.mozc.inputmethod.Japanese`
- `CFBundleShortVersionString` / `CFBundleVersion`: `3.35.6354` / `3.35.6354.101`
- アーキテクチャ: Mach-O 64-bit `arm64`（ad-hoc 署名済み）
- `Mozc.pkg` の主な配置先:
  - `/Library/Input Methods/Mozc.app`（配下 `Contents/Resources/` に `MozcConverter.app`、`MozcRenderer.app`、`ConfigDialog.app`、`DictionaryTool.app`、`WordRegisterDialog.app`、`AboutDialog.app`、`ErrorMessageDialog.app`、`MozcPrelauncher.app` を内包）
  - `/Applications/Mozc/`（`UninstallMozc.app`、`ConfigDialog.app`、`DictionaryTool.app`）
  - `/Library/LaunchAgents/org.mozc.inputmethod.Japanese.{Converter,Renderer}.plist`

### インストールと開発中の差し替え（要 `sudo`）

`/Library/Input Methods/` 配下への配置は `root:wheel` 権限（`sudo`）が必要です。

> **注意（既存 Mozc との競合）**: この検証環境には既に `/Library/Input Methods/Mozc.app`（`org.mozc.inputmethod.Japanese`、`1.1.0` / ZenzRuntime を含む Mozkey 系ビルド）がインストール・稼働中です。そのまま上書きすると既存環境が置き換わるため、必要に応じて先にバックアップを取ってください。
>
> ```sh
> sudo ditto "/Library/Input Methods/Mozc.app" ~/Mozc.app.backup
> ```

- **初回導入（`.pkg` で LaunchAgents と `/Applications/Mozc/` も含めて配置）**:
  ```sh
  make mozc-install-pkg
  # または GUI で開く場合:
  # open third_party/mozc/src/bazel-bin/mac/Mozc.pkg
  ```
- **開発中の高速差し替え（`package_files.zip` から `Mozc.app` を上書き＋常駐プロセス再起動）**:
  ```sh
  make mozc-install
  ```
- **常駐プロセスのみ再起動**:
  ```sh
  make mozc-restart
  ```
- 初回導入後は「システム設定 → キーボード → 入力ソース」で Mozc を追加し、必要に応じてログアウト／再ログインしてください。

### 容量節約メモ

- `third_party/mozc/src/third_party/qt_src`（160 MB）は Qt ビルド完了後に削除しても Mozc の再ビルドには影響しません。
- `update_deps.py` に `--nondk` を付けることで、macOS ビルドに不要な Android NDK（約 975 MB）の取得・展開を省略できます。

## パッチ管理と改造ポイント

- `third_party/mozc` での変更は `git -C third_party/mozc diff > patches/0001-description.patch` で保存します（詳細は `patches/README.md`）。
- 主な改造先候補（`third_party/mozc/src/` 配下）:
  1. **文頭（BOS）→助詞の接続コスト調整**: `data/dictionary_oss/connection_single_column.txt`（約 36 MB）
  2. **一発学習なし**: `prediction/`、`rewriter/`
  3. **関西弁辞書**: `data/dictionary_oss/`（またはカスタム辞書ビルドパイプライン）
  4. **Ctrl+F / Ctrl+B 操作**: `data/keymap/`（`kotoeri.tsv`、`atok.tsv`、`ms-ime.tsv` など）
  5. **画面共有モード**: 学習・予測・ユーザー履歴サジェストの一時抑止トグル

## 次にやること

- 既存 `Mozc.app`（Mozkey 1.1.0）のバックアップ要否を確認した上で、`make mozc-install` または `make mozc-install-pkg` で実入力を確認する
- `data/repro_cases.tsv` のケースを最初のパッチ（BOS→助詞接続コスト・一発学習なし・関西弁辞書）として反映
- 変換結果の CLI 評価・CPU 100% 負荷時の入力レイテンシ計測方法の確立
