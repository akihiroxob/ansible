"""Refuse SSH Match policies, including those in recursively included files."""

import glob
from pathlib import Path
import re
import shlex
import sys


def inspect_config(path, include_base=Path("/etc/ssh"), stack=()):
    path = Path(path).resolve()
    if path in stack:
        raise ValueError(f"Recursive SSH Include: {path}")
    for number, line in enumerate(path.read_text().splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = re.split(r"[\s=]+", line, maxsplit=1)
        keyword = parts[0].lower()
        if keyword == "match":
            raise ValueError(
                f"Conditional SSH policy at {path}:{number}. "
                "Review Match rules separately before disabling password authentication."
            )
        if keyword == "include":
            if len(parts) != 2:
                raise ValueError(f"Invalid Include at {path}:{number}")
            for pattern in shlex.split(parts[1], comments=True):
                pattern_path = Path(pattern)
                if not pattern_path.is_absolute():
                    pattern_path = include_base / pattern_path
                for included in sorted(glob.glob(str(pattern_path))):
                    inspect_config(included, include_base, (*stack, path))


if __name__ == "__main__":
    try:
        inspect_config(sys.argv[1])
    except (OSError, ValueError) as error:
        print(str(error), file=sys.stderr)
        sys.exit(1)
    print("No conditional SSH policies found")
