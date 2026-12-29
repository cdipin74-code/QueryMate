import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from querymate.database import create_database


@pytest.fixture(scope="session")
def db(tmp_path_factory):
    return create_database(tmp_path_factory.mktemp("db") / "store.db")
