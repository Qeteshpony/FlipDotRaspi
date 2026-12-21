"""
Access to the Furvester game leaderboard API and the Bloop statistics endpoint.

Run as a script, this is the worker process started by FurvesterClient: it fetches the data periodically and
writes one line of JSON per update to stdout. Error messages go to stderr.
"""

import json
import os
import sys
import time
from typing import Any

import requests


class FurvesterApi:
    LEADERBOARD_URL = "https://apis.furvester.org/game/leaderboard"
    STATISTICS_URL = "https://bloop.furvester.org/statistics"

    def __init__(self, timeout: float = 10) -> None:
        self.timeout = timeout
        self.session = requests.Session()
        self.session.headers["User-Agent"] = f"flipdot-display/1.0 (by Qetesh); {self.session.headers['User-Agent']}"

    def _get_json(self, url: str, params: dict[str, Any] | None = None) -> Any:
        response = self.session.get(url, params=params, timeout=self.timeout)
        response.raise_for_status()
        return response.json()

    def get_leaderboard(self) -> list[dict[str, Any]]:
        """Return [{"rank", "name", "points"}, ...], best first. API maximum: 100 entries."""
        response = self._get_json(self.LEADERBOARD_URL, {"page[size]": 100})
        nicknames = {item["id"]: item["attributes"]["nickname"] for item in response.get("included", [])}
        return [
            {"rank": rank, "name": nicknames.get(player["id"]), "points": player["attributes"]["points"]}
            for rank, player in enumerate(response["data"], start=1)
        ]

    def get_leaders(self) -> list[dict[str, Any]]:
        """Return {"name", "points"} for the first three ranks. Missing names and unoccupied ranks become "Nobody"."""
        leaders = [
            {"name": str(player["name"] or "Nobody"), "points": player["points"]}
            for player in self.get_leaderboard()[:3]
        ]
        while len(leaders) < 3:
            leaders.append({"name": "Nobody", "points": 0})
        return leaders

    def get_statistics(self) -> dict[str, Any]:
        """Return the Bloop statistics as dict (createdAt, clients, global)."""
        return self._get_json(self.STATISTICS_URL)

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
        for key, fetch in (("leaders", self.get_leaders), ("boops", self.get_boops)):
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
    api = FurvesterApi()
    while True:
        print(json.dumps(api.get_update()), flush=True)
        time.sleep(30)
