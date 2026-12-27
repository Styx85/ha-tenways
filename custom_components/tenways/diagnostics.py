"""Diagnostics for TENWAYS BLE."""
from __future__ import annotations

from dataclasses import asdict
from datetime import datetime
from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.core import HomeAssistant

from . import TenwaysConfigEntry
from .const import CONF_ADDRESS

# discovery_keys holds the Bluetooth address as the bluetooth discovery key.
TO_REDACT = {CONF_ADDRESS, "unique_id", "serial", "discovery_keys"}


async def async_get_config_entry_diagnostics(hass: HomeAssistant, entry: TenwaysConfigEntry) -> dict[str, Any]:
    """Everything a bug report needs, without the Bluetooth address or serial number."""
    coordinator = entry.runtime_data
    data = {
        key: value.isoformat() if isinstance(value, datetime) else value
        for key, value in (asdict(coordinator.data) if coordinator.data else {}).items()
    }
    return {
        "entry": async_redact_data(entry.as_dict(), TO_REDACT),
        "last_update_success": coordinator.last_update_success,
        "polls": {
            "successful_reads": coordinator.successful_reads,
            "failed_polls": coordinator.failed_polls,
            "last_error": coordinator.last_error,
        },
        "model": {
            "name": coordinator.model_name,
            "profile": coordinator.profile.name,
            "tested": coordinator.profile.tested,
            "advertised_name": coordinator.advertised_name,
            "writes_allowed": coordinator.writes_allowed,
            "unconfirmed_writes_option": coordinator.allow_unconfirmed_writes,
            "supported": coordinator.profile.supported,
        },
        "data": async_redact_data(data, TO_REDACT),
    }
