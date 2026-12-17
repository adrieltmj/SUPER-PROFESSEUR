"""Run the scientific suite and require both successful and rejected calls per tool."""
import sys
from collections import defaultdict
from unittest.mock import patch

import pytest

from super_professeur import scientific_tool_registry as registry


def main():
    original = registry.execute
    successes = defaultdict(int)
    rejected = defaultdict(int)

    def observed(ident, arguments, **options):
        try:
            receipt = original(ident, arguments, **options)
        except ValueError as exc:
            if str(exc) == "invalid tool arguments":
                rejected[ident] += 1
            raise
        successes[ident] += 1
        return receipt

    with patch.object(registry, "execute", observed):
        code = pytest.main(sys.argv[1:])
    missing = []
    for spec in registry.catalog():
        key = spec["ident"]
        print(key, "success", successes[key], "schema_rejected", rejected[key])
        if not successes[key] or not rejected[key]:
            missing.append(key)
    if missing:
        print("Incomplete coverage:", missing)
    return code or int(bool(missing))


if __name__ == "__main__":
    sys.exit(main())
