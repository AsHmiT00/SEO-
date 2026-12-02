"""Manage dashboard login users. Run from inside content-pipeline\\.

No signup form is exposed on the dashboard on purpose -- for a handful of
named teammates, adding people via a CLI you control is safer than a public
registration endpoint.

Users are stored as a single JSON object in the AUTH_USERS_JSON env var
(not a separate auth_users.json file). This matters for deployment: on
Vercel the filesystem is read-only/ephemeral at runtime, so a file this
script wrote would never be visible to the running app anyway. Instead,
this script reads AUTH_USERS_JSON out of your local .env, makes the
add/remove/list change in memory, and:
  - writes the updated value back into .env for local dev, and
  - prints the value so you can paste it into Vercel's env var UI
    (Project -> Settings -> Environment Variables) for production.

Usage:
    python manage_users.py add ashmit --role admin
    python manage_users.py add maria
    python manage_users.py remove maria
    python manage_users.py list
    python manage_users.py list --json   # print raw AUTH_USERS_JSON, e.g. to
                                          # copy into Vercel by hand
"""

from __future__ import annotations

import argparse
import getpass
import json
import re
import sys
from pathlib import Path
from typing import Optional

import bcrypt

ENV_FILE = Path(".env")
ENV_VAR_NAME = "AUTH_USERS_JSON"


def _read_env_file() -> str:
    if not ENV_FILE.exists():
        return ""
    return ENV_FILE.read_text(encoding="utf-8")


def load_users() -> dict:
    """Load the current user dict from .env's AUTH_USERS_JSON line.

    Falls back to a real environment variable if .env doesn't define it
    (e.g. if you're running this against a shell where you've already
    exported AUTH_USERS_JSON directly).
    """
    content = _read_env_file()
    match = re.search(rf"^{ENV_VAR_NAME}=(.*)$", content, re.MULTILINE)
    if match:
        raw = match.group(1).strip()
        # Values may or may not be quoted -- support both.
        if raw.startswith("'") and raw.endswith("'"):
            raw = raw[1:-1]
        elif raw.startswith('"') and raw.endswith('"'):
            raw = raw[1:-1]
        if not raw:
            return {}
        return json.loads(raw)

    import os

    raw = os.environ.get(ENV_VAR_NAME)
    if not raw:
        return {}
    return json.loads(raw)


def save_users(users: dict) -> str:
    """Write the updated AUTH_USERS_JSON line back into .env (creating the
    file if needed), and return the raw JSON string for copy/paste
    elsewhere (e.g. into Vercel's dashboard)."""
    raw = json.dumps(users, separators=(",", ":"))
    line = f"{ENV_VAR_NAME}='{raw}'"

    content = _read_env_file()
    pattern = re.compile(rf"^{ENV_VAR_NAME}=.*$", re.MULTILINE)
    if pattern.search(content):
        content = pattern.sub(line, content)
    else:
        if content and not content.endswith("\n"):
            content += "\n"
        content += line + "\n"

    ENV_FILE.write_text(content, encoding="utf-8")
    return raw


def add_user(username: str, role: str) -> None:
    users = load_users()
    password = getpass.getpass(f"Password for {username}: ")
    confirm = getpass.getpass("Confirm password: ")
    if password != confirm:
        print("Passwords don't match.", file=sys.stderr)
        sys.exit(1)
    if len(password) < 8:
        print("Use at least 8 characters.", file=sys.stderr)
        sys.exit(1)
    password_hash = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")
    users[username.lower()] = {"password_hash": password_hash, "role": role}
    raw = save_users(users)
    print(f"Added user '{username.lower()}' (role={role}).")
    print(f"\nUpdated .env locally. For a deployed environment (e.g. Vercel),")
    print(f"set the {ENV_VAR_NAME} environment variable to:\n")
    print(raw)


def remove_user(username: str) -> None:
    users = load_users()
    if users.pop(username.lower(), None) is None:
        print(f"No such user: {username}", file=sys.stderr)
        sys.exit(1)
    raw = save_users(users)
    print(f"Removed user '{username.lower()}'.")
    print(f"\nUpdated .env locally. For a deployed environment (e.g. Vercel),")
    print(f"set the {ENV_VAR_NAME} environment variable to:\n")
    print(raw)


def list_users(as_json: bool = False) -> None:
    users = load_users()
    if as_json:
        print(json.dumps(users, separators=(",", ":")))
        return
    if not users:
        print("No users yet.")
        return
    for name, info in users.items():
        print(f"- {name} (role={info.get('role', 'member')})")


def main() -> None:
    parser = argparse.ArgumentParser(description="Manage dashboard login users.")
    sub = parser.add_subparsers(dest="command", required=True)

    p_add = sub.add_parser("add", help="Add or update a user")
    p_add.add_argument("username")
    p_add.add_argument("--role", default="member", help="e.g. member, admin")

    p_remove = sub.add_parser("remove", help="Remove a user")
    p_remove.add_argument("username")

    p_list = sub.add_parser("list", help="List all users")
    p_list.add_argument(
        "--json", action="store_true", help="Print the raw AUTH_USERS_JSON value"
    )

    args = parser.parse_args()
    if args.command == "add":
        add_user(args.username, args.role)
    elif args.command == "remove":
        remove_user(args.username)
    elif args.command == "list":
        list_users(as_json=args.json)


if __name__ == "__main__":
    main()