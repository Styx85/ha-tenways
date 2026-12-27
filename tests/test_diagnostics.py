"""Diagnostics hide the Bluetooth address and serial number."""
from custom_components.tenways.diagnostics import async_get_config_entry_diagnostics

from .test_sensor import ADDRESS, _setup_without_bike


async def test_diagnostics_are_redacted(hass):
    entry = await _setup_without_bike(hass)
    result = await async_get_config_entry_diagnostics(hass, entry)
    text = str(result)
    assert ADDRESS not in text
    assert result["entry"]["data"]["address"] == "**REDACTED**"
    assert result["last_update_success"] is True
    assert result["data"]["bluetooth_visible"] is False


async def test_diagnostics_say_whether_writes_are_allowed(hass):
    entry = await _setup_without_bike(hass)
    result = await async_get_config_entry_diagnostics(hass, entry)
    assert result["model"]["writes_allowed"] is True
    assert result["model"]["advertised_name"] == "Longtail Duo"


async def test_diagnostics_count_the_polls(hass):
    entry = await _setup_without_bike(hass)
    entry.runtime_data.failed_polls = 2
    entry.runtime_data.last_error = "TimeoutError"
    result = await async_get_config_entry_diagnostics(hass, entry)
    assert result["polls"] == {"successful_reads": 0, "failed_polls": 2, "last_error": "TimeoutError"}
