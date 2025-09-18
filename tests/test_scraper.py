from pathlib import Path
import csv

from src.scraper.handicap_scraper import parse_handicaps
from src.exporters.csv_exporter import (
   export_to_csv,
   clean_rows,
   standardize_to_name_handicap,
   filter_rows_by_allowed_names,
   normalize_name,
   missing_allowed_names,
)


def load_fixture(name: str):
   fixture_path = Path(__file__).parent / "fixtures" / name
   return fixture_path.read_text(encoding='utf-8')


def test_parse_handicaps_basic():
   html = load_fixture("sample_handicap.html")
   rows = parse_handicaps(html)
   assert len(rows) == 2
   # header slugification
   assert {"member_number", "name", "exact_hcp", "playing_hcp", "table_index"}.issubset(rows[0].keys())
   assert rows[0]["member_number"] == "1001"
   assert rows[1]["playing_hcp"] == "5"


def test_export_to_csv(tmp_path):
   html = load_fixture("sample_handicap.html")
   rows = parse_handicaps(html)
   out = tmp_path / "out.csv"
   export_to_csv(rows, out)
   assert out.exists()
   with out.open() as f:
      reader = csv.DictReader(f)
      loaded = list(reader)
   assert len(loaded) == 2
   assert loaded[0]["member_number"] == "1001"


def test_export_skips_empty(tmp_path):
   rows = [
      {"a": "1", "b": ""},
      {"a": " ", "b": "   "},  # should be skipped
      {"a": "2", "b": "3"},
   ]
   out = tmp_path / "skip.csv"
   export_to_csv(rows, out, headers=["a", "b"], skip_empty_rows=True)
   with out.open() as f:
      reader = csv.DictReader(f)
      loaded = list(reader)
   assert len(loaded) == 2
   assert [r["a"] for r in loaded] == ["1", "2"]


def test_parse_multiple_tables():
   html = load_fixture("multi_table.html")
   rows = parse_handicaps(html)
   # 4 data rows expected (2 from each table)
   assert len(rows) == 4
   # Union headers should include exact_hcp and playing_hcp plus table_index
   keys = set(rows[0].keys())
   assert {"member_number", "name", "table_index"}.issubset(keys)
   # At least one row should have playing_hcp populated and exact_hcp empty (second table)
   playing_rows = [r for r in rows if r.get("playing_hcp")] 
   assert any(r.get("exact_hcp") == "" for r in playing_rows)
   # Table indices present (0 and 1)
   assert set(r["table_index"] for r in rows) == {"0", "1"}


def test_csv_no_table_index(tmp_path):
   html = load_fixture("multi_table.html")
   rows = parse_handicaps(html)
   # mimic main's cleaning (without calling main directly)
   cleaned = [{k: v for k, v in r.items() if k != 'table_index'} for r in rows]
   out = tmp_path / "multi.csv"
   export_to_csv(cleaned, out)
   with out.open() as f:
      header_line = f.readline().strip().split(',')
   assert 'table_index' not in header_line


def test_clean_rows_dedupe_and_sort():
   rows = [
      {"member_number": "1002", "name": "B"},
      {"member_number": "1001", "name": "A"},
      {"member_number": "1001", "name": "A"},  # duplicate
      {"member_number": "1003", "name": "C"},
   ]
   cleaned = clean_rows(rows, sort_key="member_number")
   assert [r["member_number"] for r in cleaned] == ["1001", "1002", "1003"]
   assert len(cleaned) == 3


def test_export_skips_duplicate_header(tmp_path):
   rows = [
      {"member_number": "member_number", "name": "name"},  # duplicate header row should be skipped
      {"member_number": "1001", "name": "Alice"},
      {"member_number": "1002", "name": "Bob"},
   ]
   out = tmp_path / "dup_header.csv"
   export_to_csv(rows, out)
   lines = out.read_text(encoding='utf-8').strip().splitlines()
   assert len(lines) == 3  # 1 header + 2 data rows
   assert lines[0].startswith("member_number")


def test_export_skips_variant_header(tmp_path):
   rows = [
      {"player": "player", "handicap_index": "handicap_index"},
      {"player": "Player", "handicap_index": "Handicap Index"},  # variant should be treated as duplicate header
      {"player": "Alice", "handicap_index": "5.4"},
   ]
   out = tmp_path / "variant_header.csv"
   export_to_csv(rows, out)
   lines = out.read_text(encoding='utf-8').strip().splitlines()
   # Should have 1 header + 1 data line
   assert len(lines) == 2
   assert lines[1].startswith("Alice")


def test_name_whitespace_normalization(tmp_path):
   rows = [
      {"member_number": "1001", "name": "John  Smith"},
      {"member_number": "1002", "name": "Jane   Doe"},
   ]
   # clean_rows will handle normalization; keep ordering
   from src.exporters.csv_exporter import clean_rows
   cleaned = clean_rows(rows, sort_key="member_number")
   assert cleaned[0]["name"] == "John Smith"
   assert cleaned[1]["name"] == "Jane Doe"


def test_standardize_name_handicap_and_strip_chars():
   rows = [
      {"name": "Jean-Pierre O'Connor", "exact_hcp": "4.5"},
      {"player": "Ana–Maria  D'Angelo", "handicap_index": "6.2"},  # en dash & apostrophe
   ]
   std = standardize_to_name_handicap(rows)
   assert std[0]["name"] == "Jean Pierre O Connor"
   assert std[0]["handicap"] == "4.5"
   assert std[1]["name"] == "Ana Maria D Angelo"
   assert std[1]["handicap"] == "6.2"


def test_filter_rows_by_allowed_names():
   rows = [
      {"name": "Alice Smith", "handicap": "5"},
      {"name": "Bob  O'Connor", "handicap": "10"},
      {"name": "Charlie", "handicap": "7"},
   ]
   # Allowed only Alice Smith and Bob O Connor after normalization
   allowed = {normalize_name("Alice Smith"), normalize_name("Bob O'Connor")}
   kept, skipped = filter_rows_by_allowed_names(rows, allowed)
   assert [r["name"] for r in kept] == ["Alice Smith", "Bob O Connor"]
   assert "Charlie" in skipped


def test_missing_allowed_names():
   rows = [
      {"name": "Alice Smith", "handicap": "5"},
      {"name": "Bob O Connor", "handicap": "10"},
   ]
   allowed_original = ["Alice Smith", "Bob O'Connor", "Charlie Brown"]
   missing = missing_allowed_names(allowed_original, rows)
   # Bob O'Connor appears after normalization as Bob O Connor so it's present; Charlie Brown missing
   assert missing == ["Charlie Brown"]