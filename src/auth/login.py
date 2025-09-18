"""Login utilities for Burhill members site.

The login form HTML provided does not expose full form details here, so
field names are guessed (common pattern: 'username' / 'password'). Adjust
`USERNAME_FIELD` / `PASSWORD_FIELD` if necessary after inspecting live form.
Hidden CSRF tokens (if any) are auto-detected and included.
"""
from __future__ import annotations

import re
from typing import Dict

import requests
from bs4 import BeautifulSoup

from src.config.settings import settings

USERNAME_FIELD = "memberid"  # adjust if site uses different name e.g. 'login'
PASSWORD_FIELD = "pin"  # adjust if site uses different name


class LoginError(RuntimeError):
   pass


def _extract_hidden_fields(soup: BeautifulSoup) -> Dict[str, str]:
   data: Dict[str, str] = {}
   for inp in soup.select("form input[type='hidden']"):
      name = inp.get("name")
      if not name:
         continue
      value = inp.get("value", "")
      data[name] = value
   return data


def login(session: requests.Session, username: str | None = None, password: str | None = None) -> None:
   """Perform login, mutating the provided session.

   Raises LoginError on failure.
   """
   username = username or settings.username
   password = password or settings.password

   headers = {
      "User-Agent": settings.user_agent,
      "Referer": settings.login_url,
   }
   # Fetch login page to obtain cookies & hidden fields
   resp = session.get(settings.login_url, timeout=settings.request_timeout, headers=headers)
   if resp.status_code != 200:
      raise LoginError(f"Failed to load login page (status {resp.status_code})")

   soup = BeautifulSoup(resp.text, "html.parser")
   form = soup.find("form")
   if not form:
      raise LoginError("Login form not found in page HTML")

   action = form.get("action") or settings.login_url
   if not re.match(r'^https?://', action):  # handle relative
      if action.startswith('/'):
         action = settings.base_url.rstrip('/') + action
      else:
         action = settings.login_url.rstrip('/') + '/' + action

   payload = _extract_hidden_fields(soup)
   payload[USERNAME_FIELD] = username
   payload[PASSWORD_FIELD] = password

   post_resp = session.post(action, data=payload, headers=headers, timeout=settings.request_timeout)
   if post_resp.status_code != 200:
      raise LoginError(f"Login POST failed (status {post_resp.status_code})")

   # Heuristic: if login form still present, assume failure
   if USERNAME_FIELD in post_resp.text and PASSWORD_FIELD in post_resp.text:
      raise LoginError("Login appears to have failed (form still present)")

__all__ = ["login", "LoginError"]