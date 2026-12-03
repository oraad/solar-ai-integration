"""Repair flows for Solar AI Optimizer."""

from __future__ import annotations

import inspect
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any

import voluptuous as vol

from homeassistant.components.repairs import ConfirmRepairFlow, RepairsFlow
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir

from .const import (
    CONF_GRID_CHARGE_ENABLE,
    CONF_MAX_GRID_CHARGE_CURRENT,
    DOMAIN,
)

if TYPE_CHECKING:
    from homeassistant.components.repairs import RepairsFlowResult
else:
    try:
        from homeassistant.components.repairs import RepairsFlowResult
    except ImportError:  # HA releases before RepairsFlowResult existed
        from homeassistant.data_entry_flow import FlowResult as RepairsFlowResult

# config_entry_id support in the issue registry is newer than our HA floor.
_ISSUE_SUPPORTS_ENTRY = (
    "config_entry_id" in inspect.signature(ir.async_create_issue).parameters
)

ISSUE_FAILSAFE_INCOMPLETE = "failsafe_incomplete"
ISSUE_FAILSAFE_CLEARED_VERIFY = "failsafe_cleared_verify"
ISSUE_FAILSAFE_AMPS_FALLBACK = "failsafe_amps_fallback"


def _create_issue(
    hass: HomeAssistant, entry_id: str, issue_id: str, translation_key: str
) -> None:
    """Create a fixable warning issue, bound to the config entry when supported."""
    kwargs: dict[str, Any] = {}
    if _ISSUE_SUPPORTS_ENTRY and hass.config_entries.async_get_entry(entry_id):
        kwargs["config_entry_id"] = entry_id
    ir.async_create_issue(
        hass,
        DOMAIN,
        issue_id,
        is_fixable=True,
        severity=ir.IssueSeverity.WARNING,
        translation_key=translation_key,
        data={"entry_id": entry_id},
        **kwargs,
    )


def async_check_failsafe_repair(
    hass: HomeAssistant,
    entry_id: str,
    *,
    switch_id: str | None,
    number_id: str | None,
) -> None:
    """Create or clear the incomplete fail-safe repair issue."""
    issue_id = f"{ISSUE_FAILSAFE_INCOMPLETE}_{entry_id}"
    incomplete = bool(switch_id) ^ bool(number_id)
    if incomplete:
        _create_issue(hass, entry_id, issue_id, ISSUE_FAILSAFE_INCOMPLETE)
    else:
        ir.async_delete_issue(hass, DOMAIN, issue_id)


def async_create_failsafe_cleared_issue(hass: HomeAssistant, entry_id: str) -> None:
    """Create a repair issue after the fail-safe latch clears.

    Persists until the user dismisses it via ConfirmRepairFlow, reminding them
    to verify inverter settings before Solar reclaims control.
    """
    _create_issue(hass, entry_id, f"{ISSUE_FAILSAFE_CLEARED_VERIFY}_{entry_id}", ISSUE_FAILSAFE_CLEARED_VERIFY)


def async_create_amps_fallback_issue(hass: HomeAssistant, entry_id: str) -> None:
    """Create a repair issue when max_amps falls back to the built-in default.

    Indicates that Solar config was unavailable when the fail-safe fired.
    """
    _create_issue(hass, entry_id, f"{ISSUE_FAILSAFE_AMPS_FALLBACK}_{entry_id}", ISSUE_FAILSAFE_AMPS_FALLBACK)


def async_clear_amps_fallback_issue(hass: HomeAssistant, entry_id: str) -> None:
    """Delete the amps-fallback repair issue (e.g. after fail-safe clears)."""
    ir.async_delete_issue(hass, DOMAIN, f"{ISSUE_FAILSAFE_AMPS_FALLBACK}_{entry_id}")


class _SolarRepairsFlow(RepairsFlow):
    """Base repair flow that remembers the owning config entry id."""

    entry_id: str | None = None


class FailsafeIncompleteRepairFlow(_SolarRepairsFlow):
    """Guide the user to set both fail-safe entities via Configure."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> RepairsFlowResult:
        # Core passes the issue id as user_input here; it is not a confirmation.
        _ = user_input
        return await self.async_step_confirm()

    async def async_step_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> RepairsFlowResult:
        if user_input is not None:
            return self.async_create_entry(data={})
        return self.async_show_form(step_id="confirm", data_schema=vol.Schema({}))


class FailsafeClearedVerifyRepairFlow(_SolarRepairsFlow):
    """Ask the user to verify inverter settings after fail-safe cleared."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> RepairsFlowResult:
        # Core passes the issue id as user_input here; it is not a confirmation.
        _ = user_input
        return await self.async_step_confirm()

    async def async_step_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> RepairsFlowResult:
        if user_input is not None:
            return self.async_create_entry(data={})
        return self.async_show_form(step_id="confirm", data_schema=vol.Schema({}))


class FailsafeAmpsFallbackRepairFlow(_SolarRepairsFlow):
    """Ask the user to verify Solar config after amps fallback to default."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> RepairsFlowResult:
        # Core passes the issue id as user_input here; it is not a confirmation.
        _ = user_input
        return await self.async_step_confirm()

    async def async_step_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> RepairsFlowResult:
        if user_input is not None:
            return self.async_create_entry(data={})
        return self.async_show_form(step_id="confirm", data_schema=vol.Schema({}))


async def async_create_fix_flow(
    hass: HomeAssistant,
    issue_id: str,
    data: dict[str, str | int | float | None] | None = None,
) -> RepairsFlow:
    """Create a repair flow for the given issue id."""
    _ = hass
    flow: _SolarRepairsFlow
    if issue_id.startswith(ISSUE_FAILSAFE_INCOMPLETE):
        flow = FailsafeIncompleteRepairFlow()
    elif issue_id.startswith(ISSUE_FAILSAFE_CLEARED_VERIFY):
        flow = FailsafeClearedVerifyRepairFlow()
    elif issue_id.startswith(ISSUE_FAILSAFE_AMPS_FALLBACK):
        flow = FailsafeAmpsFallbackRepairFlow()
    else:
        return ConfirmRepairFlow()
    entry_id = (data or {}).get("entry_id")
    flow.entry_id = str(entry_id) if entry_id else None
    return flow


def failsafe_entity_ids(
    entry_options: Mapping[str, Any], entry_data: Mapping[str, Any]
) -> tuple[str | None, str | None]:
    """Return configured fail-safe entity ids from options or data."""
    switch_id = entry_options.get(CONF_GRID_CHARGE_ENABLE) or entry_data.get(
        CONF_GRID_CHARGE_ENABLE
    )
    number_id = entry_options.get(CONF_MAX_GRID_CHARGE_CURRENT) or entry_data.get(
        CONF_MAX_GRID_CHARGE_CURRENT
    )
    return (
        str(switch_id) if switch_id else None,
        str(number_id) if number_id else None,
    )
