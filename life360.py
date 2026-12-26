#!/usr/bin/python3
#
# Life360 Domoticz plugin API helper
#
# Author : Syds Post
# Version: 2.0.0
# Date   : 23-12-2026
#

import sys
import json
import uuid
from datetime import datetime, timezone
from curl_cffi import requests

BASE_URL = "https://api-cloudfront.life360.com"


def get_circles(token):

    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/json"
    }

    response = requests.get(
        BASE_URL + "/v4/circles",
        headers=headers,
        impersonate="chrome120",
        timeout=20
    )

    response.raise_for_status()

    return response.json().get("circles", [])


def get_devices(token, circle_id):

    ce_time = (
        datetime.now(timezone.utc)
        .strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"
    )

    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/json",
        "ce-id": str(uuid.uuid4()),
        "ce-time": ce_time,
        "ce-specversion": "1.0",
        "ce-type": "com.life360.cloud.platform.devices.locations.v1",
        "ce-source": "/android/life360",
        "circleid": circle_id
    }

    response = requests.get(
        BASE_URL + "/v5/circles/devices/locations",
        headers=headers,
        impersonate="chrome120",
        timeout=20
    )

    response.raise_for_status()

    return response.json()


def main():

    # Token via stdin, niet via commandoregel
    token = sys.stdin.readline().strip()

    if not token:
        raise ValueError("AccessToken ontbreekt")

    circles = get_circles(token)

    if not circles:
        print(json.dumps({"error": "Geen circles gevonden"}))
        return

    circle_id = circles[0]["id"]

    devices = get_devices(token, circle_id)

    print(json.dumps({
        "circle_id": circle_id,
        "devices": devices
    }))


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(
            json.dumps({
                "error": type(error).__name__,
                "message": str(error)
            })
        )
        sys.exit(1)
