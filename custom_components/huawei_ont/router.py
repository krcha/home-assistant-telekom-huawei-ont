"""Local client for the HG8145X6-6Te web administration interface."""
from __future__ import annotations

import asyncio
import base64
import logging
import re
from contextlib import asynccontextmanager
from dataclasses import dataclass, replace
from urllib.parse import urlsplit

import aiohttp
from yarl import URL

DEVICE = "/html/ssmp/deviceinfo/deviceinfo.asp"
OPTICS = "/html/amp/opticinfo/opticinfo.asp"
CLIENTS = "/html/bbsp/common/GetLanUserDevInfo.asp"
WIFI = "/html/amp/wlanbasic/WlanBasic.asp"
MAINTENANCE = "/html/ssmp/cfgfile/cfgfile.asp"
RADIO_LIST = "/html/amp/common/wlan_list.asp"
AUTO_REBOOT = "/html/ssmp/reboot/reboot.asp"
RADIO_ROOT = "InternetGatewayDevice.LANDevice.1.WiFi.Radio."
AUTO_ROOT = "InternetGatewayDevice.X_HW_AutoReboot"
EXTRA_SLOTS = {2, 3, 4, 6, 7, 8}
_LOGGER = logging.getLogger(__name__)


class RouterError(Exception):
    """Router unavailable or response not recognized."""


class InvalidAuth(RouterError):
    """Incorrect credentials."""


class SessionBusy(RouterError):
    """Router refused another session or is in its login cooldown."""


class Unsupported(RouterError):
    """Unsupported model or login method."""


def normalize_address(value):
    value = value.strip()
    parts = urlsplit(value if "://" in value else "http://" + value)
    if (
        parts.scheme not in {"http", "https"}
        or not parts.hostname
        or parts.username is not None
        or parts.password is not None
        or parts.path not in {"", "/"}
        or parts.query
        or parts.fragment
        or any(c.isspace() for c in value)
        or "\\" in value
    ):
        raise ValueError("Enter a router address with no path or credentials.")
    url = URL.build(scheme=parts.scheme, host=parts.hostname, port=parts.port)
    return str(url.origin())


def scalar(page, name):
    match = re.search(r"\bvar\s+" + name + r"""\s*=\s*['"]([^'"]*)['"]""", page)
    return match[1] if match else ""


def unescape(value):
    return re.sub(
        r"""\\x([\da-fA-F]{2})|\\u([\da-fA-F]{4})|\\([\\'"])""",
        lambda m: chr(int(m[1] or m[2], 16)) if not m[3] else m[3],
        value,
    )


def records(page, constructor):
    """Read only literal rows. Never evaluate router-supplied JavaScript."""
    arg = r'"((?:\\.|[^"\\])*)"'
    for match in re.finditer(
        r"\bnew\s+" + constructor + r"\s*\(([^\r\n]*?)\)(?=\s*[,;)])", page
    ):
        values = re.findall(arg, match[1])
        if re.fullmatch(r"\s*" + arg + r"(?:\s*,\s*" + arg + r")*\s*", match[1]):
            yield [unescape(v) for v in values]


def csrf(page):
    for tag in re.findall(r"<input\b[^>]+>", page, re.I):
        if not re.search(r"""\bname\s*=\s*["']onttoken["']""", tag, re.I):
            continue
        value = re.search(r"""\bvalue\s*=\s*["']([a-zA-Z0-9_-]+)["']""", tag, re.I)
        if value:
            return value[1]
    raise RouterError("The router did not provide a session token.")


@dataclass(frozen=True)
class Profile:
    slot: int
    name: str
    enabled: bool
    secured: bool


def profiles(page):
    result = {}
    for row in records(page, "stWlan"):
        if len(row) < 18:
            continue
        slot = re.fullmatch(
            r"InternetGatewayDevice\.LANDevice\.1\.WLANConfiguration\.(\d+)", row[0]
        )
        if slot and (index := int(slot[1])) in EXTRA_SLOTS:
            secured = (
                row[7] in {"11i", "WPAand11i"}
                and row[15] == "PSKAuthentication"
                and "AES" in row[14]
            )
            result[index] = Profile(index, row[3], row[2] == "1", secured)
    return result


@dataclass(frozen=True)
class Radio:
    instance: int
    enabled: bool


