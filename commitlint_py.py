#!/usr/bin/env python3
"""Zero-dependency CLI to validate Git commit messages against Conventional Commits."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable

DEFAULT_TYPES = (
    "feat",
    "fix",
    "docs",
    "style",
    "refactor",
    "perf",
    "test",
    "build",
    "ci",
    "chore",
    "revert",
)

HEADER_RE = re.compile(
    r"^(?P<type>[a-z]+)(?:\((?P<scope>[a-z0-9._/-]+)\))?(?P<breaking>!)?:\s+(?P<desc>.+)$"
)

IGNORED_PREFIXES = (
    "Merge ",
    "Revert \"",
    "fixup! ",
    "squash! ",
    "amend! ",
)


@dataclass
class LintResult:
    subject: str
    ok: bool
    errors: list[str] = field(default_factory=list)
    commit: str | None = None
    ignored: bool = False

    def to_dict(self) -> dict[str, object]:
        data: dict[str, object] = {
            "subject": self.subject,
            "ok": self.ok,
            "errors": self.errors,
        }
        if self.commit:
            data["commit"] = self.commit
        if self.ignored:
            data["ignored"] = True
        return data


def first_line(message: str) -> str:
    for line in message.splitlines():
        stripped = line.strip()
        if stripped and not stripped.startswith("#"):
            return stripped
    return ""


def lint_message(
    message: str,
    *,
    allowed_types: Iterable[str] = DEFAULT_TYPES,
    max_length: int = 72,
    allow_ignored: bool = True,
    commit: str | None = None,
) -> LintResult:
    subject = first_line(message)
    if not subject:
        return LintResult(subject="", ok=False, errors=["commit message is empty"], commit=commit)

    if allow_ignored and subject.startswith(IGNORED_PREFIXES):
        return LintResult(subject=subject, ok=True, commit=commit, ignored=True)

    errors: list[str] = []
    match = HEADER_RE.match(subject)
    allowed = tuple(allowed_types)

    if not match:
        errors.append("must match '<type>(<scope>): <description>' (lowercase type, space after colon)")
    else:
        commit_type = match.group("type")
        desc = match.group("desc").strip()

        if commit_type not in allowed:
            errors.append(f"unknown type '{commit_type}' (allowed: {', '.join(allowed)})")
        if not desc:
            errors.append("description cannot be empty")
        elif desc.endswith("."):
            errors.append("description should not end with a period")

    if len(subject) > max_length:
        errors.append(f"subject line is {len(subject)} chars (max {max_length})")

    return LintResult(subject=subject, ok=not errors, errors=errors, commit=commit)


def read_git_range(rev_range: str) -> list[tuple[str, str]]:
    cmd = ["git", "log", "--format=%h%x1f%s", rev_range]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        err = proc.stderr.strip() or f"git log failed for range '{rev_range}'"
        raise RuntimeError(err)

    commits: list[tuple[str, str]] = []
    for line in proc.stdout.splitlines():
        if "\x1f" not in line:
            continue
        sha, subject = line.split("\x1f", 1)
        commits.append((sha, subject))
    return commits


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="commitlint-py",
        description="Check Git commit messages against Conventional Commits.",
    )
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("message", nargs="?", help="Commit message string, or '-' to read from stdin")
    source.add_argument("-f", "--file", type=Path, help="Path to a commit message file (e.g. .git/COMMIT_EDITMSG)")
    source.add_argument("-r", "--range", dest="rev_range", help="Git commit range (e.g. HEAD~5..HEAD or main..HEAD)")

    parser.add_argument(
        "--max-length",
        type=int,
        default=72,
        help="Maximum subject line length (default: 72)",
    )
    parser.add_argument(
        "--types",
        help="Comma-separated list of allowed commit types",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Do not skip Merge/Revert/fixup commits",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        dest="as_json",
        help="Print results as JSON",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    allowed_types = DEFAULT_TYPES
    if args.types:
        allowed_types = tuple(t.strip() for t in args.types.split(",") if t.strip())
        if not allowed_types:
            print("error: --types must contain at least one type", file=sys.stderr)
            return 2

    results: list[LintResult] = []
    try:
        if args.rev_range:
            commits = read_git_range(args.rev_range)
            for sha, subject in commits:
                results.append(
                    lint_message(
                        subject,
                        allowed_types=allowed_types,
                        max_length=args.max_length,
                        allow_ignored=not args.strict,
                        commit=sha,
                    )
                )
        elif args.file:
            text = args.file.read_text(encoding="utf-8")
            results.append(
                lint_message(
                    text,
                    allowed_types=allowed_types,
                    max_length=args.max_length,
                    allow_ignored=not args.strict,
                )
            )
        else:
            text = sys.stdin.read() if args.message == "-" else args.message
            results.append(
                lint_message(
                    text,
                    allowed_types=allowed_types,
                    max_length=args.max_length,
                    allow_ignored=not args.strict,
                )
            )
    except (OSError, RuntimeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    all_ok = all(r.ok for r in results)

    if args.as_json:
        print(json.dumps({"ok": all_ok, "results": [r.to_dict() for r in results]}, indent=2))
    else:
        for res in results:
            prefix = f"{res.commit} " if res.commit else ""
            if res.ok:
                tag = "SKIP" if res.ignored else "OK"
                print(f"[{tag}] {prefix}{res.subject}")
            else:
                print(f"[FAIL] {prefix}{res.subject or '<empty>'}")
                for err in res.errors:
                    print(f"  - {err}")

    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
