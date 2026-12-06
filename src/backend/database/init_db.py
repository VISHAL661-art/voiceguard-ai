"""Database schema initialization and idempotent startup seeding."""

from __future__ import annotations

import logging
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from src.backend.core.config import Settings, get_settings
from src.backend.database.session import Base, get_engine, get_session_factory
from src.backend.models.entities import Call, Policy
from src.backend.policies.catalog import DEFAULT_POLICIES
from src.backend.services.evaluation_service import run_batch_evaluation
from src.backend.services.ingestion import ingest_calls, parse_json_upload

logger = logging.getLogger(__name__)


def create_tables() -> None:
    """Create all SQLAlchemy tables if they do not exist."""
    engine = get_engine()
    Base.metadata.create_all(bind=engine)


def seed_default_policies(db: Session) -> int:
    """Idempotently seed the 10 default compliance policies."""
    existing_ids = set(db.scalars(select(Policy.policy_id)).all())
    added = 0
    for item in DEFAULT_POLICIES:
        if item["policy_id"] in existing_ids:
            continue
        db.add(
            Policy(
                policy_id=item["policy_id"],
                name=item["name"],
                description=item["description"],
                category=item["category"],
                severity=item["severity"],
                rule_definition=item["rule_definition"],
                enabled=item["enabled"],
                version=item["version"],
            )
        )
        added += 1
    if added:
        db.commit()
    return added


def seed_sample_dataset(db: Session, settings: Settings) -> int:
    """Load synthetic sample calls on clean startup if database has no calls yet."""
    existing_calls = db.scalar(select(func.count(Call.id))) or 0
    if existing_calls > 0 or not settings.auto_seed_sample_data or settings.auto_seed_sample_limit <= 0:
        return 0

    candidates = [
        Path("datasets/sample_calls.json"),
        Path(__file__).resolve().parents[3] / "datasets" / "sample_calls.json",
    ]
    dataset_path = next((p for p in candidates if p.exists()), None)
    if dataset_path is None:
        logger.info("Sample dataset not found on disk; skipping startup sample seed.")
        return 0

    raw_items = parse_json_upload(dataset_path.read_bytes())[: settings.auto_seed_sample_limit]
    res = ingest_calls(db, raw_items, source_format="json", actor="startup_seed")
    if res.ingested_count > 0:
        run_batch_evaluation(
            db,
            call_ids=res.ingested_call_ids,
            batch_size=settings.auto_seed_sample_limit,
            settings=settings,
            actor="startup_seed",
        )
    logger.info("Seeded %s sample calls at startup.", res.ingested_count)
    return res.ingested_count


def init_database(settings: Settings | None = None) -> None:
    """Initialize tables and run idempotent policy/sample seeding."""
    cfg = settings or get_settings()
    create_tables()
    session_factory = get_session_factory()
    with session_factory() as db:
        if cfg.auto_seed_policies:
            seed_default_policies(db)
        if cfg.auto_seed_sample_data:
            seed_sample_dataset(db, cfg)
