"""CSV export utilities."""
from __future__ import annotations

from typing import Sequence, Mapping, List, Dict, Iterable
import csv
import re
from pathlib import Path


def _normalize_name(raw: str) -> str:
   if not raw:
      return ""
   # Replace special punctuation (apostrophes, dashes, non-word) with space then collapse
   # Keep letters, numbers and spaces.
   tmp = re.sub(r"[\-'`]+", " ", raw)
   tmp = re.sub(r"[^A-Za-z0-9 ]+", " ", tmp)
   tmp = re.sub(r"\s+", " ", tmp).strip()
   return tmp

def normalize_name(raw: str) -> str:
   """Public wrapper for name normalization used for filtering and tests."""
   return _normalize_name(raw)


def clean_rows(rows: Iterable[Mapping[str, str]], sort_key: str | None = None) -> List[Dict[str, str]]:
   """Return a list of rows with duplicates removed and optionally sorted.

   Duplicates are identified by the full tuple of values (all keys) after converting
   to a stable ordered representation of keys from first row.
   """
   rows = list(rows)
   if not rows:
      return []
   # Determine key order from first row
   key_order = list(rows[0].keys())
   seen = set()
   unique: List[Dict[str, str]] = []
   for r in rows:
      signature = tuple(r.get(k, "") for k in key_order)
      if signature in seen:
         continue
      seen.add(signature)
      # Ensure row only has keys in key_order (drop extras if any)
      cleaned_row = {k: r.get(k, "") for k in key_order}
      # Normalize whitespace in common name fields
      for name_key in ("name", "player", "player_name"):
         if name_key in cleaned_row and cleaned_row[name_key]:
            cleaned_row[name_key] = _normalize_name(str(cleaned_row[name_key]))
      unique.append(cleaned_row)
   if sort_key and sort_key in key_order:
      unique.sort(key=lambda x: (x.get(sort_key) or ""))
   return unique


def export_to_csv(
   rows: Sequence[Mapping[str, str]],
   path: str | Path,
   headers: Sequence[str] | None = None,
   skip_empty_rows: bool = True,
) -> Path:
   path = Path(path)
   path.parent.mkdir(parents=True, exist_ok=True)
   if not rows and not headers:
      raise ValueError("Cannot export empty dataset without explicit headers")
   if headers is None:
      # union of keys preserving order from first row
      first = rows[0]
      headers = list(first.keys())
   with path.open('w', newline='', encoding='utf-8') as f:
      writer = csv.DictWriter(f, fieldnames=list(headers))
      writer.writeheader()
      def _norm(s: str) -> str:
         s = s.strip().lower()
         s = s.replace('_', ' ')
         s = re.sub(r'\s+', ' ', s)
         return s
      normalized_header_values = [_norm(h) for h in headers]
      for r in rows:
         if skip_empty_rows:
            if all((str(r.get(k, "")).strip() == "" for k in headers)):
               continue
         # Skip if row replicates header text (case/underscore/space insensitive)
         row_norm = [_norm(str(r.get(h, ""))) for h in headers]
         header_duplicate = row_norm == normalized_header_values
         if header_duplicate:
            continue
         writer.writerow({k: r.get(k, "") for k in headers})
   return path

def standardize_to_name_handicap(rows: Sequence[Mapping[str, str]]) -> List[Dict[str, str]]:
   """Map arbitrary parsed rows to fixed schema: name, handicap.

   Handicap preference order: exact_hcp, handicap_index, playing_hcp, handicap, hcp.
   Name preference order: name, player, player_name, member, member_name.
   """
   name_keys = ["name", "player", "player_name", "member", "member_name"]
   hcp_keys = ["exact_hcp", "handicap_index", "playing_hcp", "handicap", "hcp"]
   out: List[Dict[str, str]] = []
   for r in rows:
      # name
      name_val = ""
      for k in name_keys:
         if k in r and r[k]:
            name_val = str(r[k])
            break
      name_val = _normalize_name(name_val)
      # handicap
      hcp_val = ""
      for k in hcp_keys:
         if k in r and r[k]:
            hcp_val = str(r[k]).strip()
            break
      out.append({"name": name_val, "handicap": hcp_val})
   return out

def filter_rows_by_allowed_names(rows: Sequence[Mapping[str, str]], allowed_names: set[str]) -> tuple[List[Dict[str, str]], List[str]]:
   """Filter standardized rows (expecting 'name' field) by allowed names.

   allowed_names should already contain normalized names. Returns (kept_rows, skipped_original_names).
   """
   kept: List[Dict[str, str]] = []
   skipped: List[str] = []
   for r in rows:
      name = normalize_name(r.get("name", ""))
      if not name:
         skipped.append(r.get("name", ""))
         continue
      if name in allowed_names:
         kept.append({**r, "name": name})
      else:
         skipped.append(r.get("name", ""))
   return kept, skipped

def missing_allowed_names(all_allowed_original: Sequence[str], rows: Sequence[Mapping[str, str]]) -> List[str]:
   """Return list of allowed names (original form) that are not present in rows.

   all_allowed_original: original names as read from file (not normalized) to preserve display form.
   rows: standardized rows containing normalized 'name'.
   Comparison is done using normalized forms of both.
   """
   present = {normalize_name(r.get("name", "")) for r in rows}
   missing: List[str] = []
   for original in all_allowed_original:
      if normalize_name(original) not in present:
         missing.append(original)
   return missing

__all__ = [
   "export_to_csv",
   "clean_rows",
   "standardize_to_name_handicap",
   "normalize_name",
   "filter_rows_by_allowed_names",
   "missing_allowed_names",
]