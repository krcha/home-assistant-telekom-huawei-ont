"""Exercise the normal login, diagnostics and controls against a local test router."""
import socket
import unittest

from aiohttp import web

from custom_components.huawei_ont.router import (
    CLIENTS,
    DEVICE,
    MAINTENANCE,
    OPTICS,
    WIFI,
    InvalidAuth,
    Router,
    RouterError,
    SessionBusy,
    Unsupported,
    normalize_address,
)

TOKEN = '<input type="hidden" name="onttoken" value="example_token">'
DEVICE_INFO = 'new stDeviceInfo("device","TEST-SERIAL","A","test-release","HG8145X6\\x2d6Te"),null;'
ADDRESS = "InternetGatewayDevice.LANDevice.1.WLANConfiguration."


def profile(slot, name, enabled, secured=True):
    values = [
        ADDRESS + str(slot),
        "ath",
        str(int(enabled)),
        name,
        "",
        "",
        "",
        "11i" if secured else "None",
        "",
        "",
        "",
        "",
        "",
        "",
        "AESEncryption",
        "PSKAuthentication",
        "",
        "",
    ]
    return "new stWlan(" + ",".join(f'"{v}"' for v in values) + "),"


class RouterTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.busy = self.bad_password = self.broken = self.restarted = False
        self.enabled = False
        self.name = "Test guest"
        self.secured = True
        self.logins = self.logouts = self.writes = 0
        app = web.Application()
        app.router.add_route("*", "/{path:.*}", self.route)
        self.runner = web.AppRunner(app)
        await self.runner.setup()
        sock = socket.socket()
        sock.bind(("127.0.0.1", 0))
        host, port = sock.getsockname()
        await web.SockSite(self.runner, sock).start()
        self.router = Router(f"http://{host}:{port}", "test", "example")

    async def asyncTearDown(self):
        await self.runner.cleanup()

    async def route(self, request):
        path = request.path
        if path == "/":
            text = (
                "var ProductName = 'HG8145X6-6Te'; var LockLeftTime = '%s';"
                "var LoginTimes = '%s';"
                % (60 if self.busy else 0, int(self.bad_password))
            )
        elif path == "/asp/GetRandCount.asp":
            text = "\ufeffexample_nonce"
        elif path == "/login.cgi":
            self.logins += 1
            data = await request.post()
            self.assertEqual(
                request.cookies.get("Cookie"), "body:Language:english:id=-1"
            )
            self.assertEqual(data["x.X_HW_Token"], "example_nonce")
            if self.bad_password:
                return web.Response(text="var pageName = 'login.asp';")
            self.assertEqual(data["PassWord"], "ZXhhbXBsZQ==")
            result = web.Response(text="var pageName = 'index.asp';")
            result.set_cookie("CookieHttp", "test")
            return result
        elif request.cookies.get("CookieHttp") != "test":
            raise web.HTTPForbidden
        elif path == "/index.asp":
            text = TOKEN
        elif path == "/logout.cgi":
            self.assertEqual((await request.post())["x.X_HW_Token"], "example_token")
            self.logouts += 1
            text = "logged out"
        elif path == DEVICE:
            text = "" if self.broken else DEVICE_INFO
        elif path == OPTICS:
            text = (
                'new stOpticInfo("optic","ok","2.10","\\x2d15.2","3300","39","8"),null;'
            )
        elif path == CLIENTS:
            text = 'function USERDevice(){} new USERDevice("d","","","","","","Online","WIFI"),null;'
        elif path == WIFI:
            text = (
                TOKEN
                + profile(1, "Primary", True)
                + profile(2, self.name, self.enabled, self.secured)
            )
        elif path == "/html/amp/wlanbasic/set.cgi":
            data = await request.post()
            self.assertEqual(request.query["y"], ADDRESS + "2")
            self.assertEqual(data["x.X_HW_Token"], "example_token")
            self.assertEqual(len(data), 2)
            self.writes += 1
            if "y.Enable" in data:
                self.enabled = data["y.Enable"] == "1"
            else:
                self.name = data["y.SSID"]
            text = "applied"
        elif path == MAINTENANCE:
            text = TOKEN + "function SaveandReboot(){} // SMP.DM.ResetBoard"
        elif path == "/html/ssmp/cfgfile/set.cgi":
            self.assertEqual(
                request.query["y"], "InternetGatewayDevice.X_HW_DEBUG.SMP.DM.ResetBoard"
            )
            self.assertEqual((await request.post())["x.X_HW_Token"], "example_token")
            self.restarted = True
            text = "restarting"
        else:
            raise web.HTTPNotFound
        return web.Response(text=text)

    async def test_read_and_logout(self):
        self.assertTrue(await self.router.reachable())
        self.assertEqual(self.logins, 0)
        sample = await self.router.snapshot()
        self.assertEqual(
            (sample.serial, sample.values["rx"], sample.values["wifi_clients"]),
            ("TEST-SERIAL", -15.2, 1),
        )
        self.assertEqual(list(sample.guests), [2])
        self.assertEqual(self.logins, self.logouts)

    async def test_logged_out_after_error(self):
        self.broken = True
        with self.assertRaises(Unsupported):
            await self.router.snapshot()
        self.assertEqual(self.logouts, 1)

    async def test_busy_and_invalid_credentials(self):
        self.busy = True
        with self.assertRaises(SessionBusy):
            await self.router.snapshot()
        self.assertEqual(self.logins, 0)
        self.busy, self.bad_password = False, True
        with self.assertRaises(InvalidAuth):
            await self.router.snapshot()
        self.assertEqual((self.logins, self.logouts), (1, 0))

    async def test_guest_write_readback(self):
        await self.router.change_guest(2, self.name, enabled=True)
        await self.router.change_guest(2, self.name, name="Visitor")
        self.assertTrue(self.enabled)
        self.assertEqual(self.name, "Visitor")
        self.assertFalse(
            (await self.router.change_guest(2, self.name, enabled=False)).enabled
        )
        self.assertEqual(self.writes, 3)

    async def test_guest_guardrails(self):
        for slot, name, action in (
            (1, "Primary", {"enabled": False}),
            (2, "Moved", {"enabled": True}),
            (2, self.name, {"name": "Primary"}),
            (2, self.name, {"name": "č" * 17}),
        ):
            with self.assertRaises(RouterError):
                await self.router.change_guest(slot, name, **action)
        self.secured = False
        with self.assertRaises(RouterError):
            await self.router.change_guest(2, self.name, enabled=True)
        self.assertEqual(self.writes, 0)

    async def test_refuses_to_control_another_router(self):
        self.router.expected_serial = "ANOTHER-SERIAL"
        with self.assertRaises(RouterError):
            await self.router.reboot()
        with self.assertRaises(RouterError):
            await self.router.change_guest(2, self.name, enabled=True)
        self.assertFalse(self.restarted)
        self.assertEqual(self.writes, 0)

    async def test_restart_form(self):
        await self.router.reboot()
        self.assertTrue(self.restarted)

    def test_addresses(self):
        self.assertEqual(normalize_address("router.local"), "http://router.local")
        for value in ["ftp://r", "http://user@r", "https://r/foo", "http://r:abc", ""]:
            with self.assertRaises(ValueError):
                normalize_address(value)
