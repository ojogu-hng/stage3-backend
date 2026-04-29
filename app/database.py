from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base
from sqlalchemy.pool import StaticPool
import os

# Use absolute path to existing profiles.db from stage2
DATABASE_URL = os.getenv(
    "DATABASE_URL", "sqlite:////home/ojogu/projects/hng/stage2/profiles.db"
)

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
    echo=False,
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    from app.models.profile import Profile
    from app.models.user import User
    from app.models.token import Token

    Base.metadata.create_all(bind=engine)