def radio_states(page):
    result = {}
    bands = {"2.4GHz": "2g", "2.4G": "2g", "5GHz": "5g", "5G": "5g"}
    for row in records(page, "stRadio"):
        if len(row) != 3:
            continue
        domain, frequency, enabled = row
        band = bands.get(frequency)
        if (
            band
            and domain in (RADIO_ROOT + "1", RADIO_ROOT + "2")
            and enabled in ("0", "1")
        ):
            radio = Radio(int(domain[-1]), enabled == "1")
            if band in result and result[band] != radio:
                return {}
            result[band] = radio
    if len({r.instance for r in result.values()}) != len(result):
        return {}
    return result


@dataclass(frozen=True)
class NativeRestart:
    enabled: bool
    days: int
    start: int
    end: int
    quiet_minutes: int
    traffic_kbps: int

    def form_values(self):
        return {
            "enabled": self.enabled,
            "days": self.days,
            "start": f"{self.start // 60:02}:{self.start % 60:02}",
            "end": f"{self.end // 60:02}:{self.end % 60:02}",
        }

    def validate(self):
        if not (1 <= self.days <= 365 and 0 <= self.start < self.end < 1440):
            raise RouterError(
                "Choose 1–365 days and a start time earlier than the end time on the same day."
            )
        if not (1 <= self.quiet_minutes <= 60 and 1 <= self.traffic_kbps <= 5000):
            raise RouterError("Unexpected router traffic settings.")


class PolicyChanged(RouterError):
    """The router's settings changed while the editor was open."""

    def __init__(self, current):
        super().__init__("Router restart settings changed. Reopen the editor.")
        self.current = current


def native_restart(page):
    row = next(records(page, "stEnableReboot"), [])
    if len(row) != 7 or row[0] != AUTO_ROOT or row[1] not in ("0", "1"):
        return None
    try:
        config = NativeRestart(row[1] == "1", *(int(n) for n in row[2:]))
        config.validate()
    except (ValueError, RouterError):
        return None
    return config


@dataclass(frozen=True)
class Snapshot:
    serial: str
    model: str
    hardware: str
    firmware: str
    values: dict
    guests: dict
    radios: dict
    native_restart: NativeRestart | None


def parse_snapshot(device, optics, clients, wifi, radio_page, restart_page):
    info = next(records(device, "stDeviceInfo"), [])
    if len(info) < 5 or not info[1] or info[4].upper() != "HG8145X6-6TE":
        raise Unsupported("Unsupported device information.")
    data = {}
    for key, variable in (("cpu", "cpuUsed"), ("memory", "memUsed")):
        value = scalar(device, variable)
        if re.fullmatch(r"\d{1,3}%", value) and int(value[:-1]) <= 100:
            data[key] = int(value[:-1])
    ont = next(records(device, "ONTInfo"), [])
    if len(ont) >= 3:
        data["pon"] = ont[2]
    optic = next(records(optics, "stOpticInfo"), [])
    for index, key in enumerate(("tx", "rx", "voltage", "temperature", "bias"), 2):
        if len(optic) > index and re.fullmatch(
            r"-?\d+(?:\.\d+)?", optic[index].strip()
        ):
            data[key] = float(optic[index])
    if "function USERDevice(" in clients:
        online = [
            r[7]
            for r in records(clients, "USERDevice")
            if len(r) > 7 and r[6] == "Online"
        ]
        data.update(
            wifi_clients=online.count("WIFI"), wired_clients=online.count("ETH")
        )
    return Snapshot(
        info[1],
        info[4],
        info[2],
        info[3],
        data,
        profiles(wifi),
        radio_states(radio_page),
        native_restart(restart_page),
    )


