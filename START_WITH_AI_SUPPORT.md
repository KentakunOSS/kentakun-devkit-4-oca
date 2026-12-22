# AI サポート利用ガイド（odoo16_for_oca）

このファイルは、Gemini などの AI に `odoo16_for_oca` 環境の操作・コマンド生成・トラブルシュートを正確にサポートしてもらうための手順書です。

## 基本方針（Single Source of Truth）

* **実装ファイルを正とする**: `README.md` は入口・概要としてのみ扱い、正確な仕様やオプションの根拠は常に実装ファイル（`scripts/`、`Dockerfile`、`docker-compose.yml`）に置きます。
* **推測させない**: 実装ファイルが未提示の項目については AI に推測させず、該当ファイルの提示またはコンテナ内での `--help` 実行結果を求めます。
* **差分を検知する**: `README.md` と実装に食い違いがある場合は、実装側を優先しつつ差分を指摘してもらいます。

## 1. AI に読み込ませるファイル

通常利用・トラブルシュートを問わず、目的に応じた実装ファイルを AI に渡してから質問してください。

* **基本セット（コマンド案内・手順確認）**
  * `START_WITH_AI_SUPPORT.md`（本ファイル）
  * `scripts/oca-helper.py`
  * `scripts/oca-scaffold.py`
  * `docker-compose.yml`
* **起動・`addons_path`・環境構築の確認が必要な場合に追加**
  * `scripts/entrypoint-wrapper.sh`
  * `Dockerfile`
* **必要に応じて追加**
  * `README.md`（概要や差分チェック用）
  * `.env.example`

> **注意**: `.env` には個人設定や機密情報が含まれる可能性があるため、そのまま貼り付けず `.env.example` を参照させてください。

## 2. 依頼時のプロンプト例

### 初期プロンプト（チャット開始時）

```text
添付した実装ファイル（scripts/, docker-compose.yml 等）を正として、odoo16_for_oca 環境の操作をサポートしてください。
- README.md と実装に差分がある場合は、実装を優先し、差分を指摘してください。
- 未提示のファイルや仕様については推測で補わず、該当ファイルの提示または `--help` の実行結果を求めてください。
- 回答は実際に実行できる PowerShell コマンドを優先して提示してください。
```

### 具体的な依頼例

* **テストを実行したい**
  > `addons/contract` 配下の `contract_sale` モジュールをテストするコマンドを教えてください。
* **新しいモジュールを作りたい**
  > `addons/my_custom_repo` に `sale_custom_note` を作成し、テストと lint まで行う一連のコマンドを教えてください。
* **提出前のチェックをしたい**
  > `contract_purchase` の README 生成・翻訳テンプレート出力・pre-commit 検証（自動修正あり）を順番に実行するコマンドをください。
* **設定を変更した**
  > `.env` の `OCA_AUTHOR` を変更しました。コンテナへ反映する正しい手順を教えてください。

## 3. AI が出力した回答のチェックポイント

AI の回答を実行する前に、以下の前提と合っているか確認してください。

1. **コマンドは `docker compose exec odoo ...` 経由になっているか**
   * `oca-scaffold` / `oca-test` / `oca-readme` / `oca-pot` / `oca-lint` はすべてコンテナ内で実行します。
2. **複数モジュールの一括指定をしていないか**
   * 1 回の実行につき 1 モジュール指定のコマンドは、対象ごとにコマンドが分かれている必要があります。
3. **同名モジュールの衝突対策があるか**
   * 複数リポジトリを運用している場合、`--repo <repo_name>` が付いていると安全です。
4. **`.env` 変更時に `restart` ではなく `up -d` になっているか**
   * `docker compose restart odoo` では `.env` の変更が反映されません。