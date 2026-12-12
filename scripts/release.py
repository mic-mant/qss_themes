"""Check a release tag and print its notes.

The ``release.yml`` workflow calls both commands before it publishes. You can
also run them by hand:

    python scripts/release.py check v1.0.0
    python scripts/release.py notes v1.0.0

``check`` fails when the tag is not ``vMAJOR.MINOR.PATCH``, when the tag does not
match ``project.version`` in ``pyproject.toml``, or when ``CHANGELOG.md`` has no
section for that version. ``notes`` prints the body of that section.
"""

from __future__ import annotations

import argparse
import re
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PYPROJECT = ROOT / "pyproject.toml"
CHANGELOG = ROOT / "CHANGELOG.md"

TAG_PATTERN = re.compile(r"^v(\d+\.\d+\.\d+(?:-[0-9A-Za-z.]+)?)$")


def project_version() -> str:
    """The version declared in ``pyproject.toml``."""
    with PYPROJECT.open("rb") as handle:
        return tomllib.load(handle)["project"]["version"]


def changelog_section(version: str) -> str | None:
    """The body of the ``## [version]`` section, or ``None`` when it is absent."""
    text = CHANGELOG.read_text(encoding="utf-8")
    pattern = re.compile(rf"^## \[{re.escape(version)}\][^\n]*\n(.*?)(?=^## |\Z)", re.M | re.S)
    match = pattern.search(text)
    if match is None:
        return None
    return match.group(1).strip()


def check(tag: str) -> list[str]:
    """Return the problems with ``tag``; an empty list means it is ready."""
    problems: list[str] = []
    match = TAG_PATTERN.match(tag)
    if match is None:
        problems.append(f"{tag!r} is not a vMAJOR.MINOR.PATCH tag, for example v1.0.0")
        return problems

    version = match.group(1)
    declared = project_version()
    if declared != version:
        problems.append(
            f"tag {tag} says {version}, but pyproject.toml declares {declared}; "
            "bump project.version and commit it before you tag"
        )
    if not changelog_section(version):
        problems.append(f"CHANGELOG.md has no '## [{version}]' section")
    return problems


def _parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="release",
        description="Check a release tag and print its changelog section.",
    )
    parser.add_argument("command", choices=("check", "notes"))
    parser.add_argument("tag", metavar="TAG", help="the release tag, for example v1.0.0")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(list(sys.argv[1:] if argv is None else argv))

    if args.command == "check":
        problems = check(args.tag)
        for problem in problems:
            print(f"error: {problem}", file=sys.stderr)
        if problems:
            return 1
        print(f"{args.tag} is ready to publish")
        return 0

    match = TAG_PATTERN.match(args.tag)
    version = match.group(1) if match is not None else args.tag.removeprefix("v")
    notes = changelog_section(version)
    if not notes:
        print(f"error: CHANGELOG.md has no '## [{version}]' section", file=sys.stderr)
        return 1
    print(notes)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
