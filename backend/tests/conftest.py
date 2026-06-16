import os
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

# Force settings to use SQLite for tests
os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["SQLITE_URL"] = "sqlite:///:memory:"

from app.database import Base, get_db
from app.main import app

# Create in-memory SQLite engine
engine = create_engine(
    "sqlite:///:memory:",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Override get_db dependency
def override_get_db():
    try:
        db = TestingSessionLocal()
        yield db
    finally:
        db.close()

app.dependency_overrides[get_db] = override_get_db

@pytest.fixture(scope="function")
def db():
    # Setup tables
    Base.metadata.create_all(bind=engine)
    db_session = TestingSessionLocal()
    yield db_session
    # Teardown
    db_session.close()
    Base.metadata.drop_all(bind=engine)

@pytest.fixture(scope="function")
def client(db):
    with TestClient(app) as c:
        yield c
