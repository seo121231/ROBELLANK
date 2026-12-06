from __future__ import annotations

import asyncio
import datetime as dt
import enum
import json
import sys
import types
import unittest
from decimal import Decimal
from unittest.mock import patch


def _install_stubs() -> None:
    if "asyncpg" not in sys.modules:
        asyncpg_mod = types.ModuleType("asyncpg")

        class PostgresError(Exception):
            pass

        asyncpg_mod.PostgresError = PostgresError
        asyncpg_mod.Pool = object
        asyncpg_mod.Connection = object
        asyncpg_mod.Record = dict
        asyncpg_mod.create_pool = lambda *a, **kw: None
        sys.modules["asyncpg"] = asyncpg_mod

    if "dotenv" not in sys.modules:
        dotenv_mod = types.ModuleType("dotenv")
        dotenv_mod.load_dotenv = lambda *a, **kw: False
        sys.modules["dotenv"] = dotenv_mod

    if "discord" in sys.modules:
        return

    discord_mod = types.ModuleType("discord")
    abc_mod = types.ModuleType("discord.abc")
    ui_mod = types.ModuleType("discord.ui")
    app_commands_mod = types.ModuleType("discord.app_commands")
    checks_mod = types.ModuleType("discord.app_commands.checks")
    ext_mod = types.ModuleType("discord.ext")
    tasks_mod = types.ModuleType("discord.ext.tasks")

    class Locale(enum.Enum):
        korean = "ko"
        american_english = "en-US"
        british_english = "en-GB"

    class ButtonStyle(enum.Enum):
        primary = 1
        secondary = 2
        success = 3
        danger = 4

    class TextStyle(enum.Enum):
        short = 1
        paragraph = 2

    class AppCommandOptionType(enum.Enum):
        string = 3
        integer = 4
        boolean = 5
        user = 6
        channel = 7
        number = 10

    class TranslationContextLocation(enum.Enum):
        command_description = 1
        group_description = 2
        parameter_description = 3
        choice_name = 4

    class Intents:
        def __init__(self) -> None:
            self.guilds = False
            self.guild_messages = False
            self.voice_states = False

        @classmethod
        def none(cls) -> "Intents":
            return cls()

    class Color:
        def __init__(self, value: int = 0) -> None:
            self.value = value

        @classmethod
        def gold(cls) -> "Color":
            return cls(0xD7B43B)

    class AllowedMentions:
        @classmethod
        def none(cls) -> "AllowedMentions":
            return cls()

    class EmbedField:
        def __init__(self, name: str, value: str, inline: bool = True) -> None:
            self.name = name
            self.value = value
            self.inline = inline

    class EmbedFooter:
        def __init__(self, text: str | None = None, icon_url: str | None = None) -> None:
            self.text = text
            self.icon_url = icon_url

    class Embed:
        def __init__(self, *, title=None, description=None, color=None, colour=None) -> None:
            self.title = title
            self.description = description
            self.color = color if color is not None else colour
            self.fields: list[EmbedField] = []
            self.footer = EmbedFooter()

        def add_field(self, *, name: str, value: str, inline: bool = True) -> "Embed":
            self.fields.append(EmbedField(name, value, inline))
            return self

        def set_footer(self, *, text: str | None = None, icon_url: str | None = None) -> "Embed":
            self.footer = EmbedFooter(text=text, icon_url=icon_url)
            return self

        def to_dict(self) -> dict:
            return {
                "title": self.title,
                "description": self.description,
                "color": self.color,
                "fields": [
                    {"name": f.name, "value": f.value, "inline": f.inline}
                    for f in self.fields
                ],
                "footer": {"text": self.footer.text, "icon_url": self.footer.icon_url},
            }

        @classmethod
        def from_dict(cls, data: dict) -> "Embed":
            emb = cls(
                title=data.get("title"),
                description=data.get("description"),
                color=data.get("color"),
            )
            for f in data.get("fields", []):
                emb.add_field(name=f["name"], value=f["value"], inline=f.get("inline", True))
            footer = data.get("footer") or {}
            if footer.get("text"):
                emb.set_footer(text=footer["text"], icon_url=footer.get("icon_url"))
            return emb

    class Object:
        def __init__(self, id: int) -> None:
            self.id = id

    class Client:
        def __init__(self, *, intents=None, **kwargs) -> None:
            self.intents = intents
            self.guilds = []

        def event(self, fn):
            return fn

        def get_guild(self, guild_id: int):
            for g in self.guilds:
                if g.id == guild_id:
                    return g
            return None

        async def wait_until_ready(self) -> None:
            return None

    class AppCommandError(Exception):
        pass

    class MissingPermissions(AppCommandError):
        pass

    class CheckFailure(AppCommandError):
        pass

    class TransformerError(AppCommandError):
        pass

    class Translator:
        pass

    class TranslationContext:
        def __init__(self, location=None, data=None) -> None:
            self.location = location
            self.data = data

    class _Subscriptable:
        def __class_getitem__(cls, item):
            return int

    class Choice(_Subscriptable):
        def __init__(self, *, name: str, value) -> None:
            self.name = name
            self.value = value

    class Range(_Subscriptable):
        pass

    class Parameter:
        def __init__(self, name: str, description: str = "") -> None:
            self.name = name
            self.display_name = name
            self.description = description
            self.choices = []
            self.type = AppCommandOptionType.string

    class Command:
        def __init__(self, *, name: str, description: str = "", callback=None) -> None:
            self.name = name
            self.description = description
            self.callback = callback
            self.checks = list(getattr(callback, "__discord_app_commands_checks__", []))
            self.parent = None
            self.parameters: list[Parameter] = []

        @property
        def qualified_name(self) -> str:
            parts = []
            cur = self
            while cur is not None and getattr(cur, "name", None):
                parts.append(cur.name)
                cur = cur.parent
            return " ".join(reversed(parts))

        def autocomplete(self, param: str):
            def deco(fn):
                return fn
            return deco

        def error(self, fn):
            return fn

    class Group:
        def __init__(self, *, name: str, description: str = "") -> None:
            self.name = name
            self.description = description
            self._commands: dict[str, Command | Group] = {}
            self.parent = None
            self.checks = []

        @property
        def qualified_name(self) -> str:
            parts = []
            cur = self
            while cur is not None and getattr(cur, "name", None):
                parts.append(cur.name)
                cur = cur.parent
            return " ".join(reversed(parts))

        @property
        def commands(self):
            return list(self._commands.values())

        def add_command(self, cmd) -> None:
            cmd.parent = self
            self._commands[cmd.name] = cmd

        def get_command(self, name: str):
            return self._commands.get(name)

        def remove_command(self, name: str):
            cmd = self._commands.pop(name, None)
            if cmd is not None:
                cmd.parent = None
            return cmd

        def walk_commands(self):
            for cmd in list(self._commands.values()):
                yield cmd
                if isinstance(cmd, Group):
                    yield from cmd.walk_commands()

        def command(self, *, name: str, description: str = ""):
            def deco(fn):
                cmd = Command(name=name, description=description, callback=fn)
                self.add_command(cmd)
                return cmd
            return deco

    class CommandTree:
        def __init__(self, client) -> None:
            self.client = client
            self._commands: dict[str, Command | Group] = {}

        def command(self, *, name: str, description: str = ""):
            def deco(fn):
                cmd = Command(name=name, description=description, callback=fn)
                self.add_command(cmd)
                return cmd
            return deco

        def add_command(self, cmd) -> None:
            cmd.parent = None
            self._commands[cmd.name] = cmd

        def get_command(self, name: str):
            return self._commands.get(name)

        def remove_command(self, name: str):
            return self._commands.pop(name, None)

        def get_commands(self):
            return list(self._commands.values())

        def walk_commands(self):
            for cmd in list(self._commands.values()):
                yield cmd
                if isinstance(cmd, Group):
                    yield from cmd.walk_commands()

        async def set_translator(self, translator) -> None:
            return None

        def clear_commands(self, *, guild=None) -> None:
            return None

        async def sync(self, *, guild=None):
            return []

    def _passthrough_decorator(*args, **kwargs):
        def deco(fn):
            return fn
        return deco

    def _has_permissions(**kwargs):
        def pred(*a, **kw):
            return True

        def deco(target):
            if isinstance(target, Command):
                target.checks.append(pred)
            else:
                checks = list(getattr(target, "__discord_app_commands_checks__", []))
                checks.append(pred)
                target.__discord_app_commands_checks__ = checks
            return target
        return deco

    def _check(pred):
        def deco(target):
            if isinstance(target, Command):
                target.checks.append(pred)
            else:
                checks = list(getattr(target, "__discord_app_commands_checks__", []))
                checks.append(pred)
                target.__discord_app_commands_checks__ = checks
            return target
        return deco

    class View:
        def __init__(self, *, timeout=None) -> None:
            self.timeout = timeout
            self.children = []

        def add_item(self, item) -> None:
            self.children.append(item)

        def clear_items(self) -> None:
            self.children.clear()

    class Modal:
        def __init_subclass__(cls, **kwargs) -> None:
            super().__init_subclass__()

        def __init__(self, *, title: str = "", timeout=None) -> None:
            self.title = title
            self.timeout = timeout

        def add_item(self, item) -> None:
            pass

    class UIItem:
        def __init__(self, *args, **kwargs) -> None:
            self.label = kwargs.get("label")
            self.placeholder = kwargs.get("placeholder")
            self.options = kwargs.get("options", [])
            self.disabled = kwargs.get("disabled", False)

    def _ui_button(*args, **kwargs):
        def deco(fn):
            return fn
        return deco

    class SelectOption:
        def __init__(self, *, label: str, value: str, description: str | None = None, default: bool = False) -> None:
            self.label = label
            self.value = value
            self.description = description
            self.default = default

    class _TaskLoop:
        def __init__(self, fn) -> None:
            self.fn = fn

        def before_loop(self, fn):
            return fn

        def start(self, *args, **kwargs) -> None:
            pass

        def is_running(self) -> bool:
            return False

        async def __call__(self, *args, **kwargs):
            return await self.fn(*args, **kwargs)

    def _tasks_loop(**kwargs):
        def deco(fn):
            return _TaskLoop(fn)
        return deco

    abc_mod.User = object
    abc_mod.GuildChannel = object
    ui_mod.View = View
    ui_mod.Modal = Modal
    ui_mod.Button = UIItem
    ui_mod.Select = UIItem
    ui_mod.UserSelect = UIItem
    ui_mod.TextInput = UIItem
    ui_mod.button = _ui_button
    checks_mod.has_permissions = _has_permissions
    checks_mod.check = _check

    app_commands_mod.Translator = Translator
    app_commands_mod.TranslationContext = TranslationContext
    app_commands_mod.TranslationContextLocation = TranslationContextLocation
    app_commands_mod.locale_str = str
    app_commands_mod.AppCommandError = AppCommandError
    app_commands_mod.MissingPermissions = MissingPermissions
    app_commands_mod.CheckFailure = CheckFailure
    app_commands_mod.TransformerError = TransformerError
    app_commands_mod.Choice = Choice
    app_commands_mod.Range = Range
    app_commands_mod.Command = Command
    app_commands_mod.Group = Group
    app_commands_mod.CommandTree = CommandTree
    app_commands_mod.describe = _passthrough_decorator
    app_commands_mod.rename = _passthrough_decorator
    app_commands_mod.choices = _passthrough_decorator
    app_commands_mod.autocomplete = _passthrough_decorator
    app_commands_mod.checks = checks_mod

    tasks_mod.loop = _tasks_loop
    ext_mod.tasks = tasks_mod

    discord_mod.abc = abc_mod
    discord_mod.ui = ui_mod
    discord_mod.app_commands = app_commands_mod
    discord_mod.ext = ext_mod
    discord_mod.Locale = Locale
    discord_mod.ButtonStyle = ButtonStyle
    discord_mod.TextStyle = TextStyle
    discord_mod.AppCommandOptionType = AppCommandOptionType
    discord_mod.Intents = Intents
    discord_mod.Color = Color
    discord_mod.AllowedMentions = AllowedMentions
    discord_mod.Embed = Embed
    discord_mod.Object = Object
    discord_mod.Client = Client
    discord_mod.Interaction = object
    discord_mod.Member = object
    discord_mod.User = object
    discord_mod.Role = object
    discord_mod.Guild = object
    discord_mod.TextChannel = object
    discord_mod.Message = object
    discord_mod.VoiceState = object
    discord_mod.SelectOption = SelectOption
    discord_mod.utils = types.SimpleNamespace(get=lambda iterable, **attrs: None)

    sys.modules["discord"] = discord_mod
    sys.modules["discord.abc"] = abc_mod
    sys.modules["discord.ui"] = ui_mod
    sys.modules["discord.app_commands"] = app_commands_mod
    sys.modules["discord.app_commands.checks"] = checks_mod
    sys.modules["discord.ext"] = ext_mod
    sys.modules["discord.ext.tasks"] = tasks_mod


