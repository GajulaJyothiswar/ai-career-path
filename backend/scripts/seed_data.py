"""Seed the indicative career catalogue and reference lists."""

import argparse
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from app import create_app  # noqa: E402
from app.seeds.seed_careers import seed_careers  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed careers, pathways, skills and resources.")
    parser.add_argument("--force", action="store_true", help="Update existing catalogue records.")
    args = parser.parse_args()

    app = create_app()
    with app.app_context():
        counts = seed_careers(force=args.force)
    print("Seed complete:")
    for key, value in counts.items():
        print(f"  {key}: {value}")
    print("Seeded records default to 'indicative'. Admins may mark them 'verified' only after adding a source reference.")


if __name__ == "__main__":
    main()
