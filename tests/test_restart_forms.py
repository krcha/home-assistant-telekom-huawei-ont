"""Exercise the same options forms used by the integration page and dashboard."""
from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock

from custom_components.huawei_ont.config_flow import RouterOptions
from custom_components.huawei_ont.router import NativeRestart


class OptionsHarness(RouterOptions):
    @property
    def config_entry(self):
        return self.entry

    def async_show_form(self, **kwargs):
        return kwargs

    def async_create_entry(self, **kwargs):
        return kwargs

    def async_abort(self, *, reason):
        return {"reason": reason}


class RestartForms(IsolatedAsyncioTestCase):
    def setUp(self):
        self.policy = NativeRestart(False, 15, 120, 330, 30, 1000)
        self.runtime = SimpleNamespace(
            sample=SimpleNamespace(native_restart=self.policy),
            online=True,
            fresh=True,
            action=AsyncMock(),
        )
        self.flow = OptionsHarness()
        self.flow.entry = SimpleNamespace(
            options={
                "interval": "10",
                "days": ["sun", "mon"],
                "restart_enabled": False,
                "restart_time": "07:00:00",
            },
            runtime_data=self.runtime,
        )

    async def test_move_entire_window_without_editing_weekly_times(self):
        form = await self.flow.async_step_router()
        validated = form["data_schema"](
            {"enabled": False, "days": 22, "start": "10:00:00", "end": "11:00:00"}
        )
        result = await self.flow.async_step_router(validated)
        self.runtime.action.assert_awaited_once_with(
            "native_policy",
            {"enabled": False, "days": 22, "start": 600, "end": 660},
            self.policy.form_values(),
        )
        self.assertEqual(result["data"], self.flow.entry.options)

    async def test_invalid_window_and_unavailable_router(self):
        await self.flow.async_step_router()
        result = await self.flow.async_step_router(
            {**self.policy.form_values(), "start": "12:00"}
        )
        self.assertEqual(result["errors"], {"end": "invalid_window"})
        self.runtime.action.assert_not_awaited()
        self.runtime.online = False
        self.assertEqual(
            await self.flow.async_step_router(), {"reason": "router_unavailable"}
        )

    async def test_weekly_and_polling_preserve_other_settings(self):
        await self.flow.async_step_weekly()
        saved = await self.flow.async_step_weekly(
            {"restart_enabled": False, "periods": [{"days": ["fri"], "time": "23:30"}]}
        )
        self.assertEqual(saved["data"]["interval"], "10")
        self.flow.entry.options = saved["data"]
        after = await self.flow.async_step_monitor({"interval": "30"})
        self.assertEqual(after["data"], {**saved["data"], "interval": "30"})
        self.runtime.action.assert_not_awaited()
