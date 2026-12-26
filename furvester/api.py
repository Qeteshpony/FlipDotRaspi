"""
Access to the Furvester game leaderboard API and the Bloop statistics endpoint.

Run as a module (python -m furvester.api), this is the worker process started by FurvesterClient: it fetches the
data periodically and writes one line of JSON per update to stdout. Error messages go to stderr.
"""

import json
import os
import sys
import time
from typing import Any

import requests

from .config import load_config


class FurvesterApi:
    def __init__(self, leaderboard_url: str, statistics_url: str, places: int, timeout: float = 10) -> None:
        """
        :param leaderboard_url:
        URL of the leaderboard API
        :param statistics_url:
        URL of the Bloop statistics
        :param places:
        Number of ranks to return. The leaderboard is not requested at all if this is 0
        :param timeout:
        Timeout for each request in seconds
        """
        self.leaderboard_url = leaderboard_url
        self.statistics_url = statistics_url
        self.places = places
        self.timeout = timeout
        self.session = requests.Session()
        self.session.headers["User-Agent"] = f"flipdot-display/1.0 (by Qetesh); {self.session.headers['User-Agent']}"

    def _get_json(self, url: str, params: dict[str, Any] | None = None) -> Any:
        response = self.session.get(url, params=params, timeout=self.timeout)
        response.raise_for_status()
        return response.json()

    def get_leaderboard(self) -> list[dict[str, Any]]:
        """Return [{"rank", "name", "points"}, ...], best first. API maximum: 100 entries."""
        response = self._get_json(self.leaderboard_url, {"page[size]": 100})
        nicknames = {item["id"]: item.get("attributes", {}).get("nickname") for item in response.get("included", [])}
        return [
            {"rank": rank, "name": nicknames.get(player["id"]), "points": player["attributes"]["points"]}
            for rank, player in enumerate(response["data"], start=1)
        ]

    def get_leaders(self) -> list[dict[str, Any]]:
        """Return {"name", "points"} for the first ranks, "Nobody" if the name is missing. Omits unoccupied ranks."""
        return [
            {"name": str(player["name"] or "Nobody"), "points": player["points"]}
            for player in self.get_leaderboard()[:self.places]
        ]

    def get_statistics(self) -> dict[str, Any]:
        """Return the Bloop statistics as dict (createdAt, clients, global)."""
        return self._get_json(self.statistics_url)

    def get_boops(self) -> dict[str, Any]:
        """Return the global statistics shown on the display."""
        stats = self.get_statistics()["global"]
        return {name: stats[name] for name in ("totalBloops", "bloopsLast24Hours", "bloopsLastHour")}

    def get_update(self) -> dict[str, Any]:
        """
        Fetch everything the display needs. Never raises, data that could not be fetched is left out.
        "online" is True if at least one server answered, even if the answer was not usable.
        """
        update = {"online": False}
        sources = {"boops": self.get_boops}
        if self.places:
            sources["leaders"] = self.get_leaders
        for key, fetch in sources.items():
            try:
                update[key] = fetch()
                update["online"] = True
            except (requests.ConnectionError, requests.Timeout) as e:
                print(f"Furvester API not reachable ({key}): {e!r}", file=sys.stderr)
            except Exception as e:
                update["online"] = True
                print(f"Furvester API error ({key}): {e!r}", file=sys.stderr)
        return update


if __name__ == "__main__":
    os.nice(10)  # the display process always goes first
    config = load_config()
    api = FurvesterApi(config["api"]["leaderboard_url"], config["api"]["statistics_url"],
                       config["pages"]["leaderboard_places"])
    while True:
        print(json.dumps(api.get_update()), flush=True)
        time.sleep(config["api"]["update_seconds"])
