#!/usr/bin/env python3
import argparse
import configparser
import os
import re
import socket
import subprocess
import sys
import shutil
import tempfile

from pathlib import Path
import psycopg2
from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT

EXTRA_ROOT = Path("/mnt/extra-addons")
CONF_FILE = Path("/etc/odoo/odoo.conf")
BASE_ADDONS = "/usr/lib/python3/dist-packages/odoo/addons"
ODOO_BIN = "/usr/bin/odoo"
ODOO_SERIES = "16.0"
OCA_LINT_CONFIG = Path("/opt/oca-lint-config")


def sync_addons_path() -> None:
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


def pick_free_ports(count: int = 2) -> list[int]:
    sockets = []
    ports = []
    try:
        for _ in range(count):
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.bind(("127.0.0.1", 0))
            ports.append(sock.getsockname()[1])
            sockets.append(sock)
        return ports
    finally:
        for sock in sockets:
            sock.close()


def find_module(module_name: str, repo_name: str = "") -> tuple[Path, Path]:
    if repo_name:
        candidate = EXTRA_ROOT / repo_name / module_name
        if (candidate / "__manifest__.py").is_file():
            return EXTRA_ROOT / repo_name, candidate
        print(f"Error: Module not found at {candidate}", file=sys.stderr)
        sys.exit(1)

    matches = []
    if EXTRA_ROOT.is_dir():
        for repo_dir in sorted(EXTRA_ROOT.iterdir()):
            if not repo_dir.is_dir():
                continue
            mod_dir = repo_dir / module_name
            if (mod_dir / "__manifest__.py").is_file():
                matches.append((repo_dir, mod_dir))

    if not matches:
        print(
            f"Error: Module '{module_name}' not found under {EXTRA_ROOT}/*/",
            file=sys.stderr,
        )
        sys.exit(1)
    if len(matches) > 1:
        repos = ", ".join(r.name for r, _ in matches)
        print(
            f"Error: Module '{module_name}' exists in multiple repos ({repos}). "
            "Specify --repo repo_name.",
            file=sys.stderr,
        )
        sys.exit(1)
    return matches[0]


def drop_db_if_exists(dbname: str) -> None:
    host = os.environ.get("HOST", "db")
    user = os.environ.get("USER", "odoo")
    password = os.environ.get("PASSWORD", "odoo")
    conn = psycopg2.connect(
        dbname="postgres", user=user, password=password, host=host
    )
    conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
                "WHERE datname = %s AND pid <> pg_backend_pid();",
                (dbname,),
            )
            cur.execute(f'DROP DATABASE IF EXISTS "{dbname}";')
    finally:
        conn.close()


def cmd_readme(module_name: str, repo_name: str, org_name: str) -> int:
    repo_dir, mod_dir = find_module(module_name, repo_name)
    cmd = [
        "oca-gen-addon-readme",
        "--org-name",
        org_name,
        "--repo-name",
        repo_dir.name,
        "--branch",
        ODOO_SERIES,
        "--addon-dir",
        str(mod_dir),
        "--no-commit",
    ]
    print(f"Generating README.rst for {repo_dir.name}/{module_name} ...")
    return subprocess.call(cmd)


