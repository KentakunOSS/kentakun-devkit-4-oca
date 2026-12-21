FROM odoo:16

USER root

RUN apt-get update \
    && apt-get install -y --no-install-recommends -t bullseye git \
    && rm -rf /var/lib/apt/lists/*

# Odoo本体側で使うパッケージのみグローバルへ導入
RUN pip install --no-cache-dir \
    jaconv \
    openupgradelib \
    coverage

# OCA maintainer-tools は /opt/oca-tools に完全隔離して導入（Odoo側の OpenSSL / urllib3 を汚染しない）
RUN SETUPTOOLS_SCM_PRETEND_VERSION=0.0.1 pip install --no-cache-dir \
        --target=/opt/oca-tools \
        https://github.com/OCA/maintainer-tools/archive/refs/heads/master.tar.gz \
    && printf '#!/bin/sh\nexport PYTHONPATH="/opt/oca-tools${PYTHONPATH:+:$PYTHONPATH}"\nexec /usr/bin/python3 /opt/oca-tools/bin/oca-gen-addon-readme "$@"\n' \
        > /usr/local/bin/oca-gen-addon-readme \
    && chmod +x /usr/local/bin/oca-gen-addon-readme

# pre-commit 本体を /opt/oca-pre-commit に隔離導入
RUN pip install --no-cache-dir \
        --target=/opt/oca-pre-commit \
        pre-commit \
    && printf '#!/bin/sh\nexport PYTHONPATH="/opt/oca-pre-commit${PYTHONPATH:+:$PYTHONPATH}"\nexport PRE_COMMIT_HOME="/opt/pre-commit-cache"\nexec /usr/bin/python3 /opt/oca-pre-commit/bin/pre-commit "$@"\n' \
        > /usr/local/bin/pre-commit \
    && chmod +x /usr/local/bin/pre-commit

# OCA/oca-addons-repo-template (master) から odoo_version=16.0 の設定一式を取得・展開
RUN mkdir -p /opt/oca-lint-config /tmp/oca-tmpl \
    && curl -fsSL https://codeload.github.com/OCA/oca-addons-repo-template/tar.gz/refs/heads/master \
        | tar -xz -C /tmp/oca-tmpl --strip-components=1 \
    && cp /tmp/oca-tmpl/src/.editorconfig /opt/oca-lint-config/.editorconfig \
    && cp '/tmp/oca-tmpl/src/{% if odoo_version >= 13 and not use_ruff %}.flake8{% endif %}' /opt/oca-lint-config/.flake8 \
    && cp '/tmp/oca-tmpl/src/{% if odoo_version > 12 and not use_ruff %}.isort.cfg{% endif %}' /opt/oca-lint-config/.isort.cfg \
    && cp '/tmp/oca-tmpl/src/{% if 12 < odoo_version < 18 %}.prettierrc.yml{% endif %}' /opt/oca-lint-config/.prettierrc.yml \
    && /usr/bin/python3 -c 'import jinja2, pathlib; env = jinja2.Environment(loader=jinja2.FileSystemLoader("/tmp/oca-tmpl"), keep_trailing_newline=True); ctx = {"odoo_version": 16.0, "org_slug": "OCA", "org_name": "Odoo Community Association (OCA)", "repo_slug": "repo", "repo_website": "https://github.com/OCA/repo", "use_pyproject_toml": False, "use_ruff": False, "generate_requirements_txt": True, "convert_readme_fragments_to_markdown": False}; out = pathlib.Path("/opt/oca-lint-config"); [out.joinpath(d).write_text(env.get_template(s).render(**ctx), encoding="utf-8") for s, d in (("src/.pylintrc-mandatory.jinja", ".pylintrc-mandatory"), ("src/.pylintrc.jinja", ".pylintrc"), ("src/{% if 12 < odoo_version < 18 %}.eslintrc.yml{% endif %}.jinja", ".eslintrc.yml"))]; pc = env.get_template("src/.pre-commit-config.yaml.jinja").render(**ctx).replace("python: python3.10", "python: python3"); pc = "\n".join(line for line in pc.splitlines() if "eslint-plugin-jsdoc@" not in line and "globals@" not in line) + "\n"; out.joinpath(".pre-commit-config.yaml").write_text(pc, encoding="utf-8")' \
    && rm -rf /tmp/oca-tmpl

# pre-commit 設定の検証とフック一式の事前取得（実行時オフライン対応）
RUN mkdir -p /opt/pre-commit-cache /tmp/pc-init \
    && /usr/local/bin/pre-commit validate-config /opt/oca-lint-config/.pre-commit-config.yaml \
    && cd /tmp/pc-init \
    && git init -q \
    && cp /opt/oca-lint-config/.pre-commit-config.yaml . \
    && git add .pre-commit-config.yaml \
    && PRE_COMMIT_HOME=/opt/pre-commit-cache /usr/local/bin/pre-commit install-hooks \
    && chown -R odoo:odoo /opt/pre-commit-cache \
    && rm -rf /tmp/pc-init

# ビルド時点で Odoo 側の OpenSSL 互換性・OCAツール・pre-commit を検証
RUN /usr/bin/python3 -c "import OpenSSL.crypto, odoo, jaconv, openupgradelib, coverage" \
    && /usr/local/bin/oca-gen-addon-readme --help >/dev/null \
    && /usr/local/bin/pre-commit --version >/dev/null

COPY scripts/entrypoint-wrapper.sh /usr/local/bin/entrypoint-wrapper.sh
COPY scripts/oca-scaffold.py /usr/local/bin/oca-scaffold
COPY scripts/oca-helper.py /usr/local/bin/oca-helper

RUN sed -i 's/\r$//' \
        /usr/local/bin/entrypoint-wrapper.sh \
        /usr/local/bin/oca-scaffold \
        /usr/local/bin/oca-helper \
    && chmod +x \
        /usr/local/bin/entrypoint-wrapper.sh \
        /usr/local/bin/oca-scaffold \
        /usr/local/bin/oca-helper \
    && ln -sf /usr/local/bin/oca-helper /usr/local/bin/oca-readme \
    && ln -sf /usr/local/bin/oca-helper /usr/local/bin/oca-test \
    && ln -sf /usr/local/bin/oca-helper /usr/local/bin/oca-pot \
    && ln -sf /usr/local/bin/oca-helper /usr/local/bin/oca-lint \
    && mkdir -p /etc/odoo \
    && chown -R odoo:odoo /etc/odoo

USER odoo

ENTRYPOINT ["/usr/local/bin/entrypoint-wrapper.sh"]
CMD ["odoo"]