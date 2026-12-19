"""Link the skill into a Claude Code skills directory. Safe to run again."""
import argparse
import os
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", nargs="?", type=Path,
                        default=Path(os.getenv("CLAUDE_CONFIG_DIR", "~/.claude")) / "skills")
    args = parser.parse_args()
    source = Path(__file__).resolve().parent / ".claude" / "skills" / "shogun"
    dest = args.directory.expanduser() / "shogun"
    dest.parent.mkdir(parents=True, exist_ok=True)
    try:
        dest.symlink_to(source, target_is_directory=True)
    except FileExistsError:
        if dest.resolve() != source:
            parser.exit(1, f"Existing skill at {dest}; choose another directory or relocate it first.\n")
    print(f"Shogun available at {dest}")


if __name__ == "__main__":
    main()
