#!/usr/bin/env python3
"""
sign_name.py
Adds a visitor's GitHub username to the signed-names block in README.md.
- Validates and sanitizes the GitHub username
- Fail-closed parsing of README.md markers
- Atomic file replacement
- Keeps the most recent unique names (newest first)
"""

import os
import re
import sys
import tempfile

USERNAME_REGEX = re.compile(r"^[a-zA-Z0-9](?:[a-zA-Z0-9]|-(?=[a-zA-Z0-9])){0,38}$")
START_MARKER = "<!-- SIGNED_START -->"
END_MARKER = "<!-- SIGNED_END -->"
MAX_NAMES = 12


def sanitize_username(raw):
    cleaned = raw.strip().lstrip("@")
    if not USERNAME_REGEX.match(cleaned):
        raise ValueError(f"Invalid GitHub username: {raw}")
    return cleaned


def parse_existing_names(block_text):
    names = []
    for match in re.finditer(r"\[@([a-zA-Z0-9-]+)\]", block_text):
        name = match.group(1)
        if name.lower() not in [n.lower() for n in names]:
            names.append(name)
    return names


def format_names_line(names):
    if not names:
        return ""
    links = " · ".join(f"[@{n}](https://github.com/{n})" for n in names)
    return f"<sub>{links}</sub>"


def update_readme(readme_path, new_user):
    new_user = sanitize_username(new_user)

    if not os.path.exists(readme_path):
        raise FileNotFoundError(f"README not found: {readme_path}")

    with open(readme_path, "r", encoding="utf-8") as f:
        content = f.read()

    if content.count(START_MARKER) != 1 or content.count(END_MARKER) != 1:
        raise ValueError("Invalid markers: START or END marker missing or duplicate")

    start_idx = content.find(START_MARKER)
    end_idx = content.find(END_MARKER)

    if start_idx >= end_idx:
        raise ValueError("Invalid marker order")

    existing_block = content[start_idx + len(START_MARKER):end_idx]
    names = [n for n in parse_existing_names(existing_block) if n.lower() != new_user.lower()]
    names.insert(0, new_user)
    names = names[:MAX_NAMES]

    new_content = (
        content[: start_idx + len(START_MARKER)]
        + "\n\n"
        + format_names_line(names)
        + "\n\n"
        + content[end_idx:]
    )

    target_dir = os.path.dirname(os.path.abspath(readme_path))
    fd, tmp_file = tempfile.mkstemp(dir=target_dir, prefix="readme_tmp_", text=True)
    try:
        with open(fd, "w", encoding="utf-8") as f:
            f.write(new_content)
        os.replace(tmp_file, readme_path)
    except Exception:
        if os.path.exists(tmp_file):
            os.remove(tmp_file)
        raise


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python3 sign_name.py <github_username>")
        sys.exit(1)

    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    readme_file = os.path.join(base_dir, "README.md")
    update_readme(readme_file, sys.argv[1])
    print(f"Signed: @{sanitize_username(sys.argv[1])}")
