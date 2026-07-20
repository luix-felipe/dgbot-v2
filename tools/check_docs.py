#!/usr/bin/env python3
"""Check whether local links in the workspace Markdown files exist."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from urllib.parse import unquote


INLINE_LINK = re.compile(r'!?\[[^\]]*\]\(([^)]+)\)')
REFERENCE_LINK = re.compile(r'^\s*\[[^\]]+\]:\s*(\S+)', re.MULTILINE)
FENCED_CODE = re.compile(r'(^|\n)(```|~~~).*?\n\2(?:\n|$)', re.DOTALL)
EXTERNAL_PREFIXES = ('http://', 'https://', 'mailto:', 'tel:', 'data:')


def markdown_files(inputs: list[Path]) -> list[Path]:
    """Expand files and directories to a unique list of Markdown files."""
    found: set[Path] = set()
    for input_path in inputs:
        if input_path.is_dir():
            found.update(input_path.rglob('*.md'))
        elif input_path.suffix.lower() == '.md':
            found.add(input_path)
    return sorted(found)


def clean_target(raw_target: str) -> str:
    """Remove optional Markdown delimiters, titles, and URL fragments."""
    target = raw_target.strip()
    if target.startswith('<') and '>' in target:
        target = target[1:target.index('>')]
    else:
        target = target.split(maxsplit=1)[0]
    return unquote(target.split('#', maxsplit=1)[0])


def local_targets(markdown: Path) -> list[str]:
    """Extract local inline and reference-style targets from one document."""
    contents = markdown.read_text(encoding='utf-8')
    contents = FENCED_CODE.sub('\n', contents)
    raw_targets = INLINE_LINK.findall(contents)
    raw_targets.extend(REFERENCE_LINK.findall(contents))

    targets = []
    for raw_target in raw_targets:
        target = clean_target(raw_target)
        if not target or target.startswith(EXTERNAL_PREFIXES):
            continue
        targets.append(target)
    return targets


def parse_args() -> argparse.Namespace:
    """Parse optional documentation paths."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        'paths',
        nargs='*',
        type=Path,
        help='Markdown files or directories (default: README.md and docs/)',
    )
    return parser.parse_args()


def main() -> int:
    """Return nonzero when a local Markdown target cannot be resolved."""
    args = parse_args()
    inputs = args.paths or [Path('README.md'), Path('docs')]
    missing_inputs = [path for path in inputs if not path.exists()]
    if missing_inputs:
        print('Documentation inputs not found:')
        for path in missing_inputs:
            print(f'  {path}')
        return 2

    documents = markdown_files(inputs)
    failures: list[tuple[Path, str]] = []

    for document in documents:
        for target in local_targets(document):
            resolved = (document.parent / target).resolve()
            if not resolved.exists():
                failures.append((document, target))

    if failures:
        print('Broken local documentation links:')
        for document, target in failures:
            print(f'  {document}: {target}')
        return 1

    print(f'Documentation links OK: {len(documents)} Markdown files checked.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
