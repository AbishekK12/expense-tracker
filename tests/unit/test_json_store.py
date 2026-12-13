"""Unit tests for legacy JSON-list persistence in backend/src/json_store.py."""

import pytest

from backend.src.json_store import load_records, save_records


def test_json_store_round_trip(tmp_path) -> None:
    target = tmp_path / "categories.json"
    records = [{"id": "cat-1", "name": "Food", "kind": "expense", "color": "#123456"}]
    save_records(records, target)
    assert load_records(target) == records


def test_json_store_missing_and_invalid(tmp_path) -> None:
    assert load_records(tmp_path / "missing.json") == []

    bad = tmp_path / "bad.json"
    bad.write_text("{broken", encoding="utf-8")
    with pytest.raises(ValueError, match="Could not read JSON"):
        load_records(bad)

    non_list = tmp_path / "non_list.json"
    non_list.write_text('{"a": 1}', encoding="utf-8")
    with pytest.raises(ValueError, match="must contain a JSON list"):
        load_records(non_list)
