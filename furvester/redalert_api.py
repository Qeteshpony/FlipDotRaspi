"""
Activates a box using the Red Alert API. Started by RedAlert for every activation:
python -m furvester.redalert_api <client id> <duration in seconds>
Expects the API key in the environment variable RED_ALERT_API_KEY. The exit code is 0 if the box was activated.
"""

import os
import sys

import requests

URL = "https://bloop.furvester.org/red-alert/activations"

if __name__ == "__main__":
    os.nice(10)  # the display process always goes first
    try:
        response = requests.post(
            URL,
            json={"clientId": sys.argv[1], "durationSeconds": int(sys.argv[2])},
            headers={"x-api-key": os.environ["RED_ALERT_API_KEY"], "User-Agent": "flipdot-display/1.0"},
            timeout=10,
            allow_redirects=False,  # never send the key anywhere else
        )
    except requests.RequestException as e:
        sys.exit(f"Red Alert API not reachable: {e!r}")
    if response.status_code != 204:
        sys.exit(f"Red Alert API error: {response.status_code} {response.text[:200]}")
