"""LAN probes must not interfere with router diagnostics or produce false zero loss."""
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from icmplib import NameLookupError, SocketPermissionError

from custom_components.huawei_ont.coordinator import Coordinator


class LanTests(unittest.IsolatedAsyncioTestCase):
    async def probe(self, *results):
        coordinator = SimpleNamespace(
            router=SimpleNamespace(address="http://router.example:80"),
            ping_values={},
            _privileged_ping=False,
        )
        with patch(
            "custom_components.huawei_ont.coordinator.async_ping",
            new_callable=AsyncMock,
        ) as ping:
            ping.side_effect = results
            await Coordinator._measure_lan(coordinator)
        return coordinator.ping_values, ping

    async def test_all_replies_lost(self):
        values, _ = await self.probe(SimpleNamespace(packet_loss=1, packets_received=0))
        self.assertEqual(values, {"packet_loss": 100})

    async def test_raw_socket_fallback(self):
        values, ping = await self.probe(
            SocketPermissionError(privileged=False),
            SimpleNamespace(packet_loss=1 / 3, packets_received=2, avg_rtt=1.234),
        )
        self.assertEqual(values, {"packet_loss": 33.3, "round_trip_time": 1.23})
        self.assertEqual(
            [c.kwargs["privileged"] for c in ping.await_args_list], [False, True]
        )

    async def test_probe_failure_leaves_readings_unavailable(self):
        values, _ = await self.probe(NameLookupError("router.example"))
        self.assertEqual(values, {})
