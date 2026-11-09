import os
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

# ponytail: URL koneksi default MySQL XAMPP lokal, pindah ke .env saat butuh multi-env
DB_USER = os.getenv("DB_USER", "root")
DB_PASSWORD = os.getenv("DB_PASSWORD", "")
DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = os.getenv("DB_PORT", "3306")
DB_NAME = os.getenv("DB_NAME", "db_ews_akademik")

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    f"mysql+pymysql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}?charset=utf8mb4",
)

engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,
    pool_recycle=3600,
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def insert_data_with_commit(db_session, model_instance):
    """Explicit transaction commit guard according to pendukung-v2.md Section 4."""
    try:
        db_session.add(model_instance)
        db_session.commit()
        db_session.refresh(model_instance)
        return True, "Berhasil menyimpan data."
    except Exception as e:
        db_session.rollback()
        return False, f"Gagal menyimpan data: {str(e)}"


if __name__ == "__main__":
    from sqlalchemy import text

    with engine.connect() as conn:
        val = conn.execute(text("SELECT DATABASE()")).scalar()
        assert val == DB_NAME, f"DB mismatch: {val} != {DB_NAME}"
        print(f"Koneksi sukses: {val}")


