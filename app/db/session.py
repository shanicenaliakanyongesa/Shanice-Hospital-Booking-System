from collections.abc import Generator
import logging
import time

from sqlalchemy import create_engine, event
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings

settings = get_settings()
logger = logging.getLogger("clinic_booking")

engine = create_engine(
    settings.database_url,
    pool_pre_ping=True,
    pool_size=3,
    max_overflow=5,
    pool_recycle=1800,
)


@event.listens_for(engine, "before_cursor_execute")
def on_before_cursor_execute(conn, cursor, statement, parameters, context, executemany):
    context._clinic_query_started = time.perf_counter()


@event.listens_for(engine, "after_cursor_execute")
def on_after_cursor_execute(conn, cursor, statement, parameters, context, executemany):
    duration_ms = round((time.perf_counter() - context._clinic_query_started) * 1000, 2)
    logger.info(
        '{"event":"db_query","duration_ms":%.2f}',
        duration_ms,
    )

SessionLocal = sessionmaker(
    bind=engine,
    class_=Session,
    autoflush=False,
    expire_on_commit=False,
)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def check_database_connection() -> bool:
    try:
        with engine.connect() as connection:
            connection.exec_driver_sql("SELECT 1")
        return True
    except SQLAlchemyError:
        return False
