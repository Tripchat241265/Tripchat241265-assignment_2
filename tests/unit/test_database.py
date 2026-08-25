"""Unit test for the real (non-overridden) get_db() dependency itself --
every other test overrides it via app.dependency_overrides, so it's
otherwise never exercised."""

import pytest

from src.database import get_db


@pytest.mark.unit
def test_get_db_yields_a_working_session_and_closes_it():
    from sqlalchemy import text

    gen = get_db()
    db = next(gen)

    assert db.execute(text("SELECT 1")).scalar() == 1

    # Exhausting the generator runs its `finally: db.close()`. A closed
    # SQLAlchemy Session is still usable (close() just ends the
    # transaction/releases the connection, it doesn't invalidate the
    # object), so the meaningful assertion is that closing raises nothing
    # -- not that the session becomes unusable.
    with pytest.raises(StopIteration):
        next(gen)
