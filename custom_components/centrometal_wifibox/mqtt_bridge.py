"""MQTT bridge: talks to the CM WiFi-Box through Home Assistant's MQTT broker.

Instead of embedding its own broker, this integration is a *client* of the MQTT broker
already configured in Home Assistant (e.g. the Mosquitto add-on). The WiFi-Box must be
pointed at that same broker (redirect DNS `portal.centrometal.hr` to the broker host,
and let the broker accept the box's connection).

The box publishes to `cm.inst.<product>.<serial>` and subscribes to
`cm.srv.<product>.<serial>`. This bridge plays the part of the Centrometal server:
it answers the box's `_sync` handshake, acknowledges its PING and error/warning
messages, asks for values (REFRESH, RSTAT) and sends control commands (CMD, SCCMD).
Every message it sends is signed (see protocol.py); every message the box sends is
checked against the same key, which tells whether the configured password is right.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from typing import Any, Callable

from homeassistant.components import mqtt
from homeassistant.core import HomeAssistant, callback

from . import protocol

_LOGGER = logging.getLogger(__name__)

REFRESH_INTERVAL = 600      # seconds between full value dumps (the box also pushes changes)
RSTAT_INTERVAL = 60         # seconds between counter (CNT_*) requests

# Box fields that are protocol bookkeeping, not boiler values.
_META_KEYS = {"clMsgId", "srvMsgId", "_sign", "_token", "_sync", "PING"}


def is_alarm(key: str) -> bool:
    """Error (E…) and warning (W…) codes, which the box wants acknowledged."""
    return key[:1] in ("E", "W")


class MqttBridge:
    """Bridges the WiFi-Box to HA over the configured MQTT broker."""

    def __init__(
        self,
        hass: HomeAssistant,
        serial: str,
        product: str,
        password: str,
        on_values: Callable[[dict[str, Any]], None],
        on_status: Callable[[], None],
    ) -> None:
        self.hass = hass
        self.serial = serial
        self.on_values = on_values
        self.on_status = on_status
        self.key = protocol.sign_key(password)
        self.inst_topic = f"cm.inst.{product}.{serial}"   # box -> us
        self.srv_topic = f"cm.srv.{product}.{serial}"      # us -> box
        self.srv_msg_id = 1
        self.cl_msg_id = 0
        # None until a signed message arrives, then whether its `_sign` matched our key.
        self.signature_ok: bool | None = None
        # time.monotonic() of the last message from the box, None before the first one.
        self.last_seen: float | None = None
        self._unsub: Callable[[], None] | None = None
        self._task: asyncio.Task | None = None

    async def async_start(self) -> None:
        self._unsub = await mqtt.async_subscribe(
            self.hass, self.inst_topic, self._on_message, qos=0
        )
        self._task = self.hass.async_create_background_task(
            self._poll_loop(), "centrometal_wifibox_poll"
        )
        _LOGGER.info("Listening to %s, talking on %s", self.inst_topic, self.srv_topic)

    async def async_stop(self) -> None:
        if self._task is not None:
            self._task.cancel()
        if self._unsub is not None:
            self._unsub()

    # --- outgoing ---------------------------------------------------------------------

    def _next_id(self) -> int:
        self.srv_msg_id += 1
        return self.srv_msg_id

    async def _send(self, fields: list[tuple[str, Any]]) -> None:
        payload = protocol.build(self.key, fields)
        await mqtt.async_publish(self.hass, self.srv_topic, payload, qos=0)
        _LOGGER.debug("-> box %s %s", self.srv_topic, payload)

    def _send_soon(self, fields: list[tuple[str, Any]]) -> None:
        self.hass.async_create_task(self._send(fields))

    async def async_command(self, name: str, value: Any) -> None:
        """Send a command such as CMD 1, CMD 0, SCCMD 1, REFRESH 0 or RSTAT ALL."""
        await self._send([(name, value), ("srvMsgId", self._next_id())])

    def _ack(self, key: str, value: Any) -> None:
        # The server writes srvMsgId as a string in acknowledgements.
        self._send_soon([(f"{key}_ACK", value), ("srvMsgId", str(self._next_id()))])

    # --- incoming ---------------------------------------------------------------------

    def _check_signature(self, payload: str) -> None:
        ok = protocol.verify(self.key, payload)
        if ok is None or ok == self.signature_ok:
            return
        self.signature_ok = ok
        if ok:
            _LOGGER.info("WiFi-Box %s: message signature verified, password is right",
                         self.serial)
        else:
            _LOGGER.warning(
                "WiFi-Box %s: message signature does not match. The configured password "
                "is probably wrong (it is the password the box uses to log in to the MQTT "
                "broker); the box will ignore the commands we send", self.serial)
        self.on_status()

    @callback
    def _on_message(self, msg: mqtt.ReceiveMessage) -> None:
        payload = msg.payload
        _LOGGER.debug("box-> %s %s", msg.topic, payload)
        if isinstance(payload, bytes):
            payload = payload.decode("utf-8", "replace")
        try:
            data = json.loads(payload)
        except (json.JSONDecodeError, ValueError, TypeError):
            return
        if not isinstance(data, dict):
            return

        first = self.last_seen is None
        self.last_seen = time.monotonic()
        if first:
            self.on_status()
        self._check_signature(payload)
        if isinstance(data.get("clMsgId"), (int, float)):
            self.cl_msg_id = int(data["clMsgId"]) + 1

        if "_sync" in data:
            # New session: the server numbering restarts.
            self.srv_msg_id = 1
            self._send_soon([
                ("_sync_ACK", "ok"),
                ("clMsgId", self.cl_msg_id),
                ("_token", data.get("_token", "")),
                ("srvMsgId", str(self._next_id())),
            ])
            # Ask for everything right away rather than waiting for the next poll.
            self._send_soon([("REFRESH", 0), ("srvMsgId", self._next_id())])
            self._send_soon([("RSTAT", "ALL"), ("srvMsgId", self._next_id())])
            return
        if first:
            # Session already open (e.g. Home Assistant restarted): no `_sync` will come.
            self._send_soon([("REFRESH", 0), ("srvMsgId", self._next_id())])

        if "PING" in data:
            self._ack("PING", data["PING"])

        values: dict[str, Any] = {}
        for key, value in data.items():
            if key in _META_KEYS or key.startswith("_") or key.endswith("_ACK"):
                continue
            if is_alarm(key):
                self._ack(key, value)
            values[key] = value
        if values:
            self.on_values(values)

    async def _poll_loop(self) -> None:
        elapsed = 0
        while True:
            try:
                await asyncio.sleep(RSTAT_INTERVAL)
                elapsed += RSTAT_INTERVAL
                # Silent box (not connected yet): nobody to poll.
                if self.last_seen is None:
                    continue
                if elapsed >= REFRESH_INTERVAL:
                    elapsed = 0
                    await self.async_command("REFRESH", 0)
                await self.async_command("RSTAT", "ALL")
            except asyncio.CancelledError:
                raise
            except Exception:  # noqa: BLE001 - keep the loop alive on transient errors
                _LOGGER.exception("Poll loop error; retrying")
