"""Print the evidence for every attack: python -m attacks.run [vulnerable|fixed]"""

import json
import sys

from lab.fixed import FixedApp
from lab.vulnerable import VulnerableApp

from .findings import FINDINGS


def main():
    build = sys.argv[1] if len(sys.argv) > 1 else "vulnerable"
    if build not in ("vulnerable", "fixed"):
        sys.exit("usage: python -m attacks.run [vulnerable|fixed]")
    app_class = VulnerableApp if build == "vulnerable" else FixedApp
    worked = 0
    for code, title, attack in FINDINGS:
        success, evidence = attack(app_class())
        worked += success
        print(f"{code}  {'WORKED ' if success else 'blocked'}  {title}")
        for key, value in evidence.items():
            print(f"        {key}: {value if isinstance(value, str) else json.dumps(value)}")
        print()
    print(f"{worked} of {len(FINDINGS)} attacks worked on the {build} build.")


if __name__ == "__main__":
    main()
