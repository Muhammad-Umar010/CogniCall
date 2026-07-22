#!/usr/bin/env python3
"""Seed development database with sample data."""

import asyncio
import sys
from pathlib import Path

# Add backend to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent / "backend"))


async def seed() -> None:
    print("Seeding development database...")
    # TODO: Implement seed logic using SQLAlchemy models
    seed_file = Path(__file__).resolve().parent.parent.parent / "database" / "seeds" / "dev_seed.sql"
    if seed_file.exists():
        print(f"Seed file found: {seed_file}")
    print("Seed complete (placeholder).")


if __name__ == "__main__":
    asyncio.run(seed())
