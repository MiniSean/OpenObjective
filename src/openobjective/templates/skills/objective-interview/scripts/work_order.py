"""Print the open leaves of an objectives file in the order the report plans them.

Usage: python work_order.py projects/<project>/objectives.yaml

Run it with the Python in which openobjective is installed.
"""

from __future__ import annotations

import sys
from pathlib import Path

from openobjective.dependencies import work_order
from openobjective.storage import ObjectivesDocument, parse_yaml


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    text = Path(sys.argv[1]).read_text(encoding="utf-8")
    document = ObjectivesDocument.model_validate(parse_yaml(text))
    still_open = [leaf for leaf in work_order(document) if not leaf.completed]
    for number, leaf in enumerate(still_open, start=1):
        hours = max(leaf.hours.estimated - leaf.hours.spent, 0)
        needs = f"  (after {', '.join(leaf.depends_on)})" if leaf.depends_on else ""
        print(f"{number:3d}  {leaf.id}  {hours:5g} h  {leaf.title}{needs}")


if __name__ == "__main__":
    main()
