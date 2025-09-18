"""CLI entry point for handicap scraper."""
from __future__ import annotations

import argparse
from datetime import datetime
from pathlib import Path
import sys
import json

import requests

from src.config.settings import settings
from src.auth.login import login, LoginError
from src.scraper.handicap_scraper import get_handicaps
from src.exporters.csv_exporter import (
	export_to_csv,
	clean_rows,
	standardize_to_name_handicap,
	normalize_name,
	filter_rows_by_allowed_names,
	    missing_allowed_names,
)


def build_parser() -> argparse.ArgumentParser:
	p = argparse.ArgumentParser(description="Download Burhill handicap list to CSV")
	p.add_argument("--output", "-o", help="Output CSV path", default=f"handicaps_{datetime.now():%Y%m%d}.csv")
	p.add_argument("--username", help="Override username (else env)")
	p.add_argument("--password", help="Override password (else env)")
	p.add_argument("--json", action="store_true", help="Also print JSON to stdout")
	p.add_argument("--debug", action="store_true", help="Verbose errors")
	p.add_argument("--gdrive", action="store_true", help="Upload CSV to Google Drive (service account)")
	p.add_argument("--gdrive-folder", help="Google Drive folder ID to upload into")
	p.add_argument("--gdrive-creds", help="Path to service account credentials JSON (else GOOGLE_APPLICATION_CREDENTIALS)")
	return p


def main(argv: list[str] | None = None) -> int:
	parser = build_parser()
	args = parser.parse_args(argv)

	session = requests.Session()
	try:
		login(session, username=args.username, password=args.password)
	except LoginError as e:
		print(f"Login failed: {e}", file=sys.stderr)
		return 1
	except Exception as e:  # pragma: no cover
		if args.debug:
			raise
		print(f"Unexpected error during login: {e}", file=sys.stderr)
		return 1

	try:
		rows = get_handicaps(session)
	except Exception as e:
		if args.debug:
			raise
		print(f"Failed to fetch handicaps: {e}", file=sys.stderr)
		return 2

	if not rows:
		print("No handicap data found.", file=sys.stderr)
	else:
		# Remove internal column then dedupe & sort
		prepped = [
			{k: v for k, v in r.items() if k != 'table_index'}
			for r in rows
		]
		# Choose a default sort key preference
		sort_key = None
		for candidate in ("member_number", "member", "name"):
			if prepped and candidate in prepped[0]:
				sort_key = candidate
				break
		processed = clean_rows(prepped, sort_key=sort_key)
		standard = standardize_to_name_handicap(processed)
		# After standardization, dedupe again on final schema
		standard = clean_rows(standard, sort_key="name")

		# Load allowed player names from player_names.txt if present
		allowed_file = Path("player_names.txt")
		allowed_set = set()
		if allowed_file.exists():
			try:
				for line in allowed_file.read_text(encoding="utf-8").splitlines():
					line = line.strip()
					if not line:
						continue
					allowed_set.add(normalize_name(line))
			except Exception as e:  # pragma: no cover
				if args.debug:
					raise
				print(f"Failed to load allowed names: {e}", file=sys.stderr)

		original_allowed_order: list[str] = []
		if allowed_set:
			# Keep original order list for missing reporting
			try:
				original_allowed_order = [l.strip() for l in allowed_file.read_text(encoding="utf-8").splitlines() if l.strip()]
			except Exception:  # pragma: no cover
				original_allowed_order = []
			filtered_rows, _ = filter_rows_by_allowed_names(standard, allowed_set)
			standard = filtered_rows
			missing = missing_allowed_names(original_allowed_order, standard)
			if missing:
				print("Names not found (no handicap data):")
				for m in missing:
					print(f"  {m}")
		else:
			print("Warning: player_names.txt not found or empty; no name filtering or missing-name reporting applied.")
		export_to_csv(standard, args.output, headers=["name", "handicap"])
		print(f"Saved {len(standard)} rows to {args.output}")
		if args.gdrive:
			try:
				from src.exporters.drive_uploader import upload_file
				file_id = upload_file(args.output, folder_id=args.gdrive_folder, credentials_path=args.gdrive_creds)
				print(f"Uploaded to Google Drive file id: {file_id}")
			except Exception as e:  # pragma: no cover
				if args.debug:
					raise
				print(f"Drive upload failed: {e}", file=sys.stderr)

	if args.json:
		print(json.dumps(rows, indent=2))
	return 0


if __name__ == "__main__":  # pragma: no cover
	raise SystemExit(main())