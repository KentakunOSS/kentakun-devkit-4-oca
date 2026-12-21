### `.env.example` 対象キー

* `OCA_AUTHOR`
* `OCA_MAINTAINERS`
* `OCA_WEBSITE`
* `OCA_ORG`



```dotenv
OCA_AUTHOR=
OCA_MAINTAINERS=
OCA_WEBSITE=
OCA_ORG=

```

### 実装と README.md の差分・不整合

* `oca-lint` コマンドが実装されているが、README.md の目次および本文に記載がない。


* README.md のコマンド例に `--org` と `--repo` の指定位置・表記の揺れがある（`oca-readme <module_name> --org your-org`、`--repo <repo_name>`）。


* `oca-helper.py` は `HOST`、`USER`、`PASSWORD` を参照するが、`docker-compose.yml` の `environment` 定義と重複する。


* `entrypoint-wrapper.sh` と `oca-scaffold.py` / `oca-helper.py` の `addons_path` 更新処理は同一仕様の重複実装。


* `oca-scaffold.py` の `repo_name` 引数は絶対パス指定に対応し、未指定時は `repo` になる。



### 修正版 README.md 案

```markdown
## 目次

- [基本の使い方（社内・個人開発向け）](#基本の使い方社内個人開発向け)
  - [ディレクトリ構成](#ディレクトリ構成)
  - [初期設定と起動](#初期設定と起動)
  - [リポジトリの配置と反映](#リポジトリの配置と反映)
  - [モジュールの作成とテスト](#モジュールの作成とテスト)
- [OCA 提出向けワークフロー](#oca-提出向けワークフロー)
  - [README.rst の生成](#readme-rst-の生成)
  - [翻訳テンプレート（.pot）の出力](#翻訳テンプレートpotの出力)
  - [pre-commit 検証（oca-lint）](#pre-commit-検証oca-lint)
  - [提出前の確認ポイント](#提出前の確認ポイント)
- [運用上の注意点](#運用上の注意点)

## 基本の使い方（社内・個人開発向け）

### ディレクトリ構成

```text
odoo16_for_oca/
├── Dockerfile
├── docker-compose.yml
├── .env
├── .env.example
├── .gitignore
├── README.md
├── scripts/
│   ├── entrypoint-wrapper.sh
│   ├── oca-scaffold.py
│   └── oca-helper.py
└── addons/
    └── <repo_name>/
        └── <module_name>/
            └── __manifest__.py

```

### 初期設定と起動

```powershell
Copy-Item .env.example .env
docker compose up -d --build
docker compose ps

```

* Web UI: `http://localhost:8079`

### リポジトリの配置と反映

* 配置先: `addons/<repo_name>/<module_name>/__manifest__.py`
* `addons_path` 再生成:

```powershell
docker compose restart odoo
docker compose exec odoo grep "^addons_path" /etc/odoo/odoo.conf

```

### モジュールの作成とテスト

```powershell
docker compose exec odoo oca-scaffold <module_name> [repo_name] [--summary "Summary"]
docker compose exec odoo oca-test <module_name> [--repo <repo_name>]

```

## OCA 提出向けワークフロー

### README.rst の生成

```powershell
docker compose exec odoo oca-readme <module_name> [--repo <repo_name>] [--org <org_name>]

```

### 翻訳テンプレート（.pot）の出力

```powershell
docker compose exec odoo oca-pot <module_name> [--repo <repo_name>]

```

### pre-commit 検証（oca-lint）

```powershell
docker compose exec odoo oca-lint <module_name> [--repo <repo_name>] [--fix]

```

### 提出前の確認ポイント

* 重複モジュール名がある場合は `--repo <repo_name>` を指定する。
* `oca-test`、`oca-readme`、`oca-pot`、`oca-lint` の終了コードを確認する。

## 運用上の注意点

* `.env` 変更時は `docker compose up -d` を実行する。
* ボリューム削除を伴う初期化は `docker compose down -v` を実行する。
* `OCA/maintainer-tools` と `pre-commit` は `/opt/oca-tools`、`/opt/oca-pre-commit` に配置されている。



```

```