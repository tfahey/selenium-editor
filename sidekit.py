#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""
sidekit.py
==========

A pure‑Python library for creating, loading, editing, and validating
**Selenium IDE .side project files**. The `.side` format is standard JSON
containing project metadata, test cases, commands, and test suites.

This module provides a high‑level object model:

- `SideProject`  – represents an entire .side project
- `SideTest`     – represents a single test case
- `SideCommand`  – represents a Selenium IDE command (open, click, etc.)
- `SideSuite`    – represents a suite grouping multiple tests

It also includes a built‑in command‑line interface for quick automation.

----------------------------------------------------------------------
PURPOSE
----------------------------------------------------------------------
This module is meant for developers who need to *programmatically
generate, inspect, or transform* Selenium IDE `.side` files, including:

- Bulk editing test steps
- Generating tests via scripts
- Validating and repairing existing `.side` projects
- Integrating with CI/CD pipelines or tooling that needs to emit `.side`

It avoids any Selenium runtime dependencies and operates strictly on the
JSON project model. The produced files remain fully compatible with
Selenium IDE and the official `selenium-side-runner`.

----------------------------------------------------------------------
BASIC USAGE
----------------------------------------------------------------------

Create a new project:
    >>> from sidekit import SideProject
    >>> p = SideProject.create("My Project", "https://example.com")
    >>> t = p.add_test("Open Home")
    >>> p.add_command(t.id, "open", "/")
    >>> p.save("test.side")

Load and modify an existing file:
    >>> proj = SideProject.load("test.side")
    >>> test = proj.get_test(name="Open Home")
    >>> proj.add_command(test.id, "assertTitle", "Example Domain")
    >>> proj.save("test.side")

Validate suite integrity:
    >>> proj.validate()

----------------------------------------------------------------------
COMMAND‑LINE MODE
----------------------------------------------------------------------
Execute:
    $ python sidekit.py --help

Examples:
    $ python sidekit.py create myproj.side --name "Demo" --base-url https://example.com
    $ python sidekit.py add-test myproj.side --name "Login"
    $ python sidekit.py add-command myproj.side --test-name Login --command click --target "#submit"
    $ python sidekit.py validate myproj.side

----------------------------------------------------------------------
PLATFORM NOTES
----------------------------------------------------------------------
This module has **no external dependencies** and works on all Python
versions ≥ 3.9, including Python 3.14.x. It is safe to use on macOS,
Linux, and Windows.

