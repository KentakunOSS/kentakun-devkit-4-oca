#!/usr/bin/env python3
import argparse
import configparser
import os
import re
import sys
from pathlib import Path

EXTRA_ROOT = Path("/mnt/extra-addons")
CONF_FILE = Path("/etc/odoo/odoo.conf")
BASE_ADDONS = "/usr/lib/python3/dist-packages/odoo/addons"


def update_odoo_conf() -> None:
    if not CONF_FILE.parent.is_dir():
        return
    paths = [BASE_ADDONS]
    if EXTRA_ROOT.is_dir():
        for repo_dir in sorted(EXTRA_ROOT.iterdir()):
            if not repo_dir.is_dir():
                continue
            has_module = any(
                sub.is_dir() and (sub / "__manifest__.py").is_file()
                for sub in repo_dir.iterdir()
            )
            if has_module:
                paths.append(str(repo_dir))

    parser = configparser.ConfigParser()
    if CONF_FILE.is_file():
        parser.read(CONF_FILE, encoding="utf-8")
    if not parser.has_section("options"):
        parser.add_section("options")
    parser.set("options", "addons_path", ",".join(paths))

    tmp_path = CONF_FILE.with_name(f"{CONF_FILE.name}.tmp.{os.getpid()}")
    with tmp_path.open("w", encoding="utf-8", newline="\n") as f:
        parser.write(f)
    tmp_path.replace(CONF_FILE)


def write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as f:
        f.write(content)


def main() -> int:
    parser = argparse.ArgumentParser(
        prog="oca-scaffold",
        description="Create an OCA-compliant Odoo 16 addon skeleton.",
    )
    parser.add_argument(
        "module_name",
        help="Technical module name (snake_case, e.g. sale_custom_note)",
    )
    parser.add_argument(
        "repo_name",
        nargs="?",
        default="repo",
        help="Target repository name or path under /mnt/extra-addons (default: repo)",
    )
    parser.add_argument(
        "--summary",
        default="",
        help="Short module summary (defaults to title-cased module name)",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Overwrite existing scaffold files if the destination already exists",
    )
    args = parser.parse_args()

    module_name = args.module_name.strip()
    if not re.fullmatch(r"[a-z][a-z0-9_]*", module_name):
        print(
            f"Error: Invalid module_name '{module_name}'. "
            "Use lowercase letters, digits, and underscores (must start with a letter).",
            file=sys.stderr,
        )
        return 1

    raw_repo = Path(args.repo_name.strip())
    if raw_repo.is_absolute():
        repo_dir = raw_repo
        repo_slug = repo_dir.name
    else:
        repo_dir = EXTRA_ROOT / raw_repo
        repo_slug = raw_repo.name

    module_dir = repo_dir / module_name
    if module_dir.exists() and not args.force:
        print(f"Error: Destination already exists: {module_dir}", file=sys.stderr)
        return 1

    author = os.environ.get(
        "OCA_AUTHOR", "Odoo Community Association (OCA)"
    ).strip()
    raw_maintainers = os.environ.get("OCA_MAINTAINERS", "").strip()
    maintainers = [m.strip() for m in raw_maintainers.split(",") if m.strip()]
    raw_contributors = os.environ.get("OCA_CONTRIBUTORS", "").strip()
    contributors = [c.strip() for c in raw_contributors.split(",") if c.strip()]
    website = os.environ.get(
        "OCA_WEBSITE", f"https://github.com/OCA/{repo_slug}"
    ).strip()

    human_title = args.summary.strip() or module_name.replace("_", " ").title()
    class_suffix = "".join(part.capitalize() for part in module_name.split("_"))

    if maintainers:
        maintainers_items = ", ".join(f'"{m}"' for m in maintainers)
        maintainers_line = f'    "maintainers": [{maintainers_items}],\n'
    else:
        maintainers_line = '    "maintainers": [],\n'

    manifest_content = (
        "# Copyright 2026\n"
        "# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).\n"
        "{\n"
        f'    "name": "{human_title}",\n'
        f'    "summary": "{human_title}",\n'
        '    "version": "16.0.1.0.0",\n'
        '    "category": "Uncategorized",\n'
        f'    "website": "{website}",\n'
        f'    "author": "{author}",\n'
        '    "license": "LGPL-3",\n'
        '    "application": False,\n'
        '    "installable": True,\n'
        f"{maintainers_line}"
        '    "depends": [\n'
        '        "base",\n'
        "    ],\n"
        '    "data": [\n'
        '        # "security/ir.model.access.csv",\n'
        "    ],\n"
        "}\n"
    )

    root_init = (
        "# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).\n"
        "from . import models\n"
    )
    models_init = (
        "# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).\n"
    )
    tests_init = (
        "# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).\n"
        f"from . import test_{module_name}\n"
    )
    test_file = (
        "# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).\n"
        "from odoo.tests import TransactionCase, tagged\n\n\n"
        '@tagged("post_install", "-at_install")\n'
        f"class Test{class_suffix}(TransactionCase):\n"
        "    @classmethod\n"
        "    def setUpClass(cls):\n"
        "        super().setUpClass()\n\n"
        "    def test_placeholder(self):\n"
        "        self.assertTrue(True)\n"
    )

    access_csv = "id,name,model_id:id,group_id:id,perm_read,perm_write,perm_create,perm_unlink\n"

    description_rst = f"{human_title}.\n"
    usage_rst = "To use this module, you need to:\n\n#. Go to ...\n"
    if contributors:
        contributors_rst = "".join(f"* {c}\n" for c in contributors)
    else:
        first_author = author.split(",")[0].strip()
        if first_author and "Odoo Community Association" not in first_author:
            contributors_rst = f"* {first_author}\n"
        else:
            contributors_rst = "* Your Name <your.email@example.com>\n"

    write_text(module_dir / "__init__.py", root_init)
    write_text(module_dir / "__manifest__.py", manifest_content)
    write_text(module_dir / "models" / "__init__.py", models_init)
    write_text(module_dir / "security" / "ir.model.access.csv", access_csv)
    write_text(module_dir / "tests" / "__init__.py", tests_init)
    write_text(module_dir / "tests" / f"test_{module_name}.py", test_file)
    write_text(module_dir / "readme" / "DESCRIPTION.rst", description_rst)
    write_text(module_dir / "readme" / "USAGE.rst", usage_rst)
    write_text(module_dir / "readme" / "CONTRIBUTORS.rst", contributors_rst)

    (module_dir / "views").mkdir(parents=True, exist_ok=True)
    (module_dir / "i18n").mkdir(parents=True, exist_ok=True)

    update_odoo_conf()

    print(f"Created OCA addon skeleton: {module_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())