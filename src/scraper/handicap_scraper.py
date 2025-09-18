"""Scrape handicap list page into structured data.

Parses the first substantial table found on the handicap list page. The
output is a list of dicts keyed by normalized header names.
"""
from __future__ import annotations

from typing import List, Dict, Set
import unicodedata

import requests
from bs4 import BeautifulSoup

from src.config.settings import settings


def _slugify(text: str) -> str:
   text = unicodedata.normalize('NFKD', text).encode('ascii', 'ignore').decode('ascii')
   text = text.strip().lower()
   text = text.replace('#', 'number')
   out = []
   for ch in text:
      if ch.isalnum():
         out.append(ch)
      else:
         out.append('_')
   return '_'.join([p for p in ''.join(out).split('_') if p])


def fetch_handicap_page(session: requests.Session) -> str:
   resp = session.get(settings.handicap_url, timeout=settings.request_timeout, headers={"User-Agent": settings.user_agent})
   resp.raise_for_status()
   return resp.text


def parse_handicaps(html: str) -> List[Dict[str, str]]:
   """Parse all tables on page and append rows.

   Produces a unified set of headers (union of all headers encountered). Missing
   values in a particular table are filled with empty strings. Adds implicit
   'table_index' column to identify source table order.
   """
   soup = BeautifulSoup(html, 'html.parser')
   tables = soup.find_all('table')
   if not tables:
      return []

   # First pass: collect headers union per table
   table_headers: List[List[str]] = []
   header_union: List[str] = []
   seen: Set[str] = set()
   for t in tables:
      rows = t.find_all('tr')
      if not rows:
         table_headers.append([])
         continue
      header_cells = None
      for r in rows:
         ths = r.find_all('th')
         if ths:
            header_cells = ths
            break
      if header_cells is None:
         header_cells = rows[0].find_all(['td', 'th'])
      headers = [_slugify(h.get_text(strip=True)) or f"col_{i}" for i, h in enumerate(header_cells)]
      table_headers.append(headers)
      for h in headers:
         if h not in seen:
            seen.add(h)
            header_union.append(h)
   # Add table_index as first column if not present
   if 'table_index' not in header_union:
      header_union.insert(0, 'table_index')

   # Second pass: harvest rows
   results: List[Dict[str, str]] = []
   for idx, t in enumerate(tables):
      headers = table_headers[idx]
      rows = t.find_all('tr')
      # locate start row (after header row if th present)
      start_index = 0
      for i, r in enumerate(rows):
         if r.find_all('th'):
            start_index = i + 1
            break
      for r in rows[start_index:]:
         cells = r.find_all('td')
         if not cells:
            continue
         values = [c.get_text(' ', strip=True) for c in cells]
         if len(values) < len(headers):
            values.extend([''] * (len(headers) - len(values)))
         elif len(values) > len(headers):
            values = values[: len(headers)]
         row_dict = {h: v for h, v in zip(headers, values)}
         row_dict.setdefault('table_index', str(idx))
         # ensure all union headers exist
         for h in header_union:
            row_dict.setdefault(h, '')
         results.append(row_dict)
   return results


def get_handicaps(session: requests.Session) -> List[Dict[str, str]]:
   html = fetch_handicap_page(session)
   return parse_handicaps(html)

__all__ = ["get_handicaps", "parse_handicaps", "fetch_handicap_page"]