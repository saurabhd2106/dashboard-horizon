"""Minimal, idempotent client for the Superset REST API.

Handles JWT login + CSRF, generic CRUD, and find-or-create / update-by-name
helpers for the resources we provision (database, dataset, chart, dashboard).
"""

from __future__ import annotations

import time
from typing import Any, Dict, List, Optional

import requests


class SupersetError(RuntimeError):
    pass


class SupersetClient:
    def __init__(self, base_url: str, username: str, password: str, timeout: int = 60):
        self.base_url = base_url.rstrip("/")
        self.username = username
        self.password = password
        self.timeout = timeout
        self.session = requests.Session()

    # --- connection / auth ---------------------------------------------------
    def wait_until_ready(self, attempts: int = 60, delay: float = 5.0) -> None:
        url = f"{self.base_url}/health"
        for i in range(attempts):
            try:
                r = self.session.get(url, timeout=self.timeout)
                if r.ok:
                    print(f"[api] Superset is healthy ({url})")
                    return
            except requests.RequestException:
                pass
            print(f"[api] waiting for Superset... ({i + 1}/{attempts})")
            time.sleep(delay)
        raise SupersetError(f"Superset not reachable at {url}")

    def login(self) -> None:
        r = self.session.post(
            f"{self.base_url}/api/v1/security/login",
            json={
                "username": self.username,
                "password": self.password,
                "provider": "db",
                "refresh": True,
            },
            timeout=self.timeout,
        )
        if not r.ok:
            raise SupersetError(f"Login failed: {r.status_code} {r.text}")
        token = r.json()["access_token"]
        self.session.headers.update({"Authorization": f"Bearer {token}"})

        # CSRF token (required for POST/PUT/DELETE). Keep cookies from this call.
        csrf = self.session.get(
            f"{self.base_url}/api/v1/security/csrf_token/",
            timeout=self.timeout,
        )
        if csrf.ok:
            self.session.headers.update(
                {
                    "X-CSRFToken": csrf.json()["result"],
                    "Referer": self.base_url,
                }
            )
        print("[api] authenticated")

    # --- low-level -----------------------------------------------------------
    def _url(self, path: str) -> str:
        return f"{self.base_url}/api/v1/{path.lstrip('/')}"

    def get(self, path: str, params: Optional[dict] = None) -> dict:
        r = self.session.get(self._url(path), params=params, timeout=self.timeout)
        if not r.ok:
            raise SupersetError(f"GET {path} -> {r.status_code} {r.text}")
        return r.json()

    def post(self, path: str, payload: dict) -> dict:
        r = self.session.post(self._url(path), json=payload, timeout=self.timeout)
        if not r.ok:
            raise SupersetError(f"POST {path} -> {r.status_code} {r.text}")
        return r.json()

    def put(self, path: str, payload: dict) -> dict:
        r = self.session.put(self._url(path), json=payload, timeout=self.timeout)
        if not r.ok:
            raise SupersetError(f"PUT {path} -> {r.status_code} {r.text}")
        return r.json()

    def list_all(self, resource: str, page_size: int = 100) -> List[Dict[str, Any]]:
        out: List[Dict[str, Any]] = []
        page = 0
        while True:
            q = f"(page:{page},page_size:{page_size})"
            data = self.get(resource, params={"q": q})
            result = data.get("result", [])
            for i, item in enumerate(result):
                # The list ids array lines up with result ordering.
                if "id" not in item and "ids" in data:
                    item = {**item, "id": data["ids"][i]}
                out.append(item)
            if len(result) < page_size:
                break
            page += 1
        return out

    def find_by(self, resource: str, field: str, value: Any) -> Optional[Dict[str, Any]]:
        for item in self.list_all(resource):
            if item.get(field) == value:
                return item
        return None

    # --- database ------------------------------------------------------------
    def upsert_database(self, name: str, sqlalchemy_uri: str) -> int:
        existing = self.find_by("database/", "database_name", name)
        payload = {
            "database_name": name,
            "sqlalchemy_uri": sqlalchemy_uri,
            "expose_in_sqllab": True,
            "allow_ctas": False,
            "allow_cvas": False,
            "allow_dml": False,
        }
        if existing:
            self.put(f"database/{existing['id']}", payload)
            print(f"[api] database '{name}' updated (id={existing['id']})")
            return existing["id"]
        res = self.post("database/", payload)
        print(f"[api] database '{name}' created (id={res['id']})")
        return res["id"]

    # --- dataset -------------------------------------------------------------
    def upsert_dataset(self, database_id: int, table_name: str, schema: str = "public") -> int:
        existing = self.find_by("dataset/", "table_name", table_name)
        if existing:
            ds_id = existing["id"]
            print(f"[api] dataset '{table_name}' exists (id={ds_id})")
        else:
            res = self.post(
                "dataset/",
                {"database": database_id, "schema": schema, "table_name": table_name},
            )
            ds_id = res["id"]
            print(f"[api] dataset '{table_name}' created (id={ds_id})")
        # Refresh columns/metrics from the source so new view columns appear.
        try:
            self.put(f"dataset/{ds_id}/refresh", {})
        except SupersetError:
            pass
        return ds_id

    # --- chart ---------------------------------------------------------------
    def upsert_chart(self, payload: dict) -> int:
        name = payload["slice_name"]
        existing = self.find_by("chart/", "slice_name", name)
        if existing:
            self.put(f"chart/{existing['id']}", payload)
            print(f"[api]   chart '{name}' updated (id={existing['id']})")
            return existing["id"]
        res = self.post("chart/", payload)
        print(f"[api]   chart '{name}' created (id={res['id']})")
        return res["id"]

    # --- dashboard -----------------------------------------------------------
    def upsert_dashboard(self, payload: dict) -> int:
        title = payload["dashboard_title"]
        existing = self.find_by("dashboard/", "dashboard_title", title)
        if existing:
            self.put(f"dashboard/{existing['id']}", payload)
            print(f"[api] dashboard '{title}' updated (id={existing['id']})")
            return existing["id"]
        res = self.post("dashboard/", payload)
        print(f"[api] dashboard '{title}' created (id={res['id']})")
        return res["id"]