_install_stubs()

import localization  # noqa: E402
import main as bot_main  # noqa: E402


class FakeTransaction:
    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False


class FakeAcquire:
    def __init__(self, conn: "FakeConnection") -> None:
        self.conn = conn

    async def __aenter__(self):
        return self.conn

    async def __aexit__(self, exc_type, exc, tb):
        return False


class FakePool:
    def __init__(self, conn: "FakeConnection") -> None:
        self.conn = conn

    def acquire(self) -> FakeAcquire:
        return FakeAcquire(self.conn)


class FakeConnection:
    def __init__(self) -> None:
        self.currencies: dict[tuple[str, str], dict] = {}
        self.accounts: dict[tuple[str, str], dict] = {}
        self.balances: dict[tuple[int, int], int] = {}
        self.bp_accounts: dict[tuple[str, str], dict] = {}
        self.voice_sessions: dict[tuple[str, str], dict] = {}
        self.daily_gambles: dict[tuple[str, str, str], int] = {}
        self.go_stop_active: set[tuple[str, str]] = set()
        self.stocks: dict[tuple[str, str], dict] = {}
        self.holdings: dict[tuple[int, int], int] = {}
        self.orders: list[dict] = []
        self.trades: list[dict] = []
        self.loans: list[dict] = []
        self.credit_history: list[dict] = []
        self.payroll_runs: set[tuple[str, str]] = set()
        self.transactions: list[dict] = []
        self._next_id = 100

    def _alloc_id(self) -> int:
        self._next_id += 1
        return self._next_id

    def transaction(self) -> FakeTransaction:
        return FakeTransaction()

    def seed_currency(
        self,
        guild_id: str,
        name: str,
        symbol: str,
        exchange_value: Decimal,
        *,
        is_base: bool = False,
    ) -> dict:
        row = {
            "id": self._alloc_id(),
            "guild_id": guild_id,
            "name": name,
            "symbol": symbol,
            "exchange_value": exchange_value,
            "deposit_rate": Decimal("0"),
            "loan_rate": Decimal("0"),
            "is_base": is_base,
            "active": True,
        }
        self.currencies[(guild_id, name.lower())] = row
        return row

    def seed_account(
        self,
        guild_id: str,
        user_id: str,
        *,
        credit_score: int = 50,
        tier_key: str = "bronze",
    ) -> dict:
        row = {
            "id": self._alloc_id(),
            "guild_id": guild_id,
            "discord_user_id": user_id,
            "frozen": False,
            "tier_key": tier_key,
            "credit_score": credit_score,
        }
        self.accounts[(guild_id, user_id)] = row
        return row

    def set_wallet(self, account_id: int, currency_id: int, amount: int) -> None:
        self.balances[(account_id, currency_id)] = amount

    def get_wallet(self, account_id: int, currency_id: int) -> int:
        return self.balances.get((account_id, currency_id), 0)

    def _find_account_by_id(self, account_id: int) -> dict | None:
        for acct in self.accounts.values():
            if acct["id"] == account_id:
                return acct
        return None

    async def fetchrow(self, query: str, *args):
        q = " ".join(query.split())
        if "FROM bank_bp_voice_sessions" in q:
            return self.voice_sessions.get((args[0], args[1]))
        if "FROM bank_currencies" in q and "lower(name)=lower($2)" in q:
            guild_id, name = args[0], str(args[1]).lower()
            for (g, cname), row in self.currencies.items():
                if g == guild_id and row["active"] and (
                    cname == name
                    or row["symbol"].lower() == name
                    or (name in {"bell", "벨"} and cname in {"bell", "벨"})
                    or (name in {"coin", "코인"} and cname in {"coin", "코인"})
                ):
                    return row
            return None
        if "FROM bank_currencies" in q and "lower(name) IN ('coin','코인')" in q:
            guild_id = args[0]
            for (g, name), row in self.currencies.items():
                if g == guild_id and row["active"] and (name in {"coin", "코인"} or row["symbol"].upper() == "COIN"):
                    return row
            return None
        if "INSERT INTO bank_currencies" in q and "VALUES ($1,$2,$3,$4" in q:
            return self.seed_currency(args[0], args[1], args[2], Decimal(str(args[3])))
        if "FROM bank_currencies" in q and "is_base=true" in q:
            guild_id = args[0]
            for (g, _), row in self.currencies.items():
                if g == guild_id and row["is_base"] and row["active"]:
                    return row
            return None
        if "INSERT INTO bank_currencies" in q and "'bell'" in q:
            return self.seed_currency(args[0], "bell", "B", Decimal("1"), is_base=True)
        if "FROM bank_accounts WHERE guild_id=$1 AND discord_user_id=$2" in q:
            return self.accounts.get((args[0], args[1]))
        if "SELECT wallet FROM bank_balances" in q:
            return {"wallet": self.balances.get((args[0], args[1]), 0)}
        if "INSERT INTO bank_bp_daily_gambles" in q:
            key = (args[0], args[1], args[2].isoformat() if hasattr(args[2], "isoformat") else str(args[2]))
            limit = int(args[3])
            cur = self.daily_gambles.get(key, 0)
            if cur >= limit:
                return None
            self.daily_gambles[key] = cur + 1
            return {"plays": cur + 1}
        if "FROM bank_stocks" in q and "lower(trim(name))=lower(trim($2))" in q:
            return self.stocks.get((args[0], str(args[1]).strip().lower()))
        if "INSERT INTO bank_stock_orders" in q:
            order = {
                "id": self._alloc_id(),
                "guild_id": args[0],
                "stock_id": args[1],
                "account_id": args[2],
                "side": args[3],
                "limit_price": args[4],
                "quantity": args[5],
                "remaining": args[5],
                "status": "open",
            }
            self.orders.append(order)
            return {"id": order["id"]}
        return None

    async def fetch(self, query: str, *args):
        q = " ".join(query.split())
        if "SELECT account_id,wallet FROM bank_balances" in q:
            currency_id, acct_ids = args[0], list(args[1])
            return [
                {"account_id": aid, "wallet": self.balances.get((aid, currency_id), 0)}
                for aid in sorted(acct_ids)
            ]
        if "FROM bank_stock_orders" in q and "status IN ('open','partial')" in q:
            stock_id, opposite, my_acct, side, limit_price = args
            matched = []
            for o in self.orders:
                if (
                    o["stock_id"] == stock_id
                    and o["side"] == opposite
                    and o["status"] in {"open", "partial"}
                    and o["account_id"] != my_acct
                ):
                    if (side == "buy" and o["limit_price"] <= limit_price) or (
                        side == "sell" and o["limit_price"] >= limit_price
                    ):
                        matched.append(dict(o))
            if side == "buy":
                matched.sort(key=lambda r: (r["limit_price"], r["id"]))
            else:
                matched.sort(key=lambda r: (-r["limit_price"], r["id"]))
            return matched
        if "FROM bank_loans l JOIN bank_accounts a" in q:
            guild_id, current_time = args
            cutoff = current_time - dt.timedelta(days=5)
            rows = []
            for loan in self.loans:
                if (
                    loan["guild_id"] == guild_id
                    and loan["loan_type"] == "credit"
                    and loan["status"] == "approved"
                    and loan["due_at"] is not None
                    and loan["due_at"] <= cutoff
                    and loan["credit_overdue_stage"] < 2
                ):
                    acct = self._find_account_by_id(loan["account_id"])
                    rows.append(
                        {
                            "id": loan["id"],
                            "account_id": loan["account_id"],
                            "due_at": loan["due_at"],
                            "credit_overdue_stage": loan["credit_overdue_stage"],
                            "discord_user_id": acct["discord_user_id"],
                            "credit_score": acct["credit_score"],
                        }
                    )
            return rows
        return []

    async def fetchval(self, query: str, *args):
        q = " ".join(query.split())
        if "EXISTS ( SELECT 1 FROM bank_bp_go_stop_sessions" in q:
            return (args[0], args[1]) in self.go_stop_active
        if "SELECT shares FROM bank_stock_holdings" in q:
            return self.holdings.get((args[0], args[1]), 0)
        if "SELECT COALESCE(SUM(remaining),0) FROM bank_stock_orders" in q:
            stock_id, account_id = args
            return sum(
                o["remaining"]
                for o in self.orders
                if o["stock_id"] == stock_id
                and o["account_id"] == account_id
                and o["side"] == "sell"
                and o["status"] in {"open", "partial"}
            )
        if "INSERT INTO bank_weekly_payroll_runs" in q:
            key = (args[0], args[1])
            if key in self.payroll_runs:
                return None
            self.payroll_runs.add(key)
            return self._alloc_id()
        return None

    async def execute(self, query: str, *args):
        q = " ".join(query.split())
        if "UPDATE bank_bp_voice_sessions SET last_rewarded_at" in q:
            sess = self.voice_sessions[(args[0], args[1])]
            sess["last_rewarded_at"] = sess["last_rewarded_at"] + dt.timedelta(
                minutes=3 * int(args[2])
            )
            return "UPDATE 1"
        if "INSERT INTO bank_bp_accounts" in q:
            key = (args[0], args[1])
            entry = self.bp_accounts.setdefault(key, {"balance": 0, "lifetime_earned": 0})
            entry["balance"] += int(args[2])
            entry["lifetime_earned"] += int(args[3])
            return "INSERT 0 1"
        if "INSERT INTO bank_accounts" in q:
            key = (args[0], args[1])
            if key not in self.accounts:
                self.seed_account(args[0], args[1])
            return "INSERT 0 1"
        if "INSERT INTO bank_balances (account_id,currency_id) VALUES ($1,$2)" in q:
            self.balances.setdefault((args[0], args[1]), 0)
            return "INSERT 0 1"
        if "UPDATE bank_balances SET wallet=$3 WHERE account_id=$1 AND currency_id=$2" in q:
            self.balances[(args[0], args[1])] = int(args[2])
            return "UPDATE 1"
        if "UPDATE bank_balances SET wallet=wallet+$1 WHERE account_id=$2 AND currency_id=$3" in q:
            key = (args[1], args[2])
            self.balances[key] = self.balances.get(key, 0) + int(args[0])
            return "UPDATE 1"
        if "UPDATE bank_balances SET wallet=wallet-$1 WHERE account_id=$2 AND currency_id=$3" in q:
            key = (args[1], args[2])
            self.balances[key] = self.balances.get(key, 0) - int(args[0])
            return "UPDATE 1"
        if "INSERT INTO bank_balances (account_id,currency_id,wallet)" in q:
            key = (args[0], args[1])
            self.balances[key] = self.balances.get(key, 0) + int(args[2])
            return "INSERT 0 1"
        if "INSERT INTO bank_stock_holdings" in q:
            key = (args[0], args[1])
            self.holdings[key] = self.holdings.get(key, 0) + int(args[2])
            return "INSERT 0 1"
        if "UPDATE bank_stock_holdings SET shares=shares-$1" in q:
            key = (args[1], args[2])
            self.holdings[key] = self.holdings.get(key, 0) - int(args[0])
            return "UPDATE 1"
        if "UPDATE bank_stock_orders SET remaining=remaining-$1" in q:
            fill, order_id = int(args[0]), args[1]
            for o in self.orders:
                if o["id"] == order_id:
                    o["remaining"] -= fill
                    o["status"] = "filled" if o["remaining"] == 0 else "partial"
            return "UPDATE 1"
        if "UPDATE bank_stock_orders SET remaining=$1" in q:
            rem, order_id = int(args[0]), args[1]
            for o in self.orders:
                if o["id"] == order_id:
                    o["remaining"] = rem
                    o["status"] = "filled" if rem == 0 else "open"
            return "UPDATE 1"
        if "INSERT INTO bank_stock_trades" in q:
            self.trades.append(
                {
                    "guild_id": args[0],
                    "stock_id": args[1],
                    "buyer_account_id": args[2],
                    "seller_account_id": args[3],
                    "currency_id": args[4],
                    "shares": args[5],
                    "execution_price": args[6],
                    "gross_amount": args[7],
                    "fee": args[8],
                }
            )
            return "INSERT 0 1"
        if "UPDATE bank_loans SET credit_overdue_stage=$2" in q:
            for loan in self.loans:
                if loan["id"] == args[0]:
                    loan["credit_overdue_stage"] = int(args[1])
            return "UPDATE 1"
        if "UPDATE bank_accounts SET credit_score=$1 WHERE id=$2" in q:
            acct = self._find_account_by_id(args[1])
            if acct is not None:
                acct["credit_score"] = int(args[0])
            return "UPDATE 1"
        if "INSERT INTO bank_credit_score_history" in q:
            self.credit_history.append(
                {
                    "guild_id": args[0],
                    "target": args[1],
                    "old_score": args[2],
                    "new_score": args[3],
                    "reason": args[4],
                }
            )
            return "INSERT 0 1"
        if "INSERT INTO bank_transactions" in q:
            self.transactions.append(
                {
                    "guild_id": args[0],
                    "type": args[1],
                    "actor_id": args[2],
                    "target_id": args[3],
                    "currency_id": args[4],
                    "amount": args[5],
                    "fee": args[6],
                    "description": args[7],
                    "metadata": json.loads(args[8]),
                }
            )
            return "INSERT 0 1"
        return "OK"


