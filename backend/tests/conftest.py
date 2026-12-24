import pytest

from app.db import Base, engine
from app.seed import seed


@pytest.fixture(scope="session", autouse=True)
def reset_database():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    seed()
