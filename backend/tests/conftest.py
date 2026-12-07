import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


@pytest.fixture(scope="session")
def client():
    from app import create_app

    app = create_app()
    app.testing = True
    return app.test_client()
