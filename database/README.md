# CogniCall Database

Database initialization scripts, seed data, and schema documentation.

## Structure

```
database/
├── init/       # PostgreSQL init scripts (run on first container start)
├── seeds/      # Development seed data
└── schemas/    # Schema documentation and ER diagrams
```

## Migrations

Database migrations are managed by Alembic in `backend/alembic/`.

```bash
cd backend
alembic upgrade head        # Apply migrations
alembic revision --autogenerate -m "description"  # Create migration
```

## Seed Data

```bash
python scripts/db/seed.py
```
