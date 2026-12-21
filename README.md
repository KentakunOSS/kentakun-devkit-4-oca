# odoo16_for_oca

Odoo 16 向け OCA 準拠アドオン開発環境です。

> **AI に使い方を相談する場合**: 詳細な仕様は実装ファイル（`scripts/`、`Dockerfile`、`docker-compose.yml`）を正としています。AI に手順やコマンドを聞く際は [`START_WITH_AI_SUPPORT.md`](START_WITH_AI_SUPPORT.md) を参照してください。

## はじめかた（アドオンの配置）

`addons/` 配下に開発・テスト対象の OCA リポジトリを `git clone` してスタートします（すでに取得済みの場合は `git pull` で最新化してください）。

```powershell
# 例: OCA/contract (16.0) を取得する場合
git clone -b 16.0 [https://github.com/OCA/contract.git](https://github.com/OCA/contract.git) addons/contract

```

配置構造は `addons/<repo_name>/<module_name>/__manifest__.py` となります。
※ `addons/` 配下は `.gitignore` で除外されているため、この開発キットのリポジトリには追跡されません。

## ディレクトリ構成

```text
odoo16_for_oca/
├── Dockerfile
├── docker-compose.yml
├── .env.example
├── README.md
├── START_WITH_AI_SUPPORT.md
├── scripts/
│   ├── entrypoint-wrapper.sh
│   ├── oca-scaffold.py
│   └── oca-helper.py
└── addons/
    └── <repo_name>/
        └── <module_name>/
            └── __manifest__.py
```

## 初期設定と起動

1. 必要に応じて `.env.example` を `.env` にコピーし、設定を編集します（未作成でも動作します）。

   ```powershell
   Copy-Item .env.example .env
   ```

   **設定可能な環境変数**

   * `OCA_AUTHOR`: `__manifest__.py` の `author`（未設定時: `Odoo Community Association (OCA)`）
   * `OCA_MAINTAINERS`: `__manifest__.py` の `maintainers`（カンマ区切り、未設定時: `[]`）
   * `OCA_WEBSITE`: `__manifest__.py` の `website`（未設定時: `https://github.com/OCA/<repo_name>`）
   * `OCA_ORG`: `oca-readme` の `--org` 既定値（未設定時: `OCA`）

2. ビルドして起動します。

   ```powershell
   docker compose up -d --build
   ```

* Web UI: `http://localhost:8079`

## リポジトリの配置と反映

* 配置ルール: `addons/<repo_name>/<module_name>/__manifest__.py`
* `addons/` 配下に既存リポジトリを追加・配置した後は、再起動して `addons_path` へ反映します。

  ```powershell
  docker compose restart odoo
  ```

## 利用可能なコマンド

コンテナ内で以下のコマンドが利用できます。最新の引数・オプションは各コマンドの `--help` で確認してください。

* `oca-scaffold`: モジュールひな形の作成
* `oca-test`: 単体テスト・カバレッジ計測
* `oca-readme`: `README.rst` の生成
* `oca-pot`: 翻訳テンプレート（`.pot`）の出力
* `oca-lint`: `pre-commit` 検証

```powershell
docker compose exec odoo oca-scaffold --help
docker compose exec odoo oca-test --help
docker compose exec odoo oca-readme --help
docker compose exec odoo oca-pot --help
docker compose exec odoo oca-lint --help
```

## 運用上の注意点

* **`.env` 変更時**: `docker compose restart odoo` ではなく `docker compose up -d` で再反映してください。
* **完全初期化**: DB・filestore のボリュームごと削除する場合は `docker compose down -v` を実行します。