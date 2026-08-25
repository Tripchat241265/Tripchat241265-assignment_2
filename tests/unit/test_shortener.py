"""Unit tests for src/shortener.py. REQ-SHORT-002/003/022."""

import re

import pytest

from src.errors import CodeGenerationExhaustedError
from src.models import ShortUrl
from src.shortener import generate_unique_code

_CODE_PATTERN = re.compile(r"^[A-Za-z0-9]{6,8}$")


@pytest.mark.unit
def test_generated_code_matches_required_format(db_session):
    code = generate_unique_code(db_session)
    assert _CODE_PATTERN.match(code), f"{code!r} does not match ^[A-Za-z0-9]{{6,8}}$"


@pytest.mark.unit
def test_generated_codes_are_not_sequential(db_session):
    # REQ-SHORT-022: CSPRNG, not a predictable/incrementing sequence.
    codes = {generate_unique_code(db_session) for _ in range(20)}
    assert len(codes) == 20, "expected 20 distinct codes from 20 generations"


@pytest.mark.unit
@pytest.mark.edge_case
def test_retries_on_collision(db_session, monkeypatch):
    # Validates: REQ-SHORT-003 -- force the first candidate to collide with
    # an existing row, then confirm generation succeeds via a retry.
    db_session.add(
        ShortUrl(
            short_code="AAAAAA",
            original_url="https://example.com/taken",
            normalized_url="https://example.com/taken",
        )
    )
    db_session.commit()

    calls = iter(["AAAAAA", "BBBBBB"])
    monkeypatch.setattr("src.shortener._random_code", lambda length: next(calls))

    code = generate_unique_code(db_session)
    assert code == "BBBBBB"


@pytest.mark.unit
@pytest.mark.edge_case
def test_raises_after_max_retries_exhausted(db_session, monkeypatch):
    # Validates: REQ-SHORT-003 -- every candidate collides, generation must
    # give up rather than looping forever or silently returning a duplicate.
    db_session.add(
        ShortUrl(
            short_code="AAAAAA",
            original_url="https://example.com/taken",
            normalized_url="https://example.com/taken",
        )
    )
    db_session.commit()

    monkeypatch.setattr("src.shortener._random_code", lambda length: "AAAAAA")

    with pytest.raises(CodeGenerationExhaustedError):
        generate_unique_code(db_session)
