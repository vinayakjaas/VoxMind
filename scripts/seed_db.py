"""
Chordy - Database Setup Script
Initialize the database and optionally seed test data.

Usage:
    python scripts/seed_db.py          # Create tables only
    python scripts/seed_db.py --seed   # Create tables and seed test data
"""

import asyncio
import sys
import os

# Add backend to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(__file__), "..", "backend", ".env"))


async def create_tables():
    """Create all database tables."""
    from db.session import init_db
    print("Creating database tables...")
    await init_db()
    print("✅ Tables created successfully!")


async def seed_test_data():
    """Seed the database with test data."""
    from db.session import async_session_factory
    from models.database import Speaker

    async with async_session_factory() as db:
        # Check if already seeded
        from sqlalchemy import select, func
        result = await db.execute(select(func.count()).select_from(Speaker))
        count = result.scalar()

        if count > 0:
            print(f"Database already has {count} speakers. Skipping seed.")
            return

        # Add sample speakers
        speakers = [
            Speaker(name="Vinayak", conversations_count=0),
            Speaker(name="Test Speaker", conversations_count=0),
        ]
        for s in speakers:
            db.add(s)

        await db.commit()
        print(f"✅ Seeded {len(speakers)} test speakers!")


async def main():
    await create_tables()

    if "--seed" in sys.argv:
        await seed_test_data()


if __name__ == "__main__":
    asyncio.run(main())
