"""Load the sample tickets into a running service, with classification (FR-10.2).

Usage: uv run python demo/seed.py [--check] [URL]
  --check   only tell, by the exit code, whether the service is up
  URL       default http://127.0.0.1:8000
"""

import sys
from pathlib import Path

import httpx

DEFAULT_URL = "http://127.0.0.1:8000"
FIXTURES = Path(__file__).parents[1] / "tests" / "fixtures"
# The UI shows the newest first, so the file imported last is on top.
SAMPLES = ("sample_tickets.xml", "sample_tickets.json", "sample_tickets.csv")


class SeedError(Exception):
    """The sample tickets could not be loaded completely."""


def connect(url: str) -> httpx.Client:
    # trust_env=False: a proxy of the environment must not come between.
    return httpx.Client(base_url=url, timeout=30, trust_env=False)


def seed(client: httpx.Client) -> int:
    """Import every sample file; return the number of tickets."""
    loaded = 0
    for name in SAMPLES:
        response = client.post(
            "/tickets/import",
            params={"auto_classify": "true"},
            files={"file": (name, (FIXTURES / name).read_bytes())},
        )
        if response.status_code != 200 or response.json()["failed"]:
            raise SeedError(f"{name}: {response.status_code} {response.text}")
        count = response.json()["successful"]
        print(f"{name}: {count} tickets")
        loaded += count
    return loaded


def is_up(client: httpx.Client) -> bool:
    # A service that accepts the connection but never answers must not stop the caller.
    response = client.get("/health", timeout=1)
    return response.status_code == 200


def main(arguments: list[str]) -> int:
    check_only = arguments[:1] == ["--check"]
    url = (arguments[1:] if check_only else arguments) or [DEFAULT_URL]
    try:
        with connect(url[0]) as client:
            if check_only:
                return 0 if is_up(client) else 1
            print(f"Loaded {seed(client)} sample tickets into {url[0]}.")
            return 0
    except SeedError as error:
        print(f"The sample tickets were not loaded. {error}", file=sys.stderr)
    except (httpx.HTTPError, httpx.InvalidURL) as error:
        print(f"Cannot reach {url[0]} ({error}). Is the service running?", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