def cmd_test(module_name: str, repo_name: str) -> int:
    sync_addons_path()
    _, mod_dir = find_module(module_name, repo_name)
    dbname = f"oca_test_{module_name}"
    cov_file = f"/tmp/.coverage.{module_name}.{os.getpid()}"
    http_port, gevent_port = pick_free_ports(2)

    drop_db_if_exists(dbname)
    env = os.environ.copy()
    env["COVERAGE_FILE"] = cov_file

    run_cmd = [
        "coverage",
        "run",
        f"--source={mod_dir}",
        "--omit=*/tests/*,*/__manifest__.py",
        ODOO_BIN,
        "-c",
        str(CONF_FILE),
        "-d",
        dbname,
        "--db_host",
        os.environ.get("HOST", "db"),
        "--db_user",
        os.environ.get("USER", "odoo"),
        "--db_password",
        os.environ.get("PASSWORD", "odoo"),
        "--http-interface=127.0.0.1",
        f"--http-port={http_port}",
        f"--gevent-port={gevent_port}",
        "--workers=0",
        "-i",
        module_name,
        "--test-enable",
        "--test-tags",
        f"/{module_name}",
        "--stop-after-init",
        "--log-level=test",
    ]

    failure_pattern = re.compile(
        r"\b(FAIL|ERROR): "
        r"|\bAt least one test failed\b"
        r"|\bCRITICAL\b"
        r"|\bFailed to (initialize database|load registry|load module)\b"
    )
    failed_in_log = False

    try:
        proc = subprocess.Popen(
            run_cmd,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
        )
        assert proc.stdout is not None
        for line in proc.stdout:
            sys.stdout.write(line)
            if failure_pattern.search(line):
                failed_in_log = True
        rc = proc.wait()

        print("\n--- Coverage Report ---")
        subprocess.call(["coverage", "report", "-m"], env=env)

        if rc != 0 or failed_in_log:
            return 1
        return 0
    finally:
        if os.path.exists(cov_file):
            os.remove(cov_file)
        drop_db_if_exists(dbname)


def cmd_pot(module_name: str, repo_name: str) -> int:
    sync_addons_path()
    _, mod_dir = find_module(module_name, repo_name)
    dbname = f"oca_pot_{module_name}"
    i18n_dir = mod_dir / "i18n"
    i18n_dir.mkdir(parents=True, exist_ok=True)
    pot_path = i18n_dir / f"{module_name}.pot"

    drop_db_if_exists(dbname)
    common_db_args = [
        ODOO_BIN,
        "-c",
        str(CONF_FILE),
        "-d",
        dbname,
        "--db_host",
        os.environ.get("HOST", "db"),
        "--db_user",
        os.environ.get("USER", "odoo"),
        "--db_password",
        os.environ.get("PASSWORD", "odoo"),
        "--no-http",
        "--workers=0",
        "--without-demo=all",
    ]
    try:
        print(f"Installing '{module_name}' into temporary DB '{dbname}' ...")
        rc = subprocess.call(
            common_db_args + ["-i", module_name, "--stop-after-init"]
        )
        if rc != 0:
            return rc

        print(f"Exporting translation template to {pot_path} ...")
        rc = subprocess.call(
            common_db_args
            + [
                f"--modules={module_name}",
                f"--i18n-export={pot_path}",
                "--stop-after-init",
            ]
        )
        if rc == 0 and pot_path.is_file():
            content = pot_path.read_bytes().replace(b"\r\n", b"\n")
            pot_path.write_bytes(content)
            print(f"Exported: {pot_path}")
        return rc
    finally:
        drop_db_if_exists(dbname)


def run_step(label: str, cmd: list[str], cwd: Path) -> int:
    print(f"\n==> [{label}] {' '.join(cmd)}")
    return subprocess.call(cmd, cwd=str(cwd))


def require_oca_config(filename: str) -> Path:
    cfg = OCA_LINT_CONFIG / filename
    if not cfg.is_file():
        print(f"Error: Required OCA config missing: {cfg}", file=sys.stderr)
        sys.exit(1)
    return cfg


