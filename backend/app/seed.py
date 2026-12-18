"""Idempotent seed runner. Seeder modules in app/seeds expose ORDER (int) and seed(db); run ascending.

ORDER convention: 10 personas, 20 policy/config, 30 catalogue/capacity, 40 orders/assets, 90 later fixtures.
Run: python -m app.seed
"""
from __future__ import annotations

import importlib
import pkgutil
from collections.abc import Callable
from types import ModuleType

from sqlalchemy.orm import Session

import app.seeds as seeds_pkg


def _load() -> list[tuple[int, str, Callable[[Session], None]]]:
    found: list[tuple[int, str, Callable[[Session], None]]] = []
    for info in pkgutil.iter_modules(seeds_pkg.__path__):
        mod: ModuleType = importlib.import_module(f"app.seeds.{info.name}")
        if hasattr(mod, "seed") and hasattr(mod, "ORDER"):
            found.append((int(mod.ORDER), info.name, mod.seed))
    return sorted(found, key=lambda t: (t[0], t[1]))


def seed_database(db: Session) -> list[str]:
    ran: list[str] = []
    for _order, name, fn in _load():
        fn(db)
        ran.append(name)
    db.commit()
    return ran


def upgrade_to_head() -> None:
    """Apply Alembic migrations (no-op at head) so the seeder never runs against an unbuilt schema."""
    from pathlib import Path

    from alembic.config import Config

    import alembic.command as command
    from app.config import get_settings

    root = Path(__file__).resolve().parents[1]
    cfg = Config(str(root / "alembic.ini"))
    cfg.set_main_option("script_location", str(root / "alembic"))
    import os

    os.environ.setdefault("DATABASE_URL", get_settings().DATABASE_URL)
    command.upgrade(cfg, "head")


def main() -> None:
    from app.database import SessionLocal

    upgrade_to_head()

    with SessionLocal() as db:
        ran = seed_database(db)
    print(f"seeded: {', '.join(ran)}")


if __name__ == "__main__":
    main()
