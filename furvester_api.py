"""Access to the Furvester game leaderboard API and the Bloop statistics endpoint."""

from typing import Any

import requests_cache


class FurvesterApi:
    LEADERBOARD_URL = "https://apis.furvester.org/game/leaderboard"
    STATISTICS_URL = "https://bloop.furvester.org/statistics"

    def __init__(self, timeout: float = 10) -> None:
        self.timeout = timeout
        # Every request goes to the server (refresh=True). The cache is only used if the server fails,
        # for responses up to expire_after + stale_if_error seconds old.
        self.session = requests_cache.CachedSession(
            backend="memory",
            expire_after=10,
            stale_if_error=3600)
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

    def get_leader(self, rank: int) -> dict[str, Any]:
        """Return {"name", "points"} for the given rank (1 = best), or name "Nobody" with 0 points if the rank is not occupied."""
        leaderboard = self.get_leaderboard()
        if not 1 <= rank <= len(leaderboard):
            return {"name": "Nobody", "points": 0}
        return {"name": leaderboard[rank - 1]["name"], "points": leaderboard[rank - 1]["points"]}

    def get_statistics(self) -> dict[str, Any]:
        """Return the Bloop statistics as dict (createdAt, clients, global)."""
        return self._get_json(self.STATISTICS_URL)

    def get_stats(self, stat: str) -> Any:
        """Return one global statistic: totalBloops, bloopsLastHour, bloopsLast24Hours or bloopsPerDay."""
        return self.get_statistics()["global"][stat]

    def get_hourly_stats(self) -> list[int]:
        """Return the bloops per hour as list of 24 values."""
        return self.get_stats("bloopsPerHour")


if __name__ == "__main__":
    api = FurvesterApi()
    print("Leader 1:", api.get_leader(1))
    for name in ("totalBloops", "bloopsLastHour", "bloopsLast24Hours", "bloopsPerDay"):
        print(f"{name}: {api.get_stats(name)}")
    print("bloopsPerHour:", api.get_hourly_stats())
