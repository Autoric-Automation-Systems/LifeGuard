"""Integrações externas opcionais."""

import json
import urllib.error
import urllib.request


def trigger_home_assistant(base_url, entity_id, token):
    if not base_url or not entity_id or not token:
        raise ValueError(
            "Configure a URL e a entidade do Home Assistant e defina "
            "LIFEGUARD_HA_TOKEN no ambiente."
        )
    url = base_url.rstrip("/") + "/api/services/switch/turn_on"
    payload = json.dumps({"entity_id": entity_id}).encode("utf-8")
    request = urllib.request.Request(
        url,
        data=payload,
        headers={
            "Authorization": "Bearer " + token,
            "Content-Type": "application/json",
        },
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=5) as response:
        if response.status < 200 or response.status >= 300:
            raise urllib.error.HTTPError(
                url, response.status, "Home Assistant retornou erro", response.headers, None
            )
