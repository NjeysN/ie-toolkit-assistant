"""Client for the IE Toolkit API (the C# library that does all the calculations)."""
import os

import httpx


class SolverError(Exception):
    """The solver rejected the input; the message explains why."""


class SolverClient:
    def __init__(self, base_url: str | None = None, timeout: float = 90.0, transport: httpx.BaseTransport | None = None):
        # A long timeout because a free host may need up to a minute to wake up.
        self._http = httpx.Client(base_url=base_url or os.environ.get("SOLVER_URL", "http://localhost:8080"),
                                  timeout=timeout, transport=transport)

    def solve(self, endpoint: str, payload: dict) -> dict:
        response = self._http.post(endpoint, json=payload)
        if response.status_code == 400:
            raise SolverError(response.json().get("error", "Invalid input."))
        response.raise_for_status()
        return response.json()

    def health(self) -> bool:
        try:
            return self._http.get("/health").status_code == 200
        except httpx.HTTPError:
            return False
