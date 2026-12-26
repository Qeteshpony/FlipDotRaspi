"""Settings for the Furvester mode, read from furvester.toml."""

import os
import sys
import tomllib
from typing import Any

from worker import BASE_DIR

DEFAULTS = {
    "enabled": False,
    "api": {
        "leaderboard_url": "https://apis.furvester.org/game/leaderboard",
        "statistics_url": "https://bloop.furvester.org/statistics",
        "update_seconds": 30,
    },
    "network_lost": {
        "after_seconds": 120,
        "texts": ["Network lost", "Call Qetesh"],
        "page_seconds": 3,
    },
    "pages": {
        "leaderboard_places": 3,
        "title_seconds": 1,
        "value_seconds": 2,
        "clock_seconds": 5,
        "info_texts": [],
        "new_year_text": "HAPPY NEW YEAR!!!",
        "new_year_seconds": 5,
    },
    "achievement": {
        "code": "",
        "min_pages": 50,
        "max_pages": 100,
    },
}


def merge(defaults: dict[str, Any], values: dict[str, Any], section: str = "") -> dict[str, Any]:
    """Return the defaults updated with the values. Raises ValueError for unknown names and wrong types."""
    result = dict(defaults)
    for key, value in values.items():
        name = section + key
        if key not in defaults:
            raise ValueError(f"unknown setting {name}")
        default = defaults[key]
        if type(value) is not type(default) and not (type(default) is int and type(value) is float):
            raise ValueError(f"{name} has the wrong type")
        if isinstance(default, dict):
            value = merge(default, value, name + ".")
        elif isinstance(default, list) and not all(isinstance(text, str) for text in value):
            raise ValueError(f"{name} must only contain texts")
        elif key.endswith("_seconds") and not 0 < value <= 86400:
            raise ValueError(f"{name} must be above 0 and not higher than 86400")
        result[key] = value
    return result


def load_config() -> dict[str, Any]:
    """Return the settings from furvester.toml, or the defaults if the file is missing or not usable."""
    # messages go to stderr because stdout of api.py is reserved for data
    try:
        with open(os.path.join(BASE_DIR, "furvester.toml"), "rb") as f:
            config = merge(DEFAULTS, tomllib.load(f))
        places = config["pages"]["leaderboard_places"]
        if type(places) is not int or not 0 <= places <= 100:
            raise ValueError("pages.leaderboard_places must be a whole number from 0 to 100")
        pages = config["achievement"]["min_pages"], config["achievement"]["max_pages"]
        if any(type(value) is not int for value in pages) or not 0 < pages[0] <= pages[1]:
            raise ValueError("achievement.min_pages and max_pages must be whole numbers above 0, "
                             "min_pages not higher than max_pages")
        if not config["network_lost"]["texts"]:
            raise ValueError("network_lost.texts must not be empty")
        if config["network_lost"]["after_seconds"] <= config["api"]["update_seconds"]:
            raise ValueError("network_lost.after_seconds must be higher than api.update_seconds")
        return config
    except FileNotFoundError:
        print("furvester.toml not found. Using the defaults.", file=sys.stderr)
    except (OSError, ValueError) as e:
        print(f"Using the defaults, furvester.toml is not usable: {e}", file=sys.stderr)
    return DEFAULTS