class RobellankPureRulesTests(unittest.TestCase):
    def test_economy_and_role_constants(self) -> None:
        self.assertEqual(bot_main.BP_BELL_EXCHANGE_RATE, 500)
        self.assertEqual(bot_main.COIN_EXCHANGE_VALUE, Decimal("10"))
        self.assertEqual(bot_main.BP_CHAT_REWARD, 50)
        self.assertEqual(bot_main.BP_VOICE_REWARD_PER_3MIN, 100)
        self.assertEqual(bot_main.BP_VOICE_INTERVAL_SECONDS, 180)
        self.assertEqual(bot_main.BP_ATTENDANCE_REWARD, 1_000)
        self.assertEqual(bot_main.GAMBLE_DAILY_LIMIT, 15)
        self.assertEqual(bot_main.GAMBLE_MAX_WAGER_COIN, 5_000)
        self.assertEqual(bot_main.GAMBLE_FEE_PERCENT, Decimal("5"))
        self.assertEqual(bot_main.STOCK_SELL_FEE_PERCENT, Decimal("7.5"))
        self.assertEqual(bot_main.GAME_MANAGER_FEE_SHARE_PERCENT, Decimal("35"))
        self.assertEqual(bot_main.MANAGEMENT_ROLE_ID, "1523122946032275456")
        self.assertEqual(bot_main.TRADING_ROLE_ID, "1523122304295506020")
        self.assertEqual(bot_main.GAME_MANAGER_ROLE_ID, "1578671683756228609")
        self.assertEqual(bot_main.GUILD_LEADER_ROLE_ID, "1524378401132118066")

    def test_gamble_payout_and_fee_rules(self) -> None:
        # Win 2x of 500 = 1000 gross -> 5% fee (50), 95% net (950)
        self.assertEqual(bot_main.calculate_gamble_payout_and_fee(1_000), (950, 50))
        # Draw 1x of 500 = 500 gross -> 5% fee (25), 95% net (475)
        self.assertEqual(bot_main.calculate_gamble_payout_and_fee(500), (475, 25))
        # Loss 0x = 0 -> (0, 0)
        self.assertEqual(bot_main.calculate_gamble_payout_and_fee(0), (0, 0))

    def test_manager_fee_pool_and_equal_split(self) -> None:
        # 35% of 100 fee = 35; shared equally among 3 managers -> 11 each
        pool_amount = bot_main.calculate_manager_fee_pool(100)
        self.assertEqual(pool_amount, 35)
        self.assertEqual(
            bot_main.split_equal_shares(pool_amount, ["u3", "u1", "u2", "u1"]),
            {"u1": 11, "u2": 11, "u3": 11},
        )
        # 7.5% stock sell fee on 2,000 COIN = 150 fee -> 35% = 53 COIN
        sell_fee = bot_main.calculate_stock_sell_fee(2_000)
        self.assertEqual(sell_fee, 150)
        self.assertEqual(bot_main.calculate_manager_fee_pool(sell_fee), 53)

    def test_pvp_game_outcomes_and_wager_validation(self) -> None:
        self.assertEqual(bot_main.rps_outcome("rock", "scissors"), 1)
        self.assertEqual(bot_main.rps_outcome("rock", "paper"), -1)
        self.assertEqual(bot_main.rps_outcome("paper", "paper"), 0)
        self.assertEqual(bot_main.dice_outcome(6, 2), 1)
        self.assertEqual(bot_main.dice_outcome(1, 5), -1)
        self.assertEqual(bot_main.dice_outcome(4, 4), 0)

        bot_main.validate_coin_wager(1)
        bot_main.validate_coin_wager(5_000)
        with self.assertRaises(ValueError):
            bot_main.validate_coin_wager(0)
        with self.assertRaises(ValueError):
            bot_main.validate_coin_wager(5_001)

    def test_weekly_payroll_and_overdue_credit_rules(self) -> None:
        self.assertEqual(
            bot_main.calculate_weekly_payroll_for_roles([bot_main.MANAGEMENT_ROLE_ID]),
            12_000,
        )
        self.assertEqual(
            bot_main.calculate_weekly_payroll_for_roles([bot_main.TRADING_ROLE_ID]),
            15_000,
        )
        self.assertEqual(
            bot_main.calculate_weekly_payroll_for_roles(
                [bot_main.MANAGEMENT_ROLE_ID, bot_main.TRADING_ROLE_ID]
            ),
            27_000,
        )

        # Overdue <5d -> 0, 5d -> stage 1 (-5), additional 5d (10d total) -> stage 2 (-10)
        self.assertEqual(bot_main.overdue_penalty_transition(0, 4 * 86_400), (0, 0))
        self.assertEqual(bot_main.overdue_penalty_transition(0, 5 * 86_400), (1, 5))
        self.assertEqual(bot_main.overdue_penalty_transition(1, 9 * 86_400), (1, 0))
        self.assertEqual(bot_main.overdue_penalty_transition(1, 10 * 86_400), (2, 10))
        self.assertEqual(bot_main.overdue_penalty_transition(0, 10 * 86_400), (2, 15))
        self.assertEqual(bot_main.overdue_penalty_transition(2, 20 * 86_400), (2, 0))

    def test_credit_adjustments_and_preserved_tiers(self) -> None:
        self.assertEqual(bot_main.CREDIT_ADJUSTMENTS["fraud"], ("사기 행위 (-25점)", -25))
        self.assertNotIn("savings_maturity", bot_main.CREDIT_ADJUSTMENTS)
        self.assertNotIn("savings_early", bot_main.CREDIT_ADJUSTMENTS)
        self.assertEqual(bot_main.TIER_REQUIREMENTS["platinum"]["bell_savings"], 200_000)

        # Manual role assignment via tier_for
        gold_member = type("Member", (), {"roles": [type("Role", (), {"name": "[gold] Member", "id": 1})()]})()
        vip_member = type("Member", (), {"roles": [type("Role", (), {"name": "[VIP] Member", "id": 2})()]})()
        self.assertEqual(bot_main.tier_for(gold_member), "gold")
        self.assertEqual(bot_main.tier_for(vip_member), "vip")

        # Registered commands include /profile rps and /profile dice
        self.assertIn("profile rps", bot_main.ACTION_COMMANDS_BY_PATH)
        self.assertIn("profile dice", bot_main.ACTION_COMMANDS_BY_PATH)
        self.assertIn("500", localization.translate_known_text("500BP 단위로 입력하세요", "en"))


class RobellankAsyncFlowTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.conn = FakeConnection()
        self.guild_id = "999999999999999999"
        self.bell = self.conn.seed_currency(self.guild_id, "bell", "B", Decimal("1"), is_base=True)
        self.coin = self.conn.seed_currency(self.guild_id, "coin", "COIN", Decimal("10"))
        self.pool_patch = patch.object(bot_main, "pool", FakePool(self.conn), create=True)
        self.pool_patch.start()

    def tearDown(self) -> None:
        self.pool_patch.stop()

    async def test_voice_settlement_awards_100_bp_per_3_minutes(self) -> None:
        now = dt.datetime(2026, 4, 1, 12, 0, 0, tzinfo=dt.UTC)
        self.conn.voice_sessions[(self.guild_id, "u1")] = {
            "last_rewarded_at": now - dt.timedelta(seconds=599)
        }
        minutes = await bot_main.settle_voice_session(self.conn, self.guild_id, "u1", now)
        self.assertEqual(minutes, 9)
        self.assertEqual(self.conn.bp_accounts[(self.guild_id, "u1")]["balance"], 300)
        # Remaining 59 seconds stays unrewarded; next check 120s later awards 100 BP
        later = now + dt.timedelta(seconds=120)
        self.assertEqual(await bot_main.settle_voice_session(self.conn, self.guild_id, "u1", later), 0)
        even_later = now + dt.timedelta(seconds=121)
        self.assertEqual(await bot_main.settle_voice_session(self.conn, self.guild_id, "u1", even_later), 3)
        self.assertEqual(self.conn.bp_accounts[(self.guild_id, "u1")]["balance"], 400)

    async def test_coin_gamble_fees_daily_limit_and_manager_share(self) -> None:
        player = self.conn.seed_account(self.guild_id, "p1")
        mgr1 = self.conn.seed_account(self.guild_id, "m1")
        mgr2 = self.conn.seed_account(self.guild_id, "m2")
        self.conn.set_wallet(player["id"], self.coin["id"], 20_000)

        today = dt.date(2026, 4, 1)
        # Win 2x on 1,000 COIN -> gross 2,000 -> fee 100, net 1,900 -> 35% of 100 = 35 -> 17 each
        new_bal, plays, net, fee = await bot_main.play_simple_coin_gamble(
            self.guild_id,
            "p1",
            1_000,
            2_000,
            today,
            game="lottery",
            manager_user_ids=["m1", "m2"],
        )
        self.assertEqual((new_bal, plays, net, fee), (20_900, 1, 1_900, 100))
        self.assertEqual(self.conn.get_wallet(mgr1["id"], self.coin["id"]), 17)
        self.assertEqual(self.conn.get_wallet(mgr2["id"], self.coin["id"]), 17)

        # Daily limit of 15 plays/day
        for _ in range(14):
            await bot_main.play_simple_coin_gamble(
                self.guild_id, "p1", 10, 0, today, game="lottery", manager_user_ids=[]
            )
        with self.assertRaises(ValueError):
            await bot_main.play_simple_coin_gamble(
                self.guild_id, "p1", 10, 0, today, game="lottery", manager_user_ids=[]
            )

    async def test_pvp_win_draw_and_fee_distribution(self) -> None:
        a = self.conn.seed_account(self.guild_id, "pvp_a")
        b = self.conn.seed_account(self.guild_id, "pvp_b")
        mgr = self.conn.seed_account(self.guild_id, "mgr")
        self.conn.set_wallet(a["id"], self.coin["id"], 2_000)
        self.conn.set_wallet(b["id"], self.coin["id"], 2_000)

        today = dt.date(2026, 4, 1)
        win_res = await bot_main.resolve_pvp_gamble(
            self.guild_id,
            "pvp_a",
            "pvp_b",
            1_000,
            1,
            game="rps",
            today=today,
            manager_user_ids=["mgr"],
        )
        self.assertEqual(win_res["net_a"], 1_900)
        self.assertEqual(win_res["net_b"], 0)
        self.assertEqual(win_res["balance_a"], 2_900)
        self.assertEqual(win_res["balance_b"], 1_000)
        self.assertEqual(win_res["manager_distributed"], 35)
        self.assertEqual(self.conn.get_wallet(mgr["id"], self.coin["id"]), 35)

        draw_res = await bot_main.resolve_pvp_gamble(
            self.guild_id,
            "pvp_a",
            "pvp_b",
            1_000,
            0,
            game="dice",
            today=today,
            manager_user_ids=["mgr"],
        )
        # Draw returns 1x with 5% fee: 950 net each, 50 fee each -> total_fee 100 -> manager +35
        self.assertEqual(draw_res["net_a"], 950)
        self.assertEqual(draw_res["net_b"], 950)
        self.assertEqual(draw_res["manager_distributed"], 35)
        self.assertEqual(self.conn.get_wallet(mgr["id"], self.coin["id"]), 70)

    async def test_stock_trade_uses_coin_7_5_fee_and_manager_share(self) -> None:
        seller = self.conn.seed_account(self.guild_id, "seller")
        buyer = self.conn.seed_account(self.guild_id, "buyer")
        mgr = self.conn.seed_account(self.guild_id, "mgr_stock")
        stock_id = 55
        self.conn.stocks[(self.guild_id, "alpha")] = {
            "id": stock_id,
            "name": "ALPHA",
            "description": "test",
            "current_price": 1_000,
            "total_shares": 100,
            "market_cap": 100_000,
            "listed": True,
        }
        self.conn.holdings[(stock_id, seller["id"])] = 10
        self.conn.set_wallet(buyer["id"], self.coin["id"], 10_000)

        fixed_kst = dt.datetime(2026, 4, 1, 14, 0, 0, tzinfo=dt.timezone(dt.timedelta(hours=9)))
        with patch.object(bot_main, "datetime") as mock_dt:
            mock_dt.now.return_value = fixed_kst
            await bot_main.place_order(
                self.guild_id, "seller", "ALPHA", "sell", 2, 1_000, manager_user_ids=["mgr_stock"]
            )
            await bot_main.place_order(
                self.guild_id, "buyer", "ALPHA", "buy", 2, 1_000, manager_user_ids=["mgr_stock"]
            )

        # Gross 2,000 COIN; 7.5% sell fee = 150; seller receives 1,850 COIN; manager receives 35% of 150 = 53
        self.assertEqual(self.conn.get_wallet(buyer["id"], self.coin["id"]), 8_000)
        self.assertEqual(self.conn.get_wallet(seller["id"], self.coin["id"]), 1_850)
        self.assertEqual(self.conn.get_wallet(mgr["id"], self.coin["id"]), 53)
        self.assertEqual(self.conn.trades[0]["currency_id"], self.coin["id"])

    async def test_overdue_penalties_and_wednesday_payroll(self) -> None:
        borrower = self.conn.seed_account(self.guild_id, "borrower", credit_score=60)
        due_at = dt.datetime(2026, 4, 1, 0, 0, 0, tzinfo=dt.UTC)
        self.conn.loans.append(
            {
                "id": 77,
                "guild_id": self.guild_id,
                "account_id": borrower["id"],
                "loan_type": "credit",
                "status": "approved",
                "due_at": due_at,
                "credit_overdue_stage": 0,
            }
        )

        # Day 5: -5
        self.assertEqual(
            await bot_main.apply_credit_overdue_penalties(self.guild_id, due_at + dt.timedelta(days=5)),
            1,
        )
        self.assertEqual(borrower["credit_score"], 55)
        # Re-running on Day 6 does not double-deduct
        self.assertEqual(
            await bot_main.apply_credit_overdue_penalties(self.guild_id, due_at + dt.timedelta(days=6)),
            0,
        )
        # Day 10 (additional 5 days): -10
        self.assertEqual(
            await bot_main.apply_credit_overdue_penalties(self.guild_id, due_at + dt.timedelta(days=10)),
            1,
        )
        self.assertEqual(borrower["credit_score"], 45)

        # Weekly payroll: Tuesday skipped, Wednesday pays once idempotently
        mgmt_member = type(
            "Member",
            (),
            {
                "id": 1001,
                "bot": False,
                "roles": [type("Role", (), {"id": int(bot_main.MANAGEMENT_ROLE_ID), "name": "관리직"})()],
            },
        )()
        trade_member = type(
            "Member",
            (),
            {
                "id": 1002,
                "bot": False,
                "roles": [type("Role", (), {"id": int(bot_main.TRADING_ROLE_ID), "name": "거래직"})()],
            },
        )()
        guild = type(
            "Guild",
            (),
            {
                "id": int(self.guild_id),
                "members": [mgmt_member, trade_member],
                "get_role": lambda self, rid: None,
            },
        )()

        tuesday_kst = dt.datetime(2026, 4, 7, 10, 0, 0, tzinfo=dt.timezone(dt.timedelta(hours=9)))
        self.assertEqual(
            await bot_main.run_weekly_payroll(guild, tuesday_kst),
            {"paid_members": 0, "total_bell": 0},
        )
        wednesday_kst = dt.datetime(2026, 4, 8, 9, 0, 0, tzinfo=dt.timezone(dt.timedelta(hours=9)))
        self.assertEqual(
            await bot_main.run_weekly_payroll(guild, wednesday_kst),
            {"paid_members": 2, "total_bell": 27_000},
        )
        # Second run same Wednesday skips idempotently
        self.assertEqual(
            await bot_main.run_weekly_payroll(guild, wednesday_kst),
            {"paid_members": 0, "total_bell": 0},
        )
        self.assertEqual(
            self.conn.get_wallet(self.conn.accounts[(self.guild_id, "1001")]["id"], self.bell["id"]),
            12_000,
        )
        self.assertEqual(
            self.conn.get_wallet(self.conn.accounts[(self.guild_id, "1002")]["id"], self.bell["id"]),
            15_000,
        )


if __name__ == "__main__":
    unittest.main()
