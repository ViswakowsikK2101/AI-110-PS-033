import argparse
from datetime import datetime
import json
from pathlib import Path
import sys

from .engine import Warehouse


def events(paths):
    rows = []
    for path in paths:
        if path is None:
            continue
        previous = None
        for number, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
            if not line.strip():
                continue
            try:
                command = json.loads(line)
                stamp = datetime.fromisoformat(command["at"])
                if stamp.tzinfo is not None or (previous and stamp < previous):
                    raise ValueError("Expected chronological local timestamps")
                previous = stamp
                rows.append((stamp, path, number, command))
            except (ValueError, KeyError, TypeError) as error:
                raise ValueError(f"{path}:{number}: {error}") from error
    return sorted(rows, key=lambda row: row[0])


def main():
    parser = argparse.ArgumentParser(description="Replay warehouse command files")
    for name in ("layout", "grns", "commands", "counts"):
        parser.add_argument("--" + name, type=Path, required=name != "counts")
    args = parser.parse_args()
    try:
        warehouse = Warehouse(json.loads(args.layout.read_text(encoding="utf-8-sig")))
        for _, path, number, command in events((args.grns, args.commands, args.counts)):
            try:
                result = warehouse.execute(command)
            except (ValueError, KeyError, ArithmeticError, TypeError) as error:
                raise ValueError(f"{path}:{number}: {error}") from error
            print(json.dumps(dict(action=command["action"], result=result)))
    except (OSError, ValueError, KeyError, ArithmeticError, TypeError) as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
