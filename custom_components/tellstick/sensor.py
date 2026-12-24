"""Support for Tellstick sensors.

Sensors are represented as subentries (one subentry per physical sensor,
identified by protocol+model+id) rather than YAML's `only_named` list --
see repairs.py for how a subentry gets created (via a confirm/ignore repair
flow triggered by live detection, never silently). Each subentry becomes one
HA device with one entity per datatype that sensor actually reports, exactly
matching the original integration's `sensor_value_descriptions`/`has_value()`
approach, plus a diagnostic "Last seen" timestamp entity. Values come with
tellcore's sensor events and are restored after a restart: the library is never
asked for one, since its `tdSensorValue` can crash the whole of Home Assistant. Protocol/model/id
are also set as the device's manufacturer/model/serial_number so that
identity survives the user renaming the device to something meaningful.
"""

from __future__ import annotations

from homeassistant.components.sensor import RestoreSensor, SensorDeviceClass
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util import dt as dt_util

from . import TellstickConfigEntry
from .const import (
    SENSOR_VALUE_DESCRIPTIONS,
    SIGNAL_SENSOR_VALUE,
    SUBENTRY_TYPE_SENSOR,
    TELLCORE_LOCK,
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: TellstickConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Tellstick sensors, one HA device per confirmed sensor subentry."""
    tellcore_lib = entry.runtime_data.tellcore_lib

    def _read_sensors():
        """Every sensor tellcore has heard, with the datatypes each one reports."""
        with TELLCORE_LOCK:
            return {
                f"{s.protocol}_{s.model}_{s.id}": (
                    s,
                    [datatype for datatype in SENSOR_VALUE_DESCRIPTIONS if s.has_value(datatype)],
                )
                for s in tellcore_lib.sensors()
            }

    sensors_by_uid = await hass.async_add_executor_job(_read_sensors)

    for subentry in entry.subentries.values():
        if subentry.subentry_type != SUBENTRY_TYPE_SENSOR:
            continue

        tellcore_sensor, datatypes = sensors_by_uid.get(subentry.unique_id, (None, []))
        if tellcore_sensor is None:
            # Confirmed previously but hasn't broadcast since this restart --
            # nothing to attach entities to yet, it'll pick up next reload
            # after it's heard from again.
            continue

        device_info = DeviceInfo(
            identifiers={(entry.domain, subentry.unique_id)},
            name=subentry.title,
            # Protocol/model/id are only in the auto-generated device name --
            # once the user renames the device to something meaningful (e.g.
            # "Guest room"), that identity would otherwise be lost. These
            # static fields keep it visible on the device page regardless.
            manufacturer=tellcore_sensor.protocol,
            model=tellcore_sensor.model,
            serial_number=str(tellcore_sensor.id),
        )

        entities = [
            TellstickSensor(subentry.unique_id, datatype, SENSOR_VALUE_DESCRIPTIONS[datatype], device_info)
            for datatype in datatypes
        ]
        entities.append(TellstickLastSeen(subentry.unique_id, device_info))
        async_add_entities(entities, config_subentry_id=subentry.subentry_id)


class TellstickSensorEntity(RestoreSensor):
    """What a sensor's entities share: the last state restored, then its events."""

    _attr_should_poll = False
    _attr_has_entity_name = True

    def __init__(self, sensor_uid, device_info):
        """Initialize the entity."""
        self._sensor_uid = sensor_uid
        self._attr_device_info = device_info

    async def async_added_to_hass(self) -> None:
        """Show the last known value until the sensor is heard, then follow it."""
        await super().async_added_to_hass()
        if (last := await self.async_get_last_sensor_data()) is not None:
            self._attr_native_value = last.native_value
        self.async_on_remove(
            async_dispatcher_connect(
                self.hass,
                f"{SIGNAL_SENSOR_VALUE}_{self._sensor_uid}",
                self._async_handle_value,
            )
        )

    @callback
    def _async_handle_value(self, datatype, value, timestamp) -> None:
        """Handle one value the sensor sent."""
        raise NotImplementedError


class TellstickSensor(TellstickSensorEntity):
    """Representation of a Tellstick sensor."""

    def __init__(self, sensor_uid, datatype, sensor_info, device_info):
        """Initialize the sensor."""
        super().__init__(sensor_uid, device_info)
        self._datatype = datatype
        self._attr_native_unit_of_measurement = sensor_info.unit or None
        self._attr_device_class = sensor_info.device_class
        self._attr_name = sensor_info.name.capitalize()
        self._attr_unique_id = f"{sensor_uid}_{datatype}"

    @callback
    def _async_handle_value(self, datatype, value, timestamp) -> None:
        """Show the value when it is of this entity's datatype."""
        if datatype == self._datatype:
            self._attr_native_value = value
            self.async_write_ha_state()


class TellstickLastSeen(TellstickSensorEntity):
    """Most recent time any datatype from this physical sensor was received.

    Useful independent of what the individual value entities show -- a
    sensor with a dead battery still reports its last known temperature
    forever, but this timestamp stops advancing.
    """

    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_name = "Last seen"

    def __init__(self, sensor_uid, device_info):
        """Initialize the last-seen sensor."""
        super().__init__(sensor_uid, device_info)
        self._attr_unique_id = f"{sensor_uid}_last_seen"

    @callback
    def _async_handle_value(self, datatype, value, timestamp) -> None:
        """Advance to the time of the value, whatever its datatype."""
        self._attr_native_value = dt_util.utc_from_timestamp(timestamp)
        self.async_write_ha_state()
