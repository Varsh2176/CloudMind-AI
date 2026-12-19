"""CLI script to regenerate backend/app/data/simulation_default.json deterministically."""
import argparse
import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.simulation import DEFAULT_SIMULATION_PATH, write_precomputed_simulation  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate deterministic CloudMind AI simulation JSON.")
    parser.add_argument("--seed", type=int, default=None, help="Random seed metadata (defaults to SIMULATION_SEED).")
    parser.add_argument("--output", type=Path, default=DEFAULT_SIMULATION_PATH, help="Output JSON file path.")
    parser.add_argument("--mode", type=str, default="demo+local", help="Mode label recorded in metadata.")
    args = parser.parse_args()

    payload = write_precomputed_simulation(output_path=args.output, seed=args.seed, mode=args.mode)
    off = payload["comparison"]["memory_off"]
    on = payload["comparison"]["memory_on"]
    print(f"Generated: {args.output}")
    print(f"Metadata : {payload['metadata']}")
    print(f"Mem OFF  : {off}")
    print(f"Mem ON   : {on}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
