from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker, DeclarativeBase
from config import DATABASE_URL


class Base(DeclarativeBase):
    pass


engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False},
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


# ── 컬럼 추가 마이그레이션 정의 ──────────────────────────────────────────────
# (테이블·컬럼이 이미 존재하면 무시, 없으면 ALTER TABLE로 추가)
_MIGRATIONS = [
    # summary_cache 테이블은 create_all 로 생성되므로 여기서는 선언 불필요
]


def _run_migrations(conn):
    """기존 DB 스키마에 누락된 컬럼을 안전하게 추가."""
    for sql in _MIGRATIONS:
        try:
            conn.execute(text(sql))
            conn.commit()
        except Exception:
            # "duplicate column name" 등 이미 존재하면 무시
            conn.rollback()


def init_db():
    """테이블 생성 (최초 실행 시) + 스키마 마이그레이션 + SQLite FK 활성화"""
    try:
        with engine.connect() as conn:
            conn.execute(text("PRAGMA foreign_keys = ON"))
            conn.commit()

        import models  # noqa: F401 — 임포트 시 테이블 등록
        # 새 테이블(summary_cache 등) 생성
        Base.metadata.create_all(bind=engine)

        # 기존 테이블에 누락된 컬럼 추가
        with engine.connect() as conn:
            _run_migrations(conn)

    except Exception as exc:
        import sys
        print(f"[DB 오류] init_db 실패: {exc}", file=sys.stderr)
        raise


def get_session():
    """DB 세션 컨텍스트 매니저"""
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()
