"""Read a single SolidWorks guide section. No CAD imports or network calls."""
from __future__ import annotations

import argparse
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parent
ROW = re.compile(
    r"\| \[([a-z][a-z0-9-]*)\]\(((?:solidworks-automation|sw-designer)"
    r"/references/[a-z0-9-]+\.md)#\1\) \| ([^|]+?) \| ([^|]+?) \|"
)
MARKER = re.compile(r'<a id="([a-z][a-z0-9-]*)"></a>')


def index(root: Path = ROOT) -> dict[str, tuple[Path, str, str]]:
    topics = {}
    for line in (root / "manuals.md").read_text(encoding="utf-8-sig").splitlines():
        if not line.startswith("| ["):
            continue
        match = ROW.fullmatch(line)
        if not match or match[1] in topics:
            raise ValueError("Invalid or duplicate manual entry")
        key, path, title, terms = match.groups()
        topics[key] = (root / path, title, terms)
    if not topics:
        raise ValueError("Empty manual index")
    return topics


def section(path: Path, key: str, root: Path = ROOT) -> str:
    """Read up to the next topic marker in the chosen guide only."""
    resolved = path.resolve(strict=True)
    if resolved != path.absolute() or not resolved.is_relative_to(root.resolve()):
        raise ValueError("Manual path is outside the guide directory or redirected")
    capture = False
    lines = []
    with resolved.open(encoding="utf-8-sig") as src:
        for line in src:
            marker = MARKER.fullmatch(line.strip())
            if marker:
                if capture:
                    break
                capture = marker[1] == key
            elif capture:
                lines.append(line)
    content = "".join(lines).strip()
    if (not content.startswith("## ") or not content.partition("\n")[2].strip()
            or "\n## " in content):
        raise ValueError(f"Missing or malformed manual section: {key}")
    return content


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument("topic", nargs="?", help="topic ID, e.g. instances")
    actions.add_argument("--find", metavar="KEYWORD", help="filter the index without opening guides")
    args = parser.parse_args(argv)
    try:
        topics = index()
        if args.topic is not None:
            key = args.topic.casefold()
            if key not in topics:
                parser.error("Unknown topic. Use manual --find KEYWORD or list topics with manual.")
            path = topics[key][0]
            body = section(path, key)
            print(f"sw/{path.relative_to(ROOT).as_posix()}#{key}\n")
            print(body)
        else:
            query = (args.find or "").strip().casefold()
            if args.find is not None and not query:
                parser.error("Supply a search term.")
            hits = [f"{key:<12} {title} / {terms}" for key, (_, title, terms) in topics.items()
                    if query in f"{key} {title} {terms}".casefold()]
            if not hits:
                parser.error("No matching topic. Use manual to list topics.")
            print("\n".join(hits))
    except (OSError, ValueError) as err:
        parser.error(str(err))
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