class Router:
    def __init__(self, address, username, password, expected_serial=None):
        self.address = normalize_address(address)
        self.expected_serial = expected_serial
        self.username = username
        self._password = password
        self._lock = asyncio.Lock()

    async def _request(self, session, method, path, **kwargs):
        try:
            async with session.request(
                method, self.address + path, allow_redirects=False, **kwargs
            ) as response:
                if response.status != 200:
                    raise RouterError(f"Router returned HTTP {response.status}.")
                # This firmware prefixes some text responses with a UTF-8 BOM.
                return (await response.read()).decode("utf-8-sig", errors="replace")
        except (aiohttp.ClientError, TimeoutError) as error:
            raise RouterError("Could not reach the router.") from error

    def _connection(self):
        # Firmware closes sockets between requests and requires unquoted cookie values.
        return aiohttp.ClientSession(
            connector=aiohttp.TCPConnector(force_close=True),
            cookie_jar=aiohttp.CookieJar(unsafe=True, quote_cookie=False),
            timeout=aiohttp.ClientTimeout(total=10),
            headers={"Referer": self.address + "/", "Origin": self.address},
        )

    async def reachable(self):
        async with self._connection() as session:
            front = await self._request(session, "GET", "/")
            return unescape(scalar(front, "ProductName")).upper() == "HG8145X6-6TE"

    @asynccontextmanager
    async def _logged_in(self):
        async with self._lock, self._connection() as session:
            # Never force a login, reuse an admin's cookie, or follow a redirect with credentials.
            front = await self._request(session, "GET", "/")
            if unescape(scalar(front, "ProductName")).upper() != "HG8145X6-6TE":
                raise Unsupported("This login page is not a supported Huawei ONT.")
            if scalar(front, "FailStat") in {"1", "2"} or scalar(
                front, "LockLeftTime"
            ) not in {"", "0"}:
                raise SessionBusy("The router is busy or delaying login.")
            nonce = (
                await self._request(session, "POST", "/asp/GetRandCount.asp")
            ).strip()
            if not re.fullmatch(r"[A-Za-z0-9_-]{8,128}", nonce):
                raise RouterError("Unexpected login challenge.")
            session.cookie_jar.update_cookies(
                {"Cookie": "body:Language:english:id=-1"},
                response_url=URL(self.address),
            )
            reply = await self._request(
                session,
                "POST",
                "/login.cgi",
                data={
                    "UserName": self.username,
                    "PassWord": base64.b64encode(self._password.encode()).decode(),
                    "Language": "english",
                    "x.X_HW_Token": nonce,
                },
            )
            if not re.search(
                r"""(?:pageName\s*=\s*|location\.replace\(\s*)["']/?index\.asp["']""",
                reply,
            ):
                front = await self._request(session, "GET", "/")
                if scalar(front, "LoginTimes") not in {"", "0"}:
                    raise InvalidAuth("The router rejected the credentials.")
                raise SessionBusy("The router declined a new session.")
            token = nonce
            try:
                token = csrf(await self._request(session, "GET", "/index.asp"))
                yield session, token
            finally:
                try:
                    await self._request(
                        session, "POST", "/logout.cgi", data={"x.X_HW_Token": token}
                    )
                except RouterError:
                    _LOGGER.warning("The router did not acknowledge logout")

    async def snapshot(self):
        async with self._logged_in() as (session, _):
            device = await self._request(session, "GET", DEVICE)

            async def optional(method, path):
                try:
                    return await self._request(session, method, path)
                except RouterError:
                    return ""

            # Some ONTs accept just one request at a time per session.
            optics = await optional("GET", OPTICS)
            clients = await optional("POST", CLIENTS)
            wifi = await optional("GET", WIFI)
            radio_page = await optional("GET", RADIO_LIST)
            restart_page = await optional("GET", AUTO_REBOOT)
            return parse_snapshot(
                device, optics, clients, wifi, radio_page, restart_page
            )

    async def _verify_target(self, session):
        if self.expected_serial is None:
            return
        page = await self._request(session, "GET", DEVICE)
        info = next(records(page, "stDeviceInfo"), [])
        if len(info) < 2 or info[1] != self.expected_serial:
            raise RouterError("The address belongs to another router.")

    async def change_guest(self, slot, expected_name, *, enabled=None, name=None):
        if slot not in EXTRA_SLOTS or (enabled is None) == (name is None):
            raise RouterError("Select an existing secondary Wi-Fi profile.")
        if name is not None and (
            not name.strip() or len(name.encode()) > 32 or not name.isprintable()
        ):
            raise RouterError("SSID must contain 1 to 32 bytes of printable text.")
        async with self._logged_in() as (session, _):
            await self._verify_target(session)
            page = await self._request(session, "GET", WIFI)
            current = profiles(page).get(slot)
            if not current or current.name != expected_name:
                raise RouterError("The Wi-Fi profile changed. Refresh the device.")
            if enabled and not current.secured:
                raise RouterError(
                    "Configure WPA2-Personal with AES on this SSID first."
                )
            if (
                name == current.name
                or enabled is not None
                and enabled == current.enabled
            ):
                return current
            if name is not None and any(
                len(row) > 3 and row[3] == name for row in records(page, "stWlan")
            ):
                raise RouterError("This SSID is already in use.")
            value = (
                {"y.SSID": name}
                if name is not None
                else {"y.Enable": str(int(enabled))}
            )
            await self._request(
                session,
                "POST",
                "/html/amp/wlanbasic/set.cgi",
                params={
                    "y": f"InternetGatewayDevice.LANDevice.1.WLANConfiguration.{slot}",
                    "RequestFile": WIFI.lstrip("/"),
                },
                data={**value, "x.X_HW_Token": csrf(page)},
                headers={"Referer": self.address + WIFI},
            )
            for delay in (0, 1, 2):
                await asyncio.sleep(delay)
                changed = profiles(await self._request(session, "GET", WIFI)).get(slot)
                if (
                    changed
                    and changed.name == (name if name is not None else current.name)
                    and changed.enabled
                    == (current.enabled if enabled is None else enabled)
                ):
                    return changed
            raise RouterError("The router did not confirm the Wi-Fi change.")

    async def set_radio(self, band, enabled):
        if band not in {"2g", "5g"} or not isinstance(enabled, bool):
            raise RouterError("Select a supported Wi-Fi band.")
        async with self._logged_in() as (session, _):
            await self._verify_target(session)

            async def read():
                return radio_states(
                    await self._request(session, "GET", RADIO_LIST)
                ).get(band)

            current = await read()
            if current is None:
                raise Unsupported("Wi-Fi band unavailable.")
            if current.enabled == enabled:
                return current
            page = await self._request(session, "GET", WIFI)
            cover = scalar(page, "HiLinkRoll")
            if cover not in {"0", "1"} or "function EnableSubmit()" not in page:
                raise Unsupported("Unknown wireless control form.")
            params = {
                "y": RADIO_ROOT + str(current.instance),
                "RequestFile": WIFI.lstrip("/"),
            }
            value = str(int(enabled))
            if cover == "1":
                params["x"] = "InternetGatewayDevice.X_HW_DEBUG.AMP.SetWifiCoverEnable"
            await self._request(
                session,
                "POST",
                "/html/amp/wlanbasic/set.cgi",
                params=params,
                data={
                    "x.Enable": value,
                    "x.RadioInst": str(current.instance),
                    "y.Enable": value,
                    "x.X_HW_Token": csrf(page),
                },
                headers={"Referer": self.address + WIFI},
            )
            for delay in (0, 1, 2):
                await asyncio.sleep(delay)
                changed = await read()
                if changed == Radio(current.instance, enabled):
                    return changed
            raise RouterError("The router did not confirm the Wi-Fi radio change.")

    async def set_native_restart(self, field, value):
        return await self.update_native_restart({field: value})

    async def update_native_restart(self, changes, expected=None):
        fields = {
            "enabled": "Enable",
            "days": "RunningDays",
            "start": "RebootStartTime",
            "end": "RebootEndTime",
        }
        if not changes or any(
            key not in fields or type(v) is not (bool if key == "enabled" else int)
            for key, v in changes.items()
        ):
            raise RouterError("Invalid router restart setting.")
        async with self._logged_in() as (session, _):
            await self._verify_target(session)
            page = await self._request(session, "GET", AUTO_REBOOT)
            current = native_restart(page)
            if current is None or "function SubmitRebootConfig()" not in page:
                raise Unsupported(
                    "The router does not expose automatic restart settings."
                )
            if expected is not None and current.form_values() != expected:
                raise PolicyChanged(current)
            desired = replace(current, **changes)
            desired.validate()
            if desired == current:
                return current
            # The firmware validates the complete window in a single form submission.
            await self._request(
                session,
                "POST",
                "/html/ssmp/reboot/set.cgi",
                params={"x": AUTO_ROOT, "RequestFile": AUTO_REBOOT.lstrip("/")},
                data={
                    **{
                        "x." + fields[k]: str(int(v))
                        for k, v in changes.items()
                        if getattr(current, k) != v
                    },
                    "x.X_HW_Token": csrf(page),
                },
                headers={"Referer": self.address + AUTO_REBOOT},
            )
            for delay in (0, 1, 2):
                await asyncio.sleep(delay)
                result = native_restart(
                    await self._request(session, "GET", AUTO_REBOOT)
                )
                if result and all(getattr(result, k) == v for k, v in changes.items()):
                    return result
            raise RouterError(
                "The router did not confirm the automatic restart setting."
            )

    async def reboot(self):
        async with self._logged_in() as (session, _):
            await self._verify_target(session)
            page = await self._request(session, "GET", MAINTENANCE)
            if (
                "function SaveandReboot()" not in page
                or "SMP.DM.ResetBoard" not in page
            ):
                raise Unsupported("Save and restart is unavailable.")
            await self._request(
                session,
                "POST",
                "/html/ssmp/cfgfile/set.cgi",
                params={
                    "x": "InternetGatewayDevice.X_HW_DEBUG.SSP.DBSave",
                    "y": "InternetGatewayDevice.X_HW_DEBUG.SMP.DM.ResetBoard",
                    "RequestFile": MAINTENANCE.lstrip("/"),
                },
                data={"x.X_HW_Token": csrf(page)},
                headers={"Referer": self.address + MAINTENANCE},
            )