----------------------------------------------------------------------
AUTHORSHIP
----------------------------------------------------------------------
Created as part of the SideKit toolset enabling structured manipulation
of Selenium IDE project files.
Copyright 2026 Thomas Fahey. Licensed under the MIT License.
Author: Thomas Fahey
Date: 2026-01-28
"""
# sidekit.py
# Compatible with Python 3.14.2
from __future__ import annotations

import argparse
import json
import sys
import uuid
from dataclasses import dataclass, field
from pathlib import Path


def _uuid() -> str:
    return str(uuid.uuid4())


# --------------------------------------
# Data Models
# --------------------------------------

@dataclass
class SideCommand:
    command: str
    target: str = ""
    value: str = ""
    id: str = field(default_factory=_uuid)
    comment: str | None = None
    fallbackTargets: list[list[str]] | None = None

    def to_dict(self) -> dict:
        data = {
            "id": self.id,
            "command": self.command,
            "target": self.target,
            "value": self.value,
        }
        if self.comment:
            data["comment"] = self.comment
        if self.fallbackTargets:
            data["fallbackTargets"] = self.fallbackTargets
        return data


@dataclass
class SideTest:
    name: str
    id: str = field(default_factory=_uuid)
    commands: list[SideCommand] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "commands": [c.to_dict() for c in self.commands],
        }


@dataclass
class SideSuite:
    name: str
    tests: list[str]
    id: str = field(default_factory=_uuid)
    parallel: bool = False
    persistSession: bool = False
    timeout: int = 30000

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "parallel": self.parallel,
            "persistSession": self.persistSession,
            "tests": self.tests,
            "timeout": self.timeout,
        }


@dataclass
class SideProject:
    name: str
    url: str
    urls: list[str] = field(default_factory=list)
    version: str = "3.0"
    id: str = field(default_factory=_uuid)
    plugins: list = field(default_factory=list)
    tests: list[SideTest] = field(default_factory=list)
    suites: list[SideSuite] = field(default_factory=list)

    # ------------------------ Factory ------------------------

    @staticmethod
    def create(name: str, base_url: str) -> SideProject:
        return SideProject(name=name, url=base_url, urls=[base_url])

    @staticmethod
    def load(path: str | Path) -> SideProject:
        raw = json.loads(Path(path).read_text(encoding="utf-8"))

        project = SideProject(
            name=raw["name"],
            url=raw["url"],
            urls=raw.get("urls", []),
            version=raw.get("version", "3.0"),
            id=raw.get("id", _uuid()),
            plugins=raw.get("plugins", []),
        )

        project.tests = [
            SideTest(
                name=t["name"],
                id=t.get("id", _uuid()),
                commands=[
                    SideCommand(
                        id=c.get("id", _uuid()),
                        command=c.get("command", ""),
                        target=c.get("target", ""),
                        value=c.get("value", ""),
                        comment=c.get("comment"),
                        fallbackTargets=c.get("fallbackTargets"),
                    )
                    for c in t.get("commands", [])
                ],
            )
            for t in raw.get("tests", [])
        ]

        project.suites = [
            SideSuite(
                name=s["name"],
                tests=s.get("tests", []),
                id=s.get("id", _uuid()),
                parallel=s.get("parallel", False),
                persistSession=s.get("persistSession", False),
                timeout=s.get("timeout", 30000),
            )
            for s in raw.get("suites", [])
        ]

        return project

    # ------------------------ Saving ------------------------

    def save(self, path: str | Path) -> None:
        data = {
            "id": self.id,
            "version": self.version,
            "name": self.name,
            "url": self.url,
            "urls": self.urls or [self.url],
            "plugins": self.plugins,
            "suites": [s.to_dict() for s in self.suites],
            "tests": [t.to_dict() for t in self.tests],
        }

        Path(path).write_text(
            json.dumps(data, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

    # ------------------------ Editing ------------------------

    def get_test(self, *, id: str | None = None, name: str | None = None) -> SideTest:
        if id:
            for t in self.tests:
                if t.id == id:
                    return t
        if name:
            for t in self.tests:
                if t.name == name:
                    return t
        raise KeyError("Test not found by id or name")

    def add_test(self, name: str) -> SideTest:
        t = SideTest(name=name)
        self.tests.append(t)
        return t

    def add_command(
        self,
        test_key: str,
        command: str,
        target: str = "",
        value: str = "",
        *,
        by_name: bool = False,
        comment: str | None = None,
        fallbackTargets: list[list[str]] | None = None,
    ) -> SideCommand:

        test = (
            self.get_test(name=test_key)
            if by_name
            else self.get_test(id=test_key)
        )

        cmd = SideCommand(
            command=command,
            target=target,
            value=value,
            comment=comment,
            fallbackTargets=fallbackTargets,
        )
        test.commands.append(cmd)
        return cmd

    def add_suite(
        self,
        name: str,
        tests: list[str],
        *,
        parallel: bool = False,
        persistSession: bool = False,
        timeout: int = 30000,
    ) -> SideSuite:

        s = SideSuite(
            name=name,
            tests=tests,
            parallel=parallel,
            persistSession=persistSession,
            timeout=timeout,
        )
        self.suites.append(s)
        return s

    # ------------------------ Validation ------------------------

    def validate(self) -> list[str]:
        warnings: list[str] = []
        test_ids = {t.id for t in self.tests}

        for s in self.suites:
            missing = [tid for tid in s.tests if tid not in test_ids]
            if missing:
                warnings.append(
                    f"Suite '{s.name}' references missing tests: {missing}"
                )

        return warnings


# -------------------------------------------------------
# CLI
# -------------------------------------------------------

def _cli() -> int:
    parser = argparse.ArgumentParser(
        prog="sidekit",
        description="Create and edit Selenium .side files (Python 3.14-ready)",
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    # create
    c = sub.add_parser("create")
    c.add_argument("path")
    c.add_argument("--name", required=True)
    c.add_argument("--base-url", required=True)

    # add-test
    at = sub.add_parser("add-test")
    at.add_argument("path")
    at.add_argument("--name", required=True)

    # add-command
    ac = sub.add_parser("add-command")
    ac.add_argument("path")
    target_group = ac.add_mutually_exclusive_group(required=True)
    target_group.add_argument("--test-id")
    target_group.add_argument("--test-name")
    ac.add_argument("--command", required=True)
    ac.add_argument("--target", default="")
    ac.add_argument("--value", default="")
    ac.add_argument("--comment")

    # add-suite
    su = sub.add_parser("add-suite")
    su.add_argument("path")
    su.add_argument("--name", required=True)
    su.add_argument("--tests", nargs="+", required=True)
    su.add_argument("--parallel", action="store_true")
    su.add_argument("--persist-session", action="store_true")
    su.add_argument("--timeout", type=int, default=30000)

    # validate
    v = sub.add_parser("validate")
    v.add_argument("path")

    args = parser.parse_args()

    # ---------------- Commands ----------------

    if args.cmd == "create":
        proj = SideProject.create(args.name, args.base_url)
        proj.add_suite("Default Suite", [])
        proj.save(args.path)
        print(f"Created project at {args.path}")
        return 0

    if args.cmd == "add-test":
        proj = SideProject.load(args.path)
        t = proj.add_test(args.name)
        proj.save(args.path)
        print(f"Added test '{t.name}' ({t.id})")
        return 0

    if args.cmd == "add-command":
        proj = SideProject.load(args.path)
        test_key = args.test_name or args.test_id
        cmd = proj.add_command(
            test_key,
            args.command,
            args.target,
            args.value,
            by_name=bool(args.test_name),
            comment=args.comment,
        )
        proj.save(args.path)
        print(f"Added command '{cmd.command}'")
        return 0

    if args.cmd == "add-suite":
        proj = SideProject.load(args.path)

        resolved = []
        for t in args.tests:
            try:
                resolved.append(proj.get_test(id=t).id)
            except KeyError:
                try:
                    resolved.append(proj.get_test(name=t).id)
                except KeyError:
                    print(f"Unknown test: {t}", file=sys.stderr)
                    return 2

        s = proj.add_suite(
            args.name,
            resolved,
            parallel=args.parallel,
            persistSession=args.persist_session,
            timeout=args.timeout,
        )
        proj.save(args.path)
        print(f"Added suite '{s.name}' ({s.id})")
        return 0

    if args.cmd == "validate":
        proj = SideProject.load(args.path)
        warnings = proj.validate()
        if warnings:
            print("Warnings:")
            for w in warnings:
                print(" -", w)
            return 1
        print("OK")
        return 0

    return 2


if __name__ == "__main__":
    raise SystemExit(_cli())