def cmd_lint(module_name: str, repo_name: str, fix: bool) -> int:
    repo_dir, mod_dir = find_module(module_name, repo_name)
    pc_cfg = require_oca_config(".pre-commit-config.yaml")
    skip_hooks = (
        "oca-update-pre-commit-excluded-addons,"
        "oca-fix-manifest-website,"
        "oca-gen-addon-readme,"
        "setuptools-odoo-make-default,"
        "setuptools-odoo-get-requirements"
    )

    with tempfile.TemporaryDirectory(prefix="oca_lint_") as tmp:
        tmp_root = Path(tmp)
        for item in OCA_LINT_CONFIG.iterdir():
            if item.is_file():
                shutil.copy2(item, tmp_root / item.name)

        dst_mod = tmp_root / module_name
        shutil.copytree(
            mod_dir,
            dst_mod,
            symlinks=True,
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
        )

        subprocess.check_call(["git", "init", "-q"], cwd=str(tmp_root))
        files = sorted(
            str(p.relative_to(tmp_root))
            for p in dst_mod.rglob("*")
            if p.is_file() or p.is_symlink()
        )
        if not files:
            print(f"Error: No files found in {mod_dir}", file=sys.stderr)
            return 1

        index_modes: dict[str, str] = {}
        if (repo_dir / ".git").exists():
            with tempfile.TemporaryDirectory(prefix="oca_githome_") as gh:
                git_home = Path(gh)
                (git_home / ".gitconfig").write_text(
                    f"[safe]\n\tdirectory = {repo_dir}\n",
                    encoding="utf-8",
                )
                git_env = os.environ.copy()
                git_env["HOME"] = str(git_home)
                git_env["XDG_CONFIG_HOME"] = str(git_home / ".config")
                res = subprocess.run(
                    [
                        "git",
                        "-C",
                        str(repo_dir),
                        "ls-files",
                        "-z",
                        "-s",
                        "--",
                        module_name,
                    ],
                    capture_output=True,
                    text=True,
                    env=git_env,
                    check=False,
                )
            if res.returncode == 0:
                for entry in res.stdout.split("\0"):
                    if not entry:
                        continue
                    meta, rel_path = entry.split("\t", 1)
                    index_modes[rel_path] = meta.split(" ", 1)[0]
            else:
                print(
                    f"Warning: git ls-files failed ({res.stderr.strip()})",
                    file=sys.stderr,
                )

        for rel in files:
            target = tmp_root / rel
            if target.is_symlink() or not target.is_file():
                continue
            mode = index_modes.get(rel)
            st_mode = target.stat().st_mode
            if mode == "100644":
                os.chmod(target, st_mode & ~0o111)
            elif mode == "100755":
                os.chmod(target, st_mode | 0o111)

        subprocess.check_call(
            ["git", "add", "-f", "--", *files], cwd=str(tmp_root)
        )

        env = os.environ.copy()
        env["SKIP"] = skip_hooks
        cmd = [
            "pre-commit",
            "run",
            "--config",
            str(tmp_root / pc_cfg.name),
            "--show-diff-on-failure",
            "--files",
            *files,
        ]
        rc = subprocess.call(cmd, cwd=str(tmp_root), env=env)

        if fix:
            for rel in files:
                src = tmp_root / rel
                dst = mod_dir / Path(rel).relative_to(module_name)
                if src.is_file() and not src.is_symlink() and dst.is_file():
                    data = src.read_bytes()
                    if data != dst.read_bytes():
                        dst.write_bytes(data)
                        print(f"Updated: {dst}")

        if rc != 0:
            print("\nPre-commit lint failed.", file=sys.stderr)
            return 1
        print("\nAll pre-commit checks passed.")
        return 0


def main() -> int:
    invoked = Path(sys.argv[0]).name
    valid_cmds = ("oca-readme", "oca-test", "oca-pot", "oca-lint")
    parser = argparse.ArgumentParser(prog=invoked)
    if invoked not in valid_cmds:
        parser.add_argument(
            "action",
            choices=["readme", "test", "pot", "lint"],
            help="Action to run",
        )
    parser.add_argument("module_name", help="Target addon technical name")
    parser.add_argument(
        "--repo", default="", help="Repository folder name (optional)"
    )
    if invoked in ("oca-readme", "oca-helper", "oca-helper.py"):
        parser.add_argument(
            "--org",
            default=os.environ.get("OCA_ORG", "OCA"),
            help="GitHub organization name for badges/links (default: OCA)",
        )
    if invoked in ("oca-lint", "oca-helper", "oca-helper.py"):
        parser.add_argument(
            "--fix",
            action="store_true",
            help="Apply black and isort formatting before checks",
        )

    args = parser.parse_args()
    action = (
        invoked.replace("oca-", "")
        if invoked in valid_cmds
        else args.action
    )

    if action == "readme":
        return cmd_readme(args.module_name, args.repo, getattr(args, "org", "OCA"))
    if action == "test":
        return cmd_test(args.module_name, args.repo)
    if action == "pot":
        return cmd_pot(args.module_name, args.repo)
    if action == "lint":
        return cmd_lint(args.module_name, args.repo, getattr(args, "fix", False))
    return 1


if __name__ == "__main__":
    sys.exit(main())