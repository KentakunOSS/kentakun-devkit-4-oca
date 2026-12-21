#!/bin/bash
set -euo pipefail

CONF_FILE="/etc/odoo/odoo.conf"
BASE_ADDONS="/usr/lib/python3/dist-packages/odoo/addons"
EXTRA_ROOT="/mnt/extra-addons"

python3 - "$CONF_FILE" "$BASE_ADDONS" "$EXTRA_ROOT" <<'PY'
import configparser
import os
import sys

conf_path, base_addons, extra_root = sys.argv[1:4]
paths = [base_addons]

if os.path.isdir(extra_root):
    for entry in sorted(os.listdir(extra_root)):
        repo_dir = os.path.join(extra_root, entry)
        if not os.path.isdir(repo_dir):
            continue
        has_module = False
        for sub in os.listdir(repo_dir):
            sub_dir = os.path.join(repo_dir, sub)
            if os.path.isdir(sub_dir) and os.path.isfile(os.path.join(sub_dir, "__manifest__.py")):
                has_module = True
                break
        if has_module:
            paths.append(repo_dir)

parser = configparser.ConfigParser()
if os.path.isfile(conf_path):
    parser.read(conf_path, encoding="utf-8")

if not parser.has_section("options"):
    parser.add_section("options")

parser.set("options", "addons_path", ",".join(paths))

os.makedirs(os.path.dirname(conf_path), exist_ok=True)
tmp_path = f"{conf_path}.tmp.{os.getpid()}"
with open(tmp_path, "w", encoding="utf-8") as f:
    parser.write(f)
os.replace(tmp_path, conf_path)
PY

exec /entrypoint.sh "$@"