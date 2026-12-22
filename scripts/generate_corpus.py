"""CLI script to deterministically generate the Helios Cloud Systems corpus and benchmark."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from evaluation.corpus_generator import generate_all, verify_eval_manifests  # noqa: E402


def main() -> None:
    result = generate_all(ROOT)
    verify_eval_manifests(ROOT / "data" / "manifests")
    print("Generated Helios Cloud Systems corpus and verified SHA-256 manifests:")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
