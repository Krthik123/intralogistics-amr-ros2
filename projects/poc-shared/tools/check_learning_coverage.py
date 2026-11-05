#!/usr/bin/env python3
"""Check that every POC source, launch and config file has a complete algorithm card.

A card lives at <POC folder>/learn/algorithms/<path with / replaced by __>.md and must:
  - have the six sections: Purpose, Inputs and outputs, Algorithm, Parameters and decisions,
    What breaks, Diagram;
  - give every numbered step in the Algorithm section a `file.py:function` pointer;
  - point only at a file that exists in that POC and a function or class method defined there.

Run it from anywhere:
    python3 projects/poc-shared/tools/check_learning_coverage.py
    python3 projects/poc-shared/tools/check_learning_coverage.py --root <other repo root>

Exit status 0 when everything is covered, 1 when a problem is printed.
"""

from __future__ import annotations

import argparse
import ast
import os
import re
import sys
from pathlib import Path

POC_FOLDERS = ("poc1-omnisort-vla", "poc2-intralogistics-amr", "poc-shared")
SOURCE_SUFFIXES = (".py",)  # launch files are .py as well
CONFIG_SUFFIXES = (".yaml", ".yml", ".json", ".toml", ".ini", ".cfg", ".xml", ".sdf", ".urdf")
CONFIG_NAMES = ("Dockerfile", "Makefile")
SKIP_DIRS = {".git", ".venv", "venv", "__pycache__", "node_modules", "results", "data", "learn"}

# (search key in lower case, label printed in the problem message)
REQUIRED_SECTIONS = (
    ("purpose", "Purpose"),
    ("inputs and outputs", "Inputs and outputs"),
    ("algorithm", "Algorithm"),
    ("parameters and decisions", "Parameters and decisions"),
    ("what breaks", "What breaks"),
    ("diagram", "Diagram"),
)

HEADING_RE = re.compile(r"^(#{1,6})\s+(.*\S)\s*$")
STEP_RE = re.compile(r"^\s*\d+[.)]\s+\S")
POINTER_RE = re.compile(
    r"`([A-Za-z0-9_./-]+\.py):([A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*)`"
)


def is_covered_file(path: Path, poc_dir: Path) -> bool:
    """True for every .py, launch and config file that needs a card."""
    rel = path.relative_to(poc_dir)
    if any(part in SKIP_DIRS for part in rel.parts[:-1]):
        return False
    name = path.name
    return name.endswith(SOURCE_SUFFIXES) or name in CONFIG_NAMES or name.endswith(CONFIG_SUFFIXES)


def list_covered_files(poc_dir: Path) -> list[Path]:
    """Walk the POC folder, pruning skipped folders, and return the files that need cards."""
    found: list[Path] = []
    for current, dirnames, filenames in os.walk(poc_dir):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for filename in filenames:
            path = Path(current) / filename
            if is_covered_file(path, poc_dir):
                found.append(path)
    return sorted(found)


def card_path(poc_dir: Path, source: Path) -> Path:
    """Where the card for a source file must live."""
    flat = source.relative_to(poc_dir).as_posix().replace("/", "__")
    return poc_dir / "learn" / "algorithms" / f"{flat}.md"


def defined_names(py_file: Path) -> set[str]:
    """Top-level functions and classes, plus Class.method for each method."""
    tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
    names: set[str] = set()
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            names.add(node.name)
        elif isinstance(node, ast.ClassDef):
            names.add(node.name)
            for sub in node.body:
                if isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    names.add(f"{node.name}.{sub.name}")
    return names


def check_pointer(poc_dir: Path, rel_file: str, func: str) -> str | None:
    """Return a problem message when the pointer does not resolve, else None."""
    if ".." in Path(rel_file).parts:
        return f"pointer `{rel_file}:{func}` leaves the POC folder"
    target = poc_dir / rel_file
    if not target.is_file():
        return f"pointer `{rel_file}:{func}`: file {rel_file} does not exist in this POC"
    try:
        names = defined_names(target)
    except SyntaxError as error:
        return f"pointer `{rel_file}:{func}`: cannot parse {rel_file} ({error.msg})"
    if func not in names:
        return f"pointer `{rel_file}:{func}`: no function or class method named {func} in {rel_file}"
    return None


def _headings(lines: list[str]) -> list[tuple[int, str, int]]:
    """Section headings only: level 2 and deeper. The level-1 title of a card is not a section."""
    found = []
    for index, line in enumerate(lines):
        match = HEADING_RE.match(line)
        if match and len(match.group(1)) >= 2:
            found.append((len(match.group(1)), match.group(2), index))
    return found


def _section_lines(lines: list[str], headings: list[tuple[int, str, int]], key: str) -> list[str] | None:
    """Lines under the first heading containing key, up to the next heading of the same or higher level."""
    for position, (level, title, index) in enumerate(headings):
        if key in title.lower():
            end = len(lines)
            for next_level, _, next_index in headings[position + 1 :]:
                if next_level <= level:
                    end = next_index
                    break
            return lines[index + 1 : end]
    return None


def check_card(card_text: str, poc_dir: Path) -> list[str]:
    """Return every problem found in one card. An empty list means the card is complete."""
    problems: list[str] = []
    lines = card_text.splitlines()
    headings = _headings(lines)

    for key, label in REQUIRED_SECTIONS:
        if _section_lines(lines, headings, key) is None:
            problems.append(f"missing section '## {label}'")

    algorithm = _section_lines(lines, headings, "algorithm")
    if algorithm is None:
        return problems

    steps: list[list[str]] = []
    for line in algorithm:
        if STEP_RE.match(line):
            steps.append([line])
        elif steps:
            steps[-1].append(line)
    if not steps:
        problems.append("Algorithm section has no numbered steps")

    for number, block in enumerate(steps, start=1):
        pointers = POINTER_RE.findall("\n".join(block))
        if not pointers:
            problems.append(f"step {number} has no `file.py:function` pointer")
        for rel_file, func in pointers:
            message = check_pointer(poc_dir, rel_file, func)
            if message:
                problems.append(f"step {number}: {message}")
    return problems


def main(argv: list[str] | None = None) -> int:
    default_root = Path(__file__).resolve().parents[3]
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("--root", type=Path, default=default_root, help="repository root")
    args = parser.parse_args(argv)

    failures: list[str] = []
    checked = 0
    for folder in POC_FOLDERS:
        poc_dir = args.root / "projects" / folder
        if not poc_dir.is_dir():
            continue
        for source in list_covered_files(poc_dir):
            checked += 1
            card = card_path(poc_dir, source)
            shown_source = source.relative_to(args.root).as_posix()
            if not card.is_file():
                failures.append(
                    f"FAIL {shown_source}: no algorithm card\n"
                    f"     fix: write {card.relative_to(args.root).as_posix()} from "
                    f"projects/poc-shared/learn/CARD_TEMPLATE.md"
                )
                continue
            for problem in check_card(card.read_text(encoding="utf-8"), poc_dir):
                failures.append(
                    f"FAIL {card.relative_to(args.root).as_posix()}: {problem}\n"
                    f"     fix: complete the card for {shown_source} using projects/poc-shared/learn/CARD_TEMPLATE.md"
                )

    if failures:
        print("\n".join(failures))
        print(f"learning coverage: {len(failures)} problem(s) in {checked} file(s) checked")
        return 1
    print(f"learning coverage OK: {checked} file(s) checked, each with a complete card")
    return 0


if __name__ == "__main__":
    sys.exit(main())
