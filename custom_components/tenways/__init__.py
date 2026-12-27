"""TENWAYS BLE integration."""
from __future__ import annotations

from homeassistant.components import bluetooth
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_NAME, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from .const import CONF_ADDRESS, CONF_ADVERTISED_NAME, CONF_AUTO_CLOCK, CONF_TRIP_RESET, TRIP_RESET_OFF, CONF_POLL_SECONDS, CONF_RIDE_HOURS_BEFORE, CONF_UNCONFIRMED_WRITES, DOMAIN, POLL_SECONDS
from .coordinator import TenwaysCoordinator
from .totals import TenwaysTotals

PLATFORMS = [Platform.SENSOR, Platform.BINARY_SENSOR, Platform.BUTTON, Platform.SELECT, Platform.SWITCH]

# Entities that earlier versions created and that no longer exist.
STALE_ENTITIES = (
    ("sensor", "assist_level"),  # 0.6.0, removed in 0.6.1: field 0x0B is the range, not a level
)

type TenwaysConfigEntry = ConfigEntry[TenwaysCoordinator]


def _remove_stale_entities(hass: HomeAssistant, entry: TenwaysConfigEntry) -> None:
    registry = er.async_get(hass)
    for domain, suffix in STALE_ENTITIES:
        if entity_id := registry.async_get_entity_id(domain, DOMAIN, f"{entry.data[CONF_ADDRESS]}_{suffix}"):
            registry.async_remove(entity_id)


def _migrate_advertised_name(hass: HomeAssistant, entry: TenwaysConfigEntry) -> None:
    """Entries from before the write gate: a name that came from an advertisement counts as seen.

    Only the placeholder of a bike added by address ("TENWAYS AB:CD") does not.
    """
    if CONF_ADVERTISED_NAME in entry.data:
        return
    name = entry.data.get(CONF_NAME)
    placeholder = f"TENWAYS {entry.data[CONF_ADDRESS][-5:].upper()}"
    if name and name != placeholder:
        hass.config_entries.async_update_entry(entry, data={**entry.data, CONF_ADVERTISED_NAME: name})


async def async_setup_entry(hass: HomeAssistant, entry: TenwaysConfigEntry) -> bool:
    _remove_stale_entities(hass, entry)
    _migrate_advertised_name(hass, entry)

    def name_seen(name: str) -> None:
        # Kept in the entry, so writes stay allowed after a restart and when the bike advertises
        # without its name for a while.
        if entry.data.get(CONF_ADVERTISED_NAME) != name:
            hass.config_entries.async_update_entry(entry, data={**entry.data, CONF_ADVERTISED_NAME: name})
    totals = TenwaysTotals(hass, entry.entry_id, entry.options.get(CONF_RIDE_HOURS_BEFORE, 0) * 3600)
    await totals.async_load()
    entry.async_on_unload(totals.async_track_midnight())
    coordinator = TenwaysCoordinator(
        hass, entry.data[CONF_ADDRESS], entry.options.get(CONF_POLL_SECONDS, POLL_SECONDS), totals,
        entry.data.get(CONF_NAME) or entry.title,
        trip_reset=entry.options.get(CONF_TRIP_RESET, TRIP_RESET_OFF),
        auto_clock=entry.options.get(CONF_AUTO_CLOCK, False),
        advertised_name=entry.data.get(CONF_ADVERTISED_NAME), on_name_seen=name_seen,
        allow_unconfirmed_writes=entry.options.get(CONF_UNCONFIRMED_WRITES, False),
        config_entry=entry,
    )
    entry.runtime_data = coordinator
    # Options that need a reload when they change (see _async_options_updated).
    coordinator.reload_options = {k: v for k, v in entry.options.items() if k not in LIVE_OPTIONS}
    # Startup should not fail while the bicycle is switched off or away.
    await coordinator.async_refresh()
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    coordinator.entities_ready = True
    entry.async_on_unload(entry.add_update_listener(_async_options_updated))
    entry.async_on_unload(bluetooth.async_register_callback(
        hass, coordinator.async_handle_advertisement,
        bluetooth.BluetoothCallbackMatcher(address=entry.data[CONF_ADDRESS], connectable=True),
        bluetooth.BluetoothScanningMode.PASSIVE,
    ))
    return True


# Options the coordinator applies at once; any other change reloads the entry.
LIVE_OPTIONS = {CONF_TRIP_RESET: TRIP_RESET_OFF, CONF_AUTO_CLOCK: False}


async def _async_options_updated(hass: HomeAssistant, entry: TenwaysConfigEntry) -> None:
    coordinator = entry.runtime_data
    others = {k: v for k, v in entry.options.items() if k not in LIVE_OPTIONS}
    if others != coordinator.reload_options:
        await hass.config_entries.async_reload(entry.entry_id)
        return
    coordinator.trip_reset = entry.options.get(CONF_TRIP_RESET, TRIP_RESET_OFF)
    coordinator.auto_clock = entry.options.get(CONF_AUTO_CLOCK, False)
    coordinator.async_update_listeners()


async def async_unload_entry(hass: HomeAssistant, entry: TenwaysConfigEntry) -> bool:
    if unloaded := await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        await entry.runtime_data.totals.async_unload()
    return unloaded


async def async_remove_entry(hass: HomeAssistant, entry: TenwaysConfigEntry) -> None:
    await TenwaysTotals(hass, entry.entry_id).async_remove()
