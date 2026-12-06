from __future__ import annotations

import asyncio
import json
import logging
import math
import os
import random
import re
import secrets
import unicodedata
import uuid
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP
from zoneinfo import ZoneInfo

import asyncpg
import discord
from discord import app_commands
from discord.ext import tasks
from dotenv import load_dotenv

from localization import SUPPORTED_LANGUAGES, translate_known_text, translate_message


load_dotenv()
DATABASE_URL = os.environ.get("DATABASE_URL")

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
logger = logging.getLogger("robellank-bankbot")
pool: asyncpg.Pool

ADMIN_DESCRIPTION_PREFIX = "Admin only · "
BANK_GOLD = 0xD7B43B
BELL_CURRENCY_NAME = "bell"
BELL_CURRENCY_SYMBOL = "B"
BP_CHAT_REWARD = 50
BP_VOICE_REWARD_PER_3MIN = 100
BP_VOICE_INTERVAL_SECONDS = 180
BP_ATTENDANCE_REWARD = 1_000
BP_BELL_EXCHANGE_RATE = 500
COIN_CURRENCY_NAME = "coin"
COIN_CURRENCY_SYMBOL = "COIN"
COIN_EXCHANGE_VALUE = Decimal("10")
GAMBLE_DAILY_LIMIT = 15
BP_DAILY_GAMBLE_LIMIT = GAMBLE_DAILY_LIMIT
GAMBLE_MAX_WAGER_COIN = 5_000
GAMBLE_FEE_PERCENT = Decimal("5")
GAME_MANAGER_FEE_SHARE_PERCENT = Decimal("35")
GAME_MANAGER_ROLE_ID = "1578671683756228609"
MANAGEMENT_ROLE_ID = "1523122946032275456"
TRADING_ROLE_ID = "1523122304295506020"
MANAGEMENT_PAYROLL_BELL = 12_000
TRADING_PAYROLL_BELL = 15_000
BP_GO_STOP_WIN_PERCENT = 49
BP_GO_STOP_MULTIPLIER = Decimal("2")
BP_MAX_BALANCE = 10**24 - 1
MESSAGE_CHUNK_LIMIT = 1800
CATEGORY_PAGE_SIZE = 25
HELP_PAGE_SIZE = 12
GUILD_LEADER_ROLE_ID = "1524378401132118066"
CREDIT_LOAN_PER_SCORE_POINT = 2_500
PLATINUM_CREDIT_LOAN_BONUS = 25_000
TIER_COLORS = {
    "bronze": 0xB87333,
    "silver": 0xAEB8C4,
    "gold": 0xD7B43B,
    "platinum": 0x63B8C1,
    "ace": 0x9470DB,
    "vip": 0xD76AA8,
}
COMMAND_CATEGORIES = (
    ("profile", "Accounts, balances, tier, history, and settings"),
    ("services", "Loans and bank storage"),
    ("requests", "Bank item requests"),
    ("savings", "Currency, transfers, exchanges, and deposits"),
    ("market", "Virtual stocks, trading, and market announcements"),
    ("admin", "Administrative bank settings and account controls"),
)
CATEGORY_LABELS = {
    "profile": {"en": "Accounts", "ko": "계정"},
    "services": {"en": "Services", "ko": "서비스"},
    "requests": {"en": "Requests", "ko": "의뢰"},
    "savings": {"en": "Savings", "ko": "저축"},
    "market": {"en": "Market", "ko": "시장"},
    "admin": {"en": "Admin", "ko": "관리자"},
}
COMMAND_DESCRIPTION_KO = {
    "profile": "계정, 잔액, 등급, 거래 내역 및 설정",
    "services": "대출 및 은행 보관 서비스",
    "profile bp": "BP 잔액과 레벨을 확인합니다",
    "profile attendance": "오늘의 BP 출석 보상을 받습니다",
    "profile lottery": "COIN을 걸고 즉석복권을 합니다",
    "profile black-white": "흑백을 골라 COIN을 겁니다",
    "profile go-stop": "GO-STOP에 COIN을 걸고 연속 도전합니다",
    "profile rps": "다른 사용자와 COIN을 걸고 가위바위보 PVP를 합니다",
    "profile dice": "다른 사용자와 COIN을 걸고 주사위 PVP를 합니다",
    "savings convert-bp": "BP를 벨로 환전합니다",
    "services vault history": "내 최근 은행 보관 기록을 확인합니다",
    "requests": "은행 아이템 의뢰",
    "savings": "재화, 송금, 환전 및 예금",
    "market": "가상주식 거래, 보유 현황 및 시장 공지",
    "admin": "은행 설정과 계좌 관리",
    "language": "봇 응답 언어를 한국어 또는 영어로 설정합니다",
    "help": "은행 봇 사용법과 전체 명령어를 확인합니다",
    "admin credit": "신용점수와 조정 관리",
    "admin currency": "재화와 이자율 관리",
    "admin market": "주식 상장, 평가 및 시장 관리",
    "admin loan": "대출 신청 심사와 담보 처리",
    "admin loan collateral": "관리자: 상환 담보 반환 또는 연체 담보 회수 기록",
    "admin storage": "은행 보관 아이템 관리",
    "admin requests": "은행 아이템 의뢰 관리",
    "admin market relist": "상장 폐지된 종목을 기존 기록과 함께 다시 상장합니다",
    "market guild-score": "관계자: 소속 길드의 합의 평가 점수를 제출합니다",
    "admin market evaluate": "관리자: 길드 합의 점수와 세부 평가 근거를 등록합니다",
    "profile level-request": "캐릭터 레벨 확인을 관리자에게 요청합니다",
    "profile level-request-status": "내 캐릭터 레벨 신청 상태를 확인합니다",
    "admin tier-level": "대기 중인 신청을 확인해 캐릭터·리더보드 레벨을 지정합니다",
    "admin tier-requests": "관리자: 캐릭터 레벨 신청 대기 목록을 확인합니다",
    "admin tier-request-reject": "관리자: 캐릭터 레벨 신청을 거절합니다",
    "admin lounge-channel": "VIP 전용 라운지 채널을 설정합니다",
    "profile guild-gold": "동맹 길드장: 골드 역할을 받을 사용자 2명을 지정합니다",
    "profile lounge": "VIP 전용 라운지 채널을 엽니다",
}
PARAMETER_LABELS_KO = {
    "activity": "활동",
    "character_level": "캐릭터 레벨",
    "adjustment": "조정 항목",
    "action": "담보 처리",
    "amount": "금액",
    "channel": "채널",
    "content": "내용",
    "currency": "재화",
    "deposit_rate": "예금 이율",
    "description": "설명",
    "detail": "세부 내용",
    "direction": "방향",
    "events": "이벤트",
    "evidence": "근거",
    "from_currency": "보낼 재화",
    "growth": "성장",
    "holder": "보유자",
    "influence": "영향",
    "initial_shares": "초기 발행 주식 수",
    "item": "아이템",
    "kind": "종류",
    "language": "언어",
    "limit_price": "지정가",
    "loan_id": "대출 번호",
    "loan_rate": "대출 이율",
    "leaderboard_level": "리더보드 레벨",
    "level": "신청 레벨",
    "membership": "회원",
    "name": "이름",
    "note": "메모",
    "officer": "담당자",
    "opinion": "의견",
    "opponent": "상대방",
    "order_id": "주문 번호",
    "price": "가격",
    "quantity": "수량",
    "reason": "사유",
    "representing_stock": "소속 종목",
    "request_id": "의뢰 번호",
    "score": "점수",
    "shares": "주식 수",
    "status": "상태",
    "stock": "종목",
    "stock_name": "종목명",
    "target_stock": "평가 대상 종목",
    "symbol": "기호",
    "title": "제목",
    "to": "받을 재화",
    "user": "사용자",
    "user_one": "첫 번째 사용자",
    "user_two": "두 번째 사용자",
    "value": "값",
    "verified_value": "확인된 가치",
    "wager": "걸 COIN",
    "color": "흑백 선택",
    "bp_amount": "환전할 BP",
}
PARAMETER_DESCRIPTIONS_KO = {
    "activity": "활동 점수 (0~6)",
    "character_level": "신청을 검토해 지정할 캐릭터 레벨",
    "adjustment": "신용점수 조정 사유",
    "action": "담보 반환 또는 연체 회수",
    "amount": "처리할 금액",
    "channel": "공지 채널을 선택하세요",
    "content": "콘텐츠 점수 (0~6)",
    "currency": "재화 이름",
    "deposit_rate": "일일 예금 이율 (%)",
    "description": "종목 소개",
    "detail": "조정 내용",
    "direction": "지갑과 예금 중 이동 방향",
    "events": "이벤트 점수 (0~8)",
    "evidence": "점수 산정 근거",
    "from_currency": "보낼 재화",
    "growth": "성장 점수 (0~5)",
    "holder": "주식 또는 재화를 받을 사용자",
    "influence": "영향력 점수 (0~5)",
    "initial_shares": "처음 발행할 주식 수",
    "item": "아이템 또는 재료 이름",
    "kind": "공지 유형을 선택하세요",
    "language": "봇에 표시할 언어를 선택하세요",
    "limit_price": "주당 지정가",
    "loan_id": "대출 번호",
    "loan_rate": "일일 대출 이율 (%)",
    "leaderboard_level": "관리자가 확인한 리더보드 봇 레벨",
    "level": "확인받을 캐릭터 레벨을 입력하세요",
    "membership": "회원 점수 (0~5)",
    "name": "재화 또는 종목 이름",
    "note": "추가 메모",
    "officer": "관계자로 지정할 사용자",
    "opinion": "여론 점수 (0~5)",
    "opponent": "대결할 상대를 선택하세요",
    "order_id": "취소할 주문 번호",
    "price": "가격",
    "quantity": "수량",
    "reason": "처리 사유",
    "representing_stock": "관계자로 지정된 본인 소속 종목을 선택하세요",
    "request_id": "의뢰 번호",
    "score": "점수",
    "shares": "주식 수",
    "status": "변경할 상태를 선택하세요",
    "stock": "종목 이름",
    "stock_name": "종목 이름",
    "target_stock": "평가할 다른 종목을 선택하세요",
    "symbol": "재화 기호",
    "title": "제목",
    "to": "받을 재화",
    "user": "대상 사용자를 선택하세요",
    "user_one": "골드로 승급할 첫 번째 사용자",
    "user_two": "골드로 승급할 두 번째 사용자",
    "value": "값",
    "verified_value": "게임에서 확인한 담보 가치",
    "wager": "보유 COIN 내에서 1~5,000 COIN을 입력하세요",
    "color": "흑 또는 백을 선택하세요",
    "bp_amount": "500BP 단위로 입력하세요",
}
ACTION_COMMANDS_BY_PATH: dict[str, app_commands.Command] = {}
ACTION_COMMANDS_BY_CATEGORY: dict[str, list[app_commands.Command]] = {}
COMMAND_DESCRIPTION_COPIES: dict[str, dict[str, str]] = {}
COMMAND_PARAMETER_DESCRIPTION_COPIES: dict[tuple[str, str], dict[str, str]] = {}
COMMAND_CHOICE_LABEL_COPIES: dict[tuple[str, str, str], dict[str, str]] = {}
PENDING_ACTIONS: dict[str, dict[str, object]] = {}


def require_discord_token() -> str:
    token_variable_names = ("DISCORD_TOKEN", "DISCORD_BOT_TOKEN")
    for variable_name in token_variable_names:
        token = (os.getenv(variable_name) or "").strip()
        if token:
            logger.info("Loaded Discord bot token from %s", variable_name)
            return token

    configured_names = [
        name for name in token_variable_names if name in os.environ
    ]
    if configured_names:
        raise RuntimeError(
            f"{', '.join(configured_names)} is set but empty or whitespace. "
            "Put only the Discord token in its value field, then restart the service."
        )
    raise RuntimeError(
        "Discord bot token was not provided to this process. Set a non-empty "
        "DISCORD_TOKEN or DISCORD_BOT_TOKEN in this service's environment variables, "
        "then redeploy or restart it."
    )


def configured_discord_guild_id() -> int | None:
    raw_guild_id = (os.getenv("DISCORD_GUILD_ID") or "").strip()
    if not raw_guild_id:
        return None
    try:
        guild_id = int(raw_guild_id)
    except ValueError as error:
        raise RuntimeError(
            "DISCORD_GUILD_ID must be a numeric Discord server ID."
        ) from error
    if guild_id <= 0:
        raise RuntimeError("DISCORD_GUILD_ID must be a positive Discord server ID.")
    return guild_id


def configure_command_registry(tree: app_commands.CommandTree) -> None:
    COMMAND_DESCRIPTION_COPIES.clear()
    COMMAND_PARAMETER_DESCRIPTION_COPIES.clear()
    COMMAND_CHOICE_LABEL_COPIES.clear()
    choice_labels = {
        "ko": "Korean",
        "en": "English",
        "accepted": "Accept",
        "declined": "Decline",
        "fulfilled": "Fulfilled",
        "fake_information": "Unverified rumor",
        "investment_tip": "Investment tip",
        "collateral_on_time": "Collateral repaid on time (+3)",
        "collateral_early": "Early collateral repayment (+1)",
        "collateral_overdue": "Collateral overdue (-5)",
        "credit_on_time": "Credit repaid on time (+3)",
        "credit_early": "Early credit repayment (+1)",
        "credit_overdue": "Credit overdue (-5)",
        "long_overdue": "Long overdue (-10)",
        "rule_violation": "Rule violation (-3)",
        "false_application": "False application (-10)",
        "rule_abuse": "Rule abuse (-5)",
        "fraud": "Fraud (-25)",
        "punishment_evasion": "Punishment evasion (-15)",
        "bank_damage": "Bank operation damage (-15)",
        "bank_staff": "Bank staff appointment (+10)",
        "return": "Return collateral",
        "seize": "Seize overdue collateral",
    }

    def english_copy(value: str, fallback: str) -> str:
        translated = translate_known_text(value, "en")
        return fallback if re.search(r"[가-힣]", translated) else translated

    def remove_admin_prefix(value: str) -> str:
        for prefix in (
            "관리자 전용 ·",
            "관리자:",
            ADMIN_DESCRIPTION_PREFIX,
            "Administrator only ·",
            "Administrator:",
        ):
            value = value.removeprefix(prefix).strip()
        return value

    commands_by_path = {
        command.qualified_name: command for command in tree.walk_commands()
    }
    commands_by_path.update(
        {
            command.qualified_name: command
            for command in ACTION_COMMANDS_BY_PATH.values()
        }
    )

    for command in commands_by_path.values():
        command_path = command.qualified_name.replace("-", " ").title().replace(
            "Go Stop", "GO-STOP"
        )
        if isinstance(command, app_commands.Group):
            descendants = list(command.walk_commands())
            leaf_commands = [
                descendant
                for descendant in descendants
                if not isinstance(descendant, app_commands.Group)
            ]
            description = remove_admin_prefix(command.description)
            english_description = english_copy(
                description,
                f"Open {command.name.replace('-', ' ').title().replace('Go Stop', 'GO-STOP')} tools",
            )[:100]
            is_admin_group = bool(
                leaf_commands and all(leaf.checks for leaf in leaf_commands)
            )
            korean_description = COMMAND_DESCRIPTION_KO.get(
                command.qualified_name, description
            )
            if is_admin_group:
                english_description = (
                    ADMIN_DESCRIPTION_PREFIX
                    + english_description[: 100 - len(ADMIN_DESCRIPTION_PREFIX)]
                )
                if re.search(r"[가-힣]", korean_description):
                    korean_description = f"관리자 전용 · {korean_description}"
            COMMAND_DESCRIPTION_COPIES[command.qualified_name] = {
                "ko": korean_description[:100],
                "en": english_description[:100],
            }
            command.description = english_description
            continue

        if command.checks:
            command.checks[:] = [server_admin_command_check]
        description = remove_admin_prefix(command.description)
        korean_description = COMMAND_DESCRIPTION_KO.get(
            command.qualified_name, description
        )
        english_description = english_copy(
            description, f"Run the {command_path} action"
        )
        if getattr(command, "checks", ()):
            english_description = (
                ADMIN_DESCRIPTION_PREFIX
                + english_description[: 100 - len(ADMIN_DESCRIPTION_PREFIX)]
            )
            if re.search(r"[가-힣]", korean_description):
                korean_description = f"관리자 전용 · {korean_description}"
        COMMAND_DESCRIPTION_COPIES[command.qualified_name] = {
            "ko": korean_description[:100],
            "en": english_description[:100],
        }
        command.description = english_description[:100]

        for parameter in command.parameters:
            parent_parameter = parameter._Parameter__parent
            korean_parameter_description = parameter.description
            if not re.search(r"[가-힣]", korean_parameter_description):
                korean_parameter_description = PARAMETER_DESCRIPTIONS_KO.get(
                    parameter.name, "값을 입력하세요"
                )
            english_parameter_description = english_copy(
                korean_parameter_description,
                f"Enter {parameter.name.replace('_', ' ')}",
            )
            COMMAND_PARAMETER_DESCRIPTION_COPIES[
                (command.qualified_name, parameter.name)
            ] = {
                "ko": korean_parameter_description[:100],
                "en": english_parameter_description[:100],
            }
            parent_parameter.description = english_parameter_description[:100]
            if parent_parameter.choices:
                localized_choices = []
                for choice in parent_parameter.choices:
                    korean_choice_name = choice.name
                    english_choice_name = (
                        choice.name
                        if not re.search(r"[가-힣]", choice.name)
                        else choice_labels.get(
                            str(choice.value),
                            str(choice.value).replace("_", " ").title(),
                        )
                    )
                    COMMAND_CHOICE_LABEL_COPIES[
                        (
                            command.qualified_name,
                            parameter.name,
                            str(choice.value),
                        )
                    ] = {
                        "ko": korean_choice_name[:100],
                        "en": english_choice_name[:100],
                    }
                    localized_choices.append(
                        app_commands.Choice(
                            name=english_choice_name[:100],
                            value=choice.value,
                        )
                    )
                parent_parameter.choices = localized_choices


def localized_command_description(
    command: app_commands.Command, language: str
) -> str:
    return COMMAND_DESCRIPTION_COPIES.get(command.qualified_name, {}).get(
        language, command.description
    )


def localized_parameter_description(
    command: app_commands.Command,
    parameter: app_commands.Parameter,
    language: str,
) -> str:
    return COMMAND_PARAMETER_DESCRIPTION_COPIES.get(
        (command.qualified_name, parameter.name), {}
    ).get(language, parameter.description)


def localized_choice_label(
    command: app_commands.Command,
    parameter: app_commands.Parameter,
    choice: app_commands.Choice,
    language: str,
) -> str:
    return COMMAND_CHOICE_LABEL_COPIES.get(
        (command.qualified_name, parameter.name, str(choice.value)), {}
    ).get(language, choice.name)


def localized_parameter_label(parameter: app_commands.Parameter, language: str) -> str:
    if language == "en":
        return parameter.name.replace("_", " ").title()
    return PARAMETER_LABELS_KO.get(
        parameter.name, parameter.name.replace("_", " ")
    )



TIERS = [
    ("bronze", "브론즈", 0, "1524024521999253514"),
    ("silver", "실버", 1, "1524024634213929031"),
    ("gold", "골드", 2, "1524024821808369765"),
    ("platinum", "플래티넘", 3, "1524398392606855269"),
    ("ace", "에이스", 4, "1524024941438304316"),
    ("vip", "VIP", 5, "1524024999973884066"),
]
TIER_ORDER = {key: rank for key, _, rank, _ in TIERS}
TIER_NAME = {key: label for key, label, _, _ in TIERS}
TIER_NAME_EN = {
    "bronze": "Bronze",
    "silver": "Silver",
    "gold": "Gold",
    "platinum": "Platinum",
    "ace": "Ace",
    "vip": "VIP",
}
TIER_ROLE = {key: role_id for key, _, _, role_id in TIERS}
TIER_ROLE_BY_ID = {role_id: key for key, role_id in TIER_ROLE.items()}
TIER_REQUIREMENTS = {
    "silver": {"character_level": 50, "leaderboard_level": 25, "credit_score": 40},
    "gold": {"character_level": 80, "leaderboard_level": 50, "credit_score": 50},
    "platinum": {
        "character_level": 150,
        "leaderboard_level": 85,
        "credit_score": 60,
        "bell_savings": 200_000,
        "bank_transactions": 10,
    },
    "ace": {"character_level": 200, "leaderboard_level": 120, "credit_score": 70},
    "vip": {"character_level": 250, "leaderboard_level": 150, "credit_score": 80},
}
BASIC_TIER_USAGE_KEYS = ("balance", "transfer", "deposit", "withdraw", "exchange")
ACE_LOAN_RATE_REDUCTION = Decimal("0.5")
PLATINUM_REQUEST_FEE_PERCENT = 30
ACE_REQUEST_FEE_DISCOUNT_PERCENT = 5
VIP_DEPOSIT_RATE_BONUS_DEFAULT = Decimal("0.05")
BASE_DEPOSIT_RATE_DEFAULT = Decimal("0.2")
TIER_ROLE_TAGS = {
    "bronze": "bronze",
    "브론즈": "bronze",
    "silver": "silver",
    "실버": "silver",
    "gold": "gold",
    "골드": "gold",
    "platinum": "platinum",
    "플레티넘": "platinum",
    "플래티넘": "platinum",
    "ace": "ace",
    "에이스": "ace",
    "VIP": "vip",
}
TIER_ROLE_NAME_ALIASES = {
    "bronze": {"bronze", "브론즈"},
    "silver": {"silver", "실버"},
    "gold": {"gold", "골드"},
    "platinum": {"platinum", "플레티넘", "플래티넘"},
    "ace": {"ace", "에이스"},
    "vip": {"vip"},
}
ADMIN_ROLE_NAME_ALIASES = {
    "admin",
    "administrator",
    "serveradmin",
    "serveradministrator",
    "관리자",
    "서버관리자",
    "은행관리자",
    "운영자",
}
CREDIT_ADJUSTMENTS = {
    "collateral_on_time": ("담보대출 기한 내 상환 (+3점)", 3),
    "collateral_early": ("담보대출 조기 상환 추가 (+1점)", 1),
    "collateral_overdue": ("담보대출 연체 (-5점)", -5),
    "credit_on_time": ("신용대출 기한 내 상환 (+3점)", 3),
    "credit_early": ("신용대출 조기 상환 추가 (+1점)", 1),
    "credit_overdue": ("신용대출 연체 (-5점)", -5),
    "long_overdue": ("장기 연체 (-10점)", -10),
    "rule_violation": ("은행 규칙 위반 (-3점)", -3),
    "false_application": ("허위 신청·인증 (-10점)", -10),
    "rule_abuse": ("규칙 악용 (-5점)", -5),
    "fraud": ("사기 행위 (-25점)", -25),
    "punishment_evasion": ("처벌 회피 시도 (-15점 · 타임아웃 별도)", -15),
    "bank_damage": ("은행 운영 피해 (-15점)", -15),
    "bank_staff": ("은행 직원 선임 (+10점)", 10),
}


def fmt(value: object) -> str:
    try:
        return f"{int(value or 0):,}"
    except (ValueError, TypeError):
        return str(value)


def signed(value: int | float) -> str:
    return f"+{value}" if value > 0 else str(value)


def normalize_name(value: str) -> str:
    return unicodedata.normalize("NFKC", value.strip()).casefold()


def require_guild(interaction: discord.Interaction) -> str:
    if not interaction.guild_id:
        raise ValueError("서버에서만 사용할 수 있습니다.")
    return str(interaction.guild_id)


async def resolve_server_member(
    interaction: discord.Interaction, raw_value: str
) -> discord.Member:
    match = re.fullmatch(r"(?:<@!?(\d+)>|(\d+))", raw_value.strip())
    if not match or interaction.guild is None:
        raise ValueError("서버 사용자 선택 메뉴에서 사용자를 선택하세요.")
    member_id = int(match.group(1) or match.group(2))
    member = interaction.guild.get_member(member_id)
    if member is None:
        member = await interaction.guild.fetch_member(member_id)
    return member


def tier_for(member: discord.abc.User | discord.Member) -> str:
    matched_tiers = []
    for role in getattr(member, "roles", []):
        tier = role_tier(role)
        if tier is not None:
            matched_tiers.append(tier)
    return max(matched_tiers, key=TIER_ORDER.__getitem__, default="bronze")


def normalize_discord_role_name(name: object) -> str:
    normalized = unicodedata.normalize("NFKC", str(name)).casefold()
    normalized = re.sub(r"[^a-z0-9가-힣]+", "", normalized)
    affixes = ("tier", "rank", "level", "role", "등급", "티어", "레벨")
    changed = True
    while normalized and changed:
        changed = False
        for affix in affixes:
            if normalized.startswith(affix):
                normalized = normalized[len(affix) :]
                changed = True
            if normalized.endswith(affix):
                normalized = normalized[: -len(affix)]
                changed = True
    return normalized


def has_server_admin_access(member: discord.abc.User | discord.Member) -> bool:
    permissions = getattr(member, "guild_permissions", None)
    if getattr(permissions, "administrator", False) or getattr(
        permissions, "manage_guild", False
    ):
        return True

    for role in getattr(member, "roles", []):
        role_name = unicodedata.normalize(
            "NFKC", str(getattr(role, "name", ""))
        ).casefold()
        normalized_name = normalize_discord_role_name(role_name)
        name_tokens = set(re.findall(r"[a-z]+|[가-힣]+", role_name))
        if normalized_name in ADMIN_ROLE_NAME_ALIASES or name_tokens.intersection(
            {"admin", "administrator", "관리자", "운영자"}
        ):
            return True
    return False


async def server_admin_command_check(interaction: discord.Interaction) -> bool:
    return has_server_admin_access(interaction.user)


def tier_at_least(tier: str, minimum: str) -> bool:
    return TIER_ORDER.get(tier, 0) >= TIER_ORDER[minimum]


def tier_display_name(tier: str, language: str) -> str:
    return TIER_NAME_EN[tier] if language == "en" else TIER_NAME[tier]


def role_tier(role: discord.Role | object) -> str | None:
    role_name = str(getattr(role, "name", ""))
    bracket_tags = re.findall(r"\[([^\[\]]+)\]", role_name)
    if bracket_tags:
        tagged_tiers = [
            TIER_ROLE_TAGS[tag.strip()]
            for tag in bracket_tags
            if tag.strip() in TIER_ROLE_TAGS
        ]
        return max(tagged_tiers, key=TIER_ORDER.__getitem__, default=None)
    tier = TIER_ROLE_BY_ID.get(str(getattr(role, "id", "")))
    if tier is not None:
        return tier
    normalized = normalize_discord_role_name(role_name)
    return next(
        (key for key, aliases in TIER_ROLE_NAME_ALIASES.items() if normalized in aliases),
        None,
    )


def credit_loan_limit(
    credit_score: int, platinum_bonus: int = PLATINUM_CREDIT_LOAN_BONUS
) -> int:
    return credit_score * CREDIT_LOAN_PER_SCORE_POINT + platinum_bonus


def completed_loan_credit_delta(
    due_at: datetime | None, paid_at: datetime
) -> int:
    if due_at is not None and paid_at > due_at:
        return 0
    return 4 if due_at is not None and paid_at < due_at else 3


def validate_market_opinion_score(
    opinion_score: int, selected_count: int, submitted_count: int
) -> None:
    if opinion_score and (selected_count != 7 or submitted_count != 7):
        raise ValueError(
            "여론에 점수를 주려면 오늘 무작위 선정된 7명 모두의 의견과 근거가 필요합니다. 미충족 시 0점으로 처리하세요."
        )


def loan_rate_for_tier(base_rate: object, tier: str) -> Decimal:
    rate = Decimal(str(base_rate or 0))
    if tier_at_least(tier, "ace"):
        return max(Decimal("0"), rate - ACE_LOAN_RATE_REDUCTION)
    return rate


def request_fee_percent(tier: str) -> int:
    return max(
        0,
        PLATINUM_REQUEST_FEE_PERCENT
        - (ACE_REQUEST_FEE_DISCOUNT_PERCENT if tier_at_least(tier, "ace") else 0),
    )


def calculate_request_service_fee(purchase_cost: int, tier: str) -> int:
    if purchase_cost < 0:
        raise ValueError("구매 금액은 0 이상이어야 합니다.")
    percent = request_fee_percent(tier)
    return (purchase_cost * percent + 99) // 100


STOCK_SELL_FEE_PERCENT = Decimal("7.5")


def calculate_stock_sell_fee(gross_amount: int) -> int:
    return int(
        (Decimal(gross_amount) * STOCK_SELL_FEE_PERCENT / 100).quantize(
            Decimal("1"), rounding=ROUND_HALF_UP
        )
    )


def calculate_gamble_payout_and_fee(gross_payout: int) -> tuple[int, int]:
    if gross_payout <= 0:
        return 0, 0
    fee = int(
        (Decimal(gross_payout) * GAMBLE_FEE_PERCENT / 100).quantize(
            Decimal("1"), rounding=ROUND_HALF_UP
        )
    )
    return max(0, gross_payout - fee), fee


def calculate_manager_fee_pool(fee_amount: int) -> int:
    if fee_amount <= 0:
        return 0
    return int(
        (Decimal(fee_amount) * GAME_MANAGER_FEE_SHARE_PERCENT / 100).quantize(
            Decimal("1"), rounding=ROUND_HALF_UP
        )
    )


def split_equal_shares(
    total_amount: int, recipient_ids: list[str] | tuple[str, ...] | set[str]
) -> dict[str, int]:
    unique_ids = sorted({str(uid).strip() for uid in recipient_ids if str(uid).strip()})
    if total_amount <= 0 or not unique_ids:
        return {}
    each = total_amount // len(unique_ids)
    if each <= 0:
        return {}
    return {uid: each for uid in unique_ids}


def role_holder_ids(guild: discord.Guild | None, role_id: str) -> list[str]:
    if guild is None:
        return []
    role = guild.get_role(int(role_id))
    members = getattr(role, "members", None) if role is not None else None
    if members is None:
        members = [
            member
            for member in getattr(guild, "members", [])
            if any(
                str(getattr(member_role, "id", "")) == role_id
                for member_role in getattr(member, "roles", [])
            )
        ]
    return sorted(
        {
            str(member.id)
            for member in members
            if not getattr(member, "bot", False)
        }
    )


def calculate_weekly_payroll_for_roles(
    role_ids: set[str] | list[str] | tuple[str, ...],
) -> int:
    normalized = {str(role_id) for role_id in role_ids}
    payout = 0
    if MANAGEMENT_ROLE_ID in normalized:
        payout += MANAGEMENT_PAYROLL_BELL
    if TRADING_ROLE_ID in normalized:
        payout += TRADING_PAYROLL_BELL
    return payout


def overdue_penalty_transition(
    current_stage: int, overdue_seconds: float
) -> tuple[int, int]:
    days_overdue = overdue_seconds / 86_400
    target_stage = current_stage
    penalty = 0
    if current_stage < 1 and days_overdue >= 5:
        target_stage = 1
        penalty += 5
    if target_stage < 2 and days_overdue >= 10:
        target_stage = 2
        penalty += 10
    return target_stage, penalty


def calculate_guild_consensus_score(
    consensus_scores: list[int], eligible_guild_count: int
) -> int:
    if eligible_guild_count < 0 or len(consensus_scores) > eligible_guild_count:
        raise ValueError("길드 합의 점수 집계 범위가 올바르지 않습니다.")
    if any(score < -40 or score > 40 for score in consensus_scores):
        raise ValueError("길드 합의 점수는 -40~40 사이여야 합니다.")
    if eligible_guild_count == 0:
        return 0
    weighted_total = Decimal(sum(consensus_scores)) / eligible_guild_count
    return int(weighted_total.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


async def base_currency(
    conn: asyncpg.Connection, guild_id: str, *, lock: bool = False
) -> asyncpg.Record:
    row = await conn.fetchrow(
        f"""SELECT id, name, symbol, exchange_value, deposit_rate, loan_rate, is_base, active
             FROM bank_currencies
            WHERE guild_id=$1 AND is_base=true AND active=true
            LIMIT 1{" FOR SHARE" if lock else ""}""",
        guild_id,
    )
    if row:
        if str(row["name"]).strip().casefold() == "벨":
            normalized = await conn.fetchrow(
                """UPDATE bank_currencies AS legacy
                      SET name=$2,symbol=$3
                    WHERE legacy.id=$1
                      AND NOT EXISTS (
                        SELECT 1 FROM bank_currencies AS existing
                         WHERE existing.guild_id=legacy.guild_id
                           AND lower(existing.name)=lower($2)
                           AND existing.id<>legacy.id
                      )
                    RETURNING id,name,symbol,exchange_value,deposit_rate,loan_rate,
                              is_base,active""",
                row["id"],
                BELL_CURRENCY_NAME,
                BELL_CURRENCY_SYMBOL,
            )
            if normalized:
                row = normalized
        return row
    return await conn.fetchrow(
        """INSERT INTO bank_currencies
             (guild_id,name,symbol,exchange_value,deposit_rate,loan_rate,is_base,active)
           VALUES ($1,'bell','B',1,0.2,0,true,true)
           ON CONFLICT (guild_id,name) DO UPDATE SET active=true,is_base=true
           RETURNING id,name,symbol,exchange_value,deposit_rate,loan_rate,is_base,active""",
        guild_id,
    )


async def lock_base_currency(conn: asyncpg.Connection, guild_id: str) -> None:
    await conn.fetchval(
        "SELECT pg_advisory_xact_lock(hashtext($1), hashtext($2))",
        guild_id,
        "robellank-bankbot:base-currency",
    )


async def coin_currency(
    conn: asyncpg.Connection, guild_id: str, *, lock: bool = False
) -> asyncpg.Record:
    row = await conn.fetchrow(
        f"""SELECT id, name, symbol, exchange_value, deposit_rate, loan_rate, is_base, active
             FROM bank_currencies
            WHERE guild_id=$1
              AND active=true
              AND (lower(name) IN ('coin','코인') OR upper(symbol)='COIN')
            ORDER BY CASE WHEN lower(name)='coin' THEN 0 ELSE 1 END
            LIMIT 1{" FOR SHARE" if lock else ""}""",
        guild_id,
    )
    if row:
        return row
    return await conn.fetchrow(
        """INSERT INTO bank_currencies
             (guild_id,name,symbol,exchange_value,deposit_rate,loan_rate,is_base,active)
           VALUES ($1,$2,$3,$4,0,0,false,true)
           ON CONFLICT (guild_id,name)
           DO UPDATE SET active=true,exchange_value=$4,symbol=$3
           RETURNING id,name,symbol,exchange_value,deposit_rate,loan_rate,is_base,active""",
        guild_id,
        COIN_CURRENCY_NAME,
        COIN_CURRENCY_SYMBOL,
        COIN_EXCHANGE_VALUE,
    )


async def ensure_guild(guild_id: str) -> None:
    async with pool.acquire() as conn:
        await base_currency(conn, guild_id)
        await coin_currency(conn, guild_id)
        await conn.execute(
            "INSERT INTO bank_tier_settings (guild_id) VALUES ($1) ON CONFLICT DO NOTHING",
            guild_id,
        )


async def account(
    conn: asyncpg.Connection,
    guild_id: str,
    user_id: str,
    *,
    lock: bool = False,
    allow_frozen: bool = False,
) -> asyncpg.Record:
    row = await conn.fetchrow(
        f"""SELECT id,frozen,tier_key,credit_score FROM bank_accounts
             WHERE guild_id=$1 AND discord_user_id=$2 LIMIT 1{" FOR UPDATE" if lock else ""}""",
        guild_id,
        user_id,
    )
    if not row:
        raise ValueError("계좌가 없습니다. `/profile`에서 계좌 기능을 선택하세요.")
    if row["frozen"] and not allow_frozen:
        raise ValueError("계좌가 동결되어 거래할 수 없습니다. 관리자에게 문의하세요.")
    return row


async def get_or_create_account(
    conn: asyncpg.Connection, guild_id: str, user_id: str
) -> asyncpg.Record:
    base = await base_currency(conn, guild_id)
    await conn.execute(
        """INSERT INTO bank_accounts (guild_id,discord_user_id) VALUES ($1,$2)
           ON CONFLICT (guild_id,discord_user_id) DO NOTHING""",
        guild_id,
        user_id,
    )
    row = await account(conn, guild_id, user_id, lock=True, allow_frozen=True)
    await conn.execute(
        """INSERT INTO bank_balances (account_id,currency_id) VALUES ($1,$2)
           ON CONFLICT (account_id,currency_id) DO NOTHING""",
        row["id"],
        base["id"],
    )
    return row


async def get_currency(
    conn: asyncpg.Connection,
    guild_id: str,
    name: str,
    *,
    lock: bool = False,
) -> asyncpg.Record:
    row = await conn.fetchrow(
        f"""SELECT id,name,symbol,exchange_value,deposit_rate,loan_rate,is_base,active
             FROM bank_currencies
             WHERE guild_id=$1 AND active=true
               AND (
                 lower(name)=lower($2)
                 OR upper(symbol)=upper($2)
                 OR (lower($2) IN ('bell','벨') AND lower(name) IN ('bell','벨'))
                 OR (upper($2)='B' AND lower(name) IN ('bell','벨')
                     AND upper(symbol) IN ('B','BELL','벨'))
                 OR (lower($2) IN ('coin','코인') AND (lower(name) IN ('coin','코인') OR upper(symbol)='COIN'))
               )
             ORDER BY CASE
                 WHEN is_base=true AND lower(name) IN ('bell','벨') THEN 0
                 WHEN lower(name)=lower($2) THEN 1
                 WHEN upper(symbol)=upper($2) THEN 2
                 ELSE 3
             END
             LIMIT 1
             {"FOR UPDATE" if lock else ""}""",
        guild_id,
        name,
    )
    if not row:
        raise ValueError(f"재화 '{name}'을(를) 찾을 수 없습니다.")
    return row


def is_bell_currency(currency: asyncpg.Record) -> bool:
    return str(currency["name"]).strip().casefold() in {"bell", "벨"}


def is_coin_currency(currency: asyncpg.Record) -> bool:
    return (
        str(currency["name"]).strip().casefold() in {"coin", "코인"}
        or str(currency["symbol"]).strip().upper() == "COIN"
    )


async def ensure_balance(
    conn: asyncpg.Connection, account_id: int, currency_id: int
) -> None:
    await conn.execute(
        """INSERT INTO bank_balances (account_id,currency_id) VALUES ($1,$2)
           ON CONFLICT (account_id,currency_id) DO NOTHING""",
        account_id,
        currency_id,
    )


async def distribute_game_manager_fee(
    conn: asyncpg.Connection,
    guild_id: str,
    currency_id: int,
    fee_amount: int,
    source: str,
    manager_user_ids: list[str] | tuple[str, ...] | set[str] | None = None,
) -> int:
    if manager_user_ids is None:
        guild = bot.get_guild(int(guild_id)) if guild_id.isdigit() else None
        recipients = role_holder_ids(guild, GAME_MANAGER_ROLE_ID)
    else:
        recipients = list(manager_user_ids)
    manager_pool = calculate_manager_fee_pool(fee_amount)
    shares = split_equal_shares(manager_pool, recipients)
    distributed = 0
    for manager_id, share in shares.items():
        manager_acct = await get_or_create_account(conn, guild_id, manager_id)
        await ensure_balance(conn, manager_acct["id"], currency_id)
        await conn.execute(
            """UPDATE bank_balances SET wallet=wallet+$1
                WHERE account_id=$2 AND currency_id=$3""",
            share,
            manager_acct["id"],
            currency_id,
        )
        await record_transaction(
            conn,
            guild_id,
            "game_manager_fee_share",
            currency_id,
            share,
            target_id=manager_acct["id"],
            description=f"게임 매니저 수수료 분배 ({source})",
            metadata={
                "source": source,
                "grossFee": fee_amount,
                "managerPool": manager_pool,
            },
        )
        distributed += share
    return distributed


async def record_transaction(
    conn: asyncpg.Connection,
    guild_id: str,
    transaction_type: str,
    currency_id: int,
    amount: int,
    *,
    actor_id: int | None = None,
    target_id: int | None = None,
    fee: int = 0,
    description: str = "",
    metadata: dict | None = None,
) -> None:
    await conn.execute(
        """INSERT INTO bank_transactions
             (guild_id,type,actor_account_id,target_account_id,currency_id,amount,fee,description,metadata)
           VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9::jsonb)""",
        guild_id,
        transaction_type,
        actor_id,
        target_id,
        currency_id,
        amount,
        fee,
        description,
        json.dumps(metadata or {}),
    )


async def ensure_bp_schema() -> None:
    statements = (
        """CREATE TABLE IF NOT EXISTS bank_bp_accounts (
             guild_id text NOT NULL,
             discord_user_id text NOT NULL,
             balance numeric(24,0) NOT NULL DEFAULT 0 CHECK (balance >= 0),
             lifetime_earned numeric(24,0) NOT NULL DEFAULT 0 CHECK (lifetime_earned >= 0),
             last_attendance_date date,
             created_at timestamptz NOT NULL DEFAULT now(),
             PRIMARY KEY (guild_id,discord_user_id)
           )""",
        """CREATE TABLE IF NOT EXISTS bank_bp_daily_gambles (
             guild_id text NOT NULL,
             discord_user_id text NOT NULL,
             activity_date date NOT NULL,
             plays integer NOT NULL DEFAULT 0 CHECK (plays BETWEEN 0 AND 15),
             PRIMARY KEY (guild_id,discord_user_id,activity_date)
           )""",
        """CREATE TABLE IF NOT EXISTS bank_bp_voice_sessions (
             guild_id text NOT NULL,
             discord_user_id text NOT NULL,
             voice_channel_id text NOT NULL,
             started_at timestamptz NOT NULL DEFAULT now(),
             last_rewarded_at timestamptz NOT NULL DEFAULT now(),
             PRIMARY KEY (guild_id,discord_user_id)
           )""",
        """CREATE TABLE IF NOT EXISTS bank_bp_go_stop_sessions (
             id uuid PRIMARY KEY,
             guild_id text NOT NULL,
             discord_user_id text NOT NULL,
             wager numeric(24,0) NOT NULL CHECK (wager > 0),
             cashout_amount numeric(24,0) NOT NULL DEFAULT 0 CHECK (cashout_amount >= 0),
             rounds integer NOT NULL DEFAULT 0 CHECK (rounds >= 0),
             status text NOT NULL DEFAULT 'active'
               CHECK (status IN ('active','lost','cashed_out')),
             currency_code text NOT NULL DEFAULT 'coin',
             created_at timestamptz NOT NULL DEFAULT now(),
             updated_at timestamptz NOT NULL DEFAULT now()
           )""",
        "ALTER TABLE bank_bp_go_stop_sessions ADD COLUMN IF NOT EXISTS currency_code text NOT NULL DEFAULT 'bp'",
        """CREATE UNIQUE INDEX IF NOT EXISTS bank_bp_go_stop_active_user_uq
             ON bank_bp_go_stop_sessions (guild_id,discord_user_id)
             WHERE status='active'""",
        """CREATE TABLE IF NOT EXISTS bank_weekly_payroll_runs (
             id bigserial PRIMARY KEY,
             guild_id text NOT NULL,
             run_date text NOT NULL,
             created_at timestamptz NOT NULL DEFAULT now(),
             UNIQUE (guild_id,run_date)
           )""",
        """CREATE TABLE IF NOT EXISTS bank_tier_member_progress (
             guild_id text NOT NULL,
             discord_user_id text NOT NULL,
             character_level integer NOT NULL DEFAULT 0 CHECK (character_level >= 0),
             leaderboard_level integer NOT NULL DEFAULT 0 CHECK (leaderboard_level >= 0),
             updated_by text NOT NULL,
             updated_at timestamptz NOT NULL DEFAULT now(),
             PRIMARY KEY (guild_id, discord_user_id)
           )""",
        """CREATE TABLE IF NOT EXISTS bank_tier_level_requests (
             id bigserial PRIMARY KEY,
             guild_id text NOT NULL,
             discord_user_id text NOT NULL,
             requested_level integer NOT NULL CHECK (requested_level BETWEEN 0 AND 10000),
             evidence text NOT NULL DEFAULT '',
             status text NOT NULL DEFAULT 'pending'
               CHECK (status IN ('pending','approved','declined')),
             assigned_level integer CHECK (assigned_level BETWEEN 0 AND 10000),
             reviewed_by text,
             review_note text NOT NULL DEFAULT '',
             created_at timestamptz NOT NULL DEFAULT now(),
             reviewed_at timestamptz
           )""",
        """CREATE UNIQUE INDEX IF NOT EXISTS bank_tier_level_requests_pending_uq
             ON bank_tier_level_requests (guild_id,discord_user_id)
             WHERE status='pending'""",
        """CREATE INDEX IF NOT EXISTS bank_tier_level_requests_queue_idx
             ON bank_tier_level_requests (guild_id,status,created_at)""",
        """CREATE TABLE IF NOT EXISTS bank_stock_guild_score_votes (
             id bigserial PRIMARY KEY,
             guild_id text NOT NULL,
             target_stock_id integer NOT NULL REFERENCES bank_stocks(id),
             voter_stock_id integer NOT NULL REFERENCES bank_stocks(id),
             evaluation_date text NOT NULL,
             discord_user_id text NOT NULL,
             score integer NOT NULL CHECK (score BETWEEN -40 AND 40),
             evidence text NOT NULL,
             created_at timestamptz NOT NULL DEFAULT now(),
             updated_at timestamptz NOT NULL DEFAULT now(),
             CHECK (target_stock_id <> voter_stock_id),
             UNIQUE (target_stock_id,evaluation_date,voter_stock_id,discord_user_id)
           )""",
        """CREATE INDEX IF NOT EXISTS bank_stock_guild_score_votes_target_idx
             ON bank_stock_guild_score_votes (guild_id,target_stock_id,evaluation_date)""",
        """CREATE TABLE IF NOT EXISTS bank_stock_opinion_requests (
             id bigserial PRIMARY KEY,
             guild_id text NOT NULL,
             stock_id integer NOT NULL REFERENCES bank_stocks(id),
             evaluation_date text NOT NULL,
             discord_user_id text NOT NULL,
             status text NOT NULL DEFAULT 'pending'
               CHECK (status IN ('pending','submitted')),
             delivery_status text NOT NULL DEFAULT 'pending'
               CHECK (delivery_status IN ('pending','sent','failed')),
             response text NOT NULL DEFAULT '',
             created_at timestamptz NOT NULL DEFAULT now(),
             submitted_at timestamptz,
             UNIQUE (stock_id,evaluation_date,discord_user_id)
           )""",
        """CREATE INDEX IF NOT EXISTS bank_stock_opinion_requests_lookup_idx
             ON bank_stock_opinion_requests (guild_id,stock_id,evaluation_date,status)""",
        """CREATE TABLE IF NOT EXISTS bank_tier_command_usage (
             guild_id text NOT NULL,
             discord_user_id text NOT NULL,
             command_key text NOT NULL,
             first_used_at timestamptz NOT NULL DEFAULT now(),
             PRIMARY KEY (guild_id, discord_user_id, command_key)
           )""",
        """CREATE TABLE IF NOT EXISTS bank_guild_leader_gold_grants (
             guild_id text NOT NULL,
             discord_user_id text NOT NULL,
             granted_by text NOT NULL,
             created_at timestamptz NOT NULL DEFAULT now(),
             PRIMARY KEY (guild_id, discord_user_id)
           )""",
        "ALTER TABLE bank_tier_settings ADD COLUMN IF NOT EXISTS vip_lounge_channel_id text",
        "ALTER TABLE bank_item_requests ADD COLUMN IF NOT EXISTS requested_tier text NOT NULL DEFAULT 'bronze'",
        "ALTER TABLE bank_item_requests ADD COLUMN IF NOT EXISTS purchase_cost numeric(24,0) NOT NULL DEFAULT 0",
        "ALTER TABLE bank_item_requests ADD COLUMN IF NOT EXISTS service_fee numeric(24,0) NOT NULL DEFAULT 0",
        "ALTER TABLE bank_item_requests ADD COLUMN IF NOT EXISTS total_cost numeric(24,0) NOT NULL DEFAULT 0",
        "ALTER TABLE bank_stock_evaluations ADD COLUMN IF NOT EXISTS eligible_guild_count integer NOT NULL DEFAULT 0",
        "ALTER TABLE bank_stock_evaluations ADD COLUMN IF NOT EXISTS consensus_guild_count integer NOT NULL DEFAULT 0",
        "ALTER TABLE bank_loans ADD COLUMN IF NOT EXISTS credit_overdue_penalty_applied boolean NOT NULL DEFAULT false",
        "ALTER TABLE bank_loans ADD COLUMN IF NOT EXISTS credit_overdue_stage integer NOT NULL DEFAULT 0",
        """UPDATE bank_loans
              SET credit_overdue_stage=1
            WHERE credit_overdue_penalty_applied=true AND credit_overdue_stage=0""",
        f"ALTER TABLE bank_tier_settings ALTER COLUMN platinum_loan_bonus SET DEFAULT {PLATINUM_CREDIT_LOAN_BONUS}",
        f"""UPDATE bank_tier_settings AS settings
               SET platinum_loan_bonus={PLATINUM_CREDIT_LOAN_BONUS}
             WHERE settings.platinum_loan_bonus=0
               AND NOT EXISTS (
                 SELECT 1 FROM bank_tier_setting_history history
                  WHERE history.guild_id=settings.guild_id
                    AND history.setting_key='platinum_loan_bonus'
               )""",
        "ALTER TABLE bank_tier_settings ALTER COLUMN vip_deposit_rate_bonus SET DEFAULT 0.05",
    )
    async with pool.acquire() as conn:
        async with conn.transaction():
            for statement in statements:
                await conn.execute(statement)


def bp_required_for_level(level: int) -> int:
    if level <= 0:
        return 0
    return ((5 * level) ** 2 - 1) // 2 + 1


def bp_level_for_lifetime_earned(total_earned: int) -> int:
    if total_earned <= 0:
        return 0
    low, high = 0, 1
    while bp_required_for_level(high) <= total_earned:
        high *= 2
    while low + 1 < high:
        middle = (low + high) // 2
        if bp_required_for_level(middle) <= total_earned:
            low = middle
        else:
            high = middle
    return low


def bp_payout(stake: int, multiplier: Decimal | int | str) -> int:
    return int(
        (Decimal(stake) * Decimal(multiplier)).quantize(
            Decimal("1"), rounding=ROUND_HALF_UP
        )
    )


def bp_go_stop_wins(roll: int) -> bool:
    if not 0 <= roll <= 99:
        raise ValueError("GO-STOP 추첨값은 0~99 사이여야 합니다.")
    return roll < BP_GO_STOP_WIN_PERCENT


def lottery_payout(stake: int, roll: int) -> tuple[int, str]:
    if not 0 <= roll <= 99:
        raise ValueError("복권 추첨값은 0~99 사이여야 합니다.")
    if roll < 45:
        return 0, "0배"
    if roll < 75:
        return bp_payout(stake, "1.5"), "1.5배"
    return bp_payout(stake, 2), "2배"


def black_white_payout(stake: int, color: str, roll: int) -> tuple[int, bool]:
    if color not in {"black", "white"} or roll not in {0, 1}:
        raise ValueError("흑백 선택 또는 추첨값이 올바르지 않습니다.")
    won = color == ("black" if roll == 0 else "white")
    return (bp_payout(stake, 2) if won else 0), won


async def get_bp_account(
    conn: asyncpg.Connection,
    guild_id: str,
    user_id: str,
    *,
    lock: bool = False,
) -> asyncpg.Record:
    await conn.execute(
        """INSERT INTO bank_bp_accounts (guild_id,discord_user_id)
           VALUES ($1,$2) ON CONFLICT (guild_id,discord_user_id) DO NOTHING""",
        guild_id,
        user_id,
    )
    return await conn.fetchrow(
        f"""SELECT balance,lifetime_earned,last_attendance_date
              FROM bank_bp_accounts
             WHERE guild_id=$1 AND discord_user_id=$2
             {"FOR UPDATE" if lock else ""}""",
        guild_id,
        user_id,
    )


async def credit_bp(
    conn: asyncpg.Connection,
    guild_id: str,
    user_id: str,
    amount: int,
    *,
    counts_for_level: bool = True,
) -> None:
    if amount <= 0:
        return
    earned = amount if counts_for_level else 0
    await conn.execute(
        """INSERT INTO bank_bp_accounts
             (guild_id,discord_user_id,balance,lifetime_earned)
           VALUES ($1,$2,$3,$4)
           ON CONFLICT (guild_id,discord_user_id) DO UPDATE
             SET balance=LEAST(bank_bp_accounts.balance+EXCLUDED.balance,$5),
                 lifetime_earned=LEAST(
                   bank_bp_accounts.lifetime_earned+EXCLUDED.lifetime_earned,$5
                 )""",
        guild_id,
        user_id,
        amount,
        earned,
        BP_MAX_BALANCE,
    )


async def claim_gamble_play(
    conn: asyncpg.Connection, guild_id: str, user_id: str, today: date
) -> int:
    row = await conn.fetchrow(
        """INSERT INTO bank_bp_daily_gambles
             (guild_id,discord_user_id,activity_date,plays)
           VALUES ($1,$2,$3::date,1)
           ON CONFLICT (guild_id,discord_user_id,activity_date) DO UPDATE
             SET plays=bank_bp_daily_gambles.plays+1
             WHERE bank_bp_daily_gambles.plays < $4
           RETURNING plays""",
        guild_id,
        user_id,
        today,
        BP_DAILY_GAMBLE_LIMIT,
    )
    if row is None:
        raise ValueError("오늘의 도박 횟수 15회를 모두 사용했습니다.")
    return int(row["plays"])


def korea_date() -> date:
    return datetime.now(ZoneInfo("Asia/Seoul")).date()


async def settle_voice_session(
    conn: asyncpg.Connection, guild_id: str, user_id: str, now: datetime
) -> int:
    row = await conn.fetchrow(
        """SELECT last_rewarded_at FROM bank_bp_voice_sessions
            WHERE guild_id=$1 AND discord_user_id=$2 FOR UPDATE""",
        guild_id,
        user_id,
    )
    if row is None:
        return 0
    last_rewarded_at = row["last_rewarded_at"]
    elapsed_seconds = max(0, int((now - last_rewarded_at).total_seconds()))
    reward_chunks = elapsed_seconds // BP_VOICE_INTERVAL_SECONDS
    if reward_chunks:
        await conn.execute(
            """UPDATE bank_bp_voice_sessions
                  SET last_rewarded_at=last_rewarded_at+($3 * interval '3 minutes')
                WHERE guild_id=$1 AND discord_user_id=$2""",
            guild_id,
            user_id,
            reward_chunks,
        )
        await credit_bp(
            conn,
            guild_id,
            user_id,
            reward_chunks * BP_VOICE_REWARD_PER_3MIN,
        )
    return reward_chunks * 3


def active_voice_members(guild: discord.Guild) -> dict[str, str]:
    voice_states = getattr(guild, "_voice_states", {})
    active: dict[str, str] = {}
    for raw_user_id, state in voice_states.items():
        if state.channel is None:
            continue
        member = guild.get_member(int(raw_user_id))
        if member is not None and not member.bot:
            active[str(raw_user_id)] = str(state.channel.id)
    return active


async def reconcile_bp_voice_sessions() -> None:
    now = datetime.now(UTC)
    async with pool.acquire() as conn:
        async with conn.transaction():
            for guild in bot.guilds:
                active_members = active_voice_members(guild)
                await conn.execute(
                    """DELETE FROM bank_bp_voice_sessions
                        WHERE guild_id=$1 AND discord_user_id <> ALL($2::text[])""",
                    str(guild.id),
                    list(active_members),
                )
                for user_id, channel_id in active_members.items():
                    await conn.execute(
                        """INSERT INTO bank_bp_voice_sessions
                             (guild_id,discord_user_id,voice_channel_id,started_at,last_rewarded_at)
                           VALUES ($1,$2,$3,$4,$4)
                           ON CONFLICT (guild_id,discord_user_id) DO UPDATE
                             SET voice_channel_id=EXCLUDED.voice_channel_id,
                                 started_at=EXCLUDED.started_at,
                                 last_rewarded_at=EXCLUDED.last_rewarded_at""",
                        str(guild.id),
                        user_id,
                        channel_id,
                        now,
                    )


async def accrue_voice_bp(guild: discord.Guild) -> int:
    now = datetime.now(UTC)
    active_members = active_voice_members(guild)
    total_minutes = 0
    async with pool.acquire() as conn:
        async with conn.transaction():
            rows = await conn.fetch(
                "SELECT discord_user_id FROM bank_bp_voice_sessions WHERE guild_id=$1 FOR UPDATE",
                str(guild.id),
            )
            tracked = {str(row["discord_user_id"]) for row in rows}
            for user_id, channel_id in active_members.items():
                if user_id not in tracked:
                    await conn.execute(
                        """INSERT INTO bank_bp_voice_sessions
                             (guild_id,discord_user_id,voice_channel_id,started_at,last_rewarded_at)
                           VALUES ($1,$2,$3,$4,$4) ON CONFLICT DO NOTHING""",
                        str(guild.id),
                        user_id,
                        channel_id,
                        now,
                    )
                    continue
                await conn.execute(
                    """UPDATE bank_bp_voice_sessions SET voice_channel_id=$3
                        WHERE guild_id=$1 AND discord_user_id=$2""",
                    str(guild.id),
                    user_id,
                    channel_id,
                )
                total_minutes += await settle_voice_session(
                    conn, str(guild.id), user_id, now
                )
            for user_id in tracked - active_members.keys():
                await settle_voice_session(conn, str(guild.id), user_id, now)
                await conn.execute(
                    "DELETE FROM bank_bp_voice_sessions WHERE guild_id=$1 AND discord_user_id=$2",
                    str(guild.id),
                    user_id,
                )
    return total_minutes


async def send_bp_response(
    interaction: discord.Interaction,
    korean: str,
    english: str,
    *,
    view: discord.ui.View | None = None,
) -> None:
    language = await get_user_language(interaction.user.id)
    await send_public(
        interaction,
        korean if language == "ko" else english,
        view=view,
        language=language,
    )


RPS_CHOICES = ("scissors", "rock", "paper")
RPS_LABELS_KO = {"scissors": "가위", "rock": "바위", "paper": "보"}
RPS_LABELS_EN = {"scissors": "Scissors", "rock": "Rock", "paper": "Paper"}


def rps_outcome(choice_a: str, choice_b: str) -> int:
    if choice_a not in RPS_CHOICES or choice_b not in RPS_CHOICES:
        raise ValueError("가위, 바위, 보 중 하나를 선택하세요.")
    if choice_a == choice_b:
        return 0
    wins_against = {"scissors": "paper", "rock": "scissors", "paper": "rock"}
    return 1 if wins_against[choice_a] == choice_b else -1


def dice_outcome(roll_a: int, roll_b: int) -> int:
    if not (1 <= roll_a <= 6 and 1 <= roll_b <= 6):
        raise ValueError("주사위 눈은 1~6 사이여야 합니다.")
    if roll_a == roll_b:
        return 0
    return 1 if roll_a > roll_b else -1


def validate_coin_wager(wager: int) -> None:
    if not 1 <= wager <= GAMBLE_MAX_WAGER_COIN:
        raise ValueError(
            f"도박 베팅은 1~{fmt(GAMBLE_MAX_WAGER_COIN)} COIN 사이여야 합니다."
        )


async def get_coin_gamble_status(guild_id: str, user_id: str) -> tuple[int, int]:
    today = korea_date()
    async with pool.acquire() as conn:
        acct = await account(conn, guild_id, user_id)
        coin = await coin_currency(conn, guild_id)
        await ensure_balance(conn, acct["id"], coin["id"])
        wallet = await conn.fetchval(
            "SELECT wallet FROM bank_balances WHERE account_id=$1 AND currency_id=$2",
            acct["id"],
            coin["id"],
        )
        plays = await conn.fetchval(
            """SELECT plays FROM bank_bp_daily_gambles
                WHERE guild_id=$1 AND discord_user_id=$2 AND activity_date=$3::date""",
            guild_id,
            user_id,
            today,
        )
        active_go_stop = await conn.fetchval(
            """SELECT EXISTS (
                 SELECT 1 FROM bank_bp_go_stop_sessions
                  WHERE guild_id=$1 AND discord_user_id=$2 AND status='active'
               )""",
            guild_id,
            user_id,
        )
    if active_go_stop:
        raise ValueError("진행 중인 GO-STOP 도전을 먼저 마무리하세요.")
    return int(wallet or 0), int(plays or 0)


def build_bp_instant_embed(
    game: str,
    wager: int,
    balance: int,
    plays_used: int,
    language: str,
) -> discord.Embed:
    english = language == "en"
    remaining = max(0, GAMBLE_DAILY_LIMIT - plays_used)
    if game == "lottery":
        title = "Instant lottery" if english else "즉석 복권"
        rules = (
            "Draw 00–44: no payout\n"
            "Draw 45–74: 1.5× payout (5% fee deducted, 95% paid)\n"
            "Draw 75–99: 2× payout (5% fee deducted, 95% paid)"
            if english
            else "추첨 00~44: 미당첨 (0배)\n"
            "추첨 45~74: 1.5배 당첨 (지급액의 5% 수수료 차감 후 95% 지급)\n"
            "추첨 75~99: 2배 당첨 (지급액의 5% 수수료 차감 후 95% 지급)"
        )
        action = (
            "Scratch the ticket to commit your bet."
            if english
            else "복권 긁기를 누르면 베팅이 확정됩니다."
        )
        button_label = "Scratch ticket" if english else "복권 긁기"
    else:
        title = "Black or white" if english else "흑백 승부"
        rules = (
            "Choose one side. A correct pick has a 50% chance and pays 2× your wager (5% fee deducted, 95% paid)."
            if english
            else "흑 또는 백을 고르세요. 적중 확률은 50%이며, 맞히면 베팅액의 2배에서 5% 수수료를 제외한 95%를 받습니다."
        )
        action = (
            "Your choice commits the bet immediately."
            if english
            else "흑 또는 백 버튼을 누르면 베팅이 확정됩니다."
        )
        button_label = ""

    embed = discord.Embed(
        title=title,
        description=rules,
        color=BANK_GOLD,
    )
    embed.add_field(
        name="Wager" if english else "베팅 예정",
        value=f"{fmt(wager)} COIN",
        inline=False,
    )
    embed.add_field(
        name="Available COIN" if english else "현재 보유",
        value=f"{fmt(balance)} COIN",
        inline=False,
    )
    embed.add_field(
        name="Daily starts" if english else "오늘 이용",
        value=(
            f"{plays_used}/{GAMBLE_DAILY_LIMIT} · {remaining} left"
            if english
            else f"{plays_used}/{GAMBLE_DAILY_LIMIT}회 · {remaining}회 남음"
        ),
        inline=False,
    )
    embed.add_field(
        name="Before you play" if english else "진행 안내",
        value=(
            f"{action}\nCanceling does not spend COIN or a daily play."
            if english
            else f"{action}\n취소 버튼은 COIN과 오늘 횟수를 사용하지 않습니다."
        ),
        inline=False,
    )
    if button_label:
        embed.set_footer(text=button_label)
    return embed


def build_bp_animation_embed(game: str, stage: int, language: str) -> discord.Embed:
    english = language == "en"
    if game == "lottery":
        title = "Ticket in progress" if english else "복권을 긁는 중"
        frames = (
            ("Preparing ticket\n`[■□□□□]`", "복권을 펼칩니다\n`[■□□□□]`"),
            ("Revealing the draw\n`[■■■■□]`", "당첨 숫자를 공개합니다\n`[■■■■□]`"),
        )
    else:
        title = "Mixing the sides" if english else "흑백을 섞는 중"
        frames = (
            ("The result is being drawn\n`[● ○ ● ○]`", "결과를 추첨합니다\n`[● ○ ● ○]`"),
            ("One side is about to appear\n`[○ ● ○ ●]`", "곧 결과가 공개됩니다\n`[○ ● ○ ●]`"),
        )
    description = frames[min(max(stage, 0), len(frames) - 1)][0 if english else 1]
    return discord.Embed(title=title, description=description, color=BANK_GOLD)


def build_bp_instant_result_embed(
    game: str,
    wager: int,
    payout: int,
    balance: int,
    plays_used: int,
    language: str,
    *,
    roll: int,
    won: bool,
    choice: str | None = None,
    fee: int = 0,
) -> discord.Embed:
    english = language == "en"
    remaining = max(0, GAMBLE_DAILY_LIMIT - plays_used)
    net = payout - wager
    if game == "lottery":
        title = (
            ("Ticket winner" if won else "No prize")
            if english
            else ("복권 당첨" if won else "복권 미당첨")
        )
        _, multiplier = lottery_payout(wager, roll)
        details = (
            f"Draw: **{roll:02d}** · payout band: **{multiplier}**"
            if english
            else f"추첨 숫자: **{roll:02d}** · 지급 구간: **{multiplier}**"
        )
    else:
        title = (
            ("Correct pick" if won else "Wrong pick")
            if english
            else ("선택 적중" if won else "선택 빗나감")
        )
        picked = (
            ("Black" if choice == "black" else "White")
            if english
            else ("흑" if choice == "black" else "백")
        )
        drawn = (
            ("Black" if roll == 0 else "White")
            if english
            else ("흑" if roll == 0 else "백")
        )
        details = (
            f"Your pick: **{picked}**\nDraw: **{drawn}**"
            if english
            else f"내 선택: **{picked}**\n추첨 결과: **{drawn}**"
        )
    embed = discord.Embed(
        title=title,
        description=details,
        color=0x3B9C69 if won else 0xB94B54,
    )
    fields = [
        ("Wager" if english else "베팅", f"{fmt(wager)} COIN"),
        ("Net payout (95%)" if english else "실수령 지급액 (95%)", f"{fmt(payout)} COIN"),
    ]
    if fee > 0:
        fields.append(("Fee (5%)" if english else "수수료 (5%)", f"{fmt(fee)} COIN"))
    fields.extend(
        [
            (
                "Net result" if english else "순손익",
                f"{'+' if net > 0 else ''}{fmt(net)} COIN",
            ),
            ("New COIN balance" if english else "결과 잔액", f"{fmt(balance)} COIN"),
            (
                "Daily starts" if english else "오늘 이용",
                f"{plays_used}/{GAMBLE_DAILY_LIMIT} · {remaining} left"
                if english
                else f"{plays_used}/{GAMBLE_DAILY_LIMIT}회 · {remaining}회 남음",
            ),
        ]
    )
    for name, value in fields:
        embed.add_field(name=name, value=value, inline=False)
    embed.set_footer(
        text=(
            "A 5% fee is deducted from payouts (95% paid)."
            if english
            else "당첨 지급액에서 5% 수수료를 제외하고 95%가 지급됩니다."
        )
    )
    return embed


def build_go_stop_embed(
    language: str,
    *,
    title: str,
    description: str,
    wager: int,
    cashout: int,
    rounds: int,
    plays_remaining: int | None = None,
    color: int = BANK_GOLD,
    closed: bool = False,
    currency_label: str = "COIN",
    fee: int = 0,
) -> discord.Embed:
    english = language == "en"
    embed = discord.Embed(title=title, description=description, color=color)
    rows = [
        ("Original wager" if english else "처음 베팅", f"{fmt(wager)} {currency_label}"),
        (
            ("Final payout" if closed else "Current cash-out")
            if english
            else ("최종 수령액" if closed else "현재 받기"),
            f"{fmt(cashout)} {currency_label}",
        ),
        ("Consecutive wins" if english else "연속 성공", f"{fmt(rounds)}"),
    ]
    if fee > 0:
        rows.append(("Fee (5%)" if english else "수수료 (5%)", f"{fmt(fee)} {currency_label}"))
    for name, value in rows:
        embed.add_field(name=name, value=value, inline=False)
    if plays_remaining is not None:
        used = GAMBLE_DAILY_LIMIT - plays_remaining
        embed.add_field(
            name="Daily starts" if english else "오늘 도박 이용",
            value=(
                f"{used}/{GAMBLE_DAILY_LIMIT} · {plays_remaining} left"
                if english
                else f"{used}/{GAMBLE_DAILY_LIMIT}회 · {plays_remaining}회 남음"
            ),
            inline=False,
        )
    if closed:
        footer = "This game is finished." if english else "이 도전은 종료되었습니다."
    else:
        footer = (
            "Each next round has a 49% win chance; collecting pays 95% after a 5% fee."
            if english
            else "다음 도전의 성공 확률은 49%이며, 수령 시 5% 수수료를 제외한 95%가 지급됩니다."
        )
    embed.set_footer(text=footer)
    return embed


async def play_simple_coin_gamble(
    guild_id: str,
    user_id: str,
    wager: int,
    gross_payout: int,
    today: date,
    *,
    game: str = "gamble",
    manager_user_ids: list[str] | tuple[str, ...] | set[str] | None = None,
) -> tuple[int, int, int, int]:
    validate_coin_wager(wager)
    net_payout, fee = calculate_gamble_payout_and_fee(gross_payout)
    async with pool.acquire() as conn:
        async with conn.transaction():
            acct = await account(conn, guild_id, user_id, lock=True)
            coin = await coin_currency(conn, guild_id, lock=True)
            await ensure_balance(conn, acct["id"], coin["id"])
            balance_row = await conn.fetchrow(
                "SELECT wallet FROM bank_balances WHERE account_id=$1 AND currency_id=$2 FOR UPDATE",
                acct["id"],
                coin["id"],
            )
            current_wallet = int(balance_row["wallet"])
            if current_wallet < wager:
                raise ValueError("보유 COIN이 베팅 금액보다 적습니다.")
            if await conn.fetchval(
                """SELECT EXISTS (
                     SELECT 1 FROM bank_bp_go_stop_sessions
                      WHERE guild_id=$1 AND discord_user_id=$2 AND status='active'
                   )""",
                guild_id,
                user_id,
            ):
                raise ValueError("진행 중인 GO-STOP 도전을 먼저 마무리하세요.")
            plays = await claim_gamble_play(conn, guild_id, user_id, today)
            new_balance = current_wallet - wager + net_payout
            await conn.execute(
                """UPDATE bank_balances SET wallet=$3
                    WHERE account_id=$1 AND currency_id=$2""",
                acct["id"],
                coin["id"],
                new_balance,
            )
            await record_transaction(
                conn,
                guild_id,
                "gamble",
                coin["id"],
                net_payout,
                actor_id=acct["id"],
                target_id=acct["id"],
                fee=fee,
                description=f"{game} 도박 정산",
                metadata={
                    "game": game,
                    "wager": wager,
                    "grossPayout": gross_payout,
                    "netPayout": net_payout,
                },
            )
            if fee > 0:
                await distribute_game_manager_fee(
                    conn,
                    guild_id,
                    coin["id"],
                    fee,
                    game,
                    manager_user_ids=manager_user_ids,
                )
    return new_balance, plays, net_payout, fee


async def start_go_stop(
    guild_id: str, user_id: str, wager: int, today: date, wins: bool
) -> dict[str, object]:
    validate_coin_wager(wager)
    session_id = str(uuid.uuid4())
    async with pool.acquire() as conn:
        async with conn.transaction():
            acct = await account(conn, guild_id, user_id, lock=True)
            coin = await coin_currency(conn, guild_id, lock=True)
            await ensure_balance(conn, acct["id"], coin["id"])
            balance_row = await conn.fetchrow(
                "SELECT wallet FROM bank_balances WHERE account_id=$1 AND currency_id=$2 FOR UPDATE",
                acct["id"],
                coin["id"],
            )
            active_session = await conn.fetchrow(
                """SELECT id,wager,cashout_amount,rounds,currency_code
                     FROM bank_bp_go_stop_sessions
                    WHERE guild_id=$1 AND discord_user_id=$2 AND status='active'
                    FOR UPDATE""",
                guild_id,
                user_id,
            )
            if active_session:
                plays = await conn.fetchval(
                    """SELECT plays FROM bank_bp_daily_gambles
                        WHERE guild_id=$1 AND discord_user_id=$2 AND activity_date=$3::date""",
                    guild_id,
                    user_id,
                    today,
                )
                return {
                    "id": str(active_session["id"]),
                    "wager": int(active_session["wager"]),
                    "cashout": int(active_session["cashout_amount"]),
                    "balance": int(balance_row["wallet"]),
                    "plays": int(plays or 0),
                    "wins": True,
                    "rounds": int(active_session["rounds"]),
                    "resume": True,
                    "currency_code": str(active_session["currency_code"] or "coin"),
                }
            current_wallet = int(balance_row["wallet"])
            if current_wallet < wager:
                raise ValueError("보유 COIN이 베팅 금액보다 적습니다.")
            plays = await claim_gamble_play(conn, guild_id, user_id, today)
            cashout = bp_payout(wager, "1.5") if wins else 0
            status = "active" if wins else "lost"
            new_balance = current_wallet - wager
            await conn.execute(
                """UPDATE bank_balances SET wallet=$3
                    WHERE account_id=$1 AND currency_id=$2""",
                acct["id"],
                coin["id"],
                new_balance,
            )
            await record_transaction(
                conn,
                guild_id,
                "go_stop_wager",
                coin["id"],
                wager,
                actor_id=acct["id"],
                description="GO-STOP 베팅",
                metadata={"sessionId": session_id, "wonFirstRound": wins},
            )
            await conn.execute(
                """INSERT INTO bank_bp_go_stop_sessions
                     (id,guild_id,discord_user_id,wager,cashout_amount,rounds,status,currency_code)
                   VALUES ($1::uuid,$2,$3,$4,$5,$6,$7,'coin')""",
                session_id,
                guild_id,
                user_id,
                wager,
                cashout,
                1 if wins else 0,
                status,
            )
    return {
        "id": session_id,
        "wager": wager,
        "cashout": cashout,
        "balance": new_balance,
        "plays": plays,
        "wins": wins,
        "rounds": 1 if wins else 0,
        "resume": False,
        "currency_code": "coin",
    }


async def resolve_go_stop(
    session_id: str,
    user_id: str,
    action: str,
    wins: bool = False,
    *,
    manager_user_ids: list[str] | tuple[str, ...] | set[str] | None = None,
) -> dict[str, object]:
    async with pool.acquire() as conn:
        async with conn.transaction():
            identity = await conn.fetchrow(
                """SELECT guild_id,discord_user_id,currency_code FROM bank_bp_go_stop_sessions
                    WHERE id=$1::uuid""",
                session_id,
            )
            if identity is None or str(identity["discord_user_id"]) != user_id:
                raise ValueError("이 GO-STOP 도전을 찾을 수 없습니다.")
            guild_id = str(identity["guild_id"])
            currency_code = str(identity["currency_code"] or "coin")
            if currency_code == "bp":
                bp = await get_bp_account(conn, guild_id, user_id, lock=True)
                acct = None
                coin = None
            else:
                acct = await account(conn, guild_id, user_id, lock=True)
                coin = await coin_currency(conn, guild_id, lock=True)
                await ensure_balance(conn, acct["id"], coin["id"])
                bp = None
            session = await conn.fetchrow(
                """SELECT id,guild_id,discord_user_id,wager,cashout_amount,rounds,status,currency_code
                     FROM bank_bp_go_stop_sessions
                    WHERE id=$1::uuid FOR UPDATE""",
                session_id,
            )
            if session is None or str(session["discord_user_id"]) != user_id:
                raise ValueError("이 GO-STOP 도전을 찾을 수 없습니다.")
            if session["status"] != "active":
                raise ValueError("이 GO-STOP 도전은 이미 종료되었습니다.")
            if action == "continue":
                if not wins:
                    await conn.execute(
                        """UPDATE bank_bp_go_stop_sessions
                              SET cashout_amount=0,status='lost',updated_at=now()
                            WHERE id=$1::uuid""",
                        session_id,
                    )
                    return {
                        "status": "lost",
                        "cashout": 0,
                        "fee": 0,
                        "rounds": session["rounds"],
                        "wager": int(session["wager"]),
                        "currency_code": currency_code,
                    }
                cashout = min(
                    bp_payout(
                        int(session["cashout_amount"]), BP_GO_STOP_MULTIPLIER
                    ),
                    BP_MAX_BALANCE,
                )
                rounds = int(session["rounds"]) + 1
                await conn.execute(
                    """UPDATE bank_bp_go_stop_sessions
                          SET cashout_amount=$2,rounds=$3,updated_at=now()
                        WHERE id=$1::uuid""",
                    session_id,
                    cashout,
                    rounds,
                )
                return {
                    "status": "active",
                    "cashout": cashout,
                    "fee": 0,
                    "rounds": rounds,
                    "wager": int(session["wager"]),
                    "currency_code": currency_code,
                }

            if action == "cashout":
                gross_cashout = int(session["cashout_amount"])
                if currency_code == "bp":
                    cashout = min(
                        gross_cashout,
                        BP_MAX_BALANCE - int(bp["balance"]),
                    )
                    fee = 0
                    await conn.execute(
                        """UPDATE bank_bp_accounts
                              SET balance=balance+$3,
                                  lifetime_earned=LEAST(lifetime_earned+$3,$4)
                            WHERE guild_id=$1 AND discord_user_id=$2""",
                        guild_id,
                        user_id,
                        cashout,
                        BP_MAX_BALANCE,
                    )
                else:
                    assert acct is not None and coin is not None
                    cashout, fee = calculate_gamble_payout_and_fee(gross_cashout)
                    await conn.execute(
                        """UPDATE bank_balances SET wallet=wallet+$3
                            WHERE account_id=$1 AND currency_id=$2""",
                        acct["id"],
                        coin["id"],
                        cashout,
                    )
                    await record_transaction(
                        conn,
                        guild_id,
                        "gamble",
                        coin["id"],
                        cashout,
                        actor_id=acct["id"],
                        target_id=acct["id"],
                        fee=fee,
                        description="GO-STOP 수령 정산",
                        metadata={
                            "game": "go-stop",
                            "sessionId": session_id,
                            "grossPayout": gross_cashout,
                            "netPayout": cashout,
                        },
                    )
                    if fee > 0:
                        await distribute_game_manager_fee(
                            conn,
                            guild_id,
                            coin["id"],
                            fee,
                            "go-stop",
                            manager_user_ids=manager_user_ids,
                        )
                await conn.execute(
                    """UPDATE bank_bp_go_stop_sessions
                          SET status='cashed_out',updated_at=now()
                        WHERE id=$1::uuid""",
                    session_id,
                )
                return {
                    "status": "cashed_out",
                    "cashout": cashout,
                    "gross_cashout": gross_cashout,
                    "fee": fee,
                    "rounds": session["rounds"],
                    "wager": int(session["wager"]),
                    "currency_code": currency_code,
                }
    raise ValueError("GO-STOP 처리 요청이 올바르지 않습니다.")


async def validate_pvp_challenge(
    guild_id: str,
    challenger_id: str,
    opponent_id: str,
    wager: int,
) -> tuple[int, int]:
    if challenger_id == opponent_id:
        raise ValueError("본인과는 대결할 수 없습니다.")
    validate_coin_wager(wager)
    today = korea_date()
    async with pool.acquire() as conn:
        coin = await coin_currency(conn, guild_id)
        challenger = await account(conn, guild_id, challenger_id)
        opponent = await account(conn, guild_id, opponent_id)
        await ensure_balance(conn, challenger["id"], coin["id"])
        await ensure_balance(conn, opponent["id"], coin["id"])
        challenger_wallet = int(
            await conn.fetchval(
                "SELECT wallet FROM bank_balances WHERE account_id=$1 AND currency_id=$2",
                challenger["id"],
                coin["id"],
            )
            or 0
        )
        opponent_wallet = int(
            await conn.fetchval(
                "SELECT wallet FROM bank_balances WHERE account_id=$1 AND currency_id=$2",
                opponent["id"],
                coin["id"],
            )
            or 0
        )
        if challenger_wallet < wager:
            raise ValueError("보유 COIN이 베팅 금액보다 적습니다.")
        if opponent_wallet < wager:
            raise ValueError("상대방의 보유 COIN이 베팅 금액보다 적습니다.")
        for uid, who in ((challenger_id, "본인"), (opponent_id, "상대방")):
            active = await conn.fetchval(
                """SELECT EXISTS (
                     SELECT 1 FROM bank_bp_go_stop_sessions
                      WHERE guild_id=$1 AND discord_user_id=$2 AND status='active'
                   )""",
                guild_id,
                uid,
            )
            if active:
                raise ValueError(
                    "진행 중인 GO-STOP 도전을 먼저 마무리하세요."
                    if who == "본인"
                    else "상대방이 진행 중인 GO-STOP 도전을 먼저 마무리해야 합니다."
                )
            plays = int(
                await conn.fetchval(
                    """SELECT plays FROM bank_bp_daily_gambles
                        WHERE guild_id=$1 AND discord_user_id=$2 AND activity_date=$3::date""",
                    guild_id,
                    uid,
                    today,
                )
                or 0
            )
            if plays >= GAMBLE_DAILY_LIMIT:
                raise ValueError(
                    "오늘의 도박 횟수 15회를 모두 사용했습니다."
                    if who == "본인"
                    else "상대방이 오늘의 도박 횟수 15회를 모두 사용했습니다."
                )
    return challenger_wallet, opponent_wallet


async def resolve_pvp_gamble(
    guild_id: str,
    challenger_id: str,
    opponent_id: str,
    wager: int,
    outcome: int,
    *,
    game: str,
    today: date | None = None,
    details: dict[str, object] | None = None,
    manager_user_ids: list[str] | tuple[str, ...] | set[str] | None = None,
) -> dict[str, object]:
    if challenger_id == opponent_id:
        raise ValueError("본인과는 대결할 수 없습니다.")
    if outcome not in {-1, 0, 1}:
        raise ValueError("PVP 승패 결과가 올바르지 않습니다.")
    validate_coin_wager(wager)
    activity_date = today or korea_date()
    ordered_user_ids = sorted([challenger_id, opponent_id])

    async with pool.acquire() as conn:
        async with conn.transaction():
            coin = await coin_currency(conn, guild_id, lock=True)
            accounts_by_user: dict[str, asyncpg.Record] = {}
            for uid in ordered_user_ids:
                accounts_by_user[uid] = await account(conn, guild_id, uid, lock=True)
                await ensure_balance(conn, accounts_by_user[uid]["id"], coin["id"])

            acct_ids_sorted = sorted(
                accounts_by_user[uid]["id"] for uid in ordered_user_ids
            )
            balance_rows = await conn.fetch(
                """SELECT account_id,wallet FROM bank_balances
                    WHERE currency_id=$1 AND account_id=ANY($2::int[])
                    ORDER BY account_id FOR UPDATE""",
                coin["id"],
                acct_ids_sorted,
            )
            wallets_by_acct = {
                int(row["account_id"]): int(row["wallet"]) for row in balance_rows
            }
            challenger_acct = accounts_by_user[challenger_id]
            opponent_acct = accounts_by_user[opponent_id]
            if wallets_by_acct.get(int(challenger_acct["id"]), 0) < wager:
                raise ValueError("보유 COIN이 베팅 금액보다 적습니다.")
            if wallets_by_acct.get(int(opponent_acct["id"]), 0) < wager:
                raise ValueError("상대방의 보유 COIN이 베팅 금액보다 적습니다.")

            for uid in ordered_user_ids:
                if await conn.fetchval(
                    """SELECT EXISTS (
                         SELECT 1 FROM bank_bp_go_stop_sessions
                          WHERE guild_id=$1 AND discord_user_id=$2 AND status='active'
                       )""",
                    guild_id,
                    uid,
                ):
                    raise ValueError(
                        "진행 중인 GO-STOP 도전을 먼저 마무리하세요."
                        if uid == challenger_id
                        else "상대방이 진행 중인 GO-STOP 도전을 먼저 마무리해야 합니다."
                    )

            plays_by_user: dict[str, int] = {}
            for uid in ordered_user_ids:
                try:
                    plays_by_user[uid] = await claim_gamble_play(
                        conn, guild_id, uid, activity_date
                    )
                except ValueError:
                    if uid == opponent_id:
                        raise ValueError(
                            "상대방이 오늘의 도박 횟수 15회를 모두 사용했습니다."
                        ) from None
                    raise

            if outcome == 1:
                gross_a, gross_b = wager * 2, 0
            elif outcome == -1:
                gross_a, gross_b = 0, wager * 2
            else:
                gross_a, gross_b = wager, wager

            net_a, fee_a = calculate_gamble_payout_and_fee(gross_a)
            net_b, fee_b = calculate_gamble_payout_and_fee(gross_b)

            new_bal_a = wallets_by_acct[int(challenger_acct["id"])] - wager + net_a
            new_bal_b = wallets_by_acct[int(opponent_acct["id"])] - wager + net_b

            for acct_row, new_bal in (
                (challenger_acct, new_bal_a),
                (opponent_acct, new_bal_b),
            ):
                await conn.execute(
                    """UPDATE bank_balances SET wallet=$3
                        WHERE account_id=$1 AND currency_id=$2""",
                    acct_row["id"],
                    coin["id"],
                    new_bal,
                )

            await record_transaction(
                conn,
                guild_id,
                "pvp_gamble",
                coin["id"],
                net_a,
                actor_id=challenger_acct["id"],
                target_id=opponent_acct["id"],
                fee=fee_a,
                description=f"{game} PVP 정산",
                metadata={
                    "game": game,
                    "wager": wager,
                    "outcome": outcome,
                    "grossPayout": gross_a,
                    **(details or {}),
                },
            )
            await record_transaction(
                conn,
                guild_id,
                "pvp_gamble",
                coin["id"],
                net_b,
                actor_id=opponent_acct["id"],
                target_id=challenger_acct["id"],
                fee=fee_b,
                description=f"{game} PVP 정산",
                metadata={
                    "game": game,
                    "wager": wager,
                    "outcome": -outcome,
                    "grossPayout": gross_b,
                    **(details or {}),
                },
            )

            total_fee = fee_a + fee_b
            manager_distributed = 0
            if total_fee > 0:
                manager_distributed = await distribute_game_manager_fee(
                    conn,
                    guild_id,
                    coin["id"],
                    total_fee,
                    game,
                    manager_user_ids=manager_user_ids,
                )

    return {
        "outcome": outcome,
        "wager": wager,
        "gross_a": gross_a,
        "gross_b": gross_b,
        "net_a": net_a,
        "net_b": net_b,
        "fee_a": fee_a,
        "fee_b": fee_b,
        "total_fee": total_fee,
        "manager_distributed": manager_distributed,
        "balance_a": new_bal_a,
        "balance_b": new_bal_b,
        "plays_a": plays_by_user[challenger_id],
        "plays_b": plays_by_user[opponent_id],
    }


PERSISTENT_BP_VIEW_IDS: set[str] = set()


async def reply_bp_component(
    interaction: discord.Interaction, korean: str, english: str, language: str
) -> None:
    content = korean if language == "ko" else english
    if interaction.response.is_done():
        await interaction.followup.send(content)
    else:
        await interaction.response.send_message(content)


class BPInstantGameView(discord.ui.View):
    def __init__(
        self, game: str, wager: int, owner_id: int, language: str
    ) -> None:
        super().__init__(timeout=300)
        self.game = game
        self.wager = wager
        self.owner_id = owner_id
        self.language = language
        self._action_lock = asyncio.Lock()
        self._finished = False
        english = language == "en"

        if game == "lottery":
            action_button = discord.ui.Button(
                label="Scratch" if english else "복권 긁기",
                style=discord.ButtonStyle.success,
                row=0,
            )
            action_button.callback = self.scratch
            self.add_item(action_button)
        else:
            black_button = discord.ui.Button(
                label="Choose black" if english else "흑 선택",
                style=discord.ButtonStyle.secondary,
                row=0,
            )
            white_button = discord.ui.Button(
                label="Choose white" if english else "백 선택",
                style=discord.ButtonStyle.primary,
                row=0,
            )

            async def choose_black(interaction: discord.Interaction) -> None:
                await self.play(interaction, "black")

            async def choose_white(interaction: discord.Interaction) -> None:
                await self.play(interaction, "white")

            black_button.callback = choose_black
            white_button.callback = choose_white
            self.add_item(black_button)
            self.add_item(white_button)

        cancel_button = discord.ui.Button(
            label="Cancel" if english else "취소",
            style=discord.ButtonStyle.danger,
            row=1,
        )
        cancel_button.callback = self.cancel
        self.add_item(cancel_button)

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id == self.owner_id:
            return True
        await interaction.response.send_message(
            "Only the person who opened this game can use its buttons."
            if self.language == "en"
            else "이 게임을 연 사용자만 버튼을 사용할 수 있습니다.",
            ephemeral=True,
        )
        return False

    async def cancel(self, interaction: discord.Interaction) -> None:
        if self._action_lock.locked():
            await interaction.response.send_message(
                "The draw is already in progress."
                if self.language == "en"
                else "이미 결과를 확인하고 있습니다.",
                ephemeral=True,
            )
            return
        async with self._action_lock:
            if self._finished:
                await interaction.response.send_message(
                    "This game is already complete."
                    if self.language == "en"
                    else "이 게임은 이미 끝났습니다.",
                    ephemeral=True,
                )
                return
            self._finished = True
            await interaction.response.edit_message(
                embed=discord.Embed(
                    title="Game canceled" if self.language == "en" else "게임 취소",
                    description=(
                        "No COIN or daily play was used."
                        if self.language == "en"
                        else "COIN과 오늘 도박 횟수는 사용되지 않았습니다."
                    ),
                    color=0x747F8D,
                ),
                view=None,
            )

    async def scratch(self, interaction: discord.Interaction) -> None:
        await self.play(interaction)

    async def play(
        self, interaction: discord.Interaction, choice: str | None = None
    ) -> None:
        if self._action_lock.locked():
            await interaction.response.send_message(
                "This draw is already in progress."
                if self.language == "en"
                else "이미 결과를 확인하고 있습니다.",
                ephemeral=True,
            )
            return
        async with self._action_lock:
            if self._finished:
                await interaction.response.send_message(
                    "This game is already complete."
                    if self.language == "en"
                    else "이 게임은 이미 끝났습니다.",
                    ephemeral=True,
                )
                return

            await interaction.response.defer()
            try:
                roll = secrets.randbelow(100 if self.game == "lottery" else 2)
                if self.game == "lottery":
                    gross_payout, _ = lottery_payout(self.wager, roll)
                    won = gross_payout > 0
                else:
                    assert choice is not None
                    gross_payout, won = black_white_payout(self.wager, choice, roll)

                for stage in range(2):
                    await interaction.message.edit(
                        embed=build_bp_animation_embed(
                            self.game, stage, self.language
                        ),
                        view=self,
                    )
                    await asyncio.sleep(0.65)

                guild_id = require_guild(interaction)
                balance, plays, net_payout, fee = await play_simple_coin_gamble(
                    guild_id,
                    str(interaction.user.id),
                    self.wager,
                    gross_payout,
                    korea_date(),
                    game=self.game,
                )
                self._finished = True
                await interaction.message.edit(
                    embed=build_bp_instant_result_embed(
                        self.game,
                        self.wager,
                        net_payout,
                        balance,
                        plays,
                        self.language,
                        roll=roll,
                        won=won,
                        choice=choice,
                        fee=fee,
                    ),
                    view=None,
                )
            except ValueError as error:
                self._finished = True
                english_errors = {
                    "보유 COIN이 베팅 금액보다 적습니다.": "You do not have enough COIN for this wager.",
                    "오늘의 도박 횟수 15회를 모두 사용했습니다.": "You have used all 15 daily gambling plays.",
                    "진행 중인 GO-STOP 도전을 먼저 마무리하세요.": "Finish your active GO-STOP game first.",
                    "도박 베팅은 1~5,000 COIN 사이여야 합니다.": "Wagers must be between 1 and 5,000 COIN.",
                }
                await interaction.message.edit(
                    embed=discord.Embed(
                        title="Could not play" if self.language == "en" else "게임을 진행할 수 없습니다",
                        description=(
                            english_errors.get(str(error), "The game could not be completed.")
                            if self.language == "en"
                            else str(error)
                        ),
                        color=0xB94B54,
                    ),
                    view=None,
                )
            except asyncpg.PostgresError:
                self._finished = True
                logger.exception("Could not settle COIN instant game")
                await interaction.message.edit(
                    embed=discord.Embed(
                        title="Result could not be confirmed" if self.language == "en" else "결과를 확인할 수 없습니다",
                        description=(
                            "Check `/profile balance` before starting another game."
                            if self.language == "en"
                            else "다시 게임을 시작하기 전에 `/profile balance`에서 COIN 잔액을 확인해 주세요."
                        ),
                        color=0xB94B54,
                    ),
                    view=None,
                )


class GoStopView(discord.ui.View):
    def __init__(
        self,
        session_id: str,
        owner_id: int,
        language: str,
        plays_remaining: int | None = None,
    ):
        super().__init__(timeout=None)
        self.session_id = session_id
        self.owner_id = owner_id
        self.language = language
        self.plays_remaining = plays_remaining
        self._action_lock = asyncio.Lock()
        continue_button = discord.ui.Button(
            label="한 번 더" if language == "ko" else "Go again",
            style=discord.ButtonStyle.success,
            custom_id=f"bp:go-stop:{session_id}:continue",
        )
        cashout_button = discord.ui.Button(
            label="그만하고 받기" if language == "ko" else "Collect now",
            style=discord.ButtonStyle.primary,
            custom_id=f"bp:go-stop:{session_id}:cashout",
        )
        continue_button.callback = self.continue_game
        cashout_button.callback = self.cashout
        self.add_item(continue_button)
        self.add_item(cashout_button)

    async def handle_action(
        self, interaction: discord.Interaction, action: str
    ) -> None:
        if interaction.user.id != self.owner_id:
            await interaction.response.send_message(
                "Only the user who started this game can use these buttons."
                if self.language == "en"
                else "이 도전을 시작한 사용자만 버튼을 누를 수 있습니다.",
                ephemeral=True,
            )
            return
        if self._action_lock.locked():
            await interaction.response.send_message(
                "A round is already in progress."
                if self.language == "en"
                else "이미 한 라운드를 진행 중입니다.",
                ephemeral=True,
            )
            return
        async with self._action_lock:
            await interaction.response.defer()
            await interaction.message.edit(
                embed=discord.Embed(
                    title="Drawing the next round" if self.language == "en" else "다음 라운드 추첨 중",
                    description=(
                        "Your current cash-out is at risk."
                        if self.language == "en"
                        else "현재 받을 금액이 걸려 있습니다."
                    ),
                    color=BANK_GOLD,
                ),
                view=self,
            )
            await asyncio.sleep(0.65)
            try:
                result = await resolve_go_stop(
                    self.session_id,
                    str(interaction.user.id),
                    action,
                    wins=bp_go_stop_wins(secrets.randbelow(100))
                    if action == "continue"
                    else False,
                )
            except ValueError as error:
                self.stop()
                bot.remove_view(self)
                PERSISTENT_BP_VIEW_IDS.discard(self.session_id)
                english_errors = {
                    "이 GO-STOP 도전을 찾을 수 없습니다.": "This GO-STOP game was not found.",
                    "이 GO-STOP 도전은 이미 종료되었습니다.": "This GO-STOP game has already ended.",
                }
                await interaction.message.edit(
                    embed=discord.Embed(
                        title="Game ended" if self.language == "en" else "게임 종료",
                        description=(
                            english_errors.get(str(error), "The GO-STOP action could not be completed.")
                            if self.language == "en"
                            else str(error)
                        ),
                        color=0xB94B54,
                    ),
                    view=None,
                )
                return
            except asyncpg.PostgresError:
                logger.exception("Could not resolve COIN Go Stop action")
                await interaction.message.edit(
                    embed=discord.Embed(
                        title="Could not confirm the result" if self.language == "en" else "결과를 확인할 수 없습니다",
                        description=(
                            "Check `/profile balance` before using the buttons again."
                            if self.language == "en"
                            else "`/profile balance`에서 잔액을 확인한 뒤 버튼을 다시 사용해 주세요."
                        ),
                        color=0xB94B54,
                    ),
                    view=self,
                )
                return

            rounds = int(result["rounds"])
            cashout = int(result["cashout"])
            fee = int(result.get("fee", 0))
            wager = int(result["wager"])
            status = str(result["status"])
            currency_label = (
                "BP" if str(result.get("currency_code", "coin")) == "bp" else "COIN"
            )
            if status == "active":
                title = "Go again or collect" if self.language == "en" else "계속 도전하거나 받기"
                description = (
                    "You won this round. Continue to double the current cash-out, or collect 95% (after a 5% fee)."
                    if self.language == "en"
                    else "이번 라운드에 성공했습니다. 한 번 더 성공하면 현재 받을 금액이 두 배가 되고, 지금 받으면 5% 수수료 제외 후 지급됩니다."
                )
                await interaction.message.edit(
                    embed=build_go_stop_embed(
                        self.language,
                        title=title,
                        description=description,
                        wager=wager,
                        cashout=cashout,
                        rounds=rounds,
                        plays_remaining=self.plays_remaining,
                        currency_label=currency_label,
                    ),
                    view=self,
                )
                return

            self.stop()
            if status == "lost":
                title = "Round lost" if self.language == "en" else "도전 실패"
                description = (
                    f"The {fmt(wager)} {currency_label} wager was lost · net result -{fmt(wager)} {currency_label}."
                    if self.language == "en"
                    else f"처음 베팅한 {fmt(wager)} {currency_label}을 잃었습니다 · 순손익 -{fmt(wager)} {currency_label}."
                )
                color = 0xB94B54
            else:
                title = f"{currency_label} collected" if self.language == "en" else f"{currency_label} 받기 완료"
                description = (
                    f"Collected {fmt(cashout)} {currency_label} · net result {fmt(cashout - wager)} {currency_label}."
                    if self.language == "en"
                    else f"{fmt(cashout)} {currency_label}을 받았습니다 · 순손익 {fmt(cashout - wager)} {currency_label}."
                )
                color = 0x3B9C69
            await interaction.message.edit(
                embed=build_go_stop_embed(
                    self.language,
                    title=title,
                    description=description,
                    wager=wager,
                    cashout=cashout,
                    rounds=rounds,
                    plays_remaining=self.plays_remaining,
                    color=color,
                    closed=True,
                    currency_label=currency_label,
                    fee=fee,
                ),
                view=None,
            )
            bot.remove_view(self)
            PERSISTENT_BP_VIEW_IDS.discard(self.session_id)

    async def continue_game(self, interaction: discord.Interaction) -> None:
        await self.handle_action(interaction, "continue")

    async def cashout(self, interaction: discord.Interaction) -> None:
        await self.handle_action(interaction, "cashout")


def build_pvp_challenge_embed(
    game: str,
    challenger_id: int,
    opponent_id: int,
    wager: int,
    language: str,
) -> discord.Embed:
    english = language == "en"
    if game == "rps":
        title = "Rock-Paper-Scissors PVP" if english else "가위바위보 PVP"
        rules = (
            "Both players secretly choose Rock, Paper, or Scissors.\n"
            "Win: 2× payout · Draw: 1× payout · Loss: 0×\n"
            "A 5% fee is deducted from payouts (95% paid)."
            if english
            else "두 참가자가 각자 가위·바위·보 중 하나를 비공개로 선택합니다.\n"
            "승리 2배 · 무승부 1배 · 패배 0배\n"
            "지급액의 5% 수수료를 제외하고 95%가 지급됩니다."
        )
    else:
        title = "Dice PVP" if english else "주사위 PVP"
        rules = (
            "When the opponent accepts, both players roll a 6-sided die simultaneously.\n"
            "Win: 2× payout · Draw: 1× payout · Loss: 0×\n"
            "A 5% fee is deducted from payouts (95% paid)."
            if english
            else "상대방이 수락하면 두 참가자가 동시에 1~6 주사위를 굴립니다.\n"
            "승리 2배 · 무승부 1배 · 패배 0배\n"
            "지급액의 5% 수수료를 제외하고 95%가 지급됩니다."
        )
    embed = discord.Embed(title=title, description=rules, color=BANK_GOLD)
    embed.add_field(
        name="Challenger" if english else "도전자",
        value=f"<@{challenger_id}>",
        inline=True,
    )
    embed.add_field(
        name="Opponent" if english else "상대방",
        value=f"<@{opponent_id}>",
        inline=True,
    )
    embed.add_field(
        name="Wager each" if english else "참가 베팅",
        value=f"{fmt(wager)} COIN",
        inline=False,
    )
    return embed


def build_pvp_result_embed(
    game: str,
    challenger_id: int,
    opponent_id: int,
    wager: int,
    settlement: dict[str, object],
    language: str,
    *,
    summary: str,
) -> discord.Embed:
    english = language == "en"
    outcome = int(settlement["outcome"])
    net_a = int(settlement["net_a"])
    net_b = int(settlement["net_b"])
    fee_total = int(settlement["total_fee"])
    if outcome == 1:
        title = "PVP Result: Challenger won" if english else "PVP 결과: 도전자 승리"
    elif outcome == -1:
        title = "PVP Result: Opponent won" if english else "PVP 결과: 상대방 승리"
    else:
        title = "PVP Result: Draw" if english else "PVP 결과: 무승부"

    embed = discord.Embed(
        title=title,
        description=summary,
        color=BANK_GOLD if outcome == 0 else 0x3B9C69,
    )
    embed.add_field(
        name="Wager each" if english else "각자 베팅",
        value=f"{fmt(wager)} COIN",
        inline=False,
    )
    embed.add_field(
        name="Challenger payout" if english else "도전자 수령액",
        value=f"<@{challenger_id}> · {fmt(net_a)} COIN",
        inline=True,
    )
    embed.add_field(
        name="Opponent payout" if english else "상대방 수령액",
        value=f"<@{opponent_id}> · {fmt(net_b)} COIN",
        inline=True,
    )
    embed.add_field(
        name="Total fee (5%)" if english else "총 수수료 (5%)",
        value=f"{fmt(fee_total)} COIN",
        inline=False,
    )
    embed.set_footer(
        text=(
            "5% fee deducted from payouts (95% paid); 35% of fees go to Game Managers."
            if english
            else "지급액의 5% 수수료 차감 후 95% 지급 · 수수료의 35%는 게임 매니저에게 분배됩니다."
        )
    )
    return embed


class RpsPvpView(discord.ui.View):
    def __init__(
        self,
        guild_id: str,
        challenger_id: int,
        opponent_id: int,
        wager: int,
        language: str,
    ) -> None:
        super().__init__(timeout=300)
        self.guild_id = guild_id
        self.challenger_id = challenger_id
        self.opponent_id = opponent_id
        self.wager = wager
        self.language = language
        self.choices: dict[int, str] = {}
        self._lock = asyncio.Lock()
        self._finished = False
        english = language == "en"

        for choice_key, style in (
            ("scissors", discord.ButtonStyle.primary),
            ("rock", discord.ButtonStyle.secondary),
            ("paper", discord.ButtonStyle.success),
        ):
            button = discord.ui.Button(
                label=RPS_LABELS_EN[choice_key] if english else RPS_LABELS_KO[choice_key],
                style=style,
                row=0,
            )

            async def on_pick(
                interaction: discord.Interaction, picked: str = choice_key
            ) -> None:
                await self.handle_pick(interaction, picked)

            button.callback = on_pick
            self.add_item(button)

        cancel_button = discord.ui.Button(
            label="Cancel" if english else "취소",
            style=discord.ButtonStyle.danger,
            row=1,
        )
        cancel_button.callback = self.handle_cancel
        self.add_item(cancel_button)

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id in {self.challenger_id, self.opponent_id}:
            return True
        await interaction.response.send_message(
            "Only the two challenged players can use these buttons."
            if self.language == "en"
            else "대결 참가자 두 명만 버튼을 사용할 수 있습니다.",
            ephemeral=True,
        )
        return False

    async def handle_cancel(self, interaction: discord.Interaction) -> None:
        async with self._lock:
            if self._finished:
                await interaction.response.send_message(
                    "This match is already finished."
                    if self.language == "en"
                    else "이 대결은 이미 종료되었습니다.",
                    ephemeral=True,
                )
                return
            self._finished = True
            self.stop()
            await interaction.response.edit_message(
                embed=discord.Embed(
                    title="PVP canceled" if self.language == "en" else "PVP 대결 취소",
                    description=(
                        f"<@{interaction.user.id}> canceled the match. No COIN or daily plays were spent."
                        if self.language == "en"
                        else f"<@{interaction.user.id}>님이 대결을 취소했습니다. COIN과 오늘 횟수는 차감되지 않았습니다."
                    ),
                    color=0x747F8D,
                ),
                view=None,
            )

    async def handle_pick(
        self, interaction: discord.Interaction, choice: str
    ) -> None:
        async with self._lock:
            if self._finished:
                await interaction.response.send_message(
                    "This match is already finished."
                    if self.language == "en"
                    else "이 대결은 이미 종료되었습니다.",
                    ephemeral=True,
                )
                return
            self.choices[interaction.user.id] = choice
            if len(self.choices) < 2:
                await interaction.response.send_message(
                    "Your choice has been recorded. Waiting for your opponent."
                    if self.language == "en"
                    else "선택이 비공개로 기록되었습니다. 상대방의 선택을 기다리는 중입니다.",
                    ephemeral=True,
                )
                return

            await interaction.response.defer()
            choice_a = self.choices[self.challenger_id]
            choice_b = self.choices[self.opponent_id]
            outcome = rps_outcome(choice_a, choice_b)
            try:
                settlement = await resolve_pvp_gamble(
                    self.guild_id,
                    str(self.challenger_id),
                    str(self.opponent_id),
                    self.wager,
                    outcome,
                    game="rps",
                    details={"choiceA": choice_a, "choiceB": choice_b},
                )
                self._finished = True
                self.stop()
                labels = RPS_LABELS_EN if self.language == "en" else RPS_LABELS_KO
                summary = (
                    f"<@{self.challenger_id}>: **{labels[choice_a]}** vs "
                    f"<@{self.opponent_id}>: **{labels[choice_b]}**"
                )
                await interaction.message.edit(
                    embed=build_pvp_result_embed(
                        "rps",
                        self.challenger_id,
                        self.opponent_id,
                        self.wager,
                        settlement,
                        self.language,
                        summary=summary,
                    ),
                    view=None,
                )
            except ValueError as error:
                self._finished = True
                self.stop()
                await interaction.message.edit(
                    embed=discord.Embed(
                        title="Could not settle match" if self.language == "en" else "대결을 진행할 수 없습니다",
                        description=translate_message(str(error), self.language),
                        color=0xB94B54,
                    ),
                    view=None,
                )


class DicePvpView(discord.ui.View):
    def __init__(
        self,
        guild_id: str,
        challenger_id: int,
        opponent_id: int,
        wager: int,
        language: str,
    ) -> None:
        super().__init__(timeout=300)
        self.guild_id = guild_id
        self.challenger_id = challenger_id
        self.opponent_id = opponent_id
        self.wager = wager
        self.language = language
        self._lock = asyncio.Lock()
        self._finished = False
        english = language == "en"

        accept_button = discord.ui.Button(
            label="Accept & roll" if english else "수락 및 굴리기",
            style=discord.ButtonStyle.success,
            row=0,
        )
        accept_button.callback = self.handle_accept
        self.add_item(accept_button)

        cancel_button = discord.ui.Button(
            label="Decline / Cancel" if english else "거절 / 취소",
            style=discord.ButtonStyle.danger,
            row=0,
        )
        cancel_button.callback = self.handle_cancel
        self.add_item(cancel_button)

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id in {self.challenger_id, self.opponent_id}:
            return True
        await interaction.response.send_message(
            "Only the two challenged players can use these buttons."
            if self.language == "en"
            else "대결 참가자 두 명만 버튼을 사용할 수 있습니다.",
            ephemeral=True,
        )
        return False

    async def handle_cancel(self, interaction: discord.Interaction) -> None:
        async with self._lock:
            if self._finished:
                await interaction.response.send_message(
                    "This match is already finished."
                    if self.language == "en"
                    else "이 대결은 이미 종료되었습니다.",
                    ephemeral=True,
                )
                return
            self._finished = True
            self.stop()
            await interaction.response.edit_message(
                embed=discord.Embed(
                    title="PVP canceled" if self.language == "en" else "PVP 대결 취소",
                    description=(
                        f"<@{interaction.user.id}> canceled the match. No COIN or daily plays were spent."
                        if self.language == "en"
                        else f"<@{interaction.user.id}>님이 대결을 취소했습니다. COIN과 오늘 횟수는 차감되지 않았습니다."
                    ),
                    color=0x747F8D,
                ),
                view=None,
            )

    async def handle_accept(self, interaction: discord.Interaction) -> None:
        if interaction.user.id != self.opponent_id:
            await interaction.response.send_message(
                "Only the challenged opponent can accept and roll."
                if self.language == "en"
                else "도전받은 상대방만 수락하고 주사위를 굴릴 수 있습니다.",
                ephemeral=True,
            )
            return
        async with self._lock:
            if self._finished:
                await interaction.response.send_message(
                    "This match is already finished."
                    if self.language == "en"
                    else "이 대결은 이미 종료되었습니다.",
                    ephemeral=True,
                )
                return
            await interaction.response.defer()
            roll_a = secrets.randbelow(6) + 1
            roll_b = secrets.randbelow(6) + 1
            outcome = dice_outcome(roll_a, roll_b)
            try:
                settlement = await resolve_pvp_gamble(
                    self.guild_id,
                    str(self.challenger_id),
                    str(self.opponent_id),
                    self.wager,
                    outcome,
                    game="dice",
                    details={"rollA": roll_a, "rollB": roll_b},
                )
                self._finished = True
                self.stop()
                summary = (
                    f"<@{self.challenger_id}>: 🎲 **{roll_a}** vs "
                    f"<@{self.opponent_id}>: 🎲 **{roll_b}**"
                )
                await interaction.message.edit(
                    embed=build_pvp_result_embed(
                        "dice",
                        self.challenger_id,
                        self.opponent_id,
                        self.wager,
                        settlement,
                        self.language,
                        summary=summary,
                    ),
                    view=None,
                )
            except ValueError as error:
                self._finished = True
                self.stop()
                await interaction.message.edit(
                    embed=discord.Embed(
                        title="Could not settle match" if self.language == "en" else "대결을 진행할 수 없습니다",
                        description=translate_message(str(error), self.language),
                        color=0xB94B54,
                    ),
                    view=None,
                )


async def register_active_go_stop_views() -> None:
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            """SELECT id,discord_user_id FROM bank_bp_go_stop_sessions
                WHERE status='active'"""
        )
    for row in rows:
        session_id = str(row["id"])
        if session_id in PERSISTENT_BP_VIEW_IDS:
            continue
        language = await get_user_language(str(row["discord_user_id"]))
        bot.add_view(
            GoStopView(session_id, int(row["discord_user_id"]), language)
        )
        PERSISTENT_BP_VIEW_IDS.add(session_id)


async def load_member_tier_progress(guild_id: str, user_id: str) -> dict[str, object]:
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            """SELECT COALESCE(p.character_level,0) character_level,
                      COALESCE(p.leaderboard_level,0) leaderboard_level,
                      a.id account_id,COALESCE(a.credit_score,0) credit_score,
                      COALESCE((
                        SELECT SUM(b.deposit)
                          FROM bank_balances b
                          JOIN bank_currencies c ON c.id=b.currency_id
                          WHERE b.account_id=a.id AND lower(c.name) IN ('bell','벨')
                      ),0) bell_savings,
                      COALESCE((
                        SELECT COUNT(*)
                          FROM bank_transactions t
                         WHERE t.guild_id=$1 AND t.actor_account_id=a.id
                           AND t.type IN ('transfer','deposit','withdraw','exchange',
                                          'loan_repayment','loan_disbursement',
                                          'bank_request_purchase')
                      ),0) bank_transactions
                 FROM (SELECT $1::text guild_id) g
                 LEFT JOIN bank_tier_member_progress p
                   ON p.guild_id=g.guild_id AND p.discord_user_id=$2
                 LEFT JOIN bank_accounts a
                   ON a.guild_id=g.guild_id AND a.discord_user_id=$2""",
            guild_id,
            user_id,
        )
        commands = await conn.fetch(
            """SELECT command_key FROM bank_tier_command_usage
                WHERE guild_id=$1 AND discord_user_id=$2""",
            guild_id,
            user_id,
        )
    progress = dict(row)
    progress["used_commands"] = {entry["command_key"] for entry in commands}
    return progress


async def record_tier_command_use(
    guild_id: str, user_id: str, command_key: str
) -> None:
    if command_key not in BASIC_TIER_USAGE_KEYS:
        return
    async with pool.acquire() as conn:
        await conn.execute(
            """INSERT INTO bank_tier_command_usage (guild_id,discord_user_id,command_key)
               VALUES ($1,$2,$3) ON CONFLICT DO NOTHING""",
            guild_id,
            user_id,
            command_key,
        )


def tier_usage_key(
    command: app_commands.Command, arguments: dict[str, object]
) -> str | None:
    command_name = command.name
    if command.qualified_name == "profile balance":
        return "balance"
    if command.qualified_name == "savings transfer":
        return "transfer"
    if command.qualified_name == "savings exchange":
        return "exchange"
    if command.qualified_name == "savings deposit":
        direction = arguments.get("direction")
        value = getattr(direction, "value", direction)
        return value if value in {"deposit", "withdraw"} else None
    return None


async def sync_tier(guild_id: str, user_id: str, tier_key: str) -> None:
    async with pool.acquire() as conn:
        await conn.execute(
            "UPDATE bank_accounts SET tier_key=$1 WHERE guild_id=$2 AND discord_user_id=$3",
            tier_key,
            guild_id,
            user_id,
        )


def find_tier_role(guild: discord.Guild, tier: str) -> discord.Role | None:
    for role in guild.roles:
        role_name = str(getattr(role, "name", ""))
        bracket_tags = re.findall(r"\[([^\[\]]+)\]", role_name)
        if bracket_tags and role_tier(role) == tier:
            return role
    fixed_id_role = guild.get_role(int(TIER_ROLE[tier]))
    if fixed_id_role is not None and not re.findall(
        r"\[([^\[\]]+)\]", fixed_id_role.name
    ):
        return fixed_id_role
    return next(
        (
            role
            for role in guild.roles
            if not re.findall(r"\[([^\[\]]+)\]", role.name)
            and role_tier(role) == tier
        ),
        None,
    )


def is_ally_guild_master(member: discord.Member) -> bool:
    if member.id == getattr(member.guild, "owner_id", None):
        return True
    for role in member.roles:
        if str(getattr(role, "id", "")) == GUILD_LEADER_ROLE_ID:
            return True
        role_name = str(getattr(role, "name", ""))
        tags = re.findall(r"\[([^\[\]]+)\]", role_name)
        if tags:
            if any(tag.strip().casefold() == "ally-guild master" for tag in tags):
                return True
        elif normalize_discord_role_name(role_name) in {
            "allyguildmaster",
            "동맹길드장",
        }:
            return True
    return False


class BankCommandTranslator(app_commands.Translator):
    async def translate(
        self,
        string: app_commands.locale_str,
        locale: discord.Locale,
        context: app_commands.TranslationContext,
    ) -> str | None:
        if locale is not discord.Locale.korean:
            return None

        location = context.location
        data = context.data
        if location in {
            app_commands.TranslationContextLocation.command_description,
            app_commands.TranslationContextLocation.group_description,
        }:
            return COMMAND_DESCRIPTION_COPIES.get(
                data.qualified_name, {}
            ).get("ko")

        if location == app_commands.TranslationContextLocation.parameter_description:
            command = data.command
            return COMMAND_PARAMETER_DESCRIPTION_COPIES.get(
                (command.qualified_name, data.name), {}
            ).get("ko")

        return None


class BankCommandTree(app_commands.CommandTree):
    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if not interaction.response.is_done():
            await interaction.response.defer()
        if interaction.guild_id and not interaction.user.bot:
            await sync_tier(
                str(interaction.guild_id),
                str(interaction.user.id),
                tier_for(interaction.user),
            )
        return True

    async def on_error(
        self,
        interaction: discord.Interaction,
        error: app_commands.AppCommandError,
    ) -> None:
        if isinstance(error, app_commands.MissingPermissions):
            message = "이 명령어는 서버 관리자만 사용할 수 있습니다."
        elif isinstance(error, app_commands.CheckFailure):
            message = "이 명령어를 사용할 권한이 없습니다."
        elif isinstance(error, app_commands.TransformerError):
            logger.warning("Invalid application command input: %s", error)
            message = "입력값 형식을 확인해 주세요. 채널은 목록에서 선택하거나 채널 이름을 입력해 주세요."
        else:
            logger.error(
                "Application command failed",
                exc_info=(type(error), error, error.__traceback__),
            )
            message = "명령 처리 중 오류가 발생했습니다. 관리자에게 문의하세요."
        await send_public(interaction, message)


class BankBot(discord.Client):
    def __init__(self) -> None:
        super().__init__(intents=intents)
        self.tree = BankCommandTree(self)

    async def setup_hook(self) -> None:
        global pool
        if not DATABASE_URL:
            raise RuntimeError("DATABASE_URL must be set.")
        pool = await asyncpg.create_pool(DATABASE_URL, min_size=1, max_size=8)
        await self.tree.set_translator(BankCommandTranslator())

        guild_id = configured_discord_guild_id()
        if guild_id is not None:
            guild = discord.Object(id=guild_id)
            self.tree.clear_commands(guild=guild)
            await self.tree.sync(guild=guild)
            logger.info(
                "Cleared duplicate server-scoped commands from configured server %s",
                guild_id,
            )

        synced = await self.tree.sync()
        logger.info(
            "Connected setup complete; synced %s application commands", len(synced)
        )


async def send_private(interaction: discord.Interaction, content: str) -> None:
    """Legacy name retained for existing commands; replies are public."""
    await send_public(interaction, content)


async def get_user_language(user_id: str | int) -> str:
    try:
        async with pool.acquire() as conn:
            language = await conn.fetchval(
                "SELECT language FROM bank_user_preferences WHERE discord_user_id=$1",
                str(user_id),
            )
    except asyncpg.PostgresError:
        logger.warning("Could not load user language preference", exc_info=True)
        return "ko"
    return language if language in SUPPORTED_LANGUAGES else "ko"


async def set_user_language(user_id: str | int, language: str) -> None:
    if language not in SUPPORTED_LANGUAGES:
        raise ValueError("Unsupported language.")
    async with pool.acquire() as conn:
        await conn.execute(
            """INSERT INTO bank_user_preferences (discord_user_id,language)
               VALUES ($1,$2)
               ON CONFLICT (discord_user_id)
               DO UPDATE SET language=EXCLUDED.language""",
            str(user_id),
            language,
        )


def localize_embed(embed: discord.Embed, language: str) -> discord.Embed:
    localized = discord.Embed.from_dict(embed.to_dict())
    localized.color = discord.Color(BANK_GOLD)
    if localized.title:
        localized.title = translate_known_text(localized.title, language)
    if localized.description:
        localized.description = translate_known_text(localized.description, language)
    for field in localized.fields:
        field.name = translate_known_text(field.name, language)
        field.value = translate_known_text(field.value, language)
    if localized.footer.text:
        localized.set_footer(
            text=translate_known_text(localized.footer.text, language),
            icon_url=localized.footer.icon_url,
        )
    return localized


def build_message_embed(content: str) -> discord.Embed:
    return discord.Embed(description=content or "\u200b", color=BANK_GOLD)


async def send_gold_dm(recipient: discord.abc.User, content: str) -> None:
    await recipient.send(
        embed=build_message_embed(content),
        allowed_mentions=discord.AllowedMentions.none(),
    )


def split_message_text(content: str, limit: int = MESSAGE_CHUNK_LIMIT) -> list[str]:
    """Split a response at line and word boundaries without dropping text."""
    chunks: list[str] = []
    remaining = content
    while len(remaining) > limit:
        newline = remaining.rfind("\n", 0, limit + 1)
        if newline >= 0:
            split_at = newline + 1
        else:
            space = remaining.rfind(" ", 0, limit + 1)
            split_at = space if space > 0 else limit
        chunks.append(remaining[:split_at])
        remaining = remaining[split_at:]
    if remaining or not chunks:
        chunks.append(remaining)
    return chunks


async def send_public(
    interaction: discord.Interaction,
    content: str | None = None,
    *,
    embed: discord.Embed | None = None,
    view: discord.ui.View | None = None,
    language: str | None = None,
) -> None:
    language = language or await get_user_language(interaction.user.id)
    content_chunks: list[str] = []
    if content is not None:
        content = translate_message(content, language)
        if embed is None:
            content_chunks = split_message_text(content)
            embed = build_message_embed(content_chunks.pop(0))
            content = None
        elif len(content) > MESSAGE_CHUNK_LIMIT:
            content_chunks = split_message_text(content)
            content = content_chunks.pop(0)
    elif embed is None:
        embed = build_message_embed("\u200b")
    if embed is not None:
        embed = localize_embed(embed, language)
    message_options: dict[str, object] = {"ephemeral": False}
    if content is not None:
        message_options["content"] = content
    if embed is not None:
        message_options["embed"] = embed
    if view is not None:
        message_options["view"] = view
    if interaction.response.is_done():
        await interaction.followup.send(**message_options)
    else:
        await interaction.response.send_message(**message_options)
    for chunk in content_chunks:
        await interaction.followup.send(embed=build_message_embed(chunk))


async def safe_command(interaction: discord.Interaction, action) -> None:
    try:
        await action()
    except ValueError as error:
        logger.warning("Command failed: %s", error)
        await send_private(interaction, str(error) or "요청을 처리하지 못했습니다.")
    except asyncpg.PostgresError:
        logger.exception("Database command failed")
        await send_private(
            interaction,
            "데이터베이스 문제로 요청을 처리하지 못했습니다. 잠시 후 다시 시도해 주세요.",
        )
    except Exception:
        logger.exception("Unexpected command failure")
        await send_private(
            interaction, "요청 처리 중 오류가 발생했습니다. 관리자에게 문의하세요."
        )


intents = discord.Intents.none()
intents.guilds = True
intents.guild_messages = True
intents.voice_states = True
bot = BankBot()


@bot.event
async def on_ready() -> None:
    configured_guild_id = configured_discord_guild_id()
    configured_guild_visible = configured_guild_id in {
        guild.id for guild in bot.guilds
    }
    logger.info(
        "ROBELLANK bank bot connected as %s; joined_guilds=%s; configured_guild_visible=%s",
        bot.user,
        len(bot.guilds),
        configured_guild_visible,
    )
    await ensure_bp_schema()
    await register_active_go_stop_views()
    await reconcile_bp_voice_sessions()
    for guild in bot.guilds:
        await ensure_guild(str(guild.id))
    if not scheduled_tasks.is_running():
        scheduled_tasks.start()


@bot.event
async def on_guild_join(guild: discord.Guild) -> None:
    await ensure_guild(str(guild.id))


@bot.event
async def on_message(message: discord.Message) -> None:
    if (
        message.guild is None
        or message.author.bot
        or message.webhook_id is not None
    ):
        return
    try:
        async with pool.acquire() as conn:
            await credit_bp(
                conn,
                str(message.guild.id),
                str(message.author.id),
                BP_CHAT_REWARD,
            )
    except asyncpg.PostgresError:
        logger.exception(
            "Could not grant chat BP to user %s in guild %s",
            message.author.id,
            message.guild.id,
        )


@bot.event
async def on_voice_state_update(
    member: discord.Member,
    before: discord.VoiceState,
    after: discord.VoiceState,
) -> None:
    if member.bot or before.channel == after.channel:
        return
    now = datetime.now(UTC)
    guild_id = str(member.guild.id)
    user_id = str(member.id)
    async with pool.acquire() as conn:
        async with conn.transaction():
            if before.channel is None and after.channel is not None:
                await conn.execute(
                    """INSERT INTO bank_bp_voice_sessions
                         (guild_id,discord_user_id,voice_channel_id,started_at,last_rewarded_at)
                       VALUES ($1,$2,$3,$4,$4)
                       ON CONFLICT (guild_id,discord_user_id) DO UPDATE
                         SET voice_channel_id=EXCLUDED.voice_channel_id,
                             started_at=EXCLUDED.started_at,
                             last_rewarded_at=EXCLUDED.last_rewarded_at""",
                    guild_id,
                    user_id,
                    str(after.channel.id),
                    now,
                )
            elif before.channel is not None and after.channel is None:
                await settle_voice_session(conn, guild_id, user_id, now)
                await conn.execute(
                    "DELETE FROM bank_bp_voice_sessions WHERE guild_id=$1 AND discord_user_id=$2",
                    guild_id,
                    user_id,
                )
            else:
                await conn.execute(
                    """UPDATE bank_bp_voice_sessions SET voice_channel_id=$3
                        WHERE guild_id=$1 AND discord_user_id=$2""",
                    guild_id,
                    user_id,
                    str(after.channel.id),
                )


@bot.tree.command(name="register", description="은행 계좌를 개설합니다")
async def register(interaction: discord.Interaction) -> None:
    async def run():
        guild_id = require_guild(interaction)
        async with pool.acquire() as conn:
            async with conn.transaction():
                base = await base_currency(conn, guild_id)
                row = await conn.fetchrow(
                    """INSERT INTO bank_accounts (guild_id,discord_user_id)
                       VALUES ($1,$2)
                       ON CONFLICT (guild_id,discord_user_id) DO UPDATE SET discord_user_id=EXCLUDED.discord_user_id
                       RETURNING id""",
                    guild_id,
                    str(interaction.user.id),
                )
                await ensure_balance(conn, row["id"], base["id"])
        await sync_tier(guild_id, str(interaction.user.id), tier_for(interaction.user))
        await send_private(
            interaction,
            f"계좌가 준비되었습니다. 기본재화는 {base['name']}입니다. "
            "지갑 잔액은 0, 신용점수는 50점으로 시작합니다. "
            "게임 내 재화를 관리자가 인증한 뒤 지급합니다.",
        )

    await safe_command(interaction, run)


def trim_embed_text(value: object, max_length: int) -> str:
    text = str(value)
    if len(text) <= max_length:
        return text
    return text[: max_length - 1].rstrip() + "…"


def build_account_embed(
    target: discord.User | discord.Member,
    rows: list[asyncpg.Record],
    frozen: bool,
    language: str,
) -> discord.Embed:
    english = language == "en"
    embed = discord.Embed(
        title=(
            f"{target.display_name}'s Account"
            if english
            else f"{target.display_name} 계좌"
        ),
        color=BANK_GOLD,
    )
    embed.set_thumbnail(url=target.display_avatar.url)
    description_lines = []
    if frozen:
        description_lines.append(
            "This account is frozen." if english else "동결된 계좌입니다."
        )

    for row in rows[:24]:
        symbol = trim_embed_text(row["symbol"], 20)
        currency_name = trim_embed_text(row["name"], 100)
        label = f"{currency_name} · {symbol}"
        wallet_label = "Wallet" if english else "지갑"
        savings_label = "Savings" if english else "예금"
        embed.add_field(
            name=label,
            value=(
                f"**{wallet_label}**\n{fmt(row['wallet'] or 0)} {symbol}\n"
                "\n"
                f"**{savings_label}**\n{fmt(row['deposit'] or 0)} {symbol}"
            ),
            inline=False,
        )

    if not rows:
        description_lines.append(
            "No active currencies are configured."
            if english
            else "사용 가능한 재화가 없습니다."
        )
    elif len(rows) > 24:
        embed.add_field(
            name="More" if english else "추가 재화",
            value=(
                f"{len(rows) - 24} more currencies omitted."
                if english
                else f"재화 {len(rows) - 24}개를 생략했습니다."
            ),
            inline=False,
        )
    if description_lines:
        embed.description = "\n".join(description_lines)

    embed.set_footer(
        text=(
            "ROBELLANK BANK · PERSONAL ACCOUNT"
            if english
            else "ROBELLANK BANK · 개인 계좌"
        )
    )
    return embed


@bot.tree.command(name="balance", description="지갑·예금 잔액을 확인합니다")
@app_commands.describe(user="조회할 사용자 (생략하면 본인)")
async def balance(
    interaction: discord.Interaction, user: discord.User | None = None
) -> None:
    async def run():
        guild_id = require_guild(interaction)
        target = user or interaction.user
        async with pool.acquire() as conn:
            acct = await account(conn, guild_id, str(target.id), allow_frozen=True)
            rows = await conn.fetch(
                """SELECT c.name,c.symbol,b.wallet,b.deposit,c.is_base
                     FROM bank_currencies c LEFT JOIN bank_balances b
                       ON b.currency_id=c.id AND b.account_id=$2
                    WHERE c.guild_id=$1 AND c.active=true
                    ORDER BY c.is_base DESC,c.name""",
                guild_id,
                acct["id"],
            )
        language = await get_user_language(interaction.user.id)
        await send_public(
            interaction,
            embed=build_account_embed(target, rows, acct["frozen"], language),
            language=language,
        )

    await safe_command(interaction, run)


@bot.tree.command(name="transfer", description="다른 사용자에게 재화를 송금합니다")
async def transfer(
    interaction: discord.Interaction,
    user: discord.User,
    currency: str,
    amount: app_commands.Range[int, 1, 2147483647],
) -> None:
    async def run():
        guild_id = require_guild(interaction)
        sender_id, recipient_id = str(interaction.user.id), str(user.id)
        if sender_id == recipient_id:
            raise ValueError("본인에게 송금할 수 없습니다.")
        async with pool.acquire() as conn:
            async with conn.transaction():
                sender = await account(conn, guild_id, sender_id, lock=True)
                recipient = await account(conn, guild_id, recipient_id, lock=True)
                if recipient["frozen"]:
                    raise ValueError("동결된 계좌와는 송금할 수 없습니다.")
                currency_row = await get_currency(conn, guild_id, currency, lock=True)
                await ensure_balance(conn, sender["id"], currency_row["id"])
                await ensure_balance(conn, recipient["id"], currency_row["id"])
                rows = await conn.fetch(
                    """SELECT account_id,wallet FROM bank_balances
                       WHERE currency_id=$1 AND account_id=ANY($2::int[])
                       ORDER BY account_id FOR UPDATE""",
                    currency_row["id"],
                    sorted([sender["id"], recipient["id"]]),
                )
                sender_balance = next(
                    (row for row in rows if row["account_id"] == sender["id"]), None
                )
                if not sender_balance or int(sender_balance["wallet"]) < amount:
                    raise ValueError("지갑 잔액이 부족합니다.")
                await conn.execute(
                    "UPDATE bank_balances SET wallet=wallet-$1 WHERE account_id=$2 AND currency_id=$3",
                    amount,
                    sender["id"],
                    currency_row["id"],
                )
                await conn.execute(
                    "UPDATE bank_balances SET wallet=wallet+$1 WHERE account_id=$2 AND currency_id=$3",
                    amount,
                    recipient["id"],
                    currency_row["id"],
                )
                await record_transaction(
                    conn,
                    guild_id,
                    "transfer",
                    currency_row["id"],
                    amount,
                    actor_id=sender["id"],
                    target_id=recipient["id"],
                    description=f"{currency_row['name']} 송금",
                )
        await send_private(
            interaction,
            f"<@{user.id}>에게 {fmt(amount)} {currency_row['symbol']} 송금했습니다.",
        )

    await safe_command(interaction, run)


async def move_deposit(
    interaction: discord.Interaction, currency: str, amount: int, direction: str
) -> None:
    guild_id = require_guild(interaction)
    async with pool.acquire() as conn:
        async with conn.transaction():
            acct = await account(conn, guild_id, str(interaction.user.id), lock=True)
            currency_row = await get_currency(conn, guild_id, currency, lock=True)
            await ensure_balance(conn, acct["id"], currency_row["id"])
            row = await conn.fetchrow(
                "SELECT wallet,deposit FROM bank_balances WHERE account_id=$1 AND currency_id=$2 FOR UPDATE",
                acct["id"],
                currency_row["id"],
            )
            if direction == "deposit":
                if int(row["wallet"]) < amount:
                    raise ValueError("지갑 잔액이 부족합니다.")
                await conn.execute(
                    "UPDATE bank_balances SET wallet=wallet-$1,deposit=deposit+$1 WHERE account_id=$2 AND currency_id=$3",
                    amount,
                    acct["id"],
                    currency_row["id"],
                )
            else:
                if int(row["deposit"]) < amount:
                    raise ValueError("예금 잔액이 부족합니다.")
                await conn.execute(
                    "UPDATE bank_balances SET wallet=wallet+$1,deposit=deposit-$1 WHERE account_id=$2 AND currency_id=$3",
                    amount,
                    acct["id"],
                    currency_row["id"],
                )
            await record_transaction(
                conn,
                guild_id,
                direction,
                currency_row["id"],
                amount,
                actor_id=acct["id"],
                target_id=acct["id"],
                description="지갑에서 예금"
                if direction == "deposit"
                else "예금에서 지갑",
            )
    note = (
        "예금했습니다. 이자는 매일 한국 시간 자정에 반영됩니다."
        if direction == "deposit"
        else "예금에서 지갑으로 옮겼습니다."
    )
    await send_private(interaction, f"{fmt(amount)} {currency_row['symbol']}을 {note}")


@bot.tree.command(name="deposit", description="예금과 지갑 사이에서 재화를 이동합니다")
@app_commands.choices(
    direction=[
        app_commands.Choice(name="Deposit", value="deposit"),
        app_commands.Choice(name="Withdraw", value="withdraw"),
    ]
)
async def savings_move(
    interaction: discord.Interaction,
    direction: app_commands.Choice[str],
    currency: str,
    amount: app_commands.Range[int, 1, 2147483647],
) -> None:
    await safe_command(
        interaction,
        lambda: move_deposit(interaction, currency, amount, direction.value),
    )


@bot.tree.command(name="convert-bp", description="BP를 벨로 환전합니다")
async def convert_bp(
    interaction: discord.Interaction,
    bp_amount: app_commands.Range[int, 500, 2_147_483_647],
) -> None:
    async def run():
        if bp_amount % BP_BELL_EXCHANGE_RATE:
            raise ValueError("BP 환전은 500BP 단위로만 할 수 있습니다.")
        guild_id = require_guild(interaction)
        user_id = str(interaction.user.id)
        bell_amount = bp_amount // BP_BELL_EXCHANGE_RATE
        async with pool.acquire() as conn:
            async with conn.transaction():
                bp = await get_bp_account(conn, guild_id, user_id, lock=True)
                if int(bp["balance"]) < bp_amount:
                    raise ValueError("보유 BP가 환전 금액보다 적습니다.")
                acct = await account(conn, guild_id, user_id, lock=True)
                bell = await get_currency(conn, guild_id, BELL_CURRENCY_NAME, lock=True)
                if not is_bell_currency(bell):
                    raise ValueError("벨 재화를 찾을 수 없습니다.")
                await ensure_balance(conn, acct["id"], bell["id"])
                balance_row = await conn.fetchrow(
                    """SELECT wallet FROM bank_balances
                        WHERE account_id=$1 AND currency_id=$2 FOR UPDATE""",
                    acct["id"],
                    bell["id"],
                )
                await conn.execute(
                    """UPDATE bank_bp_accounts SET balance=balance-$3
                        WHERE guild_id=$1 AND discord_user_id=$2""",
                    guild_id,
                    user_id,
                    bp_amount,
                )
                await conn.execute(
                    """UPDATE bank_balances SET wallet=wallet+$1
                        WHERE account_id=$2 AND currency_id=$3""",
                    bell_amount,
                    acct["id"],
                    bell["id"],
                )
                await record_transaction(
                    conn,
                    guild_id,
                    "bp_convert",
                    bell["id"],
                    bell_amount,
                    actor_id=acct["id"],
                    target_id=acct["id"],
                    description="BP 환전",
                    metadata={"bp_spent": bp_amount},
                )
                bell_balance = int(balance_row["wallet"]) + bell_amount
        await send_bp_response(
            interaction,
            f"{fmt(bp_amount)} BP를 {fmt(bell_amount)}벨로 환전했습니다. "
            f"벨 지갑 잔액: {fmt(bell_balance)}벨",
            f"Converted {fmt(bp_amount)} BP into {fmt(bell_amount)} Bells. "
            f"Bell wallet balance: {fmt(bell_balance)}.",
        )

    await safe_command(interaction, run)


@bot.tree.command(name="exchange", description="재화를 기본 환율로 환전합니다")
async def exchange(
    interaction: discord.Interaction,
    from_currency: str,
    to: str,
    amount: app_commands.Range[int, 1, 2147483647],
) -> None:
    async def run():
        guild_id = require_guild(interaction)
        async with pool.acquire() as conn:
            async with conn.transaction():
                acct = await account(
                    conn, guild_id, str(interaction.user.id), lock=True
                )
                source = await get_currency(conn, guild_id, from_currency, lock=True)
                target = await get_currency(conn, guild_id, to, lock=True)
                if source["id"] == target["id"]:
                    raise ValueError("서로 다른 재화를 선택하세요.")
                await ensure_balance(conn, acct["id"], source["id"])
                await ensure_balance(conn, acct["id"], target["id"])
                balances = await conn.fetch(
                    """SELECT currency_id,wallet FROM bank_balances
                       WHERE account_id=$1 AND currency_id=ANY($2::int[])
                       ORDER BY currency_id FOR UPDATE""",
                    acct["id"],
                    sorted([source["id"], target["id"]]),
                )
                wallet = next(
                    row["wallet"]
                    for row in balances
                    if row["currency_id"] == source["id"]
                )
                if int(wallet) < amount:
                    raise ValueError("지갑 잔액이 부족합니다.")
                received = int(
                    (
                        Decimal(amount)
                        * Decimal(source["exchange_value"])
                        / Decimal(target["exchange_value"])
                    ).to_integral_value(rounding="ROUND_FLOOR")
                )
                if received < 1:
                    raise ValueError(
                        "환전 결과가 1 미만입니다. 더 큰 금액을 입력하세요."
                    )
                await conn.execute(
                    "UPDATE bank_balances SET wallet=wallet-$1 WHERE account_id=$2 AND currency_id=$3",
                    amount,
                    acct["id"],
                    source["id"],
                )
                await conn.execute(
                    "UPDATE bank_balances SET wallet=wallet+$1 WHERE account_id=$2 AND currency_id=$3",
                    received,
                    acct["id"],
                    target["id"],
                )
                await record_transaction(
                    conn,
                    guild_id,
                    "exchange",
                    source["id"],
                    amount,
                    actor_id=acct["id"],
                    target_id=acct["id"],
                    description=f"{source['name']} → {target['name']} {received}",
                    metadata={"received": received, "targetCurrencyId": target["id"]},
                )
        await send_private(
            interaction,
            f"{fmt(amount)} {source['symbol']} → {fmt(received)} "
            f"{target['symbol']} 환전했습니다. "
            "소수점 이하 결과는 버림 처리됩니다.",
        )

    await safe_command(interaction, run)


@bot.tree.command(name="leaderboard", description="재화별 잔액 순위를 확인합니다")
async def leaderboard(interaction: discord.Interaction, currency: str) -> None:
    async def run():
        guild_id = require_guild(interaction)
        async with pool.acquire() as conn:
            currency_row = await get_currency(conn, guild_id, currency)
            rows = await conn.fetch(
                """SELECT a.discord_user_id,COALESCE(b.wallet,0) wallet,
                          COALESCE(b.deposit,0) deposit,
                          COALESCE(b.wallet,0)+COALESCE(b.deposit,0) total
                     FROM bank_accounts a LEFT JOIN bank_balances b
                       ON b.account_id=a.id AND b.currency_id=$2
                    WHERE a.guild_id=$1 ORDER BY total DESC,a.discord_user_id LIMIT 10""",
                guild_id,
                currency_row["id"],
            )
        lines = [
            f"{idx}. <@{row['discord_user_id']}> · {fmt(row['total'])} {currency_row['symbol']}"
            for idx, row in enumerate(rows, 1)
        ]
        await send_private(
            interaction,
            f"**{currency_row['name']} 부자 순위**\n"
            + ("\n".join(lines) or "등록된 계좌가 없습니다."),
        )

    await safe_command(interaction, run)


@bot.tree.command(name="bp", description="BP 잔액과 레벨을 확인합니다")
async def bp_balance(interaction: discord.Interaction) -> None:
    async def run():
        guild_id = require_guild(interaction)
        async with pool.acquire() as conn:
            bp = await get_bp_account(
                conn, guild_id, str(interaction.user.id)
            )
            active_session = await conn.fetchrow(
                """SELECT cashout_amount,rounds,currency_code FROM bank_bp_go_stop_sessions
                    WHERE guild_id=$1 AND discord_user_id=$2 AND status='active'""",
                guild_id,
                str(interaction.user.id),
            )
        balance = int(bp["balance"])
        lifetime_earned = int(bp["lifetime_earned"])
        level = bp_level_for_lifetime_earned(lifetime_earned)
        next_level = level + 1
        next_level_total = bp_required_for_level(next_level)
        today = korea_date()
        async with pool.acquire() as conn:
            plays_today = await conn.fetchval(
                """SELECT plays FROM bank_bp_daily_gambles
                    WHERE guild_id=$1 AND discord_user_id=$2 AND activity_date=$3::date""",
                guild_id,
                str(interaction.user.id),
                today,
            )
        used_plays = int(plays_today or 0)
        language = await get_user_language(interaction.user.id)
        english = language == "en"
        embed = discord.Embed(
            title="BP account" if english else "BP 계정 현황",
            color=BANK_GOLD,
        )
        embed.add_field(
            name="Available balance" if english else "사용 가능 잔액",
            value=f"{fmt(balance)} BP",
            inline=False,
        )
        embed.add_field(
            name="Lifetime earned" if english else "누적 획득",
            value=f"{fmt(lifetime_earned)} BP",
            inline=False,
        )
        embed.add_field(
            name="Server level" if english else "서버 레벨",
            value=(
                f"Level {fmt(level)}\n{fmt(max(0, next_level_total - lifetime_earned))} BP to level {fmt(next_level)}"
                if english
                else f"현재 레벨 {fmt(level)}\n다음 레벨까지 {fmt(max(0, next_level_total - lifetime_earned))} BP"
            ),
            inline=False,
        )
        embed.add_field(
            name="Today's gambling" if english else "오늘 도박 이용",
            value=(
                f"{used_plays}/{GAMBLE_DAILY_LIMIT} starts"
                if english
                else f"{used_plays}/{GAMBLE_DAILY_LIMIT}회"
            ),
            inline=False,
        )
        embed.add_field(
            name="How to earn BP" if english else "BP 획득 방법",
            value=(
                "Chat message: +50 BP\nVoice: +100 BP per 3 minutes\nDaily attendance: +1,000 BP\nExchange: 500 BP = 1 Bell (10 Bell = 1 COIN)"
                if english
                else "채팅 메시지: +50 BP\n음성 채널: 3분마다 +100 BP\n일일 출석: +1,000 BP\n환전: 500 BP = 1벨 (10벨 = 1 COIN)"
            ),
            inline=False,
        )
        embed.add_field(
            name="Games (COIN)" if english else "도박 게임 안내 (COIN)",
            value=(
                "Uses COIN · up to 15 plays/day · max 5,000 COIN per game (5% payout fee)\n"
                "Lottery: 0×, 1.5×, or 2× payout\n"
                "Black/white: 50% chance, 2× payout\n"
                "GO-STOP: 49% per round; collect or risk the current payout\n"
                "RPS / Dice PVP: 2× win, 1× draw, 0× loss"
                if english
                else "모든 도박은 COIN 사용 · 일일 15회 · 회당 최대 5,000 COIN (지급액 5% 수수료 차감)\n"
                "복권: 0배·1.5배·2배\n"
                "흑백: 50% 확률로 2배\n"
                "GO-STOP: 라운드별 성공 49% · 현재 금액 받기 또는 계속 도전\n"
                "가위바위보 / 주사위 PVP: 승리 2배 · 무승부 1배 · 패배 0배"
            ),
            inline=False,
        )
        if active_session:
            active_unit = (
                "BP"
                if str(active_session.get("currency_code") or "coin") == "bp"
                else "COIN"
            )
            embed.add_field(
                name="Active GO-STOP" if english else "진행 중인 GO-STOP",
                value=(
                    f"Cash-out: {fmt(active_session['cashout_amount'])} {active_unit}\n"
                    f"Consecutive wins: {fmt(active_session['rounds'])}"
                    if english
                    else f"현재 받기: {fmt(active_session['cashout_amount'])} {active_unit}\n"
                    f"연속 성공: {fmt(active_session['rounds'])}회"
                ),
                inline=False,
            )
        await send_public(interaction, embed=embed, language=language)

    await safe_command(interaction, run)


@bot.tree.command(name="attendance", description="오늘의 BP 출석 보상을 받습니다")
async def bp_attendance(interaction: discord.Interaction) -> None:
    async def run():
        guild_id = require_guild(interaction)
        user_id = str(interaction.user.id)
        today = korea_date()
        async with pool.acquire() as conn:
            async with conn.transaction():
                bp = await get_bp_account(conn, guild_id, user_id, lock=True)
                if bp["last_attendance_date"] == today:
                    raise ValueError("오늘은 이미 출석 보상을 받았습니다.")
                await conn.execute(
                    """UPDATE bank_bp_accounts
                          SET balance=LEAST(balance+$3,$4),
                              lifetime_earned=LEAST(lifetime_earned+$3,$4),
                              last_attendance_date=$5::date
                        WHERE guild_id=$1 AND discord_user_id=$2""",
                    guild_id,
                    user_id,
                    BP_ATTENDANCE_REWARD,
                    BP_MAX_BALANCE,
                    today,
                )
                balance = min(
                    int(bp["balance"]) + BP_ATTENDANCE_REWARD, BP_MAX_BALANCE
                )
        await send_bp_response(
            interaction,
            f"출석 완료! {fmt(BP_ATTENDANCE_REWARD)} BP를 받았습니다. 잔액: {fmt(balance)} BP",
            f"Attendance claimed! You received {fmt(BP_ATTENDANCE_REWARD)} BP. Balance: {fmt(balance)} BP.",
        )

    await safe_command(interaction, run)


@bot.tree.command(name="lottery", description="COIN을 걸고 즉석복권을 합니다")
async def bp_lottery(
    interaction: discord.Interaction,
    wager: app_commands.Range[int, 1, GAMBLE_MAX_WAGER_COIN],
) -> None:
    async def run():
        guild_id = require_guild(interaction)
        validate_coin_wager(wager)
        balance, plays = await get_coin_gamble_status(
            guild_id, str(interaction.user.id)
        )
        if wager > balance:
            raise ValueError("보유 COIN이 베팅 금액보다 적습니다.")
        if plays >= GAMBLE_DAILY_LIMIT:
            raise ValueError("오늘의 도박 횟수 15회를 모두 사용했습니다.")
        language = await get_user_language(interaction.user.id)
        await send_public(
            interaction,
            embed=build_bp_instant_embed(
                "lottery", wager, balance, plays, language
            ),
            view=BPInstantGameView(
                "lottery", wager, interaction.user.id, language
            ),
            language=language,
        )

    await safe_command(interaction, run)


@bot.tree.command(name="black-white", description="흑백을 골라 COIN을 겁니다")
async def bp_black_white(
    interaction: discord.Interaction,
    wager: app_commands.Range[int, 1, GAMBLE_MAX_WAGER_COIN],
) -> None:
    async def run():
        guild_id = require_guild(interaction)
        validate_coin_wager(wager)
        balance, plays = await get_coin_gamble_status(
            guild_id, str(interaction.user.id)
        )
        if wager > balance:
            raise ValueError("보유 COIN이 베팅 금액보다 적습니다.")
        if plays >= GAMBLE_DAILY_LIMIT:
            raise ValueError("오늘의 도박 횟수 15회를 모두 사용했습니다.")
        language = await get_user_language(interaction.user.id)
        await send_public(
            interaction,
            embed=build_bp_instant_embed(
                "black-white", wager, balance, plays, language
            ),
            view=BPInstantGameView(
                "black-white", wager, interaction.user.id, language
            ),
            language=language,
        )

    await safe_command(interaction, run)


@bot.tree.command(name="go-stop", description="COIN을 걸고 연속 도전 게임을 합니다")
async def bp_go_stop(
    interaction: discord.Interaction,
    wager: app_commands.Range[int, 1, GAMBLE_MAX_WAGER_COIN],
) -> None:
    async def run():
        guild_id = require_guild(interaction)
        validate_coin_wager(wager)
        won = bp_go_stop_wins(secrets.randbelow(100))
        result = await start_go_stop(
            guild_id,
            str(interaction.user.id),
            wager,
            korea_date(),
            won,
        )
        language = await get_user_language(interaction.user.id)
        currency_label = (
            "BP" if str(result.get("currency_code", "coin")) == "bp" else "COIN"
        )
        if not result["wins"]:
            remaining = GAMBLE_DAILY_LIMIT - int(result["plays"])
            await send_public(
                interaction,
                embed=build_go_stop_embed(
                    language,
                    title="First round lost" if language == "en" else "첫 도전 실패",
                    description=(
                        f"The {fmt(wager)} COIN wager was lost · net result -{fmt(wager)} COIN."
                        if language == "en"
                        else f"베팅한 {fmt(wager)} COIN을 잃었습니다 · 순손익 -{fmt(wager)} COIN."
                    ),
                    wager=wager,
                    cashout=0,
                    rounds=0,
                    plays_remaining=remaining,
                    color=0xB94B54,
                    closed=True,
                    currency_label="COIN",
                ),
                language=language,
            )
            return

        session_id = str(result["id"])
        plays_remaining = GAMBLE_DAILY_LIMIT - int(result["plays"])
        view = GoStopView(
            session_id, interaction.user.id, language, plays_remaining
        )
        if session_id not in PERSISTENT_BP_VIEW_IDS:
            bot.add_view(view)
            PERSISTENT_BP_VIEW_IDS.add(session_id)
        if result["resume"]:
            await send_public(
                interaction,
                embed=build_go_stop_embed(
                    language,
                    title="Active GO-STOP" if language == "en" else "진행 중인 GO-STOP",
                    description=(
                        "Your newly entered wager was not used. Choose whether to continue or collect."
                        if language == "en"
                        else "이번에 입력한 베팅은 사용하지 않았습니다. 계속 도전하거나 현재 금액을 받을 수 있습니다."
                    ),
                    wager=int(result["wager"]),
                    cashout=int(result["cashout"]),
                    rounds=int(result["rounds"]),
                    plays_remaining=plays_remaining,
                    currency_label=currency_label,
                ),
                view=view,
                language=language,
            )
            return
        await send_public(
            interaction,
            embed=build_go_stop_embed(
                language,
                title="First round won" if language == "en" else "첫 도전 성공",
                description=(
                    "Continue to double the current cash-out, or collect 95% after a 5% fee."
                    if language == "en"
                    else "한 번 더 성공하면 현재 받을 금액이 두 배가 됩니다. 지금 받으면 5% 수수료를 제외하고 95%가 지급됩니다."
                ),
                wager=int(result["wager"]),
                cashout=int(result["cashout"]),
                rounds=int(result["rounds"]),
                plays_remaining=plays_remaining,
                color=0x3B9C69,
                currency_label=currency_label,
            ),
            view=view,
            language=language,
        )

    await safe_command(interaction, run)


@bot.tree.command(name="rps", description="상대방과 COIN을 걸고 가위바위보를 합니다")
async def bp_rps(
    interaction: discord.Interaction,
    opponent: discord.Member,
    wager: app_commands.Range[int, 1, GAMBLE_MAX_WAGER_COIN],
) -> None:
    async def run():
        guild_id = require_guild(interaction)
        if opponent.bot:
            raise ValueError("봇과는 대결할 수 없습니다.")
        await validate_pvp_challenge(
            guild_id, str(interaction.user.id), str(opponent.id), wager
        )
        language = await get_user_language(interaction.user.id)
        await send_public(
            interaction,
            embed=build_pvp_challenge_embed(
                "rps", interaction.user.id, opponent.id, wager, language
            ),
            view=RpsPvpView(
                guild_id, interaction.user.id, opponent.id, wager, language
            ),
            language=language,
        )

    await safe_command(interaction, run)


@bot.tree.command(name="dice", description="상대방과 COIN을 걸고 주사위 대결을 합니다")
async def bp_dice(
    interaction: discord.Interaction,
    opponent: discord.Member,
    wager: app_commands.Range[int, 1, GAMBLE_MAX_WAGER_COIN],
) -> None:
    async def run():
        guild_id = require_guild(interaction)
        if opponent.bot:
            raise ValueError("봇과는 대결할 수 없습니다.")
        await validate_pvp_challenge(
            guild_id, str(interaction.user.id), str(opponent.id), wager
        )
        language = await get_user_language(interaction.user.id)
        await send_public(
            interaction,
            embed=build_pvp_challenge_embed(
                "dice", interaction.user.id, opponent.id, wager, language
            ),
            view=DicePvpView(
                guild_id, interaction.user.id, opponent.id, wager, language
            ),
            language=language,
        )

    await safe_command(interaction, run)


def tier_requirement_text(tier_key: str, language: str) -> str:
    if tier_key == "bronze":
        return "기본" if language == "ko" else "Base tier"

    requirements = TIER_REQUIREMENTS[tier_key]
    if language == "en":
        parts = [
            f"Character Lv. {requirements['character_level']}+",
            f"Leaderboard Lv. {requirements['leaderboard_level']}+",
            f"Credit {requirements['credit_score']}+",
        ]
        if tier_key == "gold":
            parts.append(f"Account + all {len(BASIC_TIER_USAGE_KEYS)} basic commands")
        if tier_key == "platinum":
            parts.extend(
                [
                    f"{fmt(requirements['bell_savings'])} Bell savings",
                    f"{fmt(requirements['bank_transactions'])}+ completed transactions",
                ]
            )
        return ", ".join(parts)

    parts = [
        f"캐릭터 Lv.{requirements['character_level']}+",
        f"리더보드 Lv.{requirements['leaderboard_level']}+",
        f"신용 {requirements['credit_score']}점+",
    ]
    if tier_key == "gold":
        parts.append(f"계좌 개설, 기본 명령 {len(BASIC_TIER_USAGE_KEYS)}종 이용")
    if tier_key == "platinum":
        parts.extend(
            [
                f"벨 예금 {fmt(requirements['bell_savings'])}+",
                f"완료 거래 {fmt(requirements['bank_transactions'])}+건",
            ]
        )
    return ", ".join(parts)


def tier_benefit_text(
    tier_key: str, settings: dict[str, object], language: str
) -> str:
    platinum_bonus = fmt(settings["platinum_loan_bonus"])
    vip_rate = settings["vip_deposit_rate_bonus"]
    if language == "en":
        benefits = {
            "bronze": "Deposits and withdrawals, no loans",
            "silver": "Bronze benefits, item/material collateral loans",
            "gold": (
                "Silver benefits, credit loans at 2,500 Bells per score point"
                ", loan extensions"
            ),
            "platinum": (
                f"Gold benefits, {platinum_bonus} Bell credit-limit bonus"
                ", bank requests (30% service fee)"
            ),
            "ace": (
                "Platinum benefits, 0.5 percentage-point lower loan interest"
                ", request fee reduced by 5 points"
            ),
            "vip": (
                f"Ace benefits, {vip_rate}%p deposit interest "
                "(0.2%p base), VIP lounge"
            ),
        }
    else:
        benefits = {
            "bronze": "입금, 출금 가능, 대출 불가",
            "silver": "브론즈 혜택, 아이템, 재료 담보 대출",
            "gold": (
                "실버 혜택, 신용점수 1점당 2,500벨 신용 대출, 대출 기간 연장"
            ),
            "platinum": (
                f"골드 혜택, 신용대출 한도 {platinum_bonus}벨 추가"
                ", 은행 의뢰(수수료 30%)"
            ),
            "ace": (
                "플래티넘 혜택, 대출 이자 0.5%p 인하, 의뢰 수수료 5%p 감소"
            ),
            "vip": (
                f"에이스 혜택, 예금 이자 {vip_rate}%p 추가(기본 0.2%)"
                ", VIP 라운지"
            ),
        }
    return benefits[tier_key]


def build_tier_overview_embed(
    *,
    tier_key: str,
    credit_score: int,
    credit_limit: int,
    loan_used: int,
    stored: int,
    storage_limit: int,
    settings: dict[str, object],
    language: str,
) -> discord.Embed:
    language = "en" if language == "en" else "ko"
    english = language == "en"
    ordered_tiers = sorted(TIER_ORDER, key=TIER_ORDER.__getitem__)
    tier_name = tier_display_name(tier_key, language)
    title = "ROBELLANK BANK TIER" if english else "ROBELLANK 은행 등급"
    current_benefit = tier_benefit_text(tier_key, settings, language)
    if tier_at_least(tier_key, "gold"):
        available_credit = (
            f"{fmt(max(0, credit_limit - loan_used))} B"
            if english
            else f"{fmt(max(0, credit_limit - loan_used))}벨"
        )
    else:
        available_credit = (
            "Available from Gold tier" if english else "골드 등급부터 신청 가능"
        )
    storage_text = (
        f"{fmt(stored)}/{fmt(storage_limit)} items"
        if english
        else f"{fmt(stored)}/{fmt(storage_limit)}개"
    )
    description = (
        f"**Tier:** {tier_name}\n"
        f"**Tier benefits:** {current_benefit}\n"
        f"**Credit score:** {credit_score} points\n"
        f"**Available credit loan:** {available_credit}\n"
        f"**Storage:** {storage_text}"
        if english
        else f"**등급:** {tier_name}\n"
        f"**등급 혜택:** {current_benefit}\n"
        f"**신용 점수:** {credit_score}점\n"
        f"**가능한 신용 대출:** {available_credit}\n"
        f"**보관함:** {storage_text}"
    )
    embed = discord.Embed(
        title=title,
        description=description,
        color=TIER_COLORS[tier_key],
    )
    embed.add_field(
        name="Tier requirements & benefits" if english else "티어 조건 / 혜택",
        value=(
            "Requirements and benefits for each role tier."
            if english
            else "각 등급의 획득 조건과 혜택을 확인하세요."
        ),
        inline=False,
    )
    current_suffix = ", CURRENT" if english else ", 현재 등급"
    for key in ordered_tiers:
        display_name = tier_display_name(key, language)
        if key == tier_key:
            display_name += current_suffix
        embed.add_field(
            name=display_name,
            value=(
                f"**Requirements:** {tier_requirement_text(key, language)}\n"
                f"**Benefits:** {tier_benefit_text(key, settings, language)}"
                if english
                else f"**조건** {tier_requirement_text(key, language)}\n"
                f"**혜택** {tier_benefit_text(key, settings, language)}"
            ),
            inline=True,
        )
    embed.set_footer(
        text=(
            "Tier benefits use staff-assigned Discord roles."
            if english
            else "등급 혜택은 운영진이 부여한 Discord 역할을 기준으로 적용됩니다."
        )
    )
    return embed


@bot.tree.command(name="tier", description="내 등급, 신용점수, 은행 혜택을 확인합니다")
async def tier(interaction: discord.Interaction) -> None:
    async def run():
        guild_id = require_guild(interaction)
        language = await get_user_language(interaction.user.id)
        tier_key = tier_for(interaction.user)
        async with pool.acquire() as conn:
            acct = await account(
                conn, guild_id, str(interaction.user.id), allow_frozen=True
            )
            await conn.execute(
                "UPDATE bank_accounts SET tier_key=$1 WHERE id=$2", tier_key, acct["id"]
            )
            await conn.execute(
                "INSERT INTO bank_tier_settings (guild_id) VALUES ($1) ON CONFLICT DO NOTHING",
                guild_id,
            )
            settings = await conn.fetchrow(
                """SELECT platinum_loan_bonus,vip_deposit_rate_bonus,
                          loan_term_days,loan_extension_days,loan_extension_limit
                     FROM bank_tier_settings WHERE guild_id=$1""",
                guild_id,
            )
            currency_row = await get_currency(conn, guild_id, BELL_CURRENCY_NAME)
            exposure = await conn.fetchval(
                """SELECT COALESCE(SUM(CASE WHEN status='approved' THEN amount_due ELSE principal END),0)
                     FROM bank_loans WHERE guild_id=$1 AND account_id=$2 AND currency_id=$3
                       AND loan_type='credit' AND status IN ('pending','approved')""",
                guild_id,
                acct["id"],
                currency_row["id"],
            )
            credit_limit = credit_loan_limit(
                acct["credit_score"],
                int(settings["platinum_loan_bonus"])
                if tier_at_least(tier_key, "platinum")
                else 0,
            )
            storage_limit = await conn.fetchval(
                f"SELECT {tier_key}_storage_limit FROM bank_tier_settings WHERE guild_id=$1",
                guild_id,
            )
            stored = await conn.fetchval(
                "SELECT COALESCE(SUM(quantity),0) FROM bank_vault_items WHERE account_id=$1",
                acct["id"],
            )
        embed = build_tier_overview_embed(
            tier_key=tier_key,
            credit_score=int(acct["credit_score"]),
            credit_limit=int(credit_limit),
            loan_used=int(exposure),
            stored=int(stored),
            storage_limit=int(storage_limit),
            settings=dict(settings),
            language=language,
        )
        await send_public(interaction, embed=embed, language=language)

    await safe_command(interaction, run)


@bot.tree.command(
    name="level-request",
    description="캐릭터 레벨 확인을 관리자에게 요청합니다",
)
@app_commands.describe(
    level="확인받을 캐릭터 레벨",
    evidence="관리자가 확인할 수 있는 근거나 메모",
)
async def request_character_level(
    interaction: discord.Interaction,
    level: app_commands.Range[int, 0, 10000],
    evidence: str = "",
) -> None:
    async def run():
        if interaction.user.bot:
            raise ValueError("봇 계정은 레벨을 신청할 수 없습니다.")
        guild_id = require_guild(interaction)
        normalized_evidence = " ".join(evidence.split())
        if len(normalized_evidence) > 1000:
            raise ValueError("레벨 신청 근거는 1,000자 이내로 입력하세요.")
        async with pool.acquire() as conn:
            request = await conn.fetchrow(
                """INSERT INTO bank_tier_level_requests
                     (guild_id,discord_user_id,requested_level,evidence)
                   VALUES ($1,$2,$3,$4)
                   ON CONFLICT DO NOTHING
                   RETURNING id""",
                guild_id,
                str(interaction.user.id),
                level,
                normalized_evidence,
            )
        if not request:
            raise ValueError("이미 처리 대기 중인 캐릭터 레벨 신청이 있습니다.")
        await send_private(
            interaction,
            f"캐릭터 레벨 신청 #{request['id']}을 접수했습니다. "
            f"신청 레벨 {fmt(level)}. 관리자가 확인한 뒤 지정합니다.",
        )

    await safe_command(interaction, run)


@bot.tree.command(
    name="level-request-status",
    description="내 캐릭터 레벨 신청 상태를 확인합니다",
)
async def character_level_request_status(
    interaction: discord.Interaction,
) -> None:
    async def run():
        guild_id = require_guild(interaction)
        async with pool.acquire() as conn:
            request = await conn.fetchrow(
                """SELECT id,requested_level,status,assigned_level,review_note
                     FROM bank_tier_level_requests
                    WHERE guild_id=$1 AND discord_user_id=$2
                    ORDER BY created_at DESC,id DESC LIMIT 1""",
                guild_id,
                str(interaction.user.id),
            )
        if not request:
            await send_private(interaction, "캐릭터 레벨 신청 내역이 없습니다.")
            return
        status_label = {
            "pending": "대기 중",
            "approved": "승인",
            "declined": "거절",
        }[request["status"]]
        message = (
            f"캐릭터 레벨 신청 #{request['id']} · "
            f"신청 레벨 {fmt(request['requested_level'])} · 상태 {status_label}"
        )
        if request["assigned_level"] is not None:
            message += f" · 지정 레벨 {fmt(request['assigned_level'])}"
        if request["review_note"]:
            message += f" · 메모: {request['review_note']}"
        await send_private(interaction, message)

    await safe_command(interaction, run)


@bot.tree.command(name="lounge", description="VIP 전용 라운지 채널을 엽니다")
async def vip_lounge(interaction: discord.Interaction) -> None:
    async def run():
        guild_id = require_guild(interaction)
        if not tier_at_least(tier_for(interaction.user), "vip"):
            raise ValueError("VIP 등급 이상만 라운지를 이용할 수 있습니다.")
        async with pool.acquire() as conn:
            channel_id = await conn.fetchval(
                "SELECT vip_lounge_channel_id FROM bank_tier_settings WHERE guild_id=$1",
                guild_id,
            )
        if not channel_id:
            raise ValueError("VIP 라운지 채널이 아직 설정되지 않았습니다.")
        channel = interaction.guild.get_channel(int(channel_id))
        if channel is None:
            try:
                channel = await bot.fetch_channel(int(channel_id))
            except discord.HTTPException:
                raise ValueError("설정된 VIP 라운지 채널을 찾을 수 없습니다.") from None
        await send_private(
            interaction,
            f"VIP 라운지: {channel.mention}",
        )

    await safe_command(interaction, run)


@bot.tree.command(
    name="guild-gold",
    description="동맹 길드장: 골드 미만 사용자 2명을 골드로 승급합니다",
)
@app_commands.describe(user_one="첫 번째 승급 대상", user_two="두 번째 승급 대상")
async def guild_leader_gold(
    interaction: discord.Interaction,
    user_one: discord.Member,
    user_two: discord.Member,
) -> None:
    async def run():
        guild_id = require_guild(interaction)
        if not isinstance(interaction.user, discord.Member) or not is_ally_guild_master(
            interaction.user
        ):
            raise ValueError(
                "이 명령어는 서버 소유자 또는 [ally-guild master] 역할만 사용할 수 있습니다."
            )
        targets = (user_one, user_two)
        if user_one.id == user_two.id:
            raise ValueError("서로 다른 사용자 2명을 선택하세요.")
        if any(target.bot for target in targets):
            raise ValueError("봇 계정은 승급할 수 없습니다.")
        if any(tier_at_least(tier_for(target), "gold") for target in targets):
            raise ValueError("골드 미만인 사용자만 이 명령어로 승급할 수 있습니다.")
        async with pool.acquire() as conn:
            async with conn.transaction():
                await conn.fetchval(
                    "SELECT pg_advisory_xact_lock(hashtext($1),hashtext($2))",
                    guild_id,
                    "robellank-bankbot:guild-leader-gold-grants",
                )
                used = await conn.fetchval(
                    "SELECT COUNT(*) FROM bank_guild_leader_gold_grants WHERE guild_id=$1",
                    guild_id,
                )
                if int(used) + 2 > 2:
                    raise ValueError(
                        "이 길드의 길드장 골드 승급 2회를 모두 사용했습니다."
                    )
                for target in targets:
                    already_granted = await conn.fetchval(
                        """SELECT 1 FROM bank_guild_leader_gold_grants
                            WHERE guild_id=$1 AND discord_user_id=$2""",
                        guild_id,
                        str(target.id),
                    )
                    if already_granted:
                        raise ValueError("이미 길드장 승급을 받은 사용자입니다.")
                    await conn.execute(
                        """INSERT INTO bank_guild_leader_gold_grants
                             (guild_id,discord_user_id,granted_by)
                           VALUES ($1,$2,$3)""",
                        guild_id,
                        str(target.id),
                        str(interaction.user.id),
                    )

        await send_private(
            interaction,
            f"<@{user_one.id}> 및 <@{user_two.id}>을(를) 길드장 골드 지정 대상자로 기록했습니다. "
            "운영진이 골드 역할을 직접 부여하면 혜택이 적용됩니다. 2/2회를 사용했습니다.",
        )

    await safe_command(interaction, run)


stock_group = app_commands.Group(name="stock", description="길드 가상주식 조회·주문")


async def list_stocks(guild_id: str) -> list[asyncpg.Record]:
    async with pool.acquire() as conn:
        return await conn.fetch(
            """SELECT s.name,s.description,s.current_price,s.total_shares,
                      s.current_price::numeric*s.total_shares market_cap,e.change_percent
                 FROM bank_stocks s LEFT JOIN LATERAL (
                   SELECT change_percent FROM bank_stock_evaluations
                    WHERE stock_id=s.id AND status='published'
                    ORDER BY evaluation_date DESC LIMIT 1
                 ) e ON true
                WHERE s.guild_id=$1 AND s.listed=true
                ORDER BY lower(s.name),s.name""",
            guild_id,
        )


def table_embed(rows: list[asyncpg.Record], page: int) -> discord.Embed:
    page_size = 12
    start = page * page_size
    selected = rows[start : start + page_size]
    columns = [
        ("번호", [str(start + index + 1) for index in range(len(selected))], True),
        ("종목 이름", [row["name"] for row in selected], False),
        ("기준가", [fmt(row["current_price"]) for row in selected], True),
        (
            "일간 변동",
            [
                "평가 전"
                if row["change_percent"] is None
                else f"{signed(row['change_percent'])}%"
                for row in selected
            ],
            True,
        ),
        ("유통량", [f"{fmt(row['total_shares'])}주" for row in selected], True),
        ("시가총액", [fmt(row["market_cap"]) for row in selected], True),
    ]

    def width(text: str) -> int:
        return sum(
            2 if unicodedata.east_asian_width(char) in "WF" else 1 for char in text
        )

    widths = [
        max(width(header), *(width(value) for value in values))
        for header, values, _ in columns
    ]

    def cell(text: str, col: int, right: bool) -> str:
        space = " " * (widths[col] - width(text))
        return space + text if right else text + space

    lines = [
        "  ".join(
            cell(header, idx, right) for idx, (header, _, right) in enumerate(columns)
        ),
    ]
    for row in range(len(selected)):
        lines.append(
            "  ".join(
                cell(values[row], idx, right)
                for idx, (_, values, right) in enumerate(columns)
            )
        )
    page_count = (len(rows) + page_size - 1) // page_size
    embed = discord.Embed(
        title=f"전체 주식 시세표 · {page + 1}/{page_count}",
        description="```text\n"
        + "\n".join(lines)
        + "\n```\n"
        + "기준가와 시가총액은 참고값입니다. 체결가는 주문 결과에 따라 달라집니다.",
        color=BANK_GOLD,
    )
    embed.set_footer(text=f"상장 종목 {len(rows)}개 · 이름순 정렬")
    return embed


@stock_group.command(name="list", description="상장 종목 목록")
async def stock_list(interaction: discord.Interaction) -> None:
    async def run():
        rows = await list_stocks(require_guild(interaction))
        if not rows:
            await send_private(interaction, "상장 종목이 없습니다.")
            return
        embed = discord.Embed(
            title="길드 가상주식",
            description=(
                "기준가는 참고값이며, 체결가는 주문 결과에 따라 달라집니다."
            ),
            color=BANK_GOLD,
        )
        for stock in rows[:24]:
            change = (
                "평가 전"
                if stock["change_percent"] is None
                else f"{signed(stock['change_percent'])}%"
            )
            embed.add_field(
                name=stock["name"],
                value=(
                    f"기준가 **{fmt(stock['current_price'])}** · 변동 {change}\n"
                    f"유통 {fmt(stock['total_shares'])}주 · "
                    f"시가총액 {fmt(stock['market_cap'])}"
                ),
                inline=False,
            )
        embed.set_footer(
            text=(
                f"총 {len(rows)}종목 · 상세 조회는 /market에서 선택"
                if len(rows) <= 24
                else f"총 {len(rows)}종목 · 목록에는 이름순 24종목 표시"
            )
        )
        await send_public(interaction, embed=embed)

    await safe_command(interaction, run)


@stock_group.command(name="table", description="상장된 모든 종목을 표로 확인합니다")
async def stock_table(interaction: discord.Interaction) -> None:
    async def run():
        rows = await list_stocks(require_guild(interaction))
        if not rows:
            await send_private(interaction, "상장 종목이 없습니다.")
            return
        pages = (len(rows) + 11) // 12
        for page in range(pages):
            if page == 0:
                await send_public(interaction, embed=table_embed(rows, page))
            else:
                await interaction.followup.send(
                    embed=localize_embed(
                        table_embed(rows, page),
                        await get_user_language(interaction.user.id),
                    ),
                    ephemeral=False,
                )

    await safe_command(interaction, run)


@stock_group.command(
    name="quote", description="종목 소개·시세·호가·평가를 확인합니다"
)
async def stock_quote(interaction: discord.Interaction, stock: str) -> None:
    async def run():
        guild_id = require_guild(interaction)
        async with pool.acquire() as conn:
            row = await conn.fetchrow(
                """SELECT id,name,description,current_price,total_shares,
                          current_price::numeric*total_shares market_cap
                     FROM bank_stocks
                    WHERE guild_id=$1
                      AND lower(trim(name))=lower(trim($2))
                      AND listed=true""",
                guild_id,
                stock,
            )
            if not row:
                raise ValueError(f"종목 이름 '{stock}'을(를) 찾을 수 없습니다.")
            evaluation = await conn.fetchrow(
                """SELECT evaluation_date,content_score,activity_score,membership_score,
                          events_score,growth_score,influence_score,opinion_score,
                          base_score,random_score,final_score,eligible_guild_count,
                          consensus_guild_count,change_percent,
                          old_price,new_price,evidence,created_by
                     FROM bank_stock_evaluations WHERE stock_id=$1 AND status='published'
                    ORDER BY evaluation_date DESC LIMIT 1""",
                row["id"],
            )
            book = await conn.fetchrow(
                """SELECT
                   (SELECT limit_price
                      FROM bank_stock_orders
                     WHERE stock_id=$1 AND side='buy'
                       AND status IN ('open','partial')
                     ORDER BY limit_price DESC,created_at,id LIMIT 1) best_bid,
                   (SELECT COALESCE(SUM(remaining),0)
                      FROM bank_stock_orders
                     WHERE stock_id=$1 AND side='buy'
                       AND status IN ('open','partial')) bid_shares,
                   (SELECT limit_price
                      FROM bank_stock_orders
                     WHERE stock_id=$1 AND side='sell'
                       AND status IN ('open','partial')
                     ORDER BY limit_price,created_at,id LIMIT 1) best_ask,
                   (SELECT COALESCE(SUM(remaining),0)
                      FROM bank_stock_orders
                     WHERE stock_id=$1 AND side='sell'
                       AND status IN ('open','partial')) ask_shares""",
                row["id"],
            )
            trades = await conn.fetch(
                """SELECT shares,execution_price,created_at FROM bank_stock_trades
                    WHERE stock_id=$1 ORDER BY created_at DESC,id DESC LIMIT 3""",
                row["id"],
            )
        if evaluation:
            if is_unscored_market_evaluation(evaluation):
                eval_text = (
                    f"{evaluation['evaluation_date']} · 미평가 · "
                    f"무작위 변동 {signed(evaluation['change_percent'])}%\n"
                    f"{fmt(evaluation['old_price'])} → {fmt(evaluation['new_price'])}"
                )
            else:
                eval_text = (
                    f"{evaluation['evaluation_date']} · 기본 {signed(evaluation['base_score'])}점 "
                    f"(길드 합의 {evaluation['consensus_guild_count']}/{evaluation['eligible_guild_count']}) + "
                    f"무작위 {signed(evaluation['random_score'])}점 = **{signed(evaluation['final_score'])}점**\n"
                    f"콘텐츠 {signed(evaluation['content_score'])}/6 · "
                    f"활동 {signed(evaluation['activity_score'])}/6 · "
                    f"인원 {signed(evaluation['membership_score'])}/5\n"
                    f"사건 {signed(evaluation['events_score'])}/8 · "
                    f"성장 {signed(evaluation['growth_score'])}/5 · "
                    f"영향력 {signed(evaluation['influence_score'])}/5 · "
                    f"여론 {signed(evaluation['opinion_score'])}/5\n"
                    f"가격 {fmt(evaluation['old_price'])} → {fmt(evaluation['new_price'])} "
                    f"({signed(evaluation['change_percent'])}%)"
                )
        else:
            eval_text = "아직 공개된 평가가 없습니다."
        embed = discord.Embed(
            title=row["name"],
            description=row["description"] or "소개가 등록되지 않았습니다.",
            color=BANK_GOLD,
        )
        embed.add_field(
            name="기준가",
            value=f"{fmt(row['current_price'])} COIN"
            + (f" · {signed(evaluation['change_percent'])}%" if evaluation else ""),
            inline=True,
        )
        embed.add_field(
            name="유통량",
            value=f"{fmt(row['total_shares'])}주 · 시가총액 {fmt(row['market_cap'])}",
            inline=True,
        )
        embed.add_field(
            name="호가",
            value=(
                f"매수 {fmt(book['best_bid']) if book['best_bid'] is not None else '없음'}"
                f" · {fmt(book['bid_shares'])}주\n"
                f"매도 {fmt(book['best_ask']) if book['best_ask'] is not None else '없음'}"
                f" · {fmt(book['ask_shares'])}주"
            ),
            inline=False,
        )
        embed.add_field(name="최근 평가", value=eval_text, inline=False)
        if evaluation:
            embed.add_field(
                name="평가 근거", value=evaluation["evidence"], inline=False
            )
        embed.add_field(
            name="최근 체결",
            value="\n".join(
                f"<t:{int(trade['created_at'].timestamp())}:R> · "
                f"{fmt(trade['shares'])}주 × {fmt(trade['execution_price'])}"
                for trade in trades
            )
            or "아직 체결된 거래가 없습니다.",
            inline=False,
        )
        await send_public(interaction, embed=embed)

    await safe_command(interaction, run)


bot.tree.add_command(stock_group)


async def find_stock(
    conn: asyncpg.Connection, guild_id: str, stock_name: str, *, lock: bool = False
) -> asyncpg.Record:
    row = await conn.fetchrow(
        f"""SELECT id,name,description,current_price,total_shares,
                   current_price::numeric*total_shares market_cap,listed
              FROM bank_stocks
             WHERE guild_id=$1 AND lower(trim(name))=lower(trim($2))
             LIMIT 1{" FOR UPDATE" if lock else ""}""",
        guild_id,
        stock_name,
    )
    if not row:
        raise ValueError(f"종목 이름 '{stock_name}'을(를) 찾을 수 없습니다.")
    if not row["listed"]:
        raise ValueError("상장 폐지된 종목입니다.")
    return row


async def load_guild_score_summary(
    conn: asyncpg.Connection,
    guild_id: str,
    target_stock_id: int,
    evaluation_date: str,
) -> dict[str, int]:
    officers = await conn.fetch(
        """SELECT s.id voter_stock_id,o.discord_user_id
             FROM bank_stocks s
             JOIN bank_stock_officers o ON o.stock_id=s.id
            WHERE s.guild_id=$1 AND s.listed=true AND s.id<>$2
            ORDER BY s.id,o.discord_user_id""",
        guild_id,
        target_stock_id,
    )
    eligible_members: dict[int, set[str]] = {}
    for row in officers:
        eligible_members.setdefault(int(row["voter_stock_id"]), set()).add(
            str(row["discord_user_id"])
        )
    votes = await conn.fetch(
        """SELECT voter_stock_id,discord_user_id,score
             FROM bank_stock_guild_score_votes
            WHERE guild_id=$1 AND target_stock_id=$2 AND evaluation_date=$3""",
        guild_id,
        target_stock_id,
        evaluation_date,
    )
    submitted: dict[int, dict[str, int]] = {}
    for vote in votes:
        submitted.setdefault(int(vote["voter_stock_id"]), {})[
            str(vote["discord_user_id"])
        ] = int(vote["score"])
    consensus_scores = []
    for voter_stock_id, members in eligible_members.items():
        member_scores = submitted.get(voter_stock_id, {})
        if set(member_scores) != members:
            continue
        scores = set(member_scores.values())
        if len(scores) == 1:
            consensus_scores.append(scores.pop())
    eligible_count = len(eligible_members)
    return {
        "base_score": calculate_guild_consensus_score(
            consensus_scores, eligible_count
        ),
        "eligible_guild_count": eligible_count,
        "consensus_guild_count": len(consensus_scores),
    }


async def place_order(
    guild_id: str,
    user_id: str,
    stock_name: str,
    side: str,
    quantity: int,
    limit_price: int,
    *,
    manager_user_ids: list[str] | tuple[str, ...] | set[str] | None = None,
) -> dict:
    now = datetime.now(ZoneInfo("Asia/Seoul"))
    if 1230 <= now.hour * 60 + now.minute < 1260:
        raise ValueError("20:30~21:00 시세 산정 시간에는 주문할 수 없습니다.")
    async with pool.acquire() as conn:
        async with conn.transaction():
            coin = await coin_currency(conn, guild_id, lock=True)
            acct = await account(conn, guild_id, user_id, lock=True)
            stock = await find_stock(conn, guild_id, stock_name, lock=True)
            if side == "buy":
                cost = quantity * limit_price
                if cost > 9_007_199_254_740_991:
                    raise ValueError("주문 금액이 너무 큽니다.")
                await ensure_balance(conn, acct["id"], coin["id"])
                balance_row = await conn.fetchrow(
                    "SELECT wallet FROM bank_balances WHERE account_id=$1 AND currency_id=$2 FOR UPDATE",
                    acct["id"],
                    coin["id"],
                )
                if int(balance_row["wallet"]) < cost:
                    raise ValueError("주문 금액을 지갑에서 확보할 수 없습니다.")
                await conn.execute(
                    "UPDATE bank_balances SET wallet=wallet-$1 WHERE account_id=$2 AND currency_id=$3",
                    cost,
                    acct["id"],
                    coin["id"],
                )
            else:
                holding = (
                    await conn.fetchval(
                        "SELECT shares FROM bank_stock_holdings WHERE stock_id=$1 AND account_id=$2",
                        stock["id"],
                        acct["id"],
                    )
                    or 0
                )
                reserved = await conn.fetchval(
                    """SELECT COALESCE(SUM(remaining),0) FROM bank_stock_orders
                        WHERE stock_id=$1 AND account_id=$2 AND side='sell' AND status IN ('open','partial')""",
                    stock["id"],
                    acct["id"],
                )
                if int(holding) - int(reserved) < quantity:
                    raise ValueError("매도 가능한 보유 주식 수가 부족합니다.")

            created = await conn.fetchrow(
                """INSERT INTO bank_stock_orders
                     (guild_id,stock_id,account_id,side,limit_price,quantity,remaining)
                   VALUES ($1,$2,$3,$4,$5,$6,$6) RETURNING id""",
                guild_id,
                stock["id"],
                acct["id"],
                side,
                limit_price,
                quantity,
            )
            remaining = quantity
            opposite = "sell" if side == "buy" else "buy"
            matches = await conn.fetch(
                """SELECT id,account_id,limit_price,remaining
                     FROM bank_stock_orders
                    WHERE stock_id=$1 AND side=$2 AND status IN ('open','partial')
                      AND account_id<>$3
                      AND (($4='buy' AND limit_price<=$5) OR ($4='sell' AND limit_price>=$5))
                    ORDER BY CASE WHEN $4='buy' THEN limit_price END ASC,
                             CASE WHEN $4='sell' THEN limit_price END DESC,
                             created_at,id
                    FOR UPDATE""",
                stock["id"],
                opposite,
                acct["id"],
                side,
                limit_price,
            )
            for resting in matches:
                if remaining <= 0:
                    break
                fill = min(remaining, int(resting["remaining"]))
                execution_price = int(resting["limit_price"])
                gross = fill * execution_price
                fee = calculate_stock_sell_fee(gross)
                buyer_id = acct["id"] if side == "buy" else resting["account_id"]
                seller_id = acct["id"] if side == "sell" else resting["account_id"]
                if side == "buy" and limit_price > execution_price:
                    await conn.execute(
                        "UPDATE bank_balances SET wallet=wallet+$1 WHERE account_id=$2 AND currency_id=$3",
                        fill * (limit_price - execution_price),
                        acct["id"],
                        coin["id"],
                    )
                await conn.execute(
                    """INSERT INTO bank_balances (account_id,currency_id,wallet)
                       VALUES ($1,$2,$3)
                       ON CONFLICT (account_id,currency_id)
                       DO UPDATE SET wallet=bank_balances.wallet+EXCLUDED.wallet""",
                    seller_id,
                    coin["id"],
                    gross - fee,
                )
                await conn.execute(
                    """INSERT INTO bank_stock_holdings (stock_id,account_id,shares)
                       VALUES ($1,$2,$3)
                       ON CONFLICT (stock_id,account_id)
                       DO UPDATE SET shares=bank_stock_holdings.shares+EXCLUDED.shares""",
                    stock["id"],
                    buyer_id,
                    fill,
                )
                await conn.execute(
                    "UPDATE bank_stock_holdings SET shares=shares-$1 WHERE stock_id=$2 AND account_id=$3",
                    fill,
                    stock["id"],
                    seller_id,
                )
                await conn.execute(
                    """UPDATE bank_stock_orders
                          SET remaining=remaining-$1,
                              status=CASE WHEN remaining-$1=0 THEN 'filled' ELSE 'partial' END
                        WHERE id=$2""",
                    fill,
                    resting["id"],
                )
                await conn.execute(
                    """INSERT INTO bank_stock_trades
                         (guild_id,stock_id,buyer_account_id,seller_account_id,currency_id,
                          shares,execution_price,gross_amount,fee)
                       VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9)""",
                    guild_id,
                    stock["id"],
                    buyer_id,
                    seller_id,
                    coin["id"],
                    fill,
                    execution_price,
                    gross,
                    fee,
                )
                await record_transaction(
                    conn,
                    guild_id,
                    "stock_buy",
                    coin["id"],
                    gross,
                    actor_id=buyer_id,
                    target_id=seller_id,
                    description=f"{stock['name']} {fill}주 매수",
                    metadata={
                        "stockId": stock["id"],
                        "shares": fill,
                        "price": execution_price,
                    },
                )
                await record_transaction(
                    conn,
                    guild_id,
                    "stock_sell",
                    coin["id"],
                    gross - fee,
                    actor_id=seller_id,
                    target_id=buyer_id,
                    fee=fee,
                    description=f"{stock['name']} {fill}주 매도",
                    metadata={
                        "stockId": stock["id"],
                        "shares": fill,
                        "price": execution_price,
                    },
                )
                if fee > 0:
                    await distribute_game_manager_fee(
                        conn,
                        guild_id,
                        coin["id"],
                        fee,
                        "stock_sell",
                        manager_user_ids=manager_user_ids,
                    )
                remaining -= fill
            await conn.execute(
                """UPDATE bank_stock_orders SET remaining=$1,
                     status=CASE WHEN $1=0 THEN 'filled' ELSE 'open' END WHERE id=$2""",
                remaining,
                created["id"],
            )
    return {
        "order_id": created["id"],
        "filled": quantity - remaining,
        "remaining": remaining,
        "stock": stock,
    }


async def _submit_stock_order(
    interaction: discord.Interaction,
    stock: str,
    shares: int,
    limit_price: int,
    side: str,
) -> None:
    async def run() -> None:
        result = await place_order(
            require_guild(interaction),
            str(interaction.user.id),
            stock,
            side,
            shares,
            limit_price,
        )
        action = "매수" if side == "buy" else "매도"
        await send_private(
            interaction,
            f"**{result['stock']['name']}** · {action} 주문 #{result['order_id']}\n"
            f"{fmt(shares)}주 · 지정가 {fmt(limit_price)} · "
            f"체결 {fmt(result['filled'])}주 · 대기 {fmt(result['remaining'])}주",
        )

    await safe_command(interaction, run)


@stock_group.command(name="buy", description="지정가로 주식을 매수합니다")
async def stock_buy(
    interaction: discord.Interaction,
    stock: str,
    shares: app_commands.Range[int, 1, 2147483647],
    limit_price: app_commands.Range[int, 1, 2147483647],
) -> None:
    await _submit_stock_order(interaction, stock, shares, limit_price, "buy")


@stock_group.command(name="sell", description="보유 주식을 지정가로 매도합니다")
async def stock_sell(
    interaction: discord.Interaction,
    stock: str,
    shares: app_commands.Range[int, 1, 2147483647],
    limit_price: app_commands.Range[int, 1, 2147483647],
) -> None:
    await _submit_stock_order(interaction, stock, shares, limit_price, "sell")


@stock_group.command(name="orders", description="내 미체결 주문을 확인합니다")
async def stock_orders(interaction: discord.Interaction) -> None:
    async def run():
        guild_id = require_guild(interaction)
        async with pool.acquire() as conn:
            acct = await account(
                conn, guild_id, str(interaction.user.id), allow_frozen=True
            )
            rows = await conn.fetch(
                """SELECT o.id,s.name,o.side,o.limit_price,o.quantity,o.remaining,o.status
                     FROM bank_stock_orders o JOIN bank_stocks s ON s.id=o.stock_id
                    WHERE o.guild_id=$1 AND o.account_id=$2 AND o.status IN ('open','partial')
                    ORDER BY o.created_at,o.id""",
                guild_id,
                acct["id"],
            )
        text = (
            "\n".join(
                f"**{r['name']}** · #{r['id']} {'매수' if r['side'] == 'buy' else '매도'} · 지정가 {fmt(r['limit_price'])}\n"
                f"{'일부 체결' if r['status'] == 'partial' else '대기 중'} · 체결 {fmt(r['quantity'] - r['remaining'])}/{fmt(r['quantity'])}주 · 잔량 {fmt(r['remaining'])}주"
                for r in rows
            )
            or "미체결 주문이 없습니다."
        )
        await send_private(interaction, text)

    await safe_command(interaction, run)


@stock_group.command(name="cancel", description="본인 미체결 주문을 취소합니다")
async def stock_cancel(
    interaction: discord.Interaction, order_id: app_commands.Range[int, 1, 2147483647]
) -> None:
    async def run():
        guild_id = require_guild(interaction)
        refund = 0
        async with pool.acquire() as conn:
            async with conn.transaction():
                acct = await account(
                    conn,
                    guild_id,
                    str(interaction.user.id),
                    lock=True,
                    allow_frozen=True,
                )
                order = await conn.fetchrow(
                    """SELECT id,side,remaining,limit_price FROM bank_stock_orders
                        WHERE id=$1 AND guild_id=$2 AND account_id=$3
                          AND status IN ('open','partial') FOR UPDATE""",
                    order_id,
                    guild_id,
                    acct["id"],
                )
                if not order:
                    raise ValueError("취소할 수 있는 본인 주문이 없습니다.")
                if order["side"] == "buy":
                    coin = await coin_currency(conn, guild_id)
                    refund = order["remaining"] * order["limit_price"]
                    await conn.execute(
                        """INSERT INTO bank_balances (account_id,currency_id,wallet) VALUES ($1,$2,$3)
                           ON CONFLICT (account_id,currency_id)
                           DO UPDATE SET wallet=bank_balances.wallet+EXCLUDED.wallet""",
                        acct["id"],
                        coin["id"],
                        refund,
                    )
                await conn.execute(
                    "UPDATE bank_stock_orders SET status='cancelled',remaining=0 WHERE id=$1",
                    order_id,
                )
        await send_private(
            interaction,
            f"주문 #{order_id}을 취소했습니다."
            + (
                f" 확보해 둔 {fmt(refund)}을 지갑으로 돌려드렸습니다." if refund else ""
            ),
        )

    await safe_command(interaction, run)


@bot.tree.command(
    name="portfolio", description="보유 주식과 평가액을 확인합니다"
)
async def portfolio(interaction: discord.Interaction) -> None:
    async def run():
        guild_id = require_guild(interaction)
        async with pool.acquire() as conn:
            acct = await account(
                conn, guild_id, str(interaction.user.id), allow_frozen=True
            )
            rows = await conn.fetch(
                """SELECT s.name,s.current_price,h.shares,h.shares*s.current_price market_value,s.listed
                     FROM bank_stock_holdings h JOIN bank_stocks s ON s.id=h.stock_id
                    WHERE s.guild_id=$1 AND h.account_id=$2 AND h.shares>0
                    ORDER BY s.listed DESC,lower(s.name),s.name""",
                guild_id,
                acct["id"],
            )
        if not rows:
            await send_private(interaction, "보유 중인 가상주식이 없습니다.")
            return
        embed = discord.Embed(
            title="내 가상주식 포트폴리오",
            description="평가액은 기준가로 계산한 참고값입니다.",
            color=BANK_GOLD,
        )
        for row in rows[:24]:
            embed.add_field(
                name=row["name"],
                value=f"{fmt(row['shares'])}주 × 기준가 {fmt(row['current_price'])}\n현재 평가액 **{fmt(row['market_value'])}**"
                + ("" if row["listed"] else " · 상장 폐지"),
                inline=False,
            )
        embed.set_footer(
            text=f"보유 종목 {len(rows)}개"
            if len(rows) <= 24
            else f"총 {len(rows)}종목 · 이름순 24종목 표시"
        )
        await send_public(interaction, embed=embed)

    await safe_command(interaction, run)


@bot.tree.command(name="help", description="은행 봇 사용법과 전체 명령어를 확인합니다")
async def help_command(interaction: discord.Interaction) -> None:
    language = await get_user_language(interaction.user.id)
    await send_public(
        interaction,
        embed=build_help_embed(language),
        view=HelpView(interaction.user.id, language),
        language=language,
    )


def build_help_entries(language: str) -> list[str]:
    entries = []
    language_command = bot.tree.get_command("language")
    if language_command:
        entries.append(
            f"`/language` — {localized_command_description(language_command, language)}"
        )

    for category, _ in COMMAND_CATEGORIES:
        category_command = bot.tree.get_command(category)
        if category_command:
            entries.append(
                f"`/{category}` — "
                f"{localized_command_description(category_command, language)}"
            )
        for command in ACTION_COMMANDS_BY_CATEGORY.get(category, []):
            action = command.qualified_name.removeprefix(
                category + " "
            ).replace("-", " ")
            if command.qualified_name == "profile go-stop":
                action = "GO-STOP"
            entries.append(
                f"`/{category}` → `{action}` — "
                f"{localized_command_description(command, language)}"
            )

    help_command_object = bot.tree.get_command("help")
    if help_command_object:
        entries.append(
            f"`/help` — "
            f"{localized_command_description(help_command_object, language)}"
        )
    return entries


def build_help_embed(language: str, page: int = 0) -> discord.Embed:
    entries = build_help_entries(language)
    page_count = max(1, (len(entries) + HELP_PAGE_SIZE - 1) // HELP_PAGE_SIZE)
    page = min(max(page, 0), page_count - 1)
    start = page * HELP_PAGE_SIZE
    embed = discord.Embed(
        title="Command guide" if language == "en" else "명령어 안내",
        description="\n".join(entries[start : start + HELP_PAGE_SIZE]),
        color=BANK_GOLD,
    )
    embed.set_footer(
        text=f"Page {page + 1} of {page_count}"
        if language == "en"
        else f"{page + 1}/{page_count} 페이지"
    )
    return embed


class HelpView(discord.ui.View):
    def __init__(self, owner_id: int, language: str, page: int = 0):
        super().__init__(timeout=300)
        self.owner_id = owner_id
        self.language = language
        page_count = max(
            1,
            (
                len(build_help_entries(language)) + HELP_PAGE_SIZE - 1
            ) // HELP_PAGE_SIZE,
        )
        self.page = min(max(page, 0), page_count - 1)
        if page_count <= 1:
            return

        previous_button = discord.ui.Button(
            label="Previous" if language == "en" else "이전",
            style=discord.ButtonStyle.secondary,
            disabled=self.page == 0,
        )

        async def previous_page(interaction: discord.Interaction) -> None:
            previous = max(0, self.page - 1)
            await interaction.response.edit_message(
                embed=build_help_embed(language, previous),
                view=HelpView(self.owner_id, language, previous),
            )

        previous_button.callback = previous_page
        self.add_item(previous_button)

        next_button = discord.ui.Button(
            label="Next" if language == "en" else "다음",
            style=discord.ButtonStyle.secondary,
            disabled=self.page >= page_count - 1,
        )

        async def next_page(interaction: discord.Interaction) -> None:
            following = min(page_count - 1, self.page + 1)
            await interaction.response.edit_message(
                embed=build_help_embed(language, following),
                view=HelpView(self.owner_id, language, following),
            )

        next_button.callback = next_page
        self.add_item(next_button)

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.owner_id:
            await send_private(
                interaction, "이 도움말을 연 사용자만 페이지를 넘길 수 있습니다."
            )
            return False
        return True


def build_category_embed(category_name: str, language: str) -> discord.Embed:
    commands = ACTION_COMMANDS_BY_CATEGORY.get(category_name)
    if commands is None:
        raise ValueError("명령 범주를 찾을 수 없습니다.")
    page_count = max(1, (len(commands) + CATEGORY_PAGE_SIZE - 1) // CATEGORY_PAGE_SIZE)
    return build_category_page_embed(category_name, language, 0, page_count)


def build_category_page_embed(
    category_name: str, language: str, page: int, page_count: int | None = None
) -> discord.Embed:
    commands = ACTION_COMMANDS_BY_CATEGORY.get(category_name)
    if commands is None:
        raise ValueError("명령 범주를 찾을 수 없습니다.")
    page_count = page_count or max(
        1, (len(commands) + CATEGORY_PAGE_SIZE - 1) // CATEGORY_PAGE_SIZE
    )
    page = min(max(page, 0), page_count - 1)
    start = page * CATEGORY_PAGE_SIZE
    page_commands = commands[start : start + CATEGORY_PAGE_SIZE]
    lines = [
        f"{'GO-STOP' if command.qualified_name == 'profile go-stop' else command.qualified_name.removeprefix(category_name + ' ')} — "
        f"{localized_command_description(command, language)}"
        for command in page_commands
    ]
    embed = discord.Embed(
        title=CATEGORY_LABELS.get(category_name, {}).get(language, category_name),
        description="\n".join(lines)
        or ("No actions to display." if language == "en" else "표시할 명령이 없습니다."),
        color=BANK_GOLD,
    )
    embed.set_footer(
        text=f"{len(commands)} actions · Page {page + 1} of {page_count}"
        if language == "en"
        else f"기능 {len(commands)}개 · {page + 1}/{page_count} 페이지"
    )
    return embed


def build_member_select_embed(
    language: str, parameter_name: str = "user"
) -> discord.Embed:
    label = PARAMETER_LABELS_KO.get(parameter_name, parameter_name)
    return discord.Embed(
        title="Select a member" if language == "en" else "사용자 선택",
        description=(
            "Choose the server member for this action."
            if language == "en"
            else f"이 작업의 {label}을(를) 아래 목록에서 선택하세요."
        ),
        color=BANK_GOLD,
    )


def build_stock_list_embed(
    rows: list[asyncpg.Record], language: str
) -> discord.Embed:
    english = language == "en"
    embed = discord.Embed(
        title="Guild stocks" if english else "길드 가상주식",
        description=(
            "Reference prices are estimates. Final prices depend on matched orders."
            if english
            else "기준가는 참고값이며, 체결가는 주문 결과에 따라 달라집니다."
        ),
        color=BANK_GOLD,
    )
    if not rows:
        embed.description = (
            "There are no listed stocks." if english else "상장 종목이 없습니다."
        )
    for stock in rows[:24]:
        change = (
            "Not evaluated"
            if stock["change_percent"] is None and english
            else "평가 전"
            if stock["change_percent"] is None
            else f"{signed(stock['change_percent'])}%"
        )
        embed.add_field(
            name=stock["name"],
            value=(
                f"Reference price **{fmt(stock['current_price'])}** · change {change}\n"
                f"{fmt(stock['total_shares'])} shares · Market cap {fmt(stock['market_cap'])}"
                if english
                else f"기준가 **{fmt(stock['current_price'])}** · 변동 {change}\n"
                f"유통 {fmt(stock['total_shares'])}주 · 시가총액 {fmt(stock['market_cap'])}"
            ),
            inline=False,
        )
    if english:
        embed.set_footer(
            text=f"{len(rows)} listed stocks · choose an action from /market"
        )
    else:
        embed.set_footer(text=f"총 {len(rows)}종목 · 상세 조회는 /market에서 선택")
    return embed


def build_language_embed(language: str, *, updated: bool = False) -> discord.Embed:
    if updated:
        title = "Language updated" if language == "en" else "언어 설정 완료"
        description = (
            "All bot commands and responses will now use English."
            if language == "en"
            else "이제 모든 명령어와 응답이 한국어로 표시됩니다."
        )
    else:
        title = "Choose a language" if language == "en" else "언어 선택"
        description = (
            "Choose the language for all bot commands and responses."
            if language == "en"
            else "모든 명령어와 응답에 사용할 언어를 선택하세요."
        )
    return discord.Embed(title=title, description=description, color=BANK_GOLD)


class LanguageSelectView(discord.ui.View):
    def __init__(self, owner_id: int):
        super().__init__(timeout=300)
        self.owner_id = owner_id

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.owner_id:
            await send_public(
                interaction,
                "This language selector belongs to another user."
                if await get_user_language(interaction.user.id) == "en"
                else "이 언어 선택 화면은 다른 사용자의 화면입니다.",
            )
            return False
        return True

    async def select_language(
        self, interaction: discord.Interaction, language: str
    ) -> None:
        try:
            await set_user_language(interaction.user.id, language)
        except Exception:
            logger.exception("Could not save user language preference")
            await send_public(
                interaction,
                "Could not save your language setting. Please try again."
                if language == "en"
                else "언어 설정을 저장하지 못했습니다. 다시 시도해 주세요.",
                language=language,
            )
            return
        await interaction.response.edit_message(
            embed=build_language_embed(language, updated=True),
            view=None,
        )

    @discord.ui.button(
        label="한국어",
        style=discord.ButtonStyle.secondary,
        custom_id="robellank-language:ko",
    )
    async def choose_korean(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ) -> None:
        await self.select_language(interaction, "ko")

    @discord.ui.button(
        label="English",
        style=discord.ButtonStyle.primary,
        custom_id="robellank-language:en",
    )
    async def choose_english(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ) -> None:
        await self.select_language(interaction, "en")


def get_command_by_path(path: str) -> app_commands.Command:
    action_command = ACTION_COMMANDS_BY_PATH.get(path)
    if action_command is not None:
        return action_command
    parts = path.split()
    command = bot.tree.get_command(parts[0])
    if command is None:
        raise ValueError(f"Command path is not registered: {path}")
    for part in parts[1:]:
        if not isinstance(command, app_commands.Group):
            raise ValueError(f"Command path is not registered: {path}")
        command = command.get_command(part)
        if command is None:
            raise ValueError(f"Command path is not registered: {path}")
    if isinstance(command, app_commands.Group):
        raise ValueError(f"A command action is required for: {path}")
    return command


async def invoke_menu_command(
    interaction: discord.Interaction,
    path: str,
    **arguments: object,
) -> None:
    command = get_command_by_path(path)
    await invoke_action_command(interaction, command, arguments)


async def require_action_permission(
    interaction: discord.Interaction,
    command: app_commands.Command,
) -> None:
    if not command.checks:
        return
    if not has_server_admin_access(interaction.user):
        raise ValueError("이 작업은 서버 관리자만 사용할 수 있습니다.")


async def invoke_action_command(
    interaction: discord.Interaction,
    command: app_commands.Command,
    arguments: dict[str, object],
) -> None:
    await require_action_permission(interaction, command)
    if interaction.guild_id and not interaction.user.bot:
        await sync_tier(
            str(interaction.guild_id),
            str(interaction.user.id),
            tier_for(interaction.user),
        )
    await command.callback(interaction, **arguments)
    if interaction.guild_id and not interaction.user.bot:
        usage_key = tier_usage_key(command, arguments)
        if usage_key is not None:
            try:
                await record_tier_command_use(
                    str(interaction.guild_id), str(interaction.user.id), usage_key
                )
            except asyncpg.PostgresError:
                logger.exception("Could not record tier requirement progress")


async def start_action_command(
    interaction: discord.Interaction,
    command: app_commands.Command,
    owner_id: int,
) -> None:
    try:
        await require_action_permission(interaction, command)
    except ValueError as error:
        await send_private(interaction, str(error))
        return

    if not command.parameters:
        await invoke_action_command(interaction, command, {})
        return

    language = await get_user_language(owner_id)
    simple_forms = {
        "savings transfer": "transfer",
        "savings deposit": "deposit",
        "savings exchange": "exchange",
        "market stock buy": "buy-stock",
        "market stock sell": "sell-stock",
    }
    action = simple_forms.get(command.qualified_name)
    if action == "transfer":
        await send_public(
            interaction,
            embed=build_member_select_embed(language),
            view=MemberSelectView(
                owner_id,
                command=command,
                action="transfer",
                language=language,
            ),
        )
        return
    if action is not None:
        await interaction.response.send_modal(
            BankActionModal(owner_id, action, language=language)
        )
        return

    user_parameters = [
        parameter
        for parameter in command.parameters
        if parameter.type == discord.AppCommandOptionType.user
    ]
    if user_parameters:
        await send_public(
            interaction,
            embed=build_member_select_embed(language, user_parameters[0].name),
            view=MemberSelectView(
                owner_id,
                command=command,
                language=language,
            ),
        )
        return

    choice_parameters = [
        parameter for parameter in command.parameters if parameter.choices
    ]
    if choice_parameters:
        await send_public(
            interaction,
            "Choose the required options, then continue."
            if language == "en"
            else "필요한 항목을 선택한 뒤 계속을 누르세요.",
            view=ChoiceActionView(
                owner_id, command, choice_parameters, language=language
            ),
            language=language,
        )
        return
    await interaction.response.send_modal(
        CommandActionModal(owner_id, command, language=language)
    )


class BankActionModal(discord.ui.Modal):
    FORM_FIELDS = {
        "transfer": (
            ("currency", "Currency", "Currency name"),
            ("amount", "Amount", "Whole number"),
        ),
        "deposit": (
            ("currency", "Currency", "Currency name"),
            ("amount", "Amount", "Whole number"),
        ),
        "withdraw": (
            ("currency", "Currency", "Currency name"),
            ("amount", "Amount", "Whole number"),
        ),
        "exchange": (
            ("from_currency", "From currency", "Currency to exchange"),
            ("to", "To currency", "Currency to receive"),
            ("amount", "Amount", "Whole number"),
        ),
        "buy-stock": (
            ("stock", "Stock", "Listed stock name"),
            ("shares", "Shares", "Whole number"),
            ("limit_price", "Limit price", "Price per share"),
        ),
        "sell-stock": (
            ("stock", "Stock", "Listed stock name"),
            ("shares", "Shares", "Whole number"),
            ("limit_price", "Limit price", "Price per share"),
        ),
    }
    FORM_FIELDS_KO = {
        "transfer": (
            ("currency", "재화", "송금할 재화 이름"),
            ("amount", "금액", "송금할 금액"),
        ),
        "deposit": (
            ("currency", "재화", "재화 이름"),
            ("amount", "금액", "정수"),
        ),
        "withdraw": (
            ("currency", "재화", "재화 이름"),
            ("amount", "금액", "정수"),
        ),
        "exchange": (
            ("from_currency", "보낼 재화", "환전할 재화"),
            ("to", "받을 재화", "받을 재화 이름"),
            ("amount", "금액", "환전할 금액"),
        ),
        "buy-stock": (
            ("stock", "종목", "상장된 종목 이름"),
            ("shares", "주식 수", "정수"),
            ("limit_price", "지정가", "주당 가격"),
        ),
        "sell-stock": (
            ("stock", "종목", "상장된 종목 이름"),
            ("shares", "주식 수", "정수"),
            ("limit_price", "지정가", "주당 가격"),
        ),
    }

    def __init__(
        self,
        owner_id: int,
        action: str,
        *,
        language: str = "ko",
        initial_values: dict[str, object] | None = None,
    ):
        english = language == "en"
        super().__init__(
            title={
                "transfer": "Transfer",
                "deposit": "Deposit",
                "withdraw": "Withdraw",
                "exchange": "Exchange",
                "buy-stock": "Buy stock",
                "sell-stock": "Sell stock",
            }[action]
            if english
            else {
                "transfer": "송금",
                "deposit": "예금",
                "withdraw": "출금",
                "exchange": "환전",
                "buy-stock": "주식 매수",
                "sell-stock": "주식 매도",
            }[action],
            timeout=300,
        )
        self.owner_id = owner_id
        self.action = action
        self.language = language
        self.initial_values = dict(initial_values or {})
        self.inputs: dict[str, discord.ui.TextInput] = {}
        form_fields = (
            self.FORM_FIELDS[action]
            if english
            else self.FORM_FIELDS_KO[action]
        )
        for name, label, placeholder in form_fields:
            if name in self.initial_values:
                continue
            field = discord.ui.TextInput(
                label=label,
                placeholder=placeholder,
                max_length=100,
                required=True,
            )
            self.inputs[name] = field
            self.add_item(field)

    async def on_submit(self, interaction: discord.Interaction) -> None:
        if interaction.user.id != self.owner_id:
            await send_private(interaction, "이 양식을 연 사용자만 제출할 수 있습니다.")
            return
        try:
            values = dict(self.initial_values)
            values.update(
                {name: field.value.strip() for name, field in self.inputs.items()}
            )
            if "amount" in values or "shares" in values:
                number_key = "amount" if "amount" in values else "shares"
                try:
                    quantity = int(values[number_key].replace(",", ""))
                except ValueError:
                    raise ValueError(
                        "Enter a whole number."
                        if self.language == "en"
                        else "정수를 입력하세요."
                    ) from None
                if not 1 <= quantity <= 2_147_483_647:
                    raise ValueError(
                        "Enter a whole number between 1 and 2,147,483,647."
                        if self.language == "en"
                        else "1부터 2,147,483,647 사이의 정수를 입력하세요."
                    )
                values[number_key] = quantity
            if "limit_price" in values:
                try:
                    limit_price = int(values["limit_price"].replace(",", ""))
                except ValueError:
                    raise ValueError(
                        "Enter a whole number."
                        if self.language == "en"
                        else "정수를 입력하세요."
                    ) from None
                if not 1 <= limit_price <= 2_147_483_647:
                    raise ValueError(
                        "Limit price must be between 1 and 2,147,483,647."
                        if self.language == "en"
                        else "지정가는 1부터 2,147,483,647 사이여야 합니다."
                    )
                values["limit_price"] = limit_price

            if self.action == "transfer":
                if "user" not in values:
                    raise ValueError("송금 대상을 먼저 선택하세요.")
                if isinstance(values["user"], str):
                    values["user"] = await resolve_server_member(
                        interaction, values["user"]
                    )

            if self.action in {"deposit", "withdraw"}:
                values["direction"] = app_commands.Choice(
                    name=self.action.title(),
                    value=self.action,
                )
                path = "savings deposit"
            elif self.action == "transfer":
                path = "savings transfer"
            elif self.action == "exchange":
                path = "savings exchange"
            else:
                path = (
                    "market stock buy"
                    if self.action == "buy-stock"
                    else "market stock sell"
                )
            await invoke_menu_command(interaction, path, **values)
        except ValueError as error:
            await send_private(interaction, str(error))
        except discord.NotFound:
            await send_private(interaction, "That member is not in this server.")
        except Exception:
            logger.exception("Bank action form failed")
            await send_private(
                interaction,
                "The action could not be completed. Please try again or contact an administrator.",
            )


class CategoryActionView(discord.ui.View):
    def __init__(
        self, owner_id: int, language: str, category: str, page: int = 0
    ):
        super().__init__(timeout=300)
        self.owner_id = owner_id
        self.language = language
        self.category = category
        self.page = page
        self.selected_path: str | None = None
        commands = [
            command
            for command in ACTION_COMMANDS_BY_CATEGORY.get(category, [])
        ]
        page_count = max(
            1, (len(commands) + CATEGORY_PAGE_SIZE - 1) // CATEGORY_PAGE_SIZE
        )
        self.page = min(max(self.page, 0), page_count - 1)
        page_commands = commands[
            self.page * CATEGORY_PAGE_SIZE : (self.page + 1) * CATEGORY_PAGE_SIZE
        ]
        selector = discord.ui.Select(
            placeholder=(
                "Choose an action"
                if language == "en"
                else "실행할 기능 선택"
            ),
            min_values=1,
            max_values=1,
            options=[
                discord.SelectOption(
                    label=(
                        "GO-STOP"
                        if command.qualified_name == "profile go-stop"
                        else command.qualified_name.removeprefix(
                            category + " "
                        ).replace("-", " ")[:100]
                    ),
                    value=command.qualified_name,
                    description=localized_command_description(
                        command, language
                    )[:100],
                )
                for command in page_commands
            ],
            row=0,
        )

        async def select_action(interaction: discord.Interaction) -> None:
            self.selected_path = selector.values[0]
            await interaction.response.edit_message(view=self)

        selector.callback = select_action
        self.add_item(selector)

        if page_count > 1:
            previous_button = discord.ui.Button(
                label="Previous" if language == "en" else "이전",
                style=discord.ButtonStyle.secondary,
                disabled=self.page == 0,
                row=1,
            )

            async def previous_page(interaction: discord.Interaction) -> None:
                previous = max(0, self.page - 1)
                await interaction.response.edit_message(
                    embed=localize_embed(
                        build_category_page_embed(
                            category, language, previous, page_count
                        ),
                        language,
                    ),
                    view=CategoryActionView(
                        self.owner_id, language, category, previous
                    ),
                )

            previous_button.callback = previous_page
            self.add_item(previous_button)

            next_button = discord.ui.Button(
                label="Next" if language == "en" else "다음",
                style=discord.ButtonStyle.secondary,
                disabled=self.page >= page_count - 1,
                row=1,
            )

            async def next_page(interaction: discord.Interaction) -> None:
                following = min(page_count - 1, self.page + 1)
                await interaction.response.edit_message(
                    embed=localize_embed(
                        build_category_page_embed(
                            category, language, following, page_count
                        ),
                        language,
                    ),
                    view=CategoryActionView(
                        self.owner_id, language, category, following
                    ),
                )

            next_button.callback = next_page
            self.add_item(next_button)

        run_button = discord.ui.Button(
            label="Run" if language == "en" else "실행",
            style=discord.ButtonStyle.primary,
            custom_id=f"robellank-action-run:{category}",
            row=2,
        )

        async def run_selected(interaction: discord.Interaction) -> None:
            if self.selected_path is None:
                await send_private(interaction, "먼저 기능을 선택하세요.")
                return
            try:
                command = get_command_by_path(self.selected_path)
                await start_action_command(interaction, command, self.owner_id)
            except Exception:
                logger.exception("Selected bank action could not be started")
                await send_private(interaction, "명령 작업을 시작하지 못했습니다.")

        run_button.callback = run_selected
        self.add_item(run_button)

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.owner_id:
            await send_private(
                interaction, "이 메뉴를 연 사용자만 사용할 수 있습니다."
            )
            return False
        return True


class ChoiceActionView(discord.ui.View):
    def __init__(
        self,
        owner_id: int,
        command: app_commands.Command,
        parameters: list[app_commands.Parameter],
        *,
        language: str = "ko",
        initial_values: dict[str, object] | None = None,
    ):
        super().__init__(timeout=300)
        self.owner_id = owner_id
        self.command = command
        self.parameters = parameters
        self.language = language
        self.selected_values: dict[str, object] = dict(initial_values or {})

        for parameter in parameters:
            selector = discord.ui.Select(
                placeholder=(
                    f"Choose {parameter.name.replace('_', ' ')}"
                    if language == "en"
                    else f"{localized_parameter_label(parameter, language)} 선택"
                ),
                min_values=1,
                max_values=1,
                options=[
                    discord.SelectOption(
                        label=localized_choice_label(
                            command, parameter, choice, language
                        )[:100],
                        value=str(choice.value)[:100],
                    )
                    for choice in parameter.choices[:25]
                ],
                custom_id=f"robellank-choice:{command.name}:{parameter.name}",
            )

            async def choose_option(
                interaction: discord.Interaction,
                selected_parameter: app_commands.Parameter = parameter,
                selected_selector: discord.ui.Select = selector,
            ) -> None:
                raw_value = selected_selector.values[0]
                option = next(
                    choice
                    for choice in selected_parameter.choices
                    if str(choice.value) == raw_value
                )
                self.selected_values[selected_parameter.name] = app_commands.Choice(
                    name=option.name,
                    value=option.value,
                )
                await interaction.response.edit_message(view=self)

            selector.callback = choose_option
            self.add_item(selector)

        continue_button = discord.ui.Button(
            label="Continue" if language == "en" else "계속",
            style=discord.ButtonStyle.primary,
            custom_id=f"robellank-choice-continue:{command.name}",
        )

        async def continue_action(interaction: discord.Interaction) -> None:
            missing = [
                parameter
                for parameter in self.parameters
                if parameter.name not in self.selected_values
            ]
            if missing:
                labels = ", ".join(
                    localized_parameter_label(parameter, self.language)
                    for parameter in missing
                )
                await send_private(
                    interaction,
                    f"Choose an option for {labels} first."
                    if self.language == "en"
                    else f"먼저 선택하세요: {labels}",
                )
                return
            remaining = [
                parameter
                for parameter in self.command.parameters
                if parameter.name not in self.selected_values
            ]
            if not remaining:
                await invoke_action_command(
                    interaction, self.command, self.selected_values
                )
            else:
                await interaction.response.send_modal(
                    CommandActionModal(
                        self.owner_id,
                        self.command,
                        values=self.selected_values,
                        language=self.language,
                    )
                )

        continue_button.callback = continue_action
        self.add_item(continue_button)

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.owner_id:
            await send_private(
                interaction,
                "Only the user who opened this menu can use it."
                if self.language == "en"
                else "이 메뉴는 명령을 실행한 사용자만 사용할 수 있습니다.",
            )
            return False
        return True


class ContinueActionView(discord.ui.View):
    def __init__(
        self, owner_id: int, state_id: str, *, language: str = "ko"
    ):
        super().__init__(timeout=300)
        self.owner_id = owner_id
        self.state_id = state_id
        self.language = language
        button = discord.ui.Button(
            label="Continue" if language == "en" else "계속",
            style=discord.ButtonStyle.primary,
            custom_id=f"robellank-action-continue:{state_id}",
        )

        async def continue_form(interaction: discord.Interaction) -> None:
            state = PENDING_ACTIONS.get(self.state_id)
            if state is None:
                await send_private(
                    interaction, "양식이 만료되었습니다. 명령어를 다시 실행하세요."
                )
                return
            if datetime.now(UTC) > state["expires_at"]:
                PENDING_ACTIONS.pop(self.state_id, None)
                await send_private(
                    interaction, "양식이 만료되었습니다. 명령어를 다시 실행하세요."
                )
                return
            await interaction.response.send_modal(
                CommandActionModal(
                    self.owner_id,
                    state["command"],
                    values=state["values"],
                    state_id=self.state_id,
                    language=state.get("language", self.language),
                )
            )

        button.callback = continue_form
        self.add_item(button)

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.owner_id:
            await send_private(interaction, "이 양식을 시작한 사용자만 계속할 수 있습니다.")
            return False
        return True

    async def on_timeout(self) -> None:
        PENDING_ACTIONS.pop(self.state_id, None)


class CommandActionModal(discord.ui.Modal):
    PAGE_SIZE = 5
    PARAGRAPH_FIELDS = {"content", "description", "evidence", "reason", "note"}

    def __init__(
        self,
        owner_id: int,
        command: app_commands.Command,
        *,
        values: dict[str, object] | None = None,
        state_id: str | None = None,
        language: str = "ko",
    ):
        super().__init__(title=command.qualified_name[:45], timeout=300)
        self.owner_id = owner_id
        self.command = command
        self.values = dict(values or {})
        self.state_id = state_id
        self.language = language
        self.parameters = [
            parameter
            for parameter in command.parameters
            if parameter.name not in self.values
        ]
        self.page_parameters = self.parameters[: self.PAGE_SIZE]
        self.inputs: dict[str, discord.ui.TextInput] = {}

        for parameter in self.page_parameters:
            placeholder = localized_parameter_description(
                command, parameter, language
            )[:100]
            if parameter.choices:
                choices = ", ".join(
                    localized_choice_label(command, parameter, choice, language)
                    for choice in parameter.choices
                )
                placeholder = (
                    f"Options: {choices}"
                    if language == "en"
                    else f"선택지: {choices}"
                )[:100]
            field = discord.ui.TextInput(
                label=localized_parameter_label(parameter, language)[:45],
                placeholder=placeholder,
                required=parameter.required,
                default=None if parameter.required else "",
                max_length=4000 if parameter.name in self.PARAGRAPH_FIELDS else 100,
                style=(
                    discord.TextStyle.paragraph
                    if parameter.name in self.PARAGRAPH_FIELDS
                    else discord.TextStyle.short
                ),
            )
            self.inputs[parameter.name] = field
            self.add_item(field)

    async def resolve_member(
        self, interaction: discord.Interaction, raw_value: str
    ) -> discord.Member:
        return await resolve_server_member(interaction, raw_value)

    async def parse_value(
        self,
        interaction: discord.Interaction,
        parameter: app_commands.Parameter,
        raw_value: str,
    ) -> object:
        if parameter.choices:
            selected = next(
                (
                    choice
                    for choice in parameter.choices
                    if raw_value.casefold()
                    in {
                        choice.name.casefold(),
                        str(choice.value).casefold(),
                        localized_choice_label(
                            self.command, parameter, choice, self.language
                        ).casefold(),
                    }
                ),
                None,
            )
            if selected is None:
                raise ValueError(
                    (
                        f"Choose one of: {', '.join(choice.name for choice in parameter.choices)}."
                        if self.language == "en"
                        else "다음 중 하나를 선택하세요: "
                        + ", ".join(
                            localized_choice_label(
                                self.command, parameter, choice, self.language
                            )
                            for choice in parameter.choices
                        )
                        + "."
                    )
                )
            return app_commands.Choice(name=selected.name, value=selected.value)

        if parameter.type == discord.AppCommandOptionType.user:
            return await self.resolve_member(interaction, raw_value)
        if parameter.type == discord.AppCommandOptionType.integer:
            try:
                value: object = int(raw_value.replace(",", ""))
            except ValueError:
                raise ValueError(
                    "Enter a whole number."
                    if self.language == "en"
                    else "정수를 입력하세요."
                ) from None
        elif parameter.type == discord.AppCommandOptionType.number:
            try:
                value = float(raw_value.replace(",", ""))
            except ValueError:
                raise ValueError(
                    "Enter a number."
                    if self.language == "en"
                    else "숫자를 입력하세요."
                ) from None
        elif parameter.type == discord.AppCommandOptionType.boolean:
            normalized = raw_value.casefold()
            if normalized not in {
                "true",
                "false",
                "yes",
                "no",
                "예",
                "아니오",
            }:
                raise ValueError(
                    "Enter true/false or yes/no."
                    if self.language == "en"
                    else "true/false 또는 예/아니오를 입력하세요."
                )
            value = normalized in {"true", "yes", "예"}
        else:
            return raw_value

        metadata = parameter._Parameter__parent
        minimum = metadata.min_value
        maximum = metadata.max_value
        if minimum is not None and value < minimum:
            raise ValueError(
                (
                    f"{localized_parameter_label(parameter, self.language)} is too small."
                    if self.language == "en"
                    else f"{localized_parameter_label(parameter, self.language)} 값이 너무 작습니다."
                )
            )
        if maximum is not None and value > maximum:
            raise ValueError(
                (
                    f"{localized_parameter_label(parameter, self.language)} is too large."
                    if self.language == "en"
                    else f"{localized_parameter_label(parameter, self.language)} 값이 너무 큽니다."
                )
            )
        return value

    async def on_submit(self, interaction: discord.Interaction) -> None:
        if interaction.user.id != self.owner_id:
            await send_private(interaction, "이 양식을 연 사용자만 제출할 수 있습니다.")
            return

        try:
            accumulated = dict(self.values)
            for parameter in self.page_parameters:
                raw_value = self.inputs[parameter.name].value.strip()
                if not raw_value:
                    if parameter.required:
                        raise ValueError(
                            (
                                f"{localized_parameter_label(parameter, self.language)} is required."
                                if self.language == "en"
                                else f"{localized_parameter_label(parameter, self.language)}은(는) 필수입니다."
                            )
                        )
                    continue
                accumulated[parameter.name] = await self.parse_value(
                    interaction, parameter, raw_value
                )

            if len(self.page_parameters) < len(self.parameters):
                state_id = self.state_id or uuid.uuid4().hex
                PENDING_ACTIONS[state_id] = {
                    "owner_id": self.owner_id,
                    "command": self.command,
                    "values": accumulated,
                    "language": self.language,
                    "expires_at": datetime.now(UTC) + timedelta(minutes=5),
                }
                await send_public(
                    interaction,
                    "Continue the form to enter the remaining details."
                    if self.language == "en"
                    else "나머지 내용을 입력하려면 계속을 누르세요.",
                    view=ContinueActionView(
                        self.owner_id, state_id, language=self.language
                    ),
                    language=self.language,
                )
                return
            if self.state_id:
                PENDING_ACTIONS.pop(self.state_id, None)
            await invoke_action_command(interaction, self.command, accumulated)
        except ValueError as error:
            await send_private(interaction, str(error))
        except discord.NotFound:
            await send_private(interaction, "해당 사용자가 이 서버에 없습니다.")
        except Exception:
            logger.exception("Command action form failed")
            await send_private(
                interaction,
                "작업을 완료하지 못했습니다. 다시 시도하거나 관리자에게 문의하세요.",
            )


class MemberSelectView(discord.ui.View):
    def __init__(
        self,
        owner_id: int,
        *,
        command: app_commands.Command,
        language: str,
        action: str | None = None,
        values: dict[str, object] | None = None,
    ):
        super().__init__(timeout=300)
        self.owner_id = owner_id
        self.command = command
        self.language = language
        self.action = action
        self.selected_values = dict(values or {})
        self.pending_user_parameters = [
            parameter
            for parameter in command.parameters
            if parameter.type == discord.AppCommandOptionType.user
            and parameter.name not in self.selected_values
        ]
        self.current_parameter = self.pending_user_parameters[0]

        selector = discord.ui.UserSelect(
            placeholder=(
                "Select a server member"
                if language == "en"
                else f"{localized_parameter_label(self.current_parameter, language)} 선택"
            ),
            min_values=1,
            max_values=1,
        )

        async def select_member(interaction: discord.Interaction) -> None:
            await self.accept_member(interaction, selector.values[0])

        selector.callback = select_member
        self.add_item(selector)

        if not self.current_parameter.required:
            skip_button = discord.ui.Button(
                label="Use my account" if language == "en" else "내 계정 사용",
                style=discord.ButtonStyle.secondary,
            )

            async def skip_member(interaction: discord.Interaction) -> None:
                await self.accept_member(interaction, None)

            skip_button.callback = skip_member
            self.add_item(skip_button)

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.owner_id:
            await send_private(
                interaction, "이 사용자 선택 화면을 연 사용자만 사용할 수 있습니다."
            )
            return False
        return True

    async def accept_member(
        self,
        interaction: discord.Interaction,
        member: discord.Member | discord.User | None,
    ) -> None:
        self.selected_values[self.current_parameter.name] = member
        remaining_users = [
            parameter
            for parameter in self.command.parameters
            if parameter.type == discord.AppCommandOptionType.user
            and parameter.name not in self.selected_values
        ]
        if remaining_users:
            next_view = MemberSelectView(
                self.owner_id,
                command=self.command,
                language=self.language,
                action=self.action,
                values=self.selected_values,
            )
            await interaction.response.edit_message(
                embed=build_member_select_embed(
                    self.language, next_view.current_parameter.name
                ),
                view=next_view,
            )
            return

        if self.action == "transfer":
            await interaction.response.send_modal(
                BankActionModal(
                    self.owner_id,
                    "transfer",
                    language=self.language,
                    initial_values=self.selected_values,
                )
            )
            return

        choice_parameters = [
            parameter
            for parameter in self.command.parameters
            if parameter.choices and parameter.name not in self.selected_values
        ]
        if choice_parameters:
            await interaction.response.edit_message(
                embed=build_message_embed(
                    "Choose the required options, then continue."
                    if self.language == "en"
                    else "필요한 항목을 선택한 뒤 계속을 누르세요."
                ),
                view=ChoiceActionView(
                    self.owner_id,
                    self.command,
                    choice_parameters,
                    language=self.language,
                    initial_values=self.selected_values,
                ),
            )
            return

        remaining_parameters = [
            parameter
            for parameter in self.command.parameters
            if parameter.name not in self.selected_values
        ]
        if remaining_parameters:
            await interaction.response.send_modal(
                CommandActionModal(
                    self.owner_id,
                    self.command,
                    values=self.selected_values,
                    language=self.language,
                )
            )
            return
        await invoke_action_command(
            interaction, self.command, self.selected_values
        )


@bot.tree.command(name="language", description="봇 응답 언어를 한국어 또는 영어로 설정합니다")
@app_commands.choices(
    language=[
        app_commands.Choice(name="한국어", value="ko"),
        app_commands.Choice(name="English", value="en"),
    ]
)
async def language_command(
    interaction: discord.Interaction, language: app_commands.Choice[str]
) -> None:
    await set_user_language(interaction.user.id, language.value)
    confirmation = (
        "Your bot language is now English."
        if language.value == "en"
        else "봇 응답 언어를 한국어로 설정했습니다."
    )
    await send_public(interaction, confirmation, language=language.value)


loan_group = app_commands.Group(name="loan", description="대출 신청·상환·조회")


@loan_group.command(name="request", description="골드 이상: 벨 신용 대출을 신청합니다")
async def loan_request(
    interaction: discord.Interaction,
    currency: str,
    amount: app_commands.Range[int, 1, 2147483647],
) -> None:
    async def run():
        guild_id = require_guild(interaction)
        tier_key = tier_for(interaction.user)
        if not tier_at_least(tier_key, "gold"):
            raise ValueError("신용 대출은 골드 등급 이상부터 신청할 수 있습니다.")
        async with pool.acquire() as conn:
            async with conn.transaction():
                acct = await account(
                    conn, guild_id, str(interaction.user.id), lock=True
                )
                await conn.execute(
                    "UPDATE bank_accounts SET tier_key=$1 WHERE id=$2",
                    tier_key,
                    acct["id"],
                )
                currency_row = await get_currency(conn, guild_id, currency, lock=True)
                if not is_bell_currency(currency_row):
                    raise ValueError("신용 대출은 벨로만 신청할 수 있습니다.")
                await conn.execute(
                    "INSERT INTO bank_tier_settings (guild_id) VALUES ($1) ON CONFLICT DO NOTHING",
                    guild_id,
                )
                settings = await conn.fetchrow(
                    "SELECT platinum_loan_bonus FROM bank_tier_settings WHERE guild_id=$1",
                    guild_id,
                )
                limit = credit_loan_limit(
                    acct["credit_score"],
                    int(settings["platinum_loan_bonus"])
                    if tier_at_least(tier_key, "platinum")
                    else 0,
                )
                used = await conn.fetchval(
                    """SELECT COALESCE(SUM(CASE WHEN status='approved' THEN amount_due ELSE principal END),0)
                         FROM bank_loans WHERE guild_id=$1 AND account_id=$2 AND currency_id=$3
                           AND loan_type='credit' AND status IN ('pending','approved')""",
                    guild_id,
                    acct["id"],
                    currency_row["id"],
                )
                available = limit - int(used)
                if amount > available:
                    raise ValueError(
                        f"신용 대출 한도를 초과합니다. 현재 한도 {fmt(limit)}벨, 사용 중 {fmt(used)}벨입니다."
                    )
                loan = await conn.fetchrow(
                    """INSERT INTO bank_loans
                         (guild_id,account_id,currency_id,principal,amount_due,rate,status,loan_type,requested_tier)
                       VALUES ($1,$2,$3,$4,$4,$5,'pending','credit',$6) RETURNING id""",
                    guild_id,
                    acct["id"],
                    currency_row["id"],
                    amount,
                    loan_rate_for_tier(currency_row["loan_rate"], tier_key),
                    tier_key,
                )
        await send_private(
            interaction,
            f"신용 대출 신청 #{loan['id']}을 접수했습니다. 한도 {fmt(limit)}벨 중 신청 후 남은 한도 {fmt(available - amount)}벨입니다. 관리자 승인을 기다려 주세요.",
        )

    await safe_command(interaction, run)


@loan_group.command(
    name="collateral-request",
    description="실버 이상: 게임에서 확인받을 담보 대출을 신청합니다",
)
async def collateral_request(
    interaction: discord.Interaction,
    item: str,
    quantity: app_commands.Range[int, 1, 2147483647],
    amount: app_commands.Range[int, 1, 2147483647],
) -> None:
    async def run():
        guild_id = require_guild(interaction)
        tier_key = tier_for(interaction.user)
        if not tier_at_least(tier_key, "silver"):
            raise ValueError("담보 대출은 실버 등급 이상부터 신청할 수 있습니다.")
        item_name = unicodedata.normalize("NFKC", item.strip())
        if not item_name:
            raise ValueError("담보 아이템 이름을 입력하세요.")
        async with pool.acquire() as conn:
            async with conn.transaction():
                acct = await account(
                    conn, guild_id, str(interaction.user.id), lock=True
                )
                await conn.execute(
                    "UPDATE bank_accounts SET tier_key=$1 WHERE id=$2",
                    tier_key,
                    acct["id"],
                )
                currency_row = await get_currency(
                    conn, guild_id, BELL_CURRENCY_NAME, lock=True
                )
                loan = await conn.fetchrow(
                    """INSERT INTO bank_loans
                         (guild_id,account_id,currency_id,principal,amount_due,rate,status,loan_type,
                          requested_tier,collateral_item,collateral_quantity,collateral_status)
                       VALUES ($1,$2,$3,$4,$4,$5,'pending','collateral',$6,$7,$8,'pending')
                       RETURNING id""",
                    guild_id,
                    acct["id"],
                    currency_row["id"],
                    amount,
                    loan_rate_for_tier(currency_row["loan_rate"], tier_key),
                    tier_key,
                    item_name,
                    quantity,
                )
        await send_private(
            interaction,
            f"담보 대출 신청 #{loan['id']}을 접수했습니다: {item_name} {fmt(quantity)}개 · {fmt(amount)}벨. 관리자가 게임 내 담보와 가치를 확인한 뒤 승인합니다.",
        )

    await safe_command(interaction, run)


@loan_group.command(name="list", description="내 대출 목록")
async def loan_list(interaction: discord.Interaction) -> None:
    async def run():
        guild_id = require_guild(interaction)
        async with pool.acquire() as conn:
            acct = await account(
                conn, guild_id, str(interaction.user.id), allow_frozen=True
            )
            rows = await conn.fetch(
                """SELECT l.id,c.name currency,l.principal,l.amount_due,l.rate,l.status,l.loan_type,
                          l.collateral_item,l.collateral_quantity,l.collateral_value,l.collateral_status,
                          l.due_at,l.extension_count,l.created_at
                     FROM bank_loans l JOIN bank_currencies c ON c.id=l.currency_id
                    WHERE l.guild_id=$1 AND l.account_id=$2 ORDER BY l.id DESC LIMIT 15""",
                guild_id,
                acct["id"],
            )

        def loan_line(row):
            kind = "담보" if row["loan_type"] == "collateral" else "신용"
            collateral = (
                f" · 담보 {row['collateral_item']} {fmt(row['collateral_quantity'])}개 · 확인 가치 {fmt(row['collateral_value'])}벨 · {row['collateral_status']}"
                if row["loan_type"] == "collateral"
                else ""
            )
            due = (
                f" · 만기 <t:{int(row['due_at'].timestamp())}:d>"
                if row["due_at"]
                else ""
            )
            return f"#{row['id']} {kind} · 원금 {fmt(row['principal'])} · 남은 원리금 {fmt(row['amount_due'])} · 일 {row['rate']}% · {row['status']}{due}{collateral}"

        await send_private(
            interaction,
            "\n".join(loan_line(row) for row in rows) or "대출 내역이 없습니다.",
        )

    await safe_command(interaction, run)


@loan_group.command(name="repay", description="대출을 상환합니다")
async def loan_repay(
    interaction: discord.Interaction,
    loan_id: app_commands.Range[int, 1, 2147483647],
    amount: app_commands.Range[int, 1, 2147483647],
) -> None:
    async def run():
        guild_id = require_guild(interaction)
        earned_points = 0
        async with pool.acquire() as conn:
            async with conn.transaction():
                acct = await account(
                    conn, guild_id, str(interaction.user.id), lock=True
                )
                loan = await conn.fetchrow(
                    """SELECT id,account_id,currency_id,amount_due,status,loan_type,due_at
                         FROM bank_loans WHERE id=$1 AND guild_id=$2 FOR UPDATE""",
                    loan_id,
                    guild_id,
                )
                if (
                    not loan
                    or loan["account_id"] != acct["id"]
                    or loan["status"] != "approved"
                ):
                    raise ValueError("상환 가능한 본인 대출을 찾을 수 없습니다.")
                payment = min(amount, int(loan["amount_due"]))
                await ensure_balance(conn, acct["id"], loan["currency_id"])
                balance_row = await conn.fetchrow(
                    "SELECT wallet FROM bank_balances WHERE account_id=$1 AND currency_id=$2 FOR UPDATE",
                    acct["id"],
                    loan["currency_id"],
                )
                if int(balance_row["wallet"]) < payment:
                    raise ValueError("지갑 잔액이 부족합니다.")
                remaining = int(loan["amount_due"]) - payment
                await conn.execute(
                    "UPDATE bank_balances SET wallet=wallet-$1 WHERE account_id=$2 AND currency_id=$3",
                    payment,
                    acct["id"],
                    loan["currency_id"],
                )
                await conn.execute(
                    """UPDATE bank_loans SET amount_due=$1,status=$2,
                         collateral_status=CASE WHEN $2='repaid' AND loan_type='collateral' THEN 'return_due' ELSE collateral_status END
                       WHERE id=$3""",
                    remaining,
                    "repaid" if remaining == 0 else "approved",
                    loan_id,
                )
                if remaining == 0:
                    paid_at = datetime.now(UTC)
                    due_at = loan["due_at"]
                    credit_delta = completed_loan_credit_delta(due_at, paid_at)
                    old_score = int(acct["credit_score"])
                    new_score = min(100, old_score + credit_delta)
                    earned_points = new_score - old_score
                    if earned_points:
                        await conn.execute(
                            "UPDATE bank_accounts SET credit_score=$1 WHERE id=$2",
                            new_score,
                            acct["id"],
                        )
                        await conn.execute(
                            """INSERT INTO bank_credit_score_history
                                 (guild_id,actor_discord_user_id,target_discord_user_id,
                                  old_score,new_score,reason)
                               VALUES ($1,$2,$3,$4,$5,$6)""",
                            guild_id,
                            str(interaction.user.id),
                            str(interaction.user.id),
                            old_score,
                            new_score,
                            (
                                "대출 기한 내 완납 (+3점)"
                                + (" · 조기 상환 추가 (+1점)" if due_at and paid_at < due_at else "")
                            ),
                        )
                await record_transaction(
                    conn,
                    guild_id,
                    "loan_repayment",
                    loan["currency_id"],
                    payment,
                    actor_id=acct["id"],
                    target_id=acct["id"],
                    description=f"대출 #{loan_id} 상환",
                )
        score_message = (
            f" 신용점수 +{earned_points}점 반영했습니다."
            if earned_points
            else ""
        )
        await send_private(
            interaction,
            f"{fmt(payment)} 상환했습니다. 남은 원리금: {fmt(remaining)}.{score_message}",
        )

    await safe_command(interaction, run)


@loan_group.command(name="extend", description="골드 이상: 대출 기간을 연장합니다")
async def loan_extend(
    interaction: discord.Interaction, loan_id: app_commands.Range[int, 1, 2147483647]
) -> None:
    async def run():
        guild_id = require_guild(interaction)
        tier_key = tier_for(interaction.user)
        if not tier_at_least(tier_key, "gold"):
            raise ValueError("대출 기간 연장은 골드 등급 이상부터 사용할 수 있습니다.")
        async with pool.acquire() as conn:
            async with conn.transaction():
                acct = await account(
                    conn, guild_id, str(interaction.user.id), lock=True
                )
                loan = await conn.fetchrow(
                    "SELECT id,account_id,due_at,extension_count,status FROM bank_loans WHERE id=$1 AND guild_id=$2 FOR UPDATE",
                    loan_id,
                    guild_id,
                )
                if (
                    not loan
                    or loan["account_id"] != acct["id"]
                    or loan["status"] != "approved"
                    or not loan["due_at"]
                ):
                    raise ValueError("연장할 수 있는 본인 대출을 찾을 수 없습니다.")
                settings = await conn.fetchrow(
                    "SELECT loan_extension_days,loan_extension_limit FROM bank_tier_settings WHERE guild_id=$1",
                    guild_id,
                )
                days, limit = (
                    settings["loan_extension_days"],
                    settings["loan_extension_limit"],
                )
                if days <= 0 or limit <= 0:
                    raise ValueError(
                        "관리자가 대출 연장 기간과 횟수를 아직 설정하지 않았습니다."
                    )
                if loan["extension_count"] >= limit:
                    raise ValueError("이 대출은 설정된 연장 횟수를 모두 사용했습니다.")
                updated = await conn.fetchrow(
                    """UPDATE bank_loans SET due_at=GREATEST(due_at,now())+($1::int*INTERVAL '1 day'),
                         extension_count=extension_count+1 WHERE id=$2 RETURNING due_at""",
                    days,
                    loan_id,
                )
                await conn.execute(
                    "INSERT INTO bank_loan_extensions (loan_id,discord_user_id,days,old_due_at,new_due_at) VALUES ($1,$2,$3,$4,$5)",
                    loan_id,
                    str(interaction.user.id),
                    days,
                    loan["due_at"],
                    updated["due_at"],
                )
        await send_private(
            interaction,
            f"대출 #{loan_id} 만기를 {days}일 연장했습니다. 새 만기: <t:{int(updated['due_at'].timestamp())}:F>",
        )

    await safe_command(interaction, run)


@loan_group.command(name="queue", description="관리자: 심사 대기 대출 목록")
@app_commands.checks.has_permissions(administrator=True)
async def loan_queue(interaction: discord.Interaction) -> None:
    async def run():
        guild_id = require_guild(interaction)
        async with pool.acquire() as conn:
            rows = await conn.fetch(
                """SELECT l.id,a.discord_user_id,l.loan_type,l.requested_tier,l.principal,
                          l.collateral_item,l.collateral_quantity,l.created_at
                     FROM bank_loans l JOIN bank_accounts a ON a.id=l.account_id
                    WHERE l.guild_id=$1 AND l.status='pending'
                    ORDER BY CASE l.requested_tier WHEN 'vip' THEN 0 WHEN 'ace' THEN 1 ELSE 2 END,l.created_at LIMIT 30""",
                guild_id,
            )
        text = (
            "\n".join(
                f"#{row['id']} <@{row['discord_user_id']}> · {TIER_NAME.get(row['requested_tier'], '브론즈')} · "
                f"{'담보 ' + str(row['collateral_item']) + ' ' + fmt(row['collateral_quantity']) + '개' if row['loan_type'] == 'collateral' else '신용'} · {fmt(row['principal'])}벨"
                for row in rows
            )
            or "심사 대기 대출이 없습니다."
        )
        await send_private(interaction, text)

    await safe_command(interaction, run)


async def review_loan(
    interaction: discord.Interaction,
    loan_id: int,
    approve: bool,
    reason: str = "",
    verified_value: int | None = None,
) -> None:
    guild_id = require_guild(interaction)
    async with pool.acquire() as conn:
        async with conn.transaction():
            actor = await get_or_create_account(
                conn, guild_id, str(interaction.user.id)
            )
            loan = await conn.fetchrow(
                """SELECT l.id,l.account_id,l.currency_id,l.principal,l.status,l.loan_type,l.requested_tier,
                          l.collateral_item,l.collateral_quantity,a.discord_user_id,a.credit_score,a.frozen
                     FROM bank_loans l JOIN bank_accounts a ON a.id=l.account_id
                    WHERE l.id=$1 AND l.guild_id=$2 FOR UPDATE""",
                loan_id,
                guild_id,
            )
            if not loan or loan["status"] != "pending":
                raise ValueError("대기 중인 대출 신청을 찾을 수 없습니다.")
            if approve:
                if loan["loan_type"] == "collateral":
                    if not verified_value or verified_value <= 0:
                        raise ValueError(
                            "관리자가 게임에서 확인한 담보 가치를 입력해야 합니다."
                        )
                    if int(loan["principal"]) > verified_value:
                        raise ValueError("신청 금액이 확인된 담보 가치보다 큽니다.")
                elif verified_value is not None:
                    raise ValueError(
                        "신용 대출 승인에는 담보 가치를 입력할 수 없습니다."
                    )
                if loan["frozen"]:
                    raise ValueError("동결된 계좌에는 대출을 지급할 수 없습니다.")
                if loan["loan_type"] == "credit":
                    if not tier_at_least(loan["requested_tier"], "gold"):
                        raise ValueError(
                            "신용 대출은 골드 등급 이상만 승인할 수 있습니다."
                        )
                    await conn.execute(
                        "INSERT INTO bank_tier_settings (guild_id) VALUES ($1) ON CONFLICT DO NOTHING",
                        guild_id,
                    )
                    settings = await conn.fetchrow(
                        "SELECT platinum_loan_bonus,loan_term_days FROM bank_tier_settings WHERE guild_id=$1",
                        guild_id,
                    )
                    limit = credit_loan_limit(
                        loan["credit_score"],
                        int(settings["platinum_loan_bonus"])
                        if tier_at_least(loan["requested_tier"], "platinum")
                        else 0,
                    )
                    used = await conn.fetchval(
                        """SELECT COALESCE(SUM(CASE WHEN status='approved' THEN amount_due ELSE principal END),0)
                             FROM bank_loans WHERE guild_id=$1 AND account_id=$2 AND currency_id=$3
                               AND loan_type='credit' AND status IN ('pending','approved') AND id<>$4""",
                        guild_id,
                        loan["account_id"],
                        loan["currency_id"],
                        loan_id,
                    )
                    if int(used) + int(loan["principal"]) > limit:
                        raise ValueError(
                            "현재 신용 대출 한도를 초과해 승인할 수 없습니다."
                        )
                else:
                    await conn.execute(
                        "INSERT INTO bank_tier_settings (guild_id) VALUES ($1) ON CONFLICT DO NOTHING",
                        guild_id,
                    )
                    settings = await conn.fetchrow(
                        "SELECT loan_term_days FROM bank_tier_settings WHERE guild_id=$1",
                        guild_id,
                    )
                term = settings["loan_term_days"]
                due_at = datetime.now(UTC) + timedelta(days=term) if term > 0 else None
                await ensure_balance(conn, loan["account_id"], loan["currency_id"])
                await conn.execute(
                    "UPDATE bank_balances SET wallet=wallet+$1 WHERE account_id=$2 AND currency_id=$3",
                    loan["principal"],
                    loan["account_id"],
                    loan["currency_id"],
                )
                await conn.execute(
                    """UPDATE bank_loans SET status='approved',reviewed_at=now(),due_at=$2,collateral_value=$3,
                         collateral_status=CASE WHEN loan_type='collateral' THEN 'held' ELSE 'none' END WHERE id=$1""",
                    loan_id,
                    due_at,
                    verified_value,
                )
                await record_transaction(
                    conn,
                    guild_id,
                    "loan_disbursement",
                    loan["currency_id"],
                    int(loan["principal"]),
                    actor_id=actor["id"],
                    target_id=loan["account_id"],
                    description=f"대출 #{loan_id} 승인",
                )
            else:
                await conn.execute(
                    """UPDATE bank_loans SET status='rejected',reviewed_at=now(),
                         collateral_status=CASE WHEN loan_type='collateral' THEN 'rejected' ELSE 'none' END WHERE id=$1""",
                    loan_id,
                )
                await record_transaction(
                    conn,
                    guild_id,
                    "loan_rejected",
                    loan["currency_id"],
                    0,
                    actor_id=actor["id"],
                    target_id=loan["account_id"],
                    description=reason or f"대출 #{loan_id} 거절",
                )


@loan_group.command(name="approve", description="대출 신청을 승인합니다")
@app_commands.checks.has_permissions(administrator=True)
@app_commands.describe(verified_value="담보 대출만 입력: 게임에서 확인한 담보 가치")
async def loan_approve(
    interaction: discord.Interaction,
    loan_id: app_commands.Range[int, 1, 2147483647],
    verified_value: app_commands.Range[int, 1, 2147483647] | None = None,
) -> None:
    async def run():
        await review_loan(interaction, loan_id, True, verified_value=verified_value)
        await send_private(
            interaction,
            f"대출 #{loan_id}을 승인하고 지급했습니다."
            + (
                f" 확인 담보 가치 {fmt(verified_value)}벨."
                if verified_value is not None
                else ""
            ),
        )

    await safe_command(interaction, run)


@loan_group.command(name="reject", description="대출 신청을 거절합니다")
@app_commands.checks.has_permissions(administrator=True)
async def loan_reject(
    interaction: discord.Interaction,
    loan_id: app_commands.Range[int, 1, 2147483647],
    reason: str,
) -> None:
    async def run():
        await review_loan(interaction, loan_id, False, reason)
        await send_private(interaction, f"대출 #{loan_id} 신청을 거절했습니다.")

    await safe_command(interaction, run)


@loan_group.command(
    name="collateral", description="담보 반환 또는 연체 담보 회수를 기록합니다"
)
@app_commands.checks.has_permissions(administrator=True)
@app_commands.choices(
    action=[
        app_commands.Choice(name="반환", value="return"),
        app_commands.Choice(name="연체 담보 회수", value="seize"),
    ]
)
async def collateral_return(
    interaction: discord.Interaction,
    loan_id: app_commands.Range[int, 1, 2147483647],
    action: app_commands.Choice[str],
    reason: str,
) -> None:
    async def run():
        guild_id = require_guild(interaction)
        async with pool.acquire() as conn:
            async with conn.transaction():
                loan = await conn.fetchrow(
                    """SELECT l.id,a.id account_id,a.discord_user_id,a.credit_score,
                              l.loan_type,l.status,l.due_at,l.collateral_item,
                              l.collateral_quantity,l.collateral_status,
                              COALESCE(l.credit_overdue_stage,0) credit_overdue_stage
                         FROM bank_loans l JOIN bank_accounts a ON a.id=l.account_id
                        WHERE l.id=$1 AND l.guild_id=$2 FOR UPDATE""",
                    loan_id,
                    guild_id,
                )
                if not loan or loan["loan_type"] != "collateral":
                    raise ValueError("해당 담보 대출을 찾을 수 없습니다.")
                if action.value == "return":
                    if (
                        loan["status"] != "repaid"
                        or loan["collateral_status"] != "return_due"
                    ):
                        raise ValueError("반환 가능한 상환 완료 담보를 찾을 수 없습니다.")
                    await conn.execute(
                        "UPDATE bank_loans SET collateral_status='returned' WHERE id=$1",
                        loan_id,
                    )
                    operation = "collateral_return"
                    result = "반환"
                    score_deducted = False
                else:
                    if (
                        loan["status"] != "approved"
                        or loan["collateral_status"] != "held"
                        or loan["due_at"] is None
                        or loan["due_at"] > datetime.now(UTC)
                    ):
                        raise ValueError("기한이 지난 보관 중인 담보를 찾을 수 없습니다.")
                    already_penalized = int(loan["credit_overdue_stage"] or 0) >= 1
                    await conn.execute(
                        """UPDATE bank_loans SET status='defaulted',
                                  collateral_status='seized',
                                  credit_overdue_penalty_applied=true,
                                  credit_overdue_stage=GREATEST(COALESCE(credit_overdue_stage,0),1)
                            WHERE id=$1""",
                        loan_id,
                    )
                    score_deducted = False
                    if not already_penalized:
                        old_score = int(loan["credit_score"])
                        new_score = max(0, old_score - 5)
                        if new_score != old_score:
                            score_deducted = True
                            await conn.execute(
                                "UPDATE bank_accounts SET credit_score=$1 WHERE id=$2",
                                new_score,
                                loan["account_id"],
                            )
                            await conn.execute(
                                """INSERT INTO bank_credit_score_history
                                     (guild_id,actor_discord_user_id,target_discord_user_id,
                                      old_score,new_score,reason)
                                   VALUES ($1,$2,$3,$4,$5,$6)""",
                                guild_id,
                                str(interaction.user.id),
                                loan["discord_user_id"],
                                old_score,
                                new_score,
                                f"담보 대출 #{loan_id} 연체 및 담보 회수 (-5점): {reason}",
                            )
                    operation = "collateral_seized"
                    result = "회수"
                await conn.execute(
                    """INSERT INTO bank_vault_history
                         (guild_id,actor_discord_user_id,target_discord_user_id,item_name,quantity,operation,reason)
                       VALUES ($1,$2,$3,$4,$5,$6,$7)""",
                    guild_id,
                    str(interaction.user.id),
                    loan["discord_user_id"],
                    loan["collateral_item"],
                    loan["collateral_quantity"],
                    operation,
                    reason,
                )
        await send_private(
            interaction,
            f"대출 #{loan_id} 담보 {result}을 기록했습니다: "
            f"{loan['collateral_item']} {fmt(loan['collateral_quantity'])}개 · "
            f"<@{loan['discord_user_id']}>"
            + (" · 신용점수 -5점" if action.value == "seize" and score_deducted else ""),
        )

    await safe_command(interaction, run)


bot.tree.add_command(loan_group)


credit_group = app_commands.Group(
    name="credit", description="관리자: 신용점수를 조정합니다"
)


@credit_group.command(
    name="set", description="관리자 재량으로 신용점수를 직접 설정합니다"
)
@app_commands.checks.has_permissions(administrator=True)
async def credit_set(
    interaction: discord.Interaction,
    user: discord.User,
    score: app_commands.Range[int, 0, 100],
    reason: str,
) -> None:
    async def run():
        guild_id = require_guild(interaction)
        async with pool.acquire() as conn:
            async with conn.transaction():
                target = await account(
                    conn, guild_id, str(user.id), lock=True, allow_frozen=True
                )
                old_score = target["credit_score"]
                await conn.execute(
                    "UPDATE bank_accounts SET credit_score=$1 WHERE id=$2",
                    score,
                    target["id"],
                )
                await conn.execute(
                    """INSERT INTO bank_credit_score_history
                         (guild_id,actor_discord_user_id,target_discord_user_id,old_score,new_score,reason)
                       VALUES ($1,$2,$3,$4,$5,$6)""",
                    guild_id,
                    str(interaction.user.id),
                    str(user.id),
                    old_score,
                    score,
                    reason,
                )
        await send_private(
            interaction,
            f"<@{user.id}> 신용점수를 {old_score}점에서 {score}점으로 변경했습니다. 사유: {reason}",
        )

    await safe_command(interaction, run)


@credit_group.command(
    name="adjust", description="규정에 따른 신용점수 증감 사유를 선택합니다"
)
@app_commands.checks.has_permissions(administrator=True)
@app_commands.choices(
    adjustment=[
        app_commands.Choice(name=label, value=key)
        for key, (label, _) in CREDIT_ADJUSTMENTS.items()
    ]
)
async def credit_adjust(
    interaction: discord.Interaction,
    user: discord.User,
    adjustment: app_commands.Choice[str],
    detail: str,
) -> None:
    async def run():
        guild_id = require_guild(interaction)
        label, delta = CREDIT_ADJUSTMENTS[adjustment.value]
        reason = f"{label} · {detail}"
        async with pool.acquire() as conn:
            async with conn.transaction():
                target = await account(
                    conn, guild_id, str(user.id), lock=True, allow_frozen=True
                )
                old_score = target["credit_score"]
                score = max(0, min(100, old_score + delta))
                actual = score - old_score
                await conn.execute(
                    "UPDATE bank_accounts SET credit_score=$1 WHERE id=$2",
                    score,
                    target["id"],
                )
                await conn.execute(
                    """INSERT INTO bank_credit_score_history
                         (guild_id,actor_discord_user_id,target_discord_user_id,old_score,new_score,reason)
                       VALUES ($1,$2,$3,$4,$5,$6)""",
                    guild_id,
                    str(interaction.user.id),
                    str(user.id),
                    old_score,
                    score,
                    reason,
                )
        await send_private(
            interaction,
            f"<@{user.id}> 신용점수 {old_score}점 → {score}점 ({signed(actual)}점 반영). 사유: {reason}",
        )

    await safe_command(interaction, run)


bot.tree.add_command(credit_group)


currency_group = app_commands.Group(name="currency", description="재화·환율·이자 관리")


@currency_group.command(
    name="list", description="활성 재화·환율·일일 이자율을 확인합니다"
)
async def currency_list(interaction: discord.Interaction) -> None:
    async def run():
        guild_id = require_guild(interaction)
        async with pool.acquire() as conn:
            await base_currency(conn, guild_id)
            rows = await conn.fetch(
                """SELECT name,symbol,exchange_value,deposit_rate,loan_rate,is_base
                     FROM bank_currencies WHERE guild_id=$1 AND active=true
                    ORDER BY is_base DESC,name""",
                guild_id,
            )
        text = (
            "\n".join(
                f"**{row['name']}** ({row['symbol']}) · 환전가치 {row['exchange_value']:.2f}"
                f"{' · 기본재화' if row['is_base'] else ''} · 일 예금 {row['deposit_rate']:.2f}% · 일 대출 {row['loan_rate']:.2f}%"
                for row in rows
            )
            or "활성 재화가 없습니다."
        )
        await send_private(interaction, text)

    await safe_command(interaction, run)


@currency_group.command(
    name="create", description="재화를 생성하거나 입력한 설정만 변경합니다"
)
@app_commands.checks.has_permissions(administrator=True)
async def currency_create(
    interaction: discord.Interaction,
    name: str,
    symbol: str | None = None,
    value: app_commands.Range[float, 0.000001, 1000000.0] | None = None,
    deposit_rate: app_commands.Range[float, 0.0, 100.0] | None = None,
    loan_rate: app_commands.Range[float, 0.0, 100.0] | None = None,
) -> None:
    async def run():
        guild_id = require_guild(interaction)
        currency_name = name.strip().lower()
        currency_symbol = symbol.strip() if symbol is not None else None
        if currency_symbol == "":
            raise ValueError("재화 기호를 입력해 주세요.")
        async with pool.acquire() as conn:
            existing = await conn.fetchrow(
                "SELECT id FROM bank_currencies WHERE guild_id=$1 AND name=$2",
                guild_id,
                currency_name,
            )
            if existing is None and currency_symbol is None:
                raise ValueError("새 재화를 등록하려면 재화 기호를 입력해 주세요.")
            if existing is not None and all(
                setting is None
                for setting in (currency_symbol, value, deposit_rate, loan_rate)
            ):
                raise ValueError("변경할 설정을 하나 이상 입력해 주세요.")
            row = await conn.fetchrow(
                """INSERT INTO bank_currencies
                     (guild_id,name,symbol,exchange_value,deposit_rate,loan_rate,active)
                   VALUES ($1,$2,$3,$4,$5,$6,true)
                   ON CONFLICT (guild_id,name) DO UPDATE SET
                     symbol=COALESCE($7,bank_currencies.symbol),
                     exchange_value=COALESCE($8,bank_currencies.exchange_value),
                     deposit_rate=COALESCE($9,bank_currencies.deposit_rate),
                     loan_rate=COALESCE($10,bank_currencies.loan_rate),active=true
                   RETURNING name,symbol,exchange_value,deposit_rate,loan_rate""",
                guild_id,
                currency_name,
                currency_symbol or "",
                value if value is not None else 1,
                deposit_rate if deposit_rate is not None else 0.2,
                loan_rate if loan_rate is not None else 0,
                currency_symbol,
                value,
                deposit_rate,
                loan_rate,
            )
        await send_private(
            interaction,
            f"재화 {row['name']} ({row['symbol']}) 설정을 저장했습니다. 환전가치 {row['exchange_value']} · 예금 이자 {row['deposit_rate']}% · 대출 이자 {row['loan_rate']}%.",
        )

    await safe_command(interaction, run)


@currency_group.command(name="setbase", description="관리자: 기본재화를 지정합니다")
@app_commands.checks.has_permissions(administrator=True)
async def currency_setbase(interaction: discord.Interaction, currency: str) -> None:
    async def run():
        guild_id = require_guild(interaction)
        async with pool.acquire() as conn:
            async with conn.transaction():
                await lock_base_currency(conn, guild_id)
                selected = await get_currency(conn, guild_id, currency, lock=True)
                current_base = await base_currency(conn, guild_id, lock=True)
                already_base = selected["id"] == current_base["id"]
                if not already_base:
                    await conn.execute(
                        "UPDATE bank_currencies SET is_base=false WHERE guild_id=$1",
                        guild_id,
                    )
                    await conn.execute(
                        "UPDATE bank_currencies SET is_base=true WHERE id=$1",
                        selected["id"],
                    )
        await send_private(
            interaction,
            f"현재 기본재화는 `{selected['name']}`입니다."
            if already_base
            else f"기본재화를 `{selected['name']}`로 지정했습니다.",
        )

    await safe_command(interaction, run)


async def request_currency_deactivation(
    interaction: discord.Interaction, currency: str, reason: str
) -> None:
    guild_id = require_guild(interaction)

    async def action():
        async with pool.acquire() as conn:
            async with conn.transaction():
                selected = await get_currency(conn, guild_id, currency, lock=True)
                if selected["is_base"]:
                    raise ValueError("기본재화는 사용 중지할 수 없습니다.")
                if is_coin_currency(selected):
                    raise ValueError("COIN 재화는 주식 및 게임 거래 재화이므로 사용 중지할 수 없습니다.")
                in_use = await conn.fetchval(
                    """SELECT 1 FROM bank_balances WHERE currency_id=$1 AND (wallet<>0 OR deposit<>0)
                       UNION ALL SELECT 1 FROM bank_loans WHERE currency_id=$1 AND status IN ('pending','approved') LIMIT 1""",
                    selected["id"],
                )
                if in_use:
                    raise ValueError(
                        "잔액이나 진행 중인 대출이 남아 있어 사용 중지할 수 없습니다."
                    )
                await conn.execute(
                    "UPDATE bank_currencies SET active=false WHERE id=$1",
                    selected["id"],
                )
        return f"재화 `{selected['name']}`를 사용 중지했습니다. 사유: {reason}"

    await send_public(
        interaction,
        f"재화 `{currency}`를 사용 중지합니다. 잔액과 거래 기록은 보존됩니다. 사유: {reason}",
        view=ConfirmActionView(interaction.user.id, action),
    )


@currency_group.command(name="remove", description="관리자: 재화를 비활성화합니다")
@app_commands.checks.has_permissions(administrator=True)
async def currency_remove(
    interaction: discord.Interaction, currency: str, reason: str
) -> None:
    await request_currency_deactivation(interaction, currency, reason)


bot.tree.add_command(currency_group)


class ConfirmActionView(discord.ui.View):
    def __init__(self, actor_id: int, action):
        super().__init__(timeout=120)
        self.actor_id = actor_id
        self.action = action

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.actor_id:
            await send_public(
                interaction, "이 확인 버튼은 요청한 관리자만 사용할 수 있습니다."
            )
            return False
        return True

    @discord.ui.button(label="확인 / Confirm", style=discord.ButtonStyle.success)
    async def confirm(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ) -> None:
        language = await get_user_language(interaction.user.id)
        if not has_server_admin_access(interaction.user):
            await interaction.response.edit_message(
                embed=build_message_embed(
                    translate_message(
                        "관리자 권한이 확인되지 않아 실행하지 않았습니다.",
                        language,
                    )
                ),
                view=None,
            )
            return
        try:
            result = await self.action()
            await interaction.response.edit_message(
                embed=build_message_embed(translate_message(result, language)),
                view=None,
            )
        except ValueError as error:
            language = await get_user_language(interaction.user.id)
            await interaction.response.edit_message(
                embed=build_message_embed(translate_message(str(error), language)),
                view=None,
            )
        except Exception:
            logger.exception("Confirmed action failed")
            language = await get_user_language(interaction.user.id)
            await interaction.response.edit_message(
                embed=build_message_embed(
                    translate_message(
                        "작업을 완료하지 못했습니다. 관리자에게 문의하세요.",
                        language,
                    )
                ),
                view=None,
            )

    @discord.ui.button(label="취소 / Cancel", style=discord.ButtonStyle.secondary)
    async def cancel(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ) -> None:
        await interaction.response.edit_message(
            embed=build_message_embed("작업을 취소했습니다."),
            view=None,
        )


async def change_money(
    guild_id: str,
    actor_user_id: str,
    target_user_id: str,
    currency_name: str,
    amount: int,
    operation: str,
    reason: str,
) -> asyncpg.Record:
    async with pool.acquire() as conn:
        async with conn.transaction():
            actor = await get_or_create_account(conn, guild_id, actor_user_id)
            target = await account(
                conn, guild_id, target_user_id, lock=True, allow_frozen=True
            )
            currency_row = await get_currency(conn, guild_id, currency_name, lock=True)
            await ensure_balance(conn, target["id"], currency_row["id"])
            balance_row = await conn.fetchrow(
                "SELECT wallet FROM bank_balances WHERE account_id=$1 AND currency_id=$2 FOR UPDATE",
                target["id"],
                currency_row["id"],
            )
            if operation == "confiscate" and int(balance_row["wallet"]) < amount:
                raise ValueError("대상 사용자의 지갑 잔액이 부족합니다.")
            if operation == "mint":
                await conn.execute(
                    "UPDATE bank_balances SET wallet=wallet+$1 WHERE account_id=$2 AND currency_id=$3",
                    amount,
                    target["id"],
                    currency_row["id"],
                )
            else:
                await conn.execute(
                    "UPDATE bank_balances SET wallet=wallet-$1 WHERE account_id=$2 AND currency_id=$3",
                    amount,
                    target["id"],
                    currency_row["id"],
                )
            await record_transaction(
                conn,
                guild_id,
                operation,
                currency_row["id"],
                amount,
                actor_id=actor["id"],
                target_id=target["id"],
                description=reason,
            )
    return currency_row


async def request_money_change(
    interaction: discord.Interaction,
    operation: str,
    user: discord.User,
    currency: str,
    amount: int,
    reason: str,
) -> None:
    guild_id = require_guild(interaction)

    async def action():
        currency_row = await change_money(
            guild_id,
            str(interaction.user.id),
            str(user.id),
            currency,
            amount,
            operation,
            reason,
        )
        return f"{'지급' if operation == 'mint' else '회수'} 완료: <@{user.id}> · {fmt(amount)} {currency_row['symbol']} · 사유: {reason}"

    await send_public(
        interaction,
        f"<@{user.id}>에게 {fmt(amount)} {currency}를 "
        f"{'지급' if operation == 'mint' else '회수'}합니다. 사유: {reason}",
        view=ConfirmActionView(interaction.user.id, action),
    )


@bot.tree.command(
    name="mint", description="관리자: 게임 내 인증을 마친 재화를 지급합니다"
)
@app_commands.checks.has_permissions(administrator=True)
async def mint(
    interaction: discord.Interaction,
    user: discord.User,
    currency: str,
    amount: app_commands.Range[int, 1, 2147483647],
    reason: str,
) -> None:
    await request_money_change(interaction, "mint", user, currency, amount, reason)


@bot.tree.command(name="confiscate", description="관리자: 재화를 회수합니다")
@app_commands.checks.has_permissions(administrator=True)
async def confiscate(
    interaction: discord.Interaction,
    user: discord.User,
    currency: str,
    amount: app_commands.Range[int, 1, 2147483647],
    reason: str,
) -> None:
    await request_money_change(
        interaction, "confiscate", user, currency, amount, reason
    )


async def cancel_user_orders(
    conn: asyncpg.Connection,
    guild_id: str,
    account_id: int,
    stock_id: int | None = None,
) -> int:
    coin = await coin_currency(conn, guild_id)
    orders = await conn.fetch(
        """SELECT id,side,remaining,limit_price FROM bank_stock_orders
            WHERE guild_id=$1 AND account_id=$2 AND status IN ('open','partial')
              AND ($3::int IS NULL OR stock_id=$3) FOR UPDATE""",
        guild_id,
        account_id,
        stock_id,
    )
    for order in orders:
        if order["side"] == "buy":
            refund = order["remaining"] * order["limit_price"]
            await conn.execute(
                """INSERT INTO bank_balances (account_id,currency_id,wallet) VALUES ($1,$2,$3)
                   ON CONFLICT (account_id,currency_id)
                   DO UPDATE SET wallet=bank_balances.wallet+EXCLUDED.wallet""",
                account_id,
                coin["id"],
                refund,
            )
        await conn.execute(
            "UPDATE bank_stock_orders SET status='cancelled',remaining=0 WHERE id=$1",
            order["id"],
        )
    return len(orders)


@bot.tree.command(name="freeze", description="관리자: 계좌를 동결합니다")
@app_commands.checks.has_permissions(administrator=True)
async def freeze(
    interaction: discord.Interaction, user: discord.User, reason: str
) -> None:
    await set_frozen(interaction, user, True, reason)


@bot.tree.command(name="unfreeze", description="관리자: 계좌 동결을 해제합니다")
@app_commands.checks.has_permissions(administrator=True)
async def unfreeze(
    interaction: discord.Interaction, user: discord.User, reason: str
) -> None:
    await set_frozen(interaction, user, False, reason)


async def set_frozen(
    interaction: discord.Interaction, user: discord.User, frozen: bool, reason: str
) -> None:
    async def run():
        guild_id = require_guild(interaction)
        async with pool.acquire() as conn:
            async with conn.transaction():
                actor = await get_or_create_account(
                    conn, guild_id, str(interaction.user.id)
                )
                target = await account(
                    conn, guild_id, str(user.id), lock=True, allow_frozen=True
                )
                if actor["id"] == target["id"]:
                    raise ValueError("본인 계좌 상태는 변경할 수 없습니다.")
                await conn.execute(
                    "UPDATE bank_accounts SET frozen=$1 WHERE id=$2",
                    frozen,
                    target["id"],
                )
                cancelled = (
                    await cancel_user_orders(conn, guild_id, target["id"])
                    if frozen
                    else 0
                )
                base = await base_currency(conn, guild_id)
                await record_transaction(
                    conn,
                    guild_id,
                    "account_frozen" if frozen else "account_unfrozen",
                    base["id"],
                    0,
                    actor_id=actor["id"],
                    target_id=target["id"],
                    description=reason,
                )
        await send_private(
            interaction,
            f"<@{user.id}> 계좌를 {'동결했습니다. 미체결 주식 주문 ' + str(cancelled) + '건을 취소했습니다.' if frozen else '해제했습니다.'}",
        )

    await safe_command(interaction, run)


@bot.tree.command(
    name="supply", description="관리자: 전체 계좌의 지갑·예금 통화량을 확인합니다"
)
@app_commands.checks.has_permissions(administrator=True)
async def supply(interaction: discord.Interaction, currency: str) -> None:
    async def run():
        guild_id = require_guild(interaction)
        async with pool.acquire() as conn:
            currency_row = await get_currency(conn, guild_id, currency)
            total = await conn.fetchval(
                "SELECT COALESCE(SUM(wallet+deposit),0) FROM bank_balances WHERE currency_id=$1",
                currency_row["id"],
            )
        await send_private(
            interaction,
            f"{currency_row['name']} 통화량: {fmt(total)} {currency_row['symbol']} (전체 계좌의 지갑 + 예금 합계).",
        )

    await safe_command(interaction, run)


TIER_SETTING_COLUMNS = {
    "platinum_loan_bonus": "platinum_loan_bonus",
    "vip_deposit_rate_bonus": "vip_deposit_rate_bonus",
    "bronze_storage_limit": "bronze_storage_limit",
    "silver_storage_limit": "silver_storage_limit",
    "gold_storage_limit": "gold_storage_limit",
    "platinum_storage_limit": "platinum_storage_limit",
    "ace_storage_limit": "ace_storage_limit",
    "vip_storage_limit": "vip_storage_limit",
    "loan_term_days": "loan_term_days",
    "loan_extension_days": "loan_extension_days",
    "loan_extension_limit": "loan_extension_limit",
}
TIER_SETTING_LABELS = {
    "platinum_loan_bonus": "플래티넘 이상 신용대출 추가 한도",
    "vip_deposit_rate_bonus": "VIP 예금 추가 일일 이자율",
    "bronze_storage_limit": "브론즈 보관 한도",
    "silver_storage_limit": "실버 보관 한도",
    "gold_storage_limit": "골드 보관 한도",
    "platinum_storage_limit": "플래티넘 보관 한도",
    "ace_storage_limit": "에이스 보관 한도",
    "vip_storage_limit": "VIP 보관 한도",
    "loan_term_days": "신규 대출 기본 기간",
    "loan_extension": "대출 연장 기간과 횟수",
}


async def load_tier_settings(guild_id: str) -> asyncpg.Record:
    async with pool.acquire() as conn:
        await conn.execute(
            "INSERT INTO bank_tier_settings (guild_id) VALUES ($1) ON CONFLICT DO NOTHING",
            guild_id,
        )
        return await conn.fetchrow(
            f"SELECT {','.join(TIER_SETTING_COLUMNS.values())} "
            "FROM bank_tier_settings WHERE guild_id=$1",
            guild_id,
        )


async def set_tier_settings(
    guild_id: str,
    actor_id: str,
    values: dict[str, int | float],
    reason: str,
) -> None:
    if not values or any(key not in TIER_SETTING_COLUMNS for key in values):
        raise ValueError("등급 혜택 설정 항목을 확인할 수 없습니다.")
    async with pool.acquire() as conn:
        async with conn.transaction():
            await conn.execute(
                "INSERT INTO bank_tier_settings (guild_id) VALUES ($1) ON CONFLICT DO NOTHING",
                guild_id,
            )
            for key, value in values.items():
                column = TIER_SETTING_COLUMNS[key]
                old_value = await conn.fetchval(
                    f"SELECT {column} FROM bank_tier_settings WHERE guild_id=$1",
                    guild_id,
                )
                await conn.execute(
                    f"UPDATE bank_tier_settings SET {column}=$1,created_at=now() WHERE guild_id=$2",
                    value,
                    guild_id,
                )
                await conn.execute(
                    """INSERT INTO bank_tier_setting_history
                         (guild_id,actor_discord_user_id,setting_key,old_value,new_value,reason)
                       VALUES ($1,$2,$3,$4,$5,$6)""",
                    guild_id,
                    actor_id,
                    key,
                    str(old_value),
                    str(value),
                    reason,
                )


def tier_setting_display(key: str, settings: dict[str, object]) -> str:
    if key == "loan_extension":
        return (
            f"{fmt(settings['loan_extension_days'])}일씩 "
            f"최대 {fmt(settings['loan_extension_limit'])}회"
        )
    value = settings[key]
    if key == "vip_deposit_rate_bonus":
        return f"{value}%p"
    if key.endswith("_storage_limit"):
        return f"{fmt(value)}개"
    if key == "platinum_loan_bonus":
        return f"{fmt(value)}벨"
    if key == "loan_term_days":
        return f"{fmt(value)}일"
    return str(value)


def tier_setting_select_options(
    settings: dict[str, object],
) -> list[discord.SelectOption]:
    return [
        discord.SelectOption(
            label=TIER_SETTING_LABELS[key],
            value=key,
            description=f"현재 설정: {tier_setting_display(key, settings)}",
        )
        for key in TIER_SETTING_LABELS
    ]


def parse_tier_setting_value(key: str, raw_value: str) -> int | float:
    try:
        value: int | float
        if key == "vip_deposit_rate_bonus":
            value = float(raw_value.strip())
            if not math.isfinite(value):
                raise ValueError
        else:
            value = int(raw_value.strip())
    except (TypeError, ValueError):
        raise ValueError("숫자 형식으로 입력해 주세요.") from None

    if key == "vip_deposit_rate_bonus":
        minimum, maximum = 0, 100
    elif key.endswith("_storage_limit") or key == "platinum_loan_bonus":
        minimum, maximum = 0, 2_147_483_647
    elif key == "loan_term_days" or key == "loan_extension_days":
        minimum, maximum = 0, 3650
    elif key == "loan_extension_limit":
        minimum, maximum = 0, 10
    else:
        raise ValueError("등급 혜택 설정 항목을 확인할 수 없습니다.")
    if not minimum <= value <= maximum:
        raise ValueError(f"허용 범위는 {minimum}~{maximum}입니다.")
    return value


def build_tier_settings_embed(settings: dict[str, object]) -> discord.Embed:
    lines = [
        f"{TIER_SETTING_LABELS[key]}: {tier_setting_display(key, settings)}"
        for key in TIER_SETTING_LABELS
    ]
    return discord.Embed(
        title="등급별 혜택 설정",
        description=(
            "아래 선택 메뉴에서 바꿀 항목을 고르면 입력 창이 열립니다. "
            "저장 내용은 변경 이력에 기록됩니다.\n\n" + "\n".join(lines)
        ),
        color=BANK_GOLD,
    )


class TierSettingModal(discord.ui.Modal):
    def __init__(
        self,
        owner_id: int,
        guild_id: str,
        key: str,
        settings: dict[str, object],
    ):
        self.owner_id = owner_id
        self.guild_id = guild_id
        self.key = key
        super().__init__(title=TIER_SETTING_LABELS[key])

        self.value_input: discord.ui.TextInput | None = None
        self.days_input: discord.ui.TextInput | None = None
        self.limit_input: discord.ui.TextInput | None = None
        if key == "loan_extension":
            self.days_input = discord.ui.TextInput(
                label="1회 연장 일수 (0~3650)",
                default=str(settings["loan_extension_days"]),
                min_length=1,
                max_length=4,
            )
            self.limit_input = discord.ui.TextInput(
                label="최대 연장 횟수 (0~10)",
                default=str(settings["loan_extension_limit"]),
                min_length=1,
                max_length=2,
            )
            self.add_item(self.days_input)
            self.add_item(self.limit_input)
        else:
            setting_key = key
            self.value_input = discord.ui.TextInput(
                label=TIER_SETTING_LABELS[key],
                default=str(settings[setting_key]),
                min_length=1,
                max_length=16 if key == "vip_deposit_rate_bonus" else 10,
            )
            self.add_item(self.value_input)
        self.reason_input = discord.ui.TextInput(
            label="변경 사유 (선택)",
            required=False,
            max_length=300,
            style=discord.TextStyle.paragraph,
        )
        self.add_item(self.reason_input)

    async def on_submit(self, interaction: discord.Interaction) -> None:
        permissions = getattr(interaction.user, "guild_permissions", None)
        if (
            interaction.user.id != self.owner_id
            or str(interaction.guild_id or "") != self.guild_id
            or not permissions
            or not permissions.administrator
        ):
            await send_public(
                interaction,
                "서버 관리자만 설정을 저장할 수 있습니다.",
            )
            return

        try:
            if self.key == "loan_extension":
                if self.days_input is None or self.limit_input is None:
                    raise ValueError("입력 항목을 확인할 수 없습니다.")
                values = {
                    "loan_extension_days": parse_tier_setting_value(
                        "loan_extension_days", self.days_input.value
                    ),
                    "loan_extension_limit": parse_tier_setting_value(
                        "loan_extension_limit", self.limit_input.value
                    ),
                }
            else:
                if self.value_input is None:
                    raise ValueError("입력 항목을 확인할 수 없습니다.")
                values = {
                    self.key: parse_tier_setting_value(
                        self.key, self.value_input.value
                    )
                }
            reason = self.reason_input.value.strip() or "관리자 등급 혜택 설정"
            await set_tier_settings(
                self.guild_id,
                str(interaction.user.id),
                values,
                reason,
            )
        except ValueError as error:
            await send_public(interaction, str(error))
            return
        except asyncpg.PostgresError:
            logger.exception("Tier settings update failed")
            await send_public(
                interaction,
                "데이터베이스 문제로 저장하지 못했습니다. 잠시 후 다시 시도해 주세요.",
            )
            return

        if self.key == "loan_extension":
            confirmation = (
                f"대출 연장 기준을 {values['loan_extension_days']}일씩 "
                f"최대 {values['loan_extension_limit']}회로 저장했습니다."
            )
        else:
            value = next(iter(values.values()))
            confirmation = (
                f"{TIER_SETTING_LABELS[self.key]}을(를) "
                f"{tier_setting_display(self.key, {**values, **{self.key: value}})}로 저장했습니다."
            )
        await send_public(interaction, confirmation)


class TierSettingsView(discord.ui.View):
    def __init__(
        self,
        owner_id: int,
        guild_id: str,
        settings: dict[str, object],
    ):
        super().__init__(timeout=600)
        self.owner_id = owner_id
        self.guild_id = guild_id
        self.settings = settings
        selector = discord.ui.Select(
            placeholder="설정할 혜택을 선택하세요",
            min_values=1,
            max_values=1,
            options=tier_setting_select_options(settings),
        )

        async def open_setting(interaction: discord.Interaction) -> None:
            key = selector.values[0]
            current = await load_tier_settings(self.guild_id)
            await interaction.response.send_modal(
                TierSettingModal(
                    self.owner_id,
                    self.guild_id,
                    key,
                    dict(current),
                )
            )

        selector.callback = open_setting
        self.add_item(selector)

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if (
            interaction.user.id != self.owner_id
            or str(interaction.guild_id or "") != self.guild_id
        ):
            await send_public(
                interaction,
                "이 설정 화면을 연 관리자만 사용할 수 있습니다.",
            )
            return False
        permissions = getattr(interaction.user, "guild_permissions", None)
        if not permissions or not permissions.administrator:
            await send_public(
                interaction,
                "서버 관리자만 설정을 변경할 수 있습니다.",
            )
            return False
        return True


@bot.tree.command(
    name="tier-benefits", description="관리자: 한 화면에서 등급별 혜택을 설정합니다"
)
@app_commands.checks.has_permissions(administrator=True)
async def tier_settings_command(interaction: discord.Interaction) -> None:
    try:
        guild_id = require_guild(interaction)
        settings = dict(await load_tier_settings(guild_id))
        await send_public(
            interaction,
            embed=build_tier_settings_embed(settings),
            view=TierSettingsView(interaction.user.id, guild_id, settings),
        )
    except ValueError as error:
        await send_public(interaction, str(error))
    except asyncpg.PostgresError:
        logger.exception("Tier settings panel failed to load")
        await send_public(
            interaction,
            "데이터베이스 문제로 설정을 불러오지 못했습니다.",
        )


@bot.tree.command(
    name="tier-level",
    description="관리자: 대기 중인 신청을 확인해 캐릭터·리더보드 레벨을 지정합니다",
)
@app_commands.checks.has_permissions(administrator=True)
@app_commands.describe(
    member="레벨 신청을 승인할 사용자",
    character_level="신청을 검토해 지정할 캐릭터 레벨",
    leaderboard_level="확인한 리더보드 봇 레벨",
)
async def tier_level(
    interaction: discord.Interaction,
    member: discord.Member,
    character_level: app_commands.Range[int, 0, 10000],
    leaderboard_level: app_commands.Range[int, 0, 10000],
) -> None:
    async def run():
        if member.bot:
            raise ValueError("봇 계정의 레벨은 등록할 수 없습니다.")
        guild_id = require_guild(interaction)
        async with pool.acquire() as conn:
            async with conn.transaction():
                request = await conn.fetchrow(
                    """SELECT id,requested_level FROM bank_tier_level_requests
                        WHERE guild_id=$1 AND discord_user_id=$2 AND status='pending'
                        FOR UPDATE""",
                    guild_id,
                    str(member.id),
                )
                if not request:
                    raise ValueError(
                        "이 사용자에게 처리 대기 중인 캐릭터 레벨 신청이 없습니다."
                    )
                await conn.execute(
                    """INSERT INTO bank_tier_member_progress
                         (guild_id,discord_user_id,character_level,leaderboard_level,updated_by)
                       VALUES ($1,$2,$3,$4,$5)
                       ON CONFLICT (guild_id,discord_user_id)
                       DO UPDATE SET character_level=EXCLUDED.character_level,
                                     leaderboard_level=EXCLUDED.leaderboard_level,
                                     updated_by=EXCLUDED.updated_by,updated_at=now()""",
                    guild_id,
                    str(member.id),
                    character_level,
                    leaderboard_level,
                    str(interaction.user.id),
                )
                await conn.execute(
                    """UPDATE bank_tier_level_requests
                          SET status='approved',assigned_level=$1,reviewed_by=$2,
                              review_note='',reviewed_at=now()
                        WHERE id=$3""",
                    character_level,
                    str(interaction.user.id),
                    request["id"],
                )
        new_tier = tier_for(member)
        await sync_tier(guild_id, str(member.id), new_tier)
        progress = await load_member_tier_progress(guild_id, str(member.id))
        await send_private(
            interaction,
            f"캐릭터 레벨 신청 #{request['id']} 승인 완료 · <@{member.id}> "
            f"신청 {fmt(request['requested_level'])} → 확인 {character_level} · "
            f"리더보드 {leaderboard_level}. 현재 등급 {TIER_NAME[new_tier]} · "
            f"기본 은행 명령 {len(set(progress['used_commands']).intersection(BASIC_TIER_USAGE_KEYS))}/5 · "
            f"완료 거래 {fmt(progress['bank_transactions'])}/10 · "
            f"벨 예금 {fmt(progress['bell_savings'])}/200,000.",
        )

    await safe_command(interaction, run)


@bot.tree.command(
    name="tier-requests",
    description="관리자: 캐릭터 레벨 신청 대기 목록을 확인합니다",
)
@app_commands.checks.has_permissions(administrator=True)
async def tier_level_requests(interaction: discord.Interaction) -> None:
    async def run():
        guild_id = require_guild(interaction)
        async with pool.acquire() as conn:
            rows = await conn.fetch(
                """SELECT id,discord_user_id,requested_level,evidence,created_at
                     FROM bank_tier_level_requests
                    WHERE guild_id=$1 AND status='pending'
                    ORDER BY created_at,id LIMIT 50""",
                guild_id,
            )
        if not rows:
            await send_private(interaction, "처리 대기 중인 캐릭터 레벨 신청이 없습니다.")
            return
        await send_private(
            interaction,
            "캐릭터 레벨 신청 대기 목록\n"
            + "\n".join(
                f"#{row['id']} <@{row['discord_user_id']}> · "
                f"신청 {fmt(row['requested_level'])}"
                + (f" · 근거: {row['evidence'][:240]}" if row["evidence"] else "")
                for row in rows
            ),
        )

    await safe_command(interaction, run)


@bot.tree.command(
    name="tier-request-reject",
    description="관리자: 캐릭터 레벨 신청을 거절합니다",
)
@app_commands.checks.has_permissions(administrator=True)
@app_commands.describe(request_id="거절할 신청 번호", reason="거절 사유")
async def reject_tier_level_request(
    interaction: discord.Interaction,
    request_id: app_commands.Range[int, 1, 2147483647],
    reason: str,
) -> None:
    async def run():
        guild_id = require_guild(interaction)
        note = " ".join(reason.split())
        if not note or len(note) > 500:
            raise ValueError("거절 사유는 1~500자로 입력하세요.")
        async with pool.acquire() as conn:
            row = await conn.fetchrow(
                """UPDATE bank_tier_level_requests
                      SET status='declined',reviewed_by=$1,review_note=$2,
                          reviewed_at=now()
                    WHERE id=$3 AND guild_id=$4 AND status='pending'
                    RETURNING discord_user_id""",
                str(interaction.user.id),
                note,
                request_id,
                guild_id,
            )
        if not row:
            raise ValueError("처리 대기 중인 신청 번호를 찾을 수 없습니다.")
        await send_private(
            interaction,
            f"캐릭터 레벨 신청 #{request_id}을 거절했습니다. 사유: {note}",
        )

    await safe_command(interaction, run)


@bot.tree.command(
    name="lounge-channel",
    description="관리자: VIP 전용 라운지 채널을 설정합니다",
)
@app_commands.checks.has_permissions(administrator=True)
@app_commands.describe(channel="VIP 전용으로 지정할 채널")
async def set_vip_lounge_channel(
    interaction: discord.Interaction, channel: discord.TextChannel
) -> None:
    guild = interaction.guild
    if guild is None:
        await send_private(interaction, "서버에서만 사용할 수 있습니다.")
        return
    vip_role = find_tier_role(guild, "vip")
    if vip_role is None:
        await send_private(
            interaction,
            "서버에서 [VIP] 등급 역할을 찾지 못했습니다.",
        )
        return

    async def action() -> str:
        vip_overwrite = channel.overwrites_for(vip_role)
        vip_overwrite.view_channel = True
        vip_overwrite.send_messages = True
        vip_overwrite.read_message_history = True
        await channel.set_permissions(
            vip_role,
            overwrite=vip_overwrite,
            reason="Configure VIP bank lounge",
        )
        everyone_overwrite = channel.overwrites_for(guild.default_role)
        everyone_overwrite.view_channel = False
        await channel.set_permissions(
            guild.default_role,
            overwrite=everyone_overwrite,
            reason="Restrict bank lounge to VIP tier",
        )
        guild_id = str(guild.id)
        async with pool.acquire() as conn:
            await conn.execute(
                """INSERT INTO bank_tier_settings (guild_id,vip_lounge_channel_id)
                   VALUES ($1,$2)
                   ON CONFLICT (guild_id)
                   DO UPDATE SET vip_lounge_channel_id=EXCLUDED.vip_lounge_channel_id,
                                 updated_at=now()""",
                guild_id,
                str(channel.id),
            )
        return (
            f"{channel.mention}을 VIP 라운지로 설정했습니다. "
            "@everyone의 채널 열람을 제한하고 VIP 역할에 열람·메시지 권한을 부여했습니다."
        )

    await send_public(
        interaction,
        f"{channel.mention}을 VIP 전용 라운지로 설정합니다. "
        "확인하면 @everyone은 채널을 볼 수 없고 VIP 역할은 보고 글을 쓸 수 있습니다. "
        "관리자 권한 사용자는 Discord 관리자 권한으로 계속 접근할 수 있습니다.",
        view=ConfirmActionView(interaction.user.id, action),
    )


vault_group = app_commands.Group(name="vault", description="은행 보관 아이템")


@vault_group.command(name="list", description="내 은행 보관 아이템을 확인합니다")
async def vault_list(interaction: discord.Interaction) -> None:
    async def run():
        guild_id = require_guild(interaction)
        async with pool.acquire() as conn:
            acct = await account(
                conn, guild_id, str(interaction.user.id), allow_frozen=True
            )
            rows = await conn.fetch(
                "SELECT item_name,quantity FROM bank_vault_items WHERE account_id=$1 AND quantity>0 ORDER BY lower(item_name)",
                acct["id"],
            )
            await conn.execute(
                "INSERT INTO bank_tier_settings (guild_id) VALUES ($1) ON CONFLICT DO NOTHING",
                guild_id,
            )
            capacity = await conn.fetchval(
                f"SELECT {acct['tier_key']}_storage_limit FROM bank_tier_settings WHERE guild_id=$1",
                guild_id,
            )
        total = sum(row["quantity"] for row in rows)
        text = (
            "\n".join(f"{row['item_name']}: {fmt(row['quantity'])}개" for row in rows)
            or "보관 중인 아이템이 없습니다."
        )
        await send_private(
            interaction,
            f"**{TIER_NAME.get(acct['tier_key'], '브론즈')} 은행 보관함** · {fmt(total)}/{fmt(capacity)}개\n{text}",
        )

    await safe_command(interaction, run)


@vault_group.command(
    name="history", description="View my recent bank storage history"
)
async def vault_history(interaction: discord.Interaction) -> None:
    async def run():
        guild_id = require_guild(interaction)
        language = await get_user_language(interaction.user.id)
        english = language == "en"
        async with pool.acquire() as conn:
            rows = await conn.fetch(
                """SELECT item_name,quantity,operation,reason,
                          actor_discord_user_id,created_at
                     FROM bank_vault_history
                    WHERE guild_id=$1 AND target_discord_user_id=$2
                    ORDER BY created_at DESC,id DESC LIMIT 10""",
                guild_id,
                str(interaction.user.id),
            )
        if not rows:
            message = (
                "No bank storage history."
                if english
                else "보관 기록이 없습니다."
            )
        else:
            lines = []
            for row in rows:
                when = int(row["created_at"].timestamp())
                operation = (
                    "Stored" if row["operation"] == "add" else "Returned"
                ) if english else (
                    "입고" if row["operation"] == "add" else "반환"
                )
                if english:
                    lines.append(
                        f"<t:{when}:R> · {operation} · {row['item_name']} "
                        f"{fmt(row['quantity'])} · by <@{row['actor_discord_user_id']}>\n"
                        f"Reason: {row['reason']}"
                    )
                else:
                    lines.append(
                        f"<t:{when}:R> · {operation} · {row['item_name']} "
                        f"{fmt(row['quantity'])}개 · 처리자 <@{row['actor_discord_user_id']}>\n"
                        f"사유: {row['reason']}"
                    )
            message = "\n".join(lines)
        await send_public(interaction, message, language=language)

    await safe_command(interaction, run)


async def adjust_vault(
    interaction: discord.Interaction,
    user: discord.User,
    item: str,
    quantity: int,
    operation: str,
    reason: str,
) -> str:
    guild_id = require_guild(interaction)
    item_name = unicodedata.normalize("NFKC", item.strip())
    if not item_name:
        raise ValueError("아이템 이름을 입력하세요.")
    item_key = item_name.casefold()
    async with pool.acquire() as conn:
        async with conn.transaction():
            acct = await account(
                conn, guild_id, str(user.id), lock=True, allow_frozen=True
            )
            await conn.execute(
                "INSERT INTO bank_tier_settings (guild_id) VALUES ($1) ON CONFLICT DO NOTHING",
                guild_id,
            )
            capacity = await conn.fetchval(
                f"SELECT {acct['tier_key']}_storage_limit FROM bank_tier_settings WHERE guild_id=$1",
                guild_id,
            )
            current = await conn.fetchval(
                "SELECT COALESCE(SUM(quantity),0) FROM bank_vault_items WHERE account_id=$1",
                acct["id"],
            )
            if operation == "add":
                if capacity <= 0:
                    raise ValueError("이 등급의 보관 한도가 설정되지 않았습니다.")
                if int(current) + quantity > capacity:
                    raise ValueError(
                        f"보관 한도를 초과합니다. 현재 {fmt(current)}개 / 한도 {fmt(capacity)}개."
                    )
                await conn.execute(
                    """INSERT INTO bank_vault_items (account_id,item_key,item_name,quantity)
                       VALUES ($1,$2,$3,$4)
                       ON CONFLICT (account_id,item_key) DO UPDATE SET item_name=EXCLUDED.item_name,
                         quantity=bank_vault_items.quantity+EXCLUDED.quantity,created_at=now()""",
                    acct["id"],
                    item_key,
                    item_name,
                    quantity,
                )
            else:
                stored = await conn.fetchrow(
                    "SELECT id,quantity FROM bank_vault_items WHERE account_id=$1 AND item_key=$2 FOR UPDATE",
                    acct["id"],
                    item_key,
                )
                if not stored or stored["quantity"] < quantity:
                    raise ValueError("은행 보관 수량이 부족합니다.")
                if stored["quantity"] == quantity:
                    await conn.execute(
                        "DELETE FROM bank_vault_items WHERE id=$1", stored["id"]
                    )
                else:
                    await conn.execute(
                        "UPDATE bank_vault_items SET quantity=quantity-$1,created_at=now() WHERE id=$2",
                        quantity,
                        stored["id"],
                    )
            await conn.execute(
                """INSERT INTO bank_vault_history
                     (guild_id,actor_discord_user_id,target_discord_user_id,item_name,quantity,operation,reason)
                   VALUES ($1,$2,$3,$4,$5,$6,$7)""",
                guild_id,
                str(interaction.user.id),
                str(user.id),
                item_name,
                quantity,
                operation,
                reason,
            )
    return f"<@{user.id}> 은행 보관 아이템 {'입고' if operation == 'add' else '반환'} 기록 완료: {item_name} {fmt(quantity)}개 · 사유: {reason}"


@vault_group.command(
    name="add", description="관리자: 게임에서 확인한 아이템을 은행에 보관합니다"
)
@app_commands.checks.has_permissions(administrator=True)
async def vault_add(
    interaction: discord.Interaction,
    user: discord.User,
    item: str,
    quantity: app_commands.Range[int, 1, 2147483647],
    reason: str,
) -> None:
    async def action():
        return await adjust_vault(interaction, user, item, quantity, "add", reason)

    await send_public(
        interaction,
        f"게임 내 확인된 {item} {fmt(quantity)}개를 <@{user.id}>의 은행 보관 기록에 추가합니다. 사유: {reason}",
        view=ConfirmActionView(interaction.user.id, action),
    )


@vault_group.command(
    name="remove", description="관리자: 게임에서 반환한 아이템을 기록에서 제거합니다"
)
@app_commands.checks.has_permissions(administrator=True)
async def vault_remove(
    interaction: discord.Interaction,
    user: discord.User,
    item: str,
    quantity: app_commands.Range[int, 1, 2147483647],
    reason: str,
) -> None:
    async def action():
        return await adjust_vault(interaction, user, item, quantity, "remove", reason)

    await send_public(
        interaction,
        f"게임 내 반환을 확인한 {item} {fmt(quantity)}개를 <@{user.id}>의 은행 보관 기록에서 제거합니다. 사유: {reason}",
        view=ConfirmActionView(interaction.user.id, action),
    )


bot.tree.add_command(vault_group)


request_group = app_commands.Group(name="bank-request", description="은행 아이템 의뢰")


@request_group.command(
    name="submit", description="아이템·재료를 은행에 찾아달라고 요청합니다"
)
async def request_submit(
    interaction: discord.Interaction,
    item: str,
    quantity: app_commands.Range[int, 1, 2147483647],
    note: str = "",
) -> None:
    async def run():
        guild_id = require_guild(interaction)
        tier_key = tier_for(interaction.user)
        if not tier_at_least(tier_key, "platinum"):
            raise ValueError("은행 의뢰는 플래티넘 등급 이상부터 이용할 수 있습니다.")
        item_name = unicodedata.normalize("NFKC", item.strip())
        if not item_name:
            raise ValueError("아이템·재료 이름을 입력하세요.")
        async with pool.acquire() as conn:
            async with conn.transaction():
                acct = await account(
                    conn, guild_id, str(interaction.user.id), lock=True
                )
                await conn.execute(
                    "UPDATE bank_accounts SET tier_key=$1 WHERE id=$2",
                    tier_key,
                    acct["id"],
                )
                active = await conn.fetchval(
                    "SELECT COUNT(*) FROM bank_item_requests WHERE guild_id=$1 AND discord_user_id=$2 AND status IN ('pending','accepted')",
                    guild_id,
                    str(interaction.user.id),
                )
                if active >= 5:
                    raise ValueError(
                        "진행 중인 은행 의뢰는 사용자당 최대 5건까지 가능합니다."
                    )
                row = await conn.fetchrow(
                    """INSERT INTO bank_item_requests
                         (guild_id,discord_user_id,item_name,quantity,note,requested_tier)
                       VALUES ($1,$2,$3,$4,$5,$6) RETURNING id""",
                    guild_id,
                    str(interaction.user.id),
                    item_name,
                    quantity,
                    note.strip(),
                    tier_key,
                )
        await send_private(
            interaction,
            f"은행 의뢰 #{row['id']}을 접수했습니다: {item_name} {fmt(quantity)}개. "
            f"구매 완료 시 실제 구매가에 {request_fee_percent(tier_key)}% 수수료가 추가됩니다. "
            "은행에서 확인 후 답변합니다.",
        )

    await safe_command(interaction, run)


def request_cost_note(row: asyncpg.Record) -> str:
    if int(row["total_cost"] or 0) <= 0:
        return ""
    return (
        f" · 구매 {fmt(row['purchase_cost'])}벨 + 수수료 "
        f"{fmt(row['service_fee'])}벨 = {fmt(row['total_cost'])}벨"
    )


@request_group.command(name="list", description="내 은행 의뢰 현황을 확인합니다")
async def request_list(interaction: discord.Interaction) -> None:
    async def run():
        guild_id = require_guild(interaction)
        async with pool.acquire() as conn:
            rows = await conn.fetch(
                """SELECT id,item_name,quantity,note,status,review_note,created_at,
                          purchase_cost,service_fee,total_cost
                     FROM bank_item_requests WHERE guild_id=$1 AND discord_user_id=$2
                    ORDER BY created_at DESC LIMIT 20""",
                guild_id,
                str(interaction.user.id),
            )
        text = (
            "\n".join(
                f"#{row['id']} · {row['item_name']} {fmt(row['quantity'])}개 · {row['status']}"
                f"{request_cost_note(row)}"
                f"{' · ' + row['review_note'] if row['review_note'] else ''}"
                for row in rows
            )
            or "은행 의뢰 내역이 없습니다."
        )
        await send_private(interaction, text)

    await safe_command(interaction, run)


@request_group.command(
    name="queue", description="관리자: 진행 중인 은행 의뢰를 확인합니다"
)
@app_commands.checks.has_permissions(administrator=True)
async def request_queue(interaction: discord.Interaction) -> None:
    async def run():
        guild_id = require_guild(interaction)
        async with pool.acquire() as conn:
            rows = await conn.fetch(
                """SELECT id,discord_user_id,item_name,quantity,note,status
                     FROM bank_item_requests WHERE guild_id=$1 AND status IN ('pending','accepted')
                    ORDER BY CASE status WHEN 'pending' THEN 0 ELSE 1 END,created_at LIMIT 50""",
                guild_id,
            )
        text = (
            "\n".join(
                f"#{row['id']} <@{row['discord_user_id']}> · {row['item_name']} {fmt(row['quantity'])}개 · {row['status']}{' · ' + row['note'] if row['note'] else ''}"
                for row in rows
            )
            or "진행 중인 은행 의뢰가 없습니다."
        )
        await send_private(interaction, text)

    await safe_command(interaction, run)


@request_group.command(
    name="update", description="관리자: 의뢰를 수락·거절·완료 처리합니다"
)
@app_commands.checks.has_permissions(administrator=True)
@app_commands.choices(
    status=[
        app_commands.Choice(name="수락", value="accepted"),
        app_commands.Choice(name="거절", value="declined"),
        app_commands.Choice(name="구매·전달 완료", value="fulfilled"),
    ]
)
async def request_update(
    interaction: discord.Interaction,
    request_id: app_commands.Range[int, 1, 2147483647],
    status: app_commands.Choice[str],
    reason: str,
    purchase_cost: app_commands.Range[int, 0, 2147483647] = 0,
) -> None:
    async def run():
        guild_id = require_guild(interaction)
        async with pool.acquire() as conn:
            async with conn.transaction():
                req = await conn.fetchrow(
                    """SELECT id,discord_user_id,item_name,quantity,status,requested_tier
                         FROM bank_item_requests WHERE id=$1 AND guild_id=$2 FOR UPDATE""",
                    request_id,
                    guild_id,
                )
                if not req:
                    raise ValueError("은행 의뢰를 찾을 수 없습니다.")
                allowed = (
                    req["status"] == "pending"
                    and status.value in ("accepted", "declined")
                ) or (
                    req["status"] == "accepted"
                    and status.value in ("fulfilled", "declined")
                )
                if not allowed:
                    raise ValueError(
                        "현재 상태에서 해당 의뢰 상태로 변경할 수 없습니다."
                    )
                purchase_values = (0, 0, 0)
                if status.value == "fulfilled":
                    if purchase_cost <= 0:
                        raise ValueError(
                            "구매 완료 처리에는 실제 구매 금액(벨)을 입력해야 합니다."
                        )
                    fee = calculate_request_service_fee(
                        purchase_cost, req["requested_tier"]
                    )
                    total_cost = purchase_cost + fee
                    target = await account(
                        conn,
                        guild_id,
                        req["discord_user_id"],
                        lock=True,
                    )
                    bell = await get_currency(
                        conn, guild_id, BELL_CURRENCY_NAME, lock=True
                    )
                    await ensure_balance(conn, target["id"], bell["id"])
                    balance = await conn.fetchrow(
                        """SELECT wallet FROM bank_balances
                            WHERE account_id=$1 AND currency_id=$2 FOR UPDATE""",
                        target["id"],
                        bell["id"],
                    )
                    if int(balance["wallet"]) < total_cost:
                        raise ValueError(
                            f"의뢰인의 벨 지갑 잔액이 부족합니다. 필요 {fmt(total_cost)}벨."
                        )
                    await conn.execute(
                        """UPDATE bank_balances SET wallet=wallet-$1
                            WHERE account_id=$2 AND currency_id=$3""",
                        total_cost,
                        target["id"],
                        bell["id"],
                    )
                    await record_transaction(
                        conn,
                        guild_id,
                        "bank_request_purchase",
                        bell["id"],
                        total_cost,
                        actor_id=target["id"],
                        target_id=target["id"],
                        fee=fee,
                        description=f"은행 의뢰 #{request_id} 구매 및 수수료",
                        metadata={
                            "requestId": request_id,
                            "purchaseCost": purchase_cost,
                            "serviceFeePercent": request_fee_percent(
                                req["requested_tier"]
                            ),
                        },
                    )
                    purchase_values = (purchase_cost, fee, total_cost)
                await conn.execute(
                    """UPDATE bank_item_requests
                          SET status=$1,review_note=$2,reviewed_by=$3,reviewed_at=now(),
                              purchase_cost=$4,service_fee=$5,total_cost=$6
                        WHERE id=$7""",
                    status.value,
                    reason,
                    str(interaction.user.id),
                    *purchase_values,
                    request_id,
                )
        price_note = (
            f" · 구매 {fmt(purchase_values[0])}벨 + 수수료 {fmt(purchase_values[1])}벨 "
            f"= {fmt(purchase_values[2])}벨 청구"
            if status.value == "fulfilled"
            else ""
        )
        await send_private(
            interaction,
            f"은행 의뢰 #{request_id} 상태를 {status.value}로 변경했습니다."
            f"{price_note} 사유: {reason}",
        )

    await safe_command(interaction, run)


bot.tree.add_command(request_group)


async def send_announcement(guild_id: str, content: str) -> bool:
    async with pool.acquire() as conn:
        channel_id = await conn.fetchval(
            "SELECT announcement_channel_id FROM bank_guild_settings WHERE guild_id=$1",
            guild_id,
        )
    if not channel_id:
        return False
    channel = bot.get_channel(int(channel_id))
    if channel is None:
        try:
            channel = await bot.fetch_channel(int(channel_id))
        except discord.HTTPException:
            logger.warning("Announcement channel is unavailable: %s", channel_id)
            return False
    if isinstance(channel, discord.abc.Messageable):
        await channel.send(
            embed=build_message_embed(content),
            allowed_mentions=discord.AllowedMentions.none(),
        )
        return True
    return False


market_group = app_commands.Group(
    name="market", description="관리자: 가상주식 시장·평가·상장 관리"
)


@market_group.command(name="news", description="최근 시장 공지를 확인합니다")
async def market_news(interaction: discord.Interaction) -> None:
    async def run():
        guild_id = require_guild(interaction)
        async with pool.acquire() as conn:
            rows = await conn.fetch(
                """SELECT n.title,n.content,s.name stock_name FROM bank_market_news n
                     LEFT JOIN bank_stocks s ON s.id=n.stock_id
                    WHERE n.guild_id=$1 ORDER BY n.created_at DESC LIMIT 8""",
                guild_id,
            )
        text = (
            "\n\n".join(
                f"**{row['stock_name'] + ' · ' if row['stock_name'] else ''}{row['title']}**\n{row['content']}"
                for row in rows
            )
            or "등록된 시장 공지가 없습니다."
        )
        await send_private(interaction, text)

    await safe_command(interaction, run)


@market_group.command(
    name="guild-score",
    description="관계자: 소속 길드의 합의 평가 점수를 제출합니다",
)
@app_commands.describe(
    representing_stock="관계자로 지정된 본인 소속 종목",
    target_stock="평가할 다른 종목",
    score="소속 길드가 합의한 기본 점수 (-40~40)",
    evidence="합의 점수의 확인된 근거",
)
async def submit_guild_consensus_score(
    interaction: discord.Interaction,
    representing_stock: str,
    target_stock: str,
    score: app_commands.Range[int, -40, 40],
    evidence: str,
) -> None:
    async def run():
        guild_id = require_guild(interaction)
        now = datetime.now(ZoneInfo("Asia/Seoul"))
        minute = now.hour * 60 + now.minute
        if not 1230 <= minute < 1260:
            raise ValueError(
                "길드 합의 점수는 한국 시간 20:30~21:00 사이에 제출할 수 있습니다."
            )
        normalized_evidence = " ".join(evidence.split())
        if not normalized_evidence or len(normalized_evidence) > 1000:
            raise ValueError("합의 점수 근거는 1~1,000자로 입력하세요.")
        async with pool.acquire() as conn:
            async with conn.transaction():
                voter_stock = await find_stock(
                    conn, guild_id, representing_stock, lock=True
                )
                target = await find_stock(conn, guild_id, target_stock, lock=True)
                if voter_stock["id"] == target["id"]:
                    raise ValueError("자기 소속 종목에는 합의 점수를 제출할 수 없습니다.")
                is_officer = await conn.fetchval(
                    """SELECT 1 FROM bank_stock_officers
                        WHERE stock_id=$1 AND discord_user_id=$2""",
                    voter_stock["id"],
                    str(interaction.user.id),
                )
                if not is_officer:
                    raise ValueError("선택한 종목의 지정 관계자만 점수를 제출할 수 있습니다.")
                await conn.execute(
                    """INSERT INTO bank_stock_guild_score_votes
                         (guild_id,target_stock_id,voter_stock_id,evaluation_date,
                          discord_user_id,score,evidence)
                       VALUES ($1,$2,$3,$4,$5,$6,$7)
                       ON CONFLICT (target_stock_id,evaluation_date,voter_stock_id,discord_user_id)
                       DO UPDATE SET score=EXCLUDED.score,evidence=EXCLUDED.evidence,
                                     updated_at=now()""",
                    guild_id,
                    target["id"],
                    voter_stock["id"],
                    now.date().isoformat(),
                    str(interaction.user.id),
                    score,
                    normalized_evidence,
                )
        await send_private(
            interaction,
            f"{voter_stock['name']} 관계자 합의 점수를 저장했습니다: "
            f"{target['name']} {signed(score)}점. 다른 관계자와 점수가 같아야 "
            "해당 길드의 합의 점수로 반영됩니다.",
        )

    await safe_command(interaction, run)


@market_group.command(
    name="opinion-submit",
    description="무작위 선정된 시장 의견 제출 대상자가 근거를 제출합니다",
)
@app_commands.describe(
    request_id="DM으로 받은 의견 요청 번호",
    response="근거를 포함한 의견",
)
async def submit_market_opinion(
    interaction: discord.Interaction,
    request_id: app_commands.Range[int, 1, 2147483647],
    response: str,
) -> None:
    async def run():
        if interaction.user.bot:
            raise ValueError("봇 계정은 시장 의견을 제출할 수 없습니다.")
        guild_id = require_guild(interaction)
        now = datetime.now(ZoneInfo("Asia/Seoul"))
        if now.hour * 60 + now.minute >= 1260:
            raise ValueError("시장 의견 제출은 한국 시간 21:00까지 가능합니다.")
        normalized_response = response.strip()
        if not normalized_response or len(normalized_response) > 1000:
            raise ValueError("시장 의견과 근거는 1~1,000자로 입력하세요.")
        async with pool.acquire() as conn:
            row = await conn.fetchrow(
                """UPDATE bank_stock_opinion_requests
                      SET response=$1,status='submitted',submitted_at=now()
                    WHERE id=$2 AND guild_id=$3 AND evaluation_date=$4
                      AND discord_user_id=$5 AND status IN ('pending','submitted')
                    RETURNING stock_id""",
                normalized_response,
                request_id,
                guild_id,
                now.date().isoformat(),
                str(interaction.user.id),
            )
        if not row:
            raise ValueError("본인에게 배정된 오늘의 시장 의견 요청을 찾을 수 없습니다.")
        await send_private(
            interaction,
            f"시장 의견 요청 #{request_id}을 접수했습니다. 관리자가 근거를 검토합니다.",
        )

    await safe_command(interaction, run)


@market_group.command(name="rumor", description="관리자: 가상 시장 찌라시를 공지합니다")
@app_commands.checks.has_permissions(administrator=True)
@app_commands.choices(
    kind=[
        app_commands.Choice(name="가짜 정보", value="fake_information"),
        app_commands.Choice(name="투자 정보", value="investment_tip"),
    ]
)
async def market_rumor(
    interaction: discord.Interaction,
    kind: app_commands.Choice[str],
    title: str,
    content: str,
    stock_name: str | None = None,
) -> None:
    async def run():
        guild_id = require_guild(interaction)
        clean_title = title.strip()
        clean_content = content.strip()
        if not clean_title or len(clean_title) > 100:
            raise ValueError("찌라시 제목은 1~100자로 입력하세요.")
        if not clean_content or len(clean_content) > 1200:
            raise ValueError("찌라시 내용은 1~1,200자로 입력하세요.")
        stock_id = None
        resolved_stock_name = None
        if stock_name and stock_name.strip():
            async with pool.acquire() as conn:
                stock = await conn.fetchrow(
                    """SELECT id,name FROM bank_stocks
                       WHERE guild_id=$1 AND lower(name)=lower($2) AND listed=true""",
                    guild_id,
                    stock_name.strip(),
                )
            if not stock:
                raise ValueError("해당 이름의 활성 주식을 찾을 수 없습니다.")
            stock_id, resolved_stock_name = stock["id"], stock["name"]
        category = "가짜 정보" if kind.value == "fake_information" else "투자 정보"
        disclaimer = (
            "운영진 작성 찌라시이며, 사실 여부와 투자 결과는 보장되지 않습니다."
        )
        posted = (
            f"**[찌라시 · {category} · 미확인] {clean_title}**\n"
            f"{'**관련 종목:** ' + resolved_stock_name + chr(10) if resolved_stock_name else ''}"
            f"{clean_content}\n\n*{disclaimer}*"
        )
        async with pool.acquire() as conn:
            await conn.execute(
                """INSERT INTO bank_market_news (guild_id,stock_id,title,content,created_by)
                   VALUES ($1,$2,$3,$4,$5)""",
                guild_id,
                stock_id,
                f"[찌라시 · {category}] {clean_title}",
                posted,
                str(interaction.user.id),
            )
        announced = await send_announcement(guild_id, posted)
        status = (
            "저장하고 공지 채널에 게시했습니다."
            if announced
            else "저장했습니다. 게시할 채널이 설정되지 않아 공지 채널에는 올라가지 않았습니다."
        )
        await send_private(interaction, status)

    await safe_command(interaction, run)


@market_group.command(name="create", description="길드 주식을 상장합니다")
@app_commands.checks.has_permissions(administrator=True)
async def market_create(
    interaction: discord.Interaction,
    name: str,
    description: str,
    price: app_commands.Range[int, 1, 2147483647],
    initial_shares: app_commands.Range[int, 1, 2147483647],
    holder: discord.User,
    reason: str,
) -> None:
    async def run():
        guild_id = require_guild(interaction)
        normalized_name = " ".join(unicodedata.normalize("NFC", name).split())
        normalized_description = description.strip()
        if not normalized_name or len(normalized_name) > 60:
            raise ValueError("종목 이름은 1~60자여야 합니다.")
        if not normalized_description or len(normalized_description) > 500:
            raise ValueError("종목 소개는 1~500자로 입력하세요.")
        async with pool.acquire() as conn:
            async with conn.transaction():
                holder_account = await account(
                    conn, guild_id, str(holder.id), lock=True
                )
                exists = await conn.fetchval(
                    "SELECT 1 FROM bank_stocks WHERE guild_id=$1 AND lower(trim(name))=lower(trim($2)) LIMIT 1",
                    guild_id,
                    normalized_name,
                )
                if exists:
                    raise ValueError("같은 이름의 종목이 이미 있습니다.")
                stock = await conn.fetchrow(
                    """INSERT INTO bank_stocks (guild_id,name,description,current_price,total_shares)
                       VALUES ($1,$2,$3,$4,$5) RETURNING id""",
                    guild_id,
                    normalized_name,
                    normalized_description,
                    price,
                    initial_shares,
                )
                await conn.execute(
                    "INSERT INTO bank_stock_holdings (stock_id,account_id,shares) VALUES ($1,$2,$3)",
                    stock["id"],
                    holder_account["id"],
                    initial_shares,
                )
                await conn.execute(
                    """INSERT INTO bank_market_news (guild_id,stock_id,title,content,created_by)
                       VALUES ($1,$2,'신규 상장',$3,$4)""",
                    guild_id,
                    stock["id"],
                    f"{normalized_description}\n상장 사유: {reason}",
                    str(interaction.user.id),
                )
        message = f"**{normalized_name} 신규 상장**\n{normalized_description}\n기준가 {fmt(price)} · 초기 발행 {fmt(initial_shares)}주"
        await send_private(interaction, message)
        await send_announcement(guild_id, message)

    await safe_command(interaction, run)


@market_group.command(name="describe", description="종목 소개를 등록하거나 수정합니다")
@app_commands.checks.has_permissions(administrator=True)
async def market_describe(
    interaction: discord.Interaction, stock: str, description: str, reason: str
) -> None:
    async def run():
        guild_id = require_guild(interaction)
        normalized = description.strip()
        if not normalized or len(normalized) > 500:
            raise ValueError("종목 소개는 1~500자로 입력하세요.")
        async with pool.acquire() as conn:
            async with conn.transaction():
                row = await find_stock(conn, guild_id, stock, lock=True)
                await conn.execute(
                    "UPDATE bank_stocks SET description=$1 WHERE id=$2",
                    normalized,
                    row["id"],
                )
                await conn.execute(
                    """INSERT INTO bank_market_news (guild_id,stock_id,title,content,created_by)
                       VALUES ($1,$2,'종목 소개 수정',$3,$4)""",
                    guild_id,
                    row["id"],
                    f"{normalized}\n변경 사유: {reason}",
                    str(interaction.user.id),
                )
        message = f"**{row['name']} 종목 소개 수정**\n{normalized}"
        await send_private(interaction, message)
        await send_announcement(guild_id, message)

    await safe_command(interaction, run)


async def change_stock_supply(
    guild_id: str,
    actor_id: str,
    stock_name: str,
    holder_id: str,
    shares: int,
    operation: str,
    reason: str,
) -> asyncpg.Record:
    async with pool.acquire() as conn:
        async with conn.transaction():
            await get_or_create_account(conn, guild_id, actor_id)
            holder = await account(
                conn, guild_id, holder_id, lock=True, allow_frozen=True
            )
            stock = await find_stock(conn, guild_id, stock_name, lock=True)
            if operation == "issue":
                validate_share_supply(stock["total_shares"], shares)
                await conn.execute(
                    "UPDATE bank_stocks SET total_shares=total_shares+$1 WHERE id=$2",
                    shares,
                    stock["id"],
                )
                await conn.execute(
                    """INSERT INTO bank_stock_holdings (stock_id,account_id,shares) VALUES ($1,$2,$3)
                       ON CONFLICT (stock_id,account_id) DO UPDATE SET shares=bank_stock_holdings.shares+EXCLUDED.shares""",
                    stock["id"],
                    holder["id"],
                    shares,
                )
            else:
                pending = await conn.fetchval(
                    """SELECT COALESCE(SUM(remaining),0) FROM bank_stock_orders
                        WHERE stock_id=$1 AND account_id=$2 AND side='sell' AND status IN ('open','partial')""",
                    stock["id"],
                    holder["id"],
                )
                holding = await conn.fetchval(
                    "SELECT shares FROM bank_stock_holdings WHERE stock_id=$1 AND account_id=$2 FOR UPDATE",
                    stock["id"],
                    holder["id"],
                )
                if holding is None or int(holding) - int(pending) < shares:
                    raise ValueError(
                        "미체결 매도 주문을 제외한 보유 주식이 부족합니다."
                    )
                await conn.execute(
                    "UPDATE bank_stock_holdings SET shares=shares-$1 WHERE stock_id=$2 AND account_id=$3",
                    shares,
                    stock["id"],
                    holder["id"],
                )
                await conn.execute(
                    "UPDATE bank_stocks SET total_shares=total_shares-$1 WHERE id=$2",
                    shares,
                    stock["id"],
                )
            await conn.execute(
                """INSERT INTO bank_market_news (guild_id,stock_id,title,content,created_by)
                   VALUES ($1,$2,$3,$4,$5)""",
                guild_id,
                stock["id"],
                "주식 신규 발행" if operation == "issue" else "주식 소각",
                f"{holder_id} · {shares}주 · {reason}",
                actor_id,
            )
    return stock


@market_group.command(
    name="issue", description="주식을 신규 발행하여 보유자에게 지급합니다"
)
@app_commands.checks.has_permissions(administrator=True)
async def market_issue(
    interaction: discord.Interaction,
    stock: str,
    holder: discord.User,
    shares: app_commands.Range[int, 1, 2147483647],
    reason: str,
) -> None:
    async def action():
        row = await change_stock_supply(
            require_guild(interaction),
            str(interaction.user.id),
            stock,
            str(holder.id),
            shares,
            "issue",
            reason,
        )
        return f"{row['name']} {fmt(shares)}주를 <@{holder.id}>에게 발행했습니다. 사유: {reason}"

    await send_public(
        interaction,
        f"{stock} {fmt(shares)}주를 <@{holder.id}>에게 발행합니다. 사유: {reason}",
        view=ConfirmActionView(interaction.user.id, action),
    )


@market_group.command(name="burn", description="보유 주식을 소각합니다")
@app_commands.checks.has_permissions(administrator=True)
async def market_burn(
    interaction: discord.Interaction,
    stock: str,
    holder: discord.User,
    shares: app_commands.Range[int, 1, 2147483647],
    reason: str,
) -> None:
    async def action():
        row = await change_stock_supply(
            require_guild(interaction),
            str(interaction.user.id),
            stock,
            str(holder.id),
            shares,
            "burn",
            reason,
        )
        return f"{row['name']} <@{holder.id}> 보유분 {fmt(shares)}주를 소각했습니다. 사유: {reason}"

    await send_public(
        interaction,
        f"{stock} <@{holder.id}> 보유분 {fmt(shares)}주를 소각합니다. 사유: {reason}",
        view=ConfirmActionView(interaction.user.id, action),
    )


async def relist_stock(
    guild_id: str, stock_name: str, actor_id: str, reason: str
) -> asyncpg.Record:
    async with pool.acquire() as conn:
        async with conn.transaction():
            stock = await conn.fetchrow(
                """SELECT id,name,listed FROM bank_stocks
                    WHERE guild_id=$1 AND lower(trim(name))=lower(trim($2))
                    LIMIT 1 FOR UPDATE""",
                guild_id,
                stock_name,
            )
            if not stock:
                raise ValueError(f"종목 이름 '{stock_name}'을(를) 찾을 수 없습니다.")
            if stock["listed"]:
                raise ValueError("이미 상장된 종목입니다.")
            await conn.execute(
                "UPDATE bank_stocks SET listed=true WHERE id=$1",
                stock["id"],
            )
            await conn.execute(
                """INSERT INTO bank_market_news (guild_id,stock_id,title,content,created_by)
                   VALUES ($1,$2,'재상장',$3,$4)""",
                guild_id,
                stock["id"],
                reason,
                actor_id,
            )
    return stock


@market_group.command(
    name="relist",
    description="상장 폐지된 종목을 기존 기록과 함께 다시 상장합니다",
)
@app_commands.checks.has_permissions(administrator=True)
async def market_relist(
    interaction: discord.Interaction, stock: str, reason: str
) -> None:
    guild_id = require_guild(interaction)

    async def action():
        row = await relist_stock(
            guild_id, stock, str(interaction.user.id), reason
        )
        message = (
            f"다음 종목을 다시 상장했습니다: `{row['name']}`. "
            f"기존 보유 주식과 거래 기록은 보존됩니다. 사유: {reason}"
        )
        await send_announcement(guild_id, message)
        return message

    await send_public(
        interaction,
        f"다음 종목을 다시 상장합니다: `{stock}`. "
        f"기존 보유 주식과 거래 기록은 보존됩니다. 사유: {reason}",
        view=ConfirmActionView(interaction.user.id, action),
    )


@market_group.command(
    name="remove", description="상장을 폐지하고 미체결 주문을 취소합니다"
)
@app_commands.checks.has_permissions(administrator=True)
async def market_remove(
    interaction: discord.Interaction, stock: str, reason: str
) -> None:
    guild_id = require_guild(interaction)

    async def action():
        async with pool.acquire() as conn:
            async with conn.transaction():
                row = await find_stock(conn, guild_id, stock, lock=True)
                accounts = await conn.fetch(
                    "SELECT DISTINCT account_id FROM bank_stock_orders WHERE stock_id=$1 AND status IN ('open','partial')",
                    row["id"],
                )
                for acct in accounts:
                    await cancel_user_orders(
                        conn, guild_id, acct["account_id"], row["id"]
                    )
                await conn.execute(
                    "UPDATE bank_stocks SET listed=false WHERE id=$1", row["id"]
                )
                await conn.execute(
                    "INSERT INTO bank_market_news (guild_id,stock_id,title,content,created_by) VALUES ($1,$2,'상장 폐지',$3,$4)",
                    guild_id,
                    row["id"],
                    reason,
                    str(interaction.user.id),
                )
        message = (
            f"{row['name']} 상장을 폐지하고 미체결 주문을 취소했습니다. "
            "보유 주식과 기록은 보존됩니다."
        )
        await send_announcement(guild_id, message)
        return message

    await send_public(
        interaction,
        f"{stock} 상장을 폐지하고 미체결 주문을 취소합니다. 사유: {reason}",
        view=ConfirmActionView(interaction.user.id, action),
    )


def evaluation_change_range(score: int) -> tuple[int, int]:
    if score == 0:
        return 0, 0
    bands = [
        (1, 5, 1, 2),
        (6, 10, 2, 4),
        (11, 15, 4, 6),
        (16, 20, 6, 8),
        (21, 25, 8, 10),
        (26, 30, 10, 12),
        (31, 35, 12, 14),
        (36, 40, 14, 16),
        (41, 45, 16, 18),
        (46, 50, 18, 20),
    ]
    band = next((entry for entry in bands if entry[0] <= abs(score) <= entry[1]), None)
    if not band:
        raise ValueError("평가 점수가 허용 범위를 벗어났습니다.")
    values = [band[2] * (1 if score > 0 else -1), band[3] * (1 if score > 0 else -1)]
    return min(values), max(values)


UNSCORED_MARKET_EVIDENCE = "관리자 평가 미등록 — 무작위 시세 변동"


def unscored_market_change() -> int:
    return random.randint(-10, 10)


def market_price_after_change(price: int, change: int) -> int:
    return max(1, math.floor(price * (1 + change / 100) + 0.5))


def is_unscored_market_evaluation(row: asyncpg.Record) -> bool:
    return (
        row["created_by"] == "system"
        and row["evidence"] == UNSCORED_MARKET_EVIDENCE
    )


def market_report_line(row: asyncpg.Record) -> str:
    price_line = (
        f"**{row['name']}** · {fmt(row['old_price'])} → {fmt(row['new_price'])} "
        f"({signed(row['change_percent'])}%)"
    )
    if is_unscored_market_evaluation(row):
        return f"{price_line} · 점수 미등록 · 무작위 변동\n{market_news_content(row)}"
    return (
        f"{price_line} · 기본 {signed(row['base_score'])}점 + "
        f"무작위 {signed(row['random_score'])}점 = "
        f"최종 {signed(row['final_score'])}점\n"
        f"길드 합의 {row['consensus_guild_count']}/{row['eligible_guild_count']}개 길드\n"
        f"{market_news_content(row)}"
    )


async def ensure_unscored_market_evaluations(
    conn: asyncpg.Connection,
    guild_id: str,
    date: str,
    stock_name: str | None = None,
) -> None:
    stocks = await conn.fetch(
        """SELECT s.id,s.current_price
             FROM bank_stocks s
            WHERE s.guild_id=$1 AND s.listed=true
              AND NOT EXISTS (
                SELECT 1 FROM bank_stock_evaluations e
                 WHERE e.stock_id=s.id AND e.evaluation_date=$2
              )
              AND ($3::text IS NULL OR lower(trim(s.name))=lower(trim($3)))
            ORDER BY lower(s.name),s.name
            FOR UPDATE OF s""",
        guild_id,
        date,
        stock_name,
    )
    for stock in stocks:
        change = unscored_market_change()
        new_price = market_price_after_change(stock["current_price"], change)
        await conn.execute(
            """INSERT INTO bank_stock_evaluations
                 (guild_id,stock_id,evaluation_date,content_score,activity_score,
                  membership_score,events_score,growth_score,influence_score,
                  opinion_score,base_score,random_score,final_score,change_percent,
                  old_price,new_price,evidence,status,created_by)
               VALUES ($1,$2,$3,0,0,0,0,0,0,0,0,0,0,$4,$5,$6,$7,'pending','system')
               ON CONFLICT (stock_id,evaluation_date) DO NOTHING""",
            guild_id,
            stock["id"],
            date,
            change,
            stock["current_price"],
            new_price,
            UNSCORED_MARKET_EVIDENCE,
        )


def market_news_content(row: asyncpg.Record) -> str:
    price_line = (
        f"기준가 {fmt(row['old_price'])} → {fmt(row['new_price'])} "
        f"({signed(row['change_percent'])}%)"
    )
    if is_unscored_market_evaluation(row):
        return f"{price_line}\n점수 미등록 종목에 하루 -10%~+10% 무작위 변동을 적용했습니다."
    return (
        f"{price_line}\n"
        f"기본 {signed(row['base_score'])}점 + 무작위 {signed(row['random_score'])}점 = "
        f"최종 {signed(row['final_score'])}점 · 길드 합의 "
        f"{row['consensus_guild_count']}/{row['eligible_guild_count']}개 길드\n"
        f"세부 평가 (콘텐츠 {signed(row['content_score'])}, "
        f"활동 {signed(row['activity_score'])}, 인원 {signed(row['membership_score'])}, "
        f"사건 {signed(row['events_score'])}, 성장 {signed(row['growth_score'])}, "
        f"영향력 {signed(row['influence_score'])}, 여론 {signed(row['opinion_score'])})\n"
        f"근거: {row['evidence']}"
    )


def validate_share_supply(total_shares: int, additional_shares: int) -> None:
    if total_shares + additional_shares > 2_147_483_647:
        raise ValueError(
            "총 발행 주식 수는 2,147,483,647주를 넘을 수 없습니다."
        )


@market_group.command(
    name="opinion-draw",
    description="관리자: 오늘의 무작위 시장 의견 제출 대상 7명을 선정합니다",
)
@app_commands.checks.has_permissions(administrator=True)
@app_commands.describe(stock="의견을 수집할 종목")
async def draw_market_opinion_sample(
    interaction: discord.Interaction, stock: str
) -> None:
    async def run():
        guild = interaction.guild
        if guild is None:
            raise ValueError("서버에서만 의견 표본을 선정할 수 있습니다.")
        guild_id = require_guild(interaction)
        now = datetime.now(ZoneInfo("Asia/Seoul"))
        if now.hour * 60 + now.minute >= 1230:
            raise ValueError("의견 표본은 한국 시간 20:30 전에 선정해야 합니다.")
        evaluation_date = now.date().isoformat()
        async with pool.acquire() as conn:
            stock_row = await find_stock(conn, guild_id, stock)
            existing = await conn.fetch(
                """SELECT id,discord_user_id,delivery_status,status
                     FROM bank_stock_opinion_requests
                    WHERE guild_id=$1 AND stock_id=$2 AND evaluation_date=$3
                    ORDER BY id""",
                guild_id,
                stock_row["id"],
                evaluation_date,
            )
            if existing:
                requests = list(existing)
                selected_members = {}
            else:
                candidates = await conn.fetch(
                    """SELECT DISTINCT a.discord_user_id
                         FROM bank_accounts a
                        WHERE a.guild_id=$1
                          AND NOT EXISTS (
                            SELECT 1
                              FROM bank_stock_officers o
                              JOIN bank_stocks s ON s.id=o.stock_id
                             WHERE s.guild_id=a.guild_id
                               AND s.listed=true
                               AND o.discord_user_id=a.discord_user_id
                          )""",
                    guild_id,
                )
                candidate_ids = [str(candidate["discord_user_id"]) for candidate in candidates]
        if not existing:
            random.shuffle(candidate_ids)
            selected_members = {}
            for user_id in candidate_ids:
                try:
                    member = guild.get_member(int(user_id))
                    if member is None:
                        member = await guild.fetch_member(int(user_id))
                except discord.HTTPException:
                    continue
                if member.bot:
                    continue
                selected_members[user_id] = member
                if len(selected_members) == 7:
                    break
            if len(selected_members) < 7:
                raise ValueError(
                    "무작위 의견 표본에는 은행 계좌가 있는 실제 서버 사용자 7명이 필요합니다."
                )
            async with pool.acquire() as conn:
                async with conn.transaction():
                    await conn.fetchval(
                        "SELECT pg_advisory_xact_lock(hashtext($1),hashtext($2))",
                        guild_id,
                        f"market-opinion:{stock_row['id']}:{evaluation_date}",
                    )
                    existing = await conn.fetch(
                        """SELECT id,discord_user_id,delivery_status,status
                             FROM bank_stock_opinion_requests
                            WHERE guild_id=$1 AND stock_id=$2 AND evaluation_date=$3
                            ORDER BY id""",
                        guild_id,
                        stock_row["id"],
                        evaluation_date,
                    )
                    if existing:
                        requests = list(existing)
                        selected_members = {}
                    else:
                        requests = []
                        for user_id in selected_members:
                            request = await conn.fetchrow(
                                """INSERT INTO bank_stock_opinion_requests
                                     (guild_id,stock_id,evaluation_date,discord_user_id)
                                   VALUES ($1,$2,$3,$4) RETURNING id,discord_user_id,
                                         delivery_status,status""",
                                guild_id,
                                stock_row["id"],
                                evaluation_date,
                                user_id,
                            )
                            requests.append(request)
        for request in requests:
            user_id = str(request["discord_user_id"])
            member = selected_members.get(user_id)
            if member is None or request["delivery_status"] != "pending":
                continue
            request_id = int(request["id"])
            try:
                language = await get_user_language(member.id)
                message = (
                    f"오늘 {stock_row['name']} 평가의 무작위 의견 제출 대상으로 선정되었습니다. "
                    f"서버에서 `/market opinion-submit`을 실행하고 요청 번호 `{request_id}`와 "
                    "근거를 입력해 주세요. 의견은 다수결이 아니라 근거를 검토해 평가에 반영합니다."
                    if language == "ko"
                    else f"You were randomly selected to share an opinion on {stock_row['name']} today. "
                    f"In the server, run `/market opinion-submit` with request ID `{request_id}` "
                    "and your reasoning. Opinions are reviewed for evidence, not counted as a simple majority."
                )
                await send_gold_dm(member, message)
                delivery_status = "sent"
            except discord.HTTPException:
                delivery_status = "failed"
            async with pool.acquire() as conn:
                await conn.execute(
                    "UPDATE bank_stock_opinion_requests SET delivery_status=$1 WHERE id=$2",
                    delivery_status,
                    request_id,
                )
            request["delivery_status"] = delivery_status
        language = await get_user_language(interaction.user.id)
        if language == "en":
            text = f"Opinion sample for {stock_row['name']} · {len(requests)}/7 selected\n"
            text += "\n".join(
                f"#{row['id']} <@{row['discord_user_id']}> · "
                f"{'DM sent' if row['delivery_status'] == 'sent' else 'DM failed'}"
                for row in requests
            )
        else:
            text = f"{stock_row['name']} 무작위 의견 표본 · {len(requests)}/7명 선정\n"
            text += "\n".join(
                f"#{row['id']} <@{row['discord_user_id']}> · "
                f"{'DM 전송됨' if row['delivery_status'] == 'sent' else 'DM 전송 실패'}"
                for row in requests
            )
        await send_private(interaction, text)

    await safe_command(interaction, run)


@market_group.command(
    name="opinions",
    description="관리자: 오늘 선정된 시장 의견과 제출 현황을 확인합니다",
)
@app_commands.checks.has_permissions(administrator=True)
@app_commands.describe(stock="의견을 확인할 종목")
async def market_opinions(
    interaction: discord.Interaction, stock: str
) -> None:
    async def run():
        guild_id = require_guild(interaction)
        today = datetime.now(ZoneInfo("Asia/Seoul")).date().isoformat()
        async with pool.acquire() as conn:
            stock_row = await find_stock(conn, guild_id, stock)
            rows = await conn.fetch(
                """SELECT id,discord_user_id,status,delivery_status,response
                     FROM bank_stock_opinion_requests
                    WHERE guild_id=$1 AND stock_id=$2 AND evaluation_date=$3
                    ORDER BY id""",
                guild_id,
                stock_row["id"],
                today,
            )
        language = await get_user_language(interaction.user.id)
        if not rows:
            message = (
                f"No opinion sample has been drawn for {stock_row['name']} today."
                if language == "en"
                else f"오늘 {stock_row['name']} 의견 표본을 아직 선정하지 않았습니다."
            )
        else:
            submitted = sum(row["status"] == "submitted" for row in rows)
            if language == "en":
                message = (
                    f"Today's opinions for {stock_row['name']} · "
                    f"{submitted}/{len(rows)} submitted\n"
                )
                message += "\n\n".join(
                    f"#{row['id']} <@{row['discord_user_id']}> · "
                    f"{'Submitted' if row['status'] == 'submitted' else 'No response'}"
                    f" · {'DM sent' if row['delivery_status'] == 'sent' else 'DM failed'}\n"
                    f"{row['response'] or 'No opinion submitted.'}"
                    for row in rows
                )
            else:
                message = (
                    f"오늘 {stock_row['name']} 의견 · "
                    f"{submitted}/{len(rows)}명 제출\n"
                )
                message += "\n\n".join(
                    f"#{row['id']} <@{row['discord_user_id']}> · "
                    f"{'제출 완료' if row['status'] == 'submitted' else '미제출'}"
                    f" · {'DM 전송됨' if row['delivery_status'] == 'sent' else 'DM 전송 실패'}\n"
                    f"{row['response'] or '의견 미제출'}"
                    for row in rows
                )
        await send_private(interaction, message)

    await safe_command(interaction, run)


@market_group.command(
    name="evaluate", description="길드 합의 점수와 세부 평가 근거를 등록합니다"
)
@app_commands.checks.has_permissions(administrator=True)
async def market_evaluate(
    interaction: discord.Interaction,
    stock: str,
    content: app_commands.Range[int, -6, 6],
    activity: app_commands.Range[int, -6, 6],
    membership: app_commands.Range[int, -5, 5],
    events: app_commands.Range[int, -8, 8],
    growth: app_commands.Range[int, -5, 5],
    influence: app_commands.Range[int, -5, 5],
    opinion: app_commands.Range[int, -5, 5],
    evidence: str,
) -> None:
    async def run():
        guild_id = require_guild(interaction)
        now = datetime.now(ZoneInfo("Asia/Seoul"))
        if not 1230 <= now.hour * 60 + now.minute < 1260:
            raise ValueError(
                "평가는 한국 시간 20:30~21:00 사이에만 등록할 수 있습니다."
            )
        random_score = random.randint(-10, 10)
        date = now.date().isoformat()
        async with pool.acquire() as conn:
            async with conn.transaction():
                row = await find_stock(conn, guild_id, stock, lock=True)
                officer = await conn.fetchval(
                    "SELECT 1 FROM bank_stock_officers WHERE stock_id=$1 AND discord_user_id=$2",
                    row["id"],
                    str(interaction.user.id),
                )
                if officer:
                    raise ValueError(
                        "해당 길드의 지정 관계자는 자기 종목 평가에 참여할 수 없습니다."
                    )
                guild_scores = await load_guild_score_summary(
                    conn, guild_id, int(row["id"]), date
                )
                opinion_counts = await conn.fetchrow(
                    """SELECT COUNT(*) total,
                              COUNT(*) FILTER (WHERE status='submitted') submitted
                         FROM bank_stock_opinion_requests
                        WHERE guild_id=$1 AND stock_id=$2 AND evaluation_date=$3""",
                    guild_id,
                    row["id"],
                    date,
                )
                validate_market_opinion_score(
                    opinion,
                    int(opinion_counts["total"]),
                    int(opinion_counts["submitted"]),
                )
                base_score = guild_scores["base_score"]
                final_score = base_score + random_score
                low, high = evaluation_change_range(final_score)
                change = random.randint(low, high) if low != high else low
                new_price = (
                    row["current_price"]
                    if change == 0
                    else max(
                        1, math.floor(row["current_price"] * (1 + change / 100) + 0.5)
                    )
                )
                ev = await conn.fetchrow(
                    """INSERT INTO bank_stock_evaluations
                         (guild_id,stock_id,evaluation_date,content_score,activity_score,membership_score,
                          events_score,growth_score,influence_score,opinion_score,base_score,random_score,
                          final_score,change_percent,old_price,new_price,evidence,
                          eligible_guild_count,consensus_guild_count,status,created_by)
                       VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14,$15,$16,$17,$18,$19,'pending',$20)
                       ON CONFLICT (stock_id,evaluation_date) DO UPDATE SET content_score=EXCLUDED.content_score,
                         activity_score=EXCLUDED.activity_score,membership_score=EXCLUDED.membership_score,
                         events_score=EXCLUDED.events_score,growth_score=EXCLUDED.growth_score,
                         influence_score=EXCLUDED.influence_score,opinion_score=EXCLUDED.opinion_score,
                         base_score=EXCLUDED.base_score,random_score=EXCLUDED.random_score,
                          final_score=EXCLUDED.final_score,change_percent=EXCLUDED.change_percent,
                          eligible_guild_count=EXCLUDED.eligible_guild_count,
                          consensus_guild_count=EXCLUDED.consensus_guild_count,
                         old_price=EXCLUDED.old_price,new_price=EXCLUDED.new_price,evidence=EXCLUDED.evidence,
                         status='pending',created_by=EXCLUDED.created_by,created_at=now(),published_at=NULL
                       RETURNING id""",
                    guild_id,
                    row["id"],
                    date,
                    content,
                    activity,
                    membership,
                    events,
                    growth,
                    influence,
                    opinion,
                    base_score,
                    random_score,
                    final_score,
                    change,
                    row["current_price"],
                    new_price,
                    evidence,
                    guild_scores["eligible_guild_count"],
                    guild_scores["consensus_guild_count"],
                    str(interaction.user.id),
                )
        await send_private(
            interaction,
            f"**{row['name']} 평가 저장**\n길드 합의 기본 {base_score}점 "
            f"({guild_scores['consensus_guild_count']}/{guild_scores['eligible_guild_count']}개 길드 합의) "
            f"+ 무작위 {signed(random_score)}점 = 최종 {final_score}점 · "
            f"변동률 {signed(change)}% · 기준가 {fmt(row['current_price'])} → {fmt(new_price)}\n"
            f"21:00 시세 공지 예정. 평가 #{ev['id']}.",
        )

    await safe_command(interaction, run)


@market_group.command(name="publish", description="오늘 평가와 새 주가를 공지합니다")
@app_commands.checks.has_permissions(administrator=True)
async def market_publish(
    interaction: discord.Interaction, stock: str | None = None
) -> None:
    async def run():
        guild_id = require_guild(interaction)
        date = datetime.now(ZoneInfo("Asia/Seoul")).date().isoformat()
        async with pool.acquire() as conn:
            async with conn.transaction():
                await ensure_unscored_market_evaluations(
                    conn, guild_id, date, stock
                )
                rows = await conn.fetch(
                    """SELECT e.id,e.stock_id,s.name,e.old_price,e.new_price,e.content_score,e.activity_score,
                              e.membership_score,e.events_score,e.growth_score,e.influence_score,e.opinion_score,
                              e.base_score,e.random_score,e.final_score,e.eligible_guild_count,
                              e.consensus_guild_count,e.change_percent,e.evidence,e.created_by
                         FROM bank_stock_evaluations e JOIN bank_stocks s ON s.id=e.stock_id
                        WHERE e.guild_id=$1 AND e.evaluation_date=$2 AND e.status='pending'
                          AND ($3::text IS NULL OR lower(trim(s.name))=lower(trim($3)))
                        ORDER BY lower(s.name),s.name FOR UPDATE OF e""",
                    guild_id,
                    date,
                    stock,
                )
                if not rows:
                    raise ValueError("오늘 공지할 미게시 평가가 없습니다.")
                for row in rows:
                    await conn.execute(
                        "UPDATE bank_stocks SET current_price=$1 WHERE id=$2",
                        row["new_price"],
                        row["stock_id"],
                    )
                    await conn.execute(
                        "UPDATE bank_stock_evaluations SET status='published',published_at=now() WHERE id=$1",
                        row["id"],
                    )
                    await conn.execute(
                        """INSERT INTO bank_market_news (guild_id,stock_id,title,content,created_by)
                           VALUES ($1,$2,$3,$4,'system')""",
                        guild_id,
                        row["stock_id"],
                        f"{row['name']} 일일 시세",
                        market_news_content(row),
                    )
                if stock is None:
                    await conn.execute(
                        "INSERT INTO bank_market_cycles (guild_id,cycle_date,stage) VALUES ($1,$2,'publish') ON CONFLICT DO NOTHING",
                        guild_id,
                        date,
                    )
        message = "오늘 가상주식 시세 발표\n" + "\n\n".join(
            market_report_line(row)
            for row in rows
        )
        await send_private(interaction, message)
        await send_announcement(guild_id, message)

    await safe_command(interaction, run)


async def announcement_channel_autocomplete(
    interaction: discord.Interaction, current: str
) -> list[app_commands.Choice[str]]:
    guild = interaction.guild
    if guild is None:
        return []

    search = current.strip().casefold().lstrip("#")
    channels = sorted(guild.text_channels, key=lambda channel: channel.name.casefold())
    matches = [
        channel
        for channel in channels
        if not search or search in channel.name.casefold() or search in str(channel.id)
    ]
    return [
        app_commands.Choice(
            name=(
                f"#{channel.name} · {channel.category.name}"
                if channel.category
                else f"#{channel.name}"
            )[:100],
            value=str(channel.id),
        )
        for channel in matches[:25]
    ]


async def autocomplete_fetch(
    interaction: discord.Interaction,
    query: str,
    *parameters: object,
) -> list[asyncpg.Record]:
    if interaction.guild_id is None:
        return []
    try:
        async with pool.acquire() as conn:
            return await conn.fetch(query, str(interaction.guild_id), *parameters)
    except asyncpg.PostgresError:
        command = getattr(interaction.command, "qualified_name", "unknown")
        logger.warning(
            "Autocomplete lookup failed for %s",
            command,
            exc_info=True,
        )
        return []


def autocomplete_search(current: str | None) -> str:
    return (current or "").strip()


def autocomplete_id_search(current: str | int) -> str:
    return str(current).strip().lstrip("#").strip()


def autocomplete_is_english(interaction: discord.Interaction) -> bool:
    return str(getattr(interaction, "locale", "")).startswith("en")


def currency_choice(row: asyncpg.Record, *, suffix: str = "") -> app_commands.Choice[str]:
    if is_bell_currency(row):
        display_name = "Bell"
        symbol = BELL_CURRENCY_SYMBOL
        value = BELL_CURRENCY_NAME
    elif is_coin_currency(row):
        display_name = "COIN"
        symbol = COIN_CURRENCY_SYMBOL
        value = COIN_CURRENCY_NAME
    else:
        display_name = row["name"]
        symbol = row["symbol"]
        value = row["name"]
    return app_commands.Choice(
        name=f"{display_name} · {symbol}{suffix}"[:100],
        value=value,
    )


async def currency_autocomplete(
    interaction: discord.Interaction, current: str
) -> list[app_commands.Choice[str]]:
    search = autocomplete_search(current)
    rows = await autocomplete_fetch(
        interaction,
        """SELECT name,symbol FROM bank_currencies
             WHERE guild_id=$1 AND active=true
               AND ($2='' OR name ILIKE '%' || $2 || '%'
                         OR symbol ILIKE '%' || $2 || '%'
                         OR (lower(name) IN ('bell','벨')
                             AND lower($2) IN ('bell','벨'))
                         OR (lower(name) IN ('bell','벨') AND upper($2)='B'
                             AND upper(symbol) IN ('B','BELL','벨'))
                         OR ((lower(name) IN ('coin','코인') OR upper(symbol)='COIN')
                             AND lower($2) IN ('coin','코인')))
             ORDER BY is_base DESC,lower(name),name LIMIT 25""",
        search,
    )
    return [currency_choice(row) for row in rows]


async def credit_loan_currency_autocomplete(
    interaction: discord.Interaction, current: str
) -> list[app_commands.Choice[str]]:
    search = autocomplete_search(current)
    rows = await autocomplete_fetch(
        interaction,
        """SELECT name,symbol FROM bank_currencies
             WHERE guild_id=$1 AND active=true
               AND lower(name) IN ('bell','벨')
               AND ($2='' OR name ILIKE '%' || $2 || '%'
                         OR symbol ILIKE '%' || $2 || '%'
                         OR lower($2) IN ('bell','벨')
                         OR (upper($2)='B' AND upper(symbol) IN ('B','BELL','벨')))
             LIMIT 25""",
        search,
    )
    return [currency_choice(row) for row in rows]


async def admin_currency_name_autocomplete(
    interaction: discord.Interaction, current: str
) -> list[app_commands.Choice[str]]:
    if not has_server_admin_access(interaction.user):
        return []
    search = autocomplete_search(current)
    rows = await autocomplete_fetch(
        interaction,
        """SELECT name,symbol,active FROM bank_currencies
             WHERE guild_id=$1
               AND ($2='' OR name ILIKE '%' || $2 || '%'
                         OR symbol ILIKE '%' || $2 || '%'
                         OR (lower(name) IN ('bell','벨')
                             AND lower($2) IN ('bell','벨'))
                         OR (lower(name) IN ('bell','벨') AND upper($2)='B'
                             AND upper(symbol) IN ('B','BELL','벨'))
                         OR ((lower(name) IN ('coin','코인') OR upper(symbol)='COIN')
                             AND lower($2) IN ('coin','코인')))
             ORDER BY active DESC,is_base DESC,lower(name),name LIMIT 25""",
        search,
    )
    english = autocomplete_is_english(interaction)
    choices = []
    for row in rows:
        state = (
            ("active" if row["active"] else "inactive")
            if english
            else ("사용 중" if row["active"] else "중지")
        )
        choices.append(
            currency_choice(row, suffix=f" · {state}")
        )
    return choices


def stock_choices(
    interaction: discord.Interaction, rows: list[asyncpg.Record]
) -> list[app_commands.Choice[str]]:
    english = autocomplete_is_english(interaction)
    return [
        app_commands.Choice(
            name=(
                f"{row['name']} · {fmt(row['current_price'])}"
                + (
                    f" · {'listed' if row['listed'] else 'delisted'}"
                    if english
                    else f" · {'상장' if row['listed'] else '폐지'}"
                )
            )[:100],
            value=row["name"],
        )
        for row in rows
    ]


async def stock_autocomplete(
    interaction: discord.Interaction,
    current: str,
    *,
    listed: bool | None = None,
) -> list[app_commands.Choice[str]]:
    search = autocomplete_search(current)
    rows = await autocomplete_fetch(
        interaction,
        """SELECT name,current_price,listed FROM bank_stocks
             WHERE guild_id=$1 AND ($2::boolean IS NULL OR listed=$2)
               AND ($3='' OR name ILIKE '%' || $3 || '%')
             ORDER BY listed DESC,lower(name),name LIMIT 25""",
        listed,
        search,
    )
    return stock_choices(interaction, rows)


async def listed_stock_autocomplete(
    interaction: discord.Interaction, current: str
) -> list[app_commands.Choice[str]]:
    return await stock_autocomplete(interaction, current, listed=True)


async def admin_stock_autocomplete(
    interaction: discord.Interaction, current: str
) -> list[app_commands.Choice[str]]:
    if not has_server_admin_access(interaction.user):
        return []
    return await stock_autocomplete(interaction, current)


async def admin_listed_stock_autocomplete(
    interaction: discord.Interaction, current: str
) -> list[app_commands.Choice[str]]:
    if not has_server_admin_access(interaction.user):
        return []
    return await stock_autocomplete(interaction, current, listed=True)


async def market_publish_stock_autocomplete(
    interaction: discord.Interaction, current: str
) -> list[app_commands.Choice[str]]:
    if not has_server_admin_access(interaction.user):
        return []
    search = autocomplete_search(current)
    today = datetime.now(ZoneInfo("Asia/Seoul")).date().isoformat()
    rows = await autocomplete_fetch(
        interaction,
        """SELECT s.name,s.current_price,s.listed FROM bank_stocks s
             WHERE s.guild_id=$1
               AND (s.listed=true OR EXISTS (
                    SELECT 1 FROM bank_stock_evaluations e
                     WHERE e.stock_id=s.id AND e.evaluation_date=$2
                       AND e.status='pending'))
               AND ($3='' OR s.name ILIKE '%' || $3 || '%')
             ORDER BY s.listed DESC,lower(s.name),s.name LIMIT 25""",
        today,
        search,
    )
    return stock_choices(interaction, rows)


async def admin_delisted_stock_autocomplete(
    interaction: discord.Interaction, current: str
) -> list[app_commands.Choice[str]]:
    if not has_server_admin_access(interaction.user):
        return []
    return await stock_autocomplete(interaction, current, listed=False)


async def order_id_autocomplete(
    interaction: discord.Interaction, current: str | int
) -> list[app_commands.Choice[int]]:
    search = autocomplete_id_search(current)
    rows = await autocomplete_fetch(
        interaction,
        """SELECT o.id,s.name,o.side,o.remaining,o.limit_price
             FROM bank_stock_orders o
             JOIN bank_accounts a ON a.id=o.account_id AND a.guild_id=o.guild_id
             JOIN bank_stocks s ON s.id=o.stock_id
            WHERE o.guild_id=$1 AND a.discord_user_id=$2
              AND o.status IN ('open','partial')
              AND ($3='' OR o.id::text ILIKE '%' || $3 || '%'
                        OR s.name ILIKE '%' || $3 || '%')
            ORDER BY o.created_at DESC,o.id DESC LIMIT 25""",
        str(interaction.user.id),
        search,
    )
    english = autocomplete_is_english(interaction)
    choices = []
    for row in rows:
        side = (
            ("Buy" if row["side"] == "buy" else "Sell")
            if english
            else ("매수" if row["side"] == "buy" else "매도")
        )
        unit = "shares" if english else "주"
        choices.append(
            app_commands.Choice(
                name=(
                    f"#{row['id']} · {row['name']} · {side} · "
                    f"{fmt(row['remaining'])} {unit} @ {fmt(row['limit_price'])}"
                )[:100],
                value=int(row["id"]),
            )
        )
    return choices


async def personal_loan_autocomplete(
    interaction: discord.Interaction, current: str | int
) -> list[app_commands.Choice[int]]:
    search = autocomplete_id_search(current)
    rows = await autocomplete_fetch(
        interaction,
        """SELECT l.id,l.loan_type,l.amount_due,l.collateral_item
             FROM bank_loans l
             JOIN bank_accounts a ON a.id=l.account_id AND a.guild_id=l.guild_id
            WHERE l.guild_id=$1 AND a.discord_user_id=$2
              AND l.status='approved' AND l.amount_due>0
              AND ($3='' OR l.id::text ILIKE '%' || $3 || '%'
                        OR COALESCE(l.collateral_item,'') ILIKE '%' || $3 || '%')
            ORDER BY l.id DESC LIMIT 25""",
        str(interaction.user.id),
        search,
    )
    english = autocomplete_is_english(interaction)
    return [
        app_commands.Choice(
            name=(
                f"#{row['id']} · "
                f"{'Collateral' if row['loan_type'] == 'collateral' else 'Credit'} · "
                f"{fmt(row['amount_due'])} Bell"
                if english
                else f"#{row['id']} · "
                f"{'담보' if row['loan_type'] == 'collateral' else '신용'} · "
                f"남은 원리금 {fmt(row['amount_due'])}벨"
            )[:100],
            value=int(row["id"]),
        )
        for row in rows
    ]


async def extendable_loan_autocomplete(
    interaction: discord.Interaction, current: str | int
) -> list[app_commands.Choice[int]]:
    if not tier_at_least(tier_for(interaction.user), "silver"):
        return []
    search = autocomplete_id_search(current)
    rows = await autocomplete_fetch(
        interaction,
        """SELECT l.id,l.loan_type,l.amount_due
             FROM bank_loans l
             JOIN bank_accounts a ON a.id=l.account_id AND a.guild_id=l.guild_id
             LEFT JOIN bank_tier_settings ts ON ts.guild_id=l.guild_id
            WHERE l.guild_id=$1 AND a.discord_user_id=$2
              AND l.status='approved' AND l.due_at IS NOT NULL
              AND ts.loan_extension_days > 0 AND ts.loan_extension_limit > 0
              AND l.extension_count < ts.loan_extension_limit
              AND ($3='' OR l.id::text ILIKE '%' || $3 || '%')
            ORDER BY l.id DESC LIMIT 25""",
        str(interaction.user.id),
        search,
    )
    english = autocomplete_is_english(interaction)
    return [
        app_commands.Choice(
            name=(
                f"#{row['id']} · "
                f"{'Collateral' if row['loan_type'] == 'collateral' else 'Credit'} · "
                f"{fmt(row['amount_due'])} Bell"
                if english
                else f"#{row['id']} · "
                f"{'담보' if row['loan_type'] == 'collateral' else '신용'} · "
                f"{fmt(row['amount_due'])}벨"
            )[:100],
            value=int(row["id"]),
        )
        for row in rows
    ]


async def admin_loan_autocomplete(
    interaction: discord.Interaction, current: str | int, mode: str
) -> list[app_commands.Choice[int]]:
    if not has_server_admin_access(interaction.user):
        return []
    conditions = {
        "credit": "l.status='pending' AND l.loan_type='credit'",
        "collateral": "l.status='pending' AND l.loan_type='collateral'",
        "pending": "l.status='pending'",
        "return": (
            "l.loan_type='collateral' AND l.status='repaid' "
            "AND l.collateral_status='return_due'"
        ),
    }
    condition = conditions[mode]
    search = autocomplete_id_search(current)
    rows = await autocomplete_fetch(
        interaction,
        f"""SELECT l.id,l.loan_type,l.principal,l.collateral_item,a.discord_user_id
              FROM bank_loans l JOIN bank_accounts a ON a.id=l.account_id
             WHERE l.guild_id=$1 AND {condition}
               AND ($2='' OR l.id::text ILIKE '%' || $2 || '%'
                         OR COALESCE(l.collateral_item,'') ILIKE '%' || $2 || '%')
             ORDER BY l.created_at,l.id LIMIT 25""",
        search,
    )
    english = autocomplete_is_english(interaction)
    guild = interaction.guild
    choices = []
    for row in rows:
        member = (
            guild.get_member(int(row["discord_user_id"]))
            if guild is not None
            else None
        )
        member_name = (
            member.display_name
            if member
            else f"<@{row['discord_user_id']}>"
        )
        if english:
            loan_type = (
                "Collateral" if row["loan_type"] == "collateral" else "Credit"
            )
        else:
            loan_type = "담보" if row["loan_type"] == "collateral" else "신용"
        choices.append(
            app_commands.Choice(
                name=(
                    f"#{row['id']} · {member_name} · {loan_type} · "
                    f"{fmt(row['principal'])} {'Bell' if english else '벨'}"
                )[:100],
                value=int(row["id"]),
            )
        )
    return choices


async def pending_credit_loan_autocomplete(
    interaction: discord.Interaction, current: str | int
) -> list[app_commands.Choice[int]]:
    return await admin_loan_autocomplete(interaction, current, "credit")


async def pending_collateral_loan_autocomplete(
    interaction: discord.Interaction, current: str | int
) -> list[app_commands.Choice[int]]:
    return await admin_loan_autocomplete(interaction, current, "collateral")


async def pending_loan_autocomplete(
    interaction: discord.Interaction, current: str | int
) -> list[app_commands.Choice[int]]:
    return await admin_loan_autocomplete(interaction, current, "pending")


async def returnable_collateral_loan_autocomplete(
    interaction: discord.Interaction, current: str | int
) -> list[app_commands.Choice[int]]:
    return await admin_loan_autocomplete(interaction, current, "return")


async def request_id_autocomplete(
    interaction: discord.Interaction, current: str | int
) -> list[app_commands.Choice[int]]:
    if not has_server_admin_access(interaction.user):
        return []
    search = autocomplete_id_search(current)
    rows = await autocomplete_fetch(
        interaction,
        """SELECT id,item_name,quantity,status
             FROM bank_item_requests
            WHERE guild_id=$1 AND status IN ('pending','accepted')
              AND ($2='' OR id::text ILIKE '%' || $2 || '%'
                        OR item_name ILIKE '%' || $2 || '%')
            ORDER BY CASE status WHEN 'pending' THEN 0 ELSE 1 END,created_at
            LIMIT 25""",
        search,
    )
    english = autocomplete_is_english(interaction)
    return [
        app_commands.Choice(
            name=(
                f"#{row['id']} · {row['item_name']} × {fmt(row['quantity'])} · "
                f"{'Pending' if row['status'] == 'pending' else 'Accepted'}"
                if english
                else f"#{row['id']} · {row['item_name']} × {fmt(row['quantity'])}개 · "
                f"{'대기' if row['status'] == 'pending' else '수락'}"
            )[:100],
            value=int(row["id"]),
        )
        for row in rows
    ]


def resolve_announcement_channel(
    guild: discord.Guild, value: str
) -> discord.TextChannel:
    channel_input = value.strip()
    if channel_input.startswith("<#") and channel_input.endswith(">"):
        channel_input = channel_input[2:-1]

    if channel_input.isdecimal():
        channel = guild.get_channel(int(channel_input))
    else:
        channel_name = channel_input.lstrip("#").casefold()
        channel = next(
            (
                candidate
                for candidate in guild.text_channels
                if candidate.name.casefold() == channel_name
            ),
            None,
        )

    if not isinstance(channel, discord.TextChannel):
        raise ValueError(
            "텍스트 채널을 찾지 못했습니다. 자동완성 목록에서 선택하거나 채널 이름을 확인해 주세요."
        )
    return channel


@market_group.command(
    name="channel", description="관리자 전용 · 시세·뉴스 공지 채널을 설정합니다"
)
@app_commands.checks.has_permissions(administrator=True)
async def market_channel(interaction: discord.Interaction, channel: str) -> None:
    async def run():
        guild = interaction.guild
        if guild is None:
            raise ValueError("서버에서만 공지 채널을 설정할 수 있습니다.")
        guild_id = require_guild(interaction)
        target_channel = resolve_announcement_channel(guild, channel)
        async with pool.acquire() as conn:
            await conn.execute(
                """INSERT INTO bank_guild_settings (guild_id,announcement_channel_id)
                   VALUES ($1,$2) ON CONFLICT (guild_id) DO UPDATE SET announcement_channel_id=EXCLUDED.announcement_channel_id""",
                guild_id,
                str(target_channel.id),
            )
        await send_private(
            interaction,
            f"시세·뉴스 공지 채널을 {target_channel.mention}로 설정했습니다.",
        )

    await safe_command(interaction, run)


@market_group.command(name="note", description="확인된 시장 소식을 등록합니다")
@app_commands.checks.has_permissions(administrator=True)
async def market_note(
    interaction: discord.Interaction, title: str, content: str, stock: str | None = None
) -> None:
    async def run():
        guild_id = require_guild(interaction)
        async with pool.acquire() as conn:
            stock_row = await find_stock(conn, guild_id, stock) if stock else None
            await conn.execute(
                """INSERT INTO bank_market_news (guild_id,stock_id,title,content,created_by)
                   VALUES ($1,$2,$3,$4,$5)""",
                guild_id,
                stock_row["id"] if stock_row else None,
                title,
                content,
                str(interaction.user.id),
            )
        message = f"**[시장 뉴스{(' · ' + stock_row['name']) if stock_row else ''}] {title}**\n{content}"
        await send_private(interaction, "시장을 공지했습니다.")
        await send_announcement(guild_id, message)

    await safe_command(interaction, run)


async def change_officer(
    guild_id: str, stock_name: str, user_id: str, add: bool
) -> str:
    async with pool.acquire() as conn:
        async with conn.transaction():
            stock = await find_stock(conn, guild_id, stock_name, lock=True)
            if add:
                count = await conn.fetchval(
                    "SELECT COUNT(*) FROM bank_stock_officers WHERE stock_id=$1",
                    stock["id"],
                )
                already = await conn.fetchval(
                    "SELECT 1 FROM bank_stock_officers WHERE stock_id=$1 AND discord_user_id=$2",
                    stock["id"],
                    user_id,
                )
                if not already and count >= 2:
                    raise ValueError("종목별 관계자는 최대 2명까지 지정할 수 있습니다.")
                await conn.execute(
                    "INSERT INTO bank_stock_officers (stock_id,discord_user_id) VALUES ($1,$2) ON CONFLICT DO NOTHING",
                    stock["id"],
                    user_id,
                )
            else:
                result = await conn.execute(
                    "DELETE FROM bank_stock_officers WHERE stock_id=$1 AND discord_user_id=$2",
                    stock["id"],
                    user_id,
                )
                if result.endswith("0"):
                    raise ValueError("해당 종목의 관계자 지정을 찾을 수 없습니다.")
    return stock["name"]


@market_group.command(
    name="officer-add", description="길드 관계자를 지정합니다 (종목별 최대 2명)"
)
@app_commands.checks.has_permissions(administrator=True)
async def market_officer_add(
    interaction: discord.Interaction, stock: str, officer: discord.User
) -> None:
    async def run():
        name = await change_officer(
            require_guild(interaction), stock, str(officer.id), True
        )
        await send_private(
            interaction,
            f"{name} 관계자를 지정했습니다. 해당 관계자는 소속 종목 평가에서 제외됩니다.",
        )

    await safe_command(interaction, run)


@market_group.command(
    name="officer-remove", description="길드 관계자 지정을 해제합니다"
)
@app_commands.checks.has_permissions(administrator=True)
async def market_officer_remove(
    interaction: discord.Interaction, stock: str, officer: discord.User
) -> None:
    async def run():
        name = await change_officer(
            require_guild(interaction), stock, str(officer.id), False
        )
        await send_private(interaction, f"{name} 관계자 지정을 해제했습니다.")

    await safe_command(interaction, run)


bot.tree.add_command(market_group)


@bot.tree.command(name="history", description="내 최근 은행·주식 거래 내역을 확인합니다")
async def history(interaction: discord.Interaction) -> None:
    async def run():
        guild_id = require_guild(interaction)
        async with pool.acquire() as conn:
            acct = await account(
                conn, guild_id, str(interaction.user.id), allow_frozen=True
            )
            rows = await conn.fetch(
                """SELECT t.type,t.amount,t.fee,t.description,t.created_at,c.name currency
                     FROM bank_transactions t JOIN bank_currencies c ON c.id=t.currency_id
                    WHERE t.guild_id=$1 AND (t.actor_account_id=$2 OR t.target_account_id=$2)
                    ORDER BY t.created_at DESC,t.id DESC LIMIT 12""",
                guild_id,
                acct["id"],
            )
        lines = []
        for row in rows:
            when = int(row["created_at"].timestamp())
            description = row["description"] or row["type"]
            fee_text = f" (수수료 {fmt(row['fee'])})" if int(row["fee"]) else ""
            lines.append(
                f"<t:{when}:R> · {description} · {fmt(row['amount'])} {row['currency']}{fee_text}"
            )
        await send_private(interaction, "\n".join(lines) or "거래 내역이 없습니다.")

    await safe_command(interaction, run)


async def apply_credit_overdue_penalties(
    guild_id: str, now: datetime | None = None
) -> int:
    current_time = now or datetime.now(UTC)
    applied_count = 0
    async with pool.acquire() as conn:
        async with conn.transaction():
            overdue_loans = await conn.fetch(
                """SELECT l.id,l.account_id,l.due_at,
                          COALESCE(l.credit_overdue_stage,0) credit_overdue_stage,
                          a.discord_user_id,a.credit_score
                     FROM bank_loans l
                     JOIN bank_accounts a ON a.id=l.account_id
                    WHERE l.guild_id=$1 AND l.loan_type='credit'
                      AND l.status='approved' AND l.due_at IS NOT NULL
                      AND l.due_at <= $2-INTERVAL '5 days'
                      AND COALESCE(l.credit_overdue_stage,0) < 2
                    FOR UPDATE OF l,a SKIP LOCKED""",
                guild_id,
                current_time,
            )
            running_scores: dict[int, int] = {}
            for loan in overdue_loans:
                current_stage = int(loan["credit_overdue_stage"] or 0)
                overdue_seconds = (current_time - loan["due_at"]).total_seconds()
                target_stage, penalty = overdue_penalty_transition(
                    current_stage, overdue_seconds
                )
                if target_stage <= current_stage or penalty <= 0:
                    continue
                applied_count += 1
                await conn.execute(
                    """UPDATE bank_loans
                          SET credit_overdue_stage=$2,
                              credit_overdue_penalty_applied=true
                        WHERE id=$1""",
                    loan["id"],
                    target_stage,
                )
                account_id = int(loan["account_id"])
                old_score = running_scores.get(account_id, int(loan["credit_score"]))
                new_score = max(0, old_score - penalty)
                running_scores[account_id] = new_score
                if new_score == old_score:
                    continue
                await conn.execute(
                    "UPDATE bank_accounts SET credit_score=$1 WHERE id=$2",
                    new_score,
                    account_id,
                )
                stage_label = (
                    "10일 이상 연체"
                    if target_stage == 2 and current_stage == 0
                    else "추가 5일 연체"
                    if target_stage == 2
                    else "5일 연체"
                )
                await conn.execute(
                    """INSERT INTO bank_credit_score_history
                         (guild_id,actor_discord_user_id,target_discord_user_id,
                          old_score,new_score,reason)
                       VALUES ($1,'system',$2,$3,$4,$5)""",
                    guild_id,
                    loan["discord_user_id"],
                    old_score,
                    new_score,
                    f"신용대출 #{loan['id']} {stage_label} (-{penalty}점)",
                )
    return applied_count


async def run_weekly_payroll(
    guild: discord.Guild, now: datetime | None = None
) -> dict[str, int]:
    current_kst = (
        now.astimezone(ZoneInfo("Asia/Seoul"))
        if now is not None and now.tzinfo is not None
        else (now.replace(tzinfo=ZoneInfo("Asia/Seoul")) if now is not None else datetime.now(ZoneInfo("Asia/Seoul")))
    )
    if current_kst.weekday() != 2:
        return {"paid_members": 0, "total_bell": 0}

    guild_id = str(guild.id)
    run_date = current_kst.date().isoformat()
    management_holders = set(role_holder_ids(guild, MANAGEMENT_ROLE_ID))
    trading_holders = set(role_holder_ids(guild, TRADING_ROLE_ID))
    all_holders = sorted(management_holders | trading_holders)

    paid_members = 0
    total_bell = 0
    async with pool.acquire() as conn:
        async with conn.transaction():
            claimed = await conn.fetchval(
                """INSERT INTO bank_weekly_payroll_runs (guild_id,run_date)
                   VALUES ($1,$2)
                   ON CONFLICT (guild_id,run_date) DO NOTHING
                   RETURNING id""",
                guild_id,
                run_date,
            )
            if not claimed:
                return {"paid_members": 0, "total_bell": 0}
            if not all_holders:
                return {"paid_members": 0, "total_bell": 0}
            bell = await get_currency(conn, guild_id, BELL_CURRENCY_NAME, lock=True)
            for user_id in all_holders:
                roles_for_user = []
                if user_id in management_holders:
                    roles_for_user.append(MANAGEMENT_ROLE_ID)
                if user_id in trading_holders:
                    roles_for_user.append(TRADING_ROLE_ID)
                payout = calculate_weekly_payroll_for_roles(roles_for_user)
                if payout <= 0:
                    continue
                acct = await get_or_create_account(conn, guild_id, user_id)
                await ensure_balance(conn, acct["id"], bell["id"])
                await conn.execute(
                    "UPDATE bank_balances SET wallet=wallet+$1 WHERE account_id=$2 AND currency_id=$3",
                    payout,
                    acct["id"],
                    bell["id"],
                )
                await record_transaction(
                    conn,
                    guild_id,
                    "weekly_payroll",
                    bell["id"],
                    payout,
                    target_id=acct["id"],
                    description="수요일 주간 급여 지급",
                    metadata={"runDate": run_date, "roles": roles_for_user},
                )
                paid_members += 1
                total_bell += payout
    return {"paid_members": paid_members, "total_bell": total_bell}


async def accrue_interest(guild_id: str, run_date: str) -> bool:
    async with pool.acquire() as conn:
        async with conn.transaction():
            inserted = await conn.fetchval(
                """INSERT INTO bank_interest_runs (guild_id,run_date) VALUES ($1,$2)
                   ON CONFLICT (guild_id,run_date) DO NOTHING RETURNING id""",
                guild_id,
                run_date,
            )
            if not inserted:
                return False
            await conn.execute(
                "INSERT INTO bank_tier_settings (guild_id) VALUES ($1) ON CONFLICT DO NOTHING",
                guild_id,
            )
            await conn.execute(
                """INSERT INTO bank_transactions (guild_id,type,target_account_id,currency_id,amount,description)
                   SELECT a.guild_id,'deposit_interest',a.id,c.id,
                          floor(b.deposit*(c.deposit_rate+CASE WHEN a.tier_key='vip' THEN COALESCE(ts.vip_deposit_rate_bonus,0) ELSE 0 END)/100),
                          '일일 예금 이자'
                     FROM bank_balances b JOIN bank_accounts a ON a.id=b.account_id
                     JOIN bank_currencies c ON c.id=b.currency_id
                     JOIN bank_tier_settings ts ON ts.guild_id=a.guild_id
                    WHERE a.guild_id=$1 AND c.active=true AND b.deposit>0
                      AND (c.deposit_rate+CASE WHEN a.tier_key='vip' THEN COALESCE(ts.vip_deposit_rate_bonus,0) ELSE 0 END)>0
                      AND floor(b.deposit*(c.deposit_rate+CASE WHEN a.tier_key='vip' THEN COALESCE(ts.vip_deposit_rate_bonus,0) ELSE 0 END)/100)>0""",
                guild_id,
            )
            await conn.execute(
                """UPDATE bank_balances b SET deposit=b.deposit+floor(b.deposit*(
                     c.deposit_rate+CASE WHEN a.tier_key='vip' THEN COALESCE(ts.vip_deposit_rate_bonus,0) ELSE 0 END
                   )/100)
                   FROM bank_accounts a,bank_currencies c,bank_tier_settings ts
                  WHERE b.account_id=a.id AND b.currency_id=c.id AND ts.guild_id=a.guild_id
                    AND a.guild_id=$1 AND c.active=true AND b.deposit>0
                    AND (c.deposit_rate+CASE WHEN a.tier_key='vip' THEN COALESCE(ts.vip_deposit_rate_bonus,0) ELSE 0 END)>0""",
                guild_id,
            )
            await conn.execute(
                """INSERT INTO bank_transactions (guild_id,type,target_account_id,currency_id,amount,description)
                   SELECT a.guild_id,'loan_interest',l.account_id,l.currency_id,
                          floor(l.amount_due*l.rate/100),'일일 대출 이자'
                     FROM bank_loans l JOIN bank_accounts a ON a.id=l.account_id
                    WHERE a.guild_id=$1 AND l.status='approved' AND l.rate>0
                      AND floor(l.amount_due*l.rate/100)>0""",
                guild_id,
            )
            await conn.execute(
                """UPDATE bank_loans l SET amount_due=l.amount_due+floor(l.amount_due*l.rate/100)
                     FROM bank_accounts a
                    WHERE l.account_id=a.id AND a.guild_id=$1 AND l.status='approved' AND l.rate>0""",
                guild_id,
            )
    return True


async def close_market_day(guild_id: str, run_date: str) -> int:
    async with pool.acquire() as conn:
        async with conn.transaction():
            claimed = await conn.fetchval(
                """INSERT INTO bank_market_cycles (guild_id,cycle_date,stage) VALUES ($1,$2,'close')
                   ON CONFLICT (guild_id,cycle_date,stage) DO NOTHING RETURNING id""",
                guild_id,
                run_date,
            )
            if not claimed:
                return 0
            accounts = await conn.fetch(
                "SELECT DISTINCT account_id FROM bank_stock_orders WHERE guild_id=$1 AND status IN ('open','partial')",
                guild_id,
            )
            total = 0
            for row in accounts:
                total += await cancel_user_orders(conn, guild_id, row["account_id"])
    return total


async def publish_market_day(guild_id: str, run_date: str) -> list[asyncpg.Record]:
    async with pool.acquire() as conn:
        async with conn.transaction():
            already_published = await conn.fetchval(
                "SELECT 1 FROM bank_market_cycles WHERE guild_id=$1 AND cycle_date=$2 AND stage='publish'",
                guild_id,
                run_date,
            )
            if already_published:
                return []
            await ensure_unscored_market_evaluations(conn, guild_id, run_date)
            rows = await conn.fetch(
                """SELECT e.id,e.stock_id,s.name,e.old_price,e.new_price,e.content_score,e.activity_score,
                          e.membership_score,e.events_score,e.growth_score,e.influence_score,e.opinion_score,
                          e.base_score,e.random_score,e.final_score,e.eligible_guild_count,
                          e.consensus_guild_count,e.change_percent,e.evidence,e.created_by
                     FROM bank_stock_evaluations e JOIN bank_stocks s ON s.id=e.stock_id
                    WHERE e.guild_id=$1 AND e.evaluation_date=$2 AND e.status='pending'
                    ORDER BY lower(s.name),s.name FOR UPDATE OF e""",
                guild_id,
                run_date,
            )
            for row in rows:
                await conn.execute(
                    "UPDATE bank_stocks SET current_price=$1 WHERE id=$2",
                    row["new_price"],
                    row["stock_id"],
                )
                await conn.execute(
                    "UPDATE bank_stock_evaluations SET status='published',published_at=now() WHERE id=$1",
                    row["id"],
                )
                await conn.execute(
                    """INSERT INTO bank_market_news (guild_id,stock_id,title,content,created_by)
                       VALUES ($1,$2,$3,$4,'system')""",
                    guild_id,
                    row["stock_id"],
                    f"{row['name']} 일일 시세",
                    market_news_content(row),
                )
            await conn.execute(
                "INSERT INTO bank_market_cycles (guild_id,cycle_date,stage) VALUES ($1,$2,'publish') ON CONFLICT DO NOTHING",
                guild_id,
                run_date,
            )
    return list(rows)


@tasks.loop(minutes=1)
async def scheduled_tasks() -> None:
    now = datetime.now(ZoneInfo("Asia/Seoul"))
    minute = now.hour * 60 + now.minute
    run_date = now.date().isoformat()
    for guild in bot.guilds:
        guild_id = str(guild.id)
        try:
            earned_voice_minutes = await accrue_voice_bp(guild)
            if earned_voice_minutes:
                logger.info(
                    "Granted voice BP for %s minutes in guild %s",
                    earned_voice_minutes,
                    guild_id,
                )
            overdue_count = await apply_credit_overdue_penalties(guild_id)
            if overdue_count:
                logger.info(
                    "Applied five-day credit-loan overdue penalties to %s loans in guild %s",
                    overdue_count,
                    guild_id,
                )
            if 1230 <= minute < 1260:
                closed = await close_market_day(guild_id, run_date)
                if closed:
                    await send_announcement(
                        guild_id,
                        f"오늘의 주식 주문 접수가 마감되어 미체결 주문 {fmt(closed)}건을 취소했습니다. 21:00 새 시세 발표 후 거래가 재개됩니다.",
                    )
            if 1260 <= minute < 1320:
                reports = await publish_market_day(guild_id, run_date)
                if reports:
                    message = "오늘 가상주식 시세 발표\n" + "\n\n".join(
                        market_report_line(row)
                        for row in reports
                    )
                    await send_announcement(guild_id, message)
            if minute < 30 and await accrue_interest(guild_id, run_date):
                logger.info("Daily interest accrued for guild %s", guild_id)
            if now.weekday() == 2:
                payroll_result = await run_weekly_payroll(guild, now)
                if payroll_result["total_bell"]:
                    logger.info(
                        "Distributed Wednesday payroll (%s Bell to %s members) in guild %s",
                        payroll_result["total_bell"],
                        payroll_result["paid_members"],
                        guild_id,
                    )
        except Exception:
            logger.exception(
                "Scheduled bank/market operation failed for guild %s", guild_id
            )


@scheduled_tasks.before_loop
async def before_scheduled_tasks() -> None:
    await bot.wait_until_ready()


def organize_command_categories(tree: app_commands.CommandTree) -> None:
    categories = {
        name: app_commands.Group(name=name, description=description)
        for name, description in COMMAND_CATEGORIES
    }
    admin_subgroups = {
        "market": app_commands.Group(
            name="market",
            description="Manage stock listings, evaluations, and market updates",
        ),
        "loan": app_commands.Group(
            name="loan", description="Review loan applications and manage collateral"
        ),
        "storage": app_commands.Group(
            name="storage", description="Manage items stored at the bank"
        ),
        "requests": app_commands.Group(
            name="requests", description="Manage bank item requests"
        ),
    }
    for subgroup in admin_subgroups.values():
        categories["admin"].add_command(subgroup)

    def move_tree_command(
        name: str, destination: app_commands.Group, new_name: str | None = None
    ) -> app_commands.Command:
        command = tree.remove_command(name)
        if command is None:
            raise RuntimeError(f"Cannot find command {name!r}.")
        if new_name is not None:
            command.name = new_name
        destination.add_command(command)
        return command

    def move_group_commands(
        source_name: str,
        public_destination: app_commands.Group,
        admin_destination: app_commands.Group | None = None,
        public_renames: dict[str, str] | None = None,
    ) -> app_commands.Group:
        source = tree.remove_command(source_name)
        if not isinstance(source, app_commands.Group):
            raise RuntimeError(f"Cannot find command group {source_name!r}.")
        for child in list(source.commands):
            command = source.get_command(child.name)
            if command is None:
                raise RuntimeError(
                    f"Cannot find {child.name!r} while organizing {source_name!r}."
                )
            source.remove_command(child.name)
            destination = (
                admin_destination
                if command.checks and admin_destination is not None
                else public_destination
            )
            if not command.checks and public_renames:
                command.name = public_renames.get(command.name, command.name)
            destination.add_command(command)
        return source

    for name in (
        "register",
        "balance",
        "bp",
        "attendance",
        "lottery",
        "black-white",
        "go-stop",
        "rps",
        "dice",
        "tier",
        "history",
        "leaderboard",
        "lounge",
        "guild-gold",
        "level-request",
        "level-request-status",
    ):
        move_tree_command(name, categories["profile"])
    for name in ("transfer", "exchange", "deposit", "convert-bp"):
        move_tree_command(name, categories["savings"])
    for name in (
        "mint",
        "confiscate",
        "freeze",
        "unfreeze",
        "supply",
        "tier-benefits",
        "tier-level",
        "tier-requests",
        "tier-request-reject",
        "lounge-channel",
    ):
        move_tree_command(name, categories["admin"])

    public_loans = app_commands.Group(
        name="loan", description="대출 신청·상환·조회"
    )
    move_group_commands(
        "loan", public_loans, admin_subgroups["loan"]
    )
    categories["services"].add_command(public_loans)
    vault = tree.remove_command("vault")
    if not isinstance(vault, app_commands.Group):
        raise RuntimeError("Cannot find command group 'vault'.")
    for child in list(vault.commands):
        if not child.checks:
            continue
        command = vault.get_command(child.name)
        if command is None:
            raise RuntimeError(f"Cannot find {child.name!r} while organizing vault.")
        vault.remove_command(child.name)
        admin_subgroups["storage"].add_command(command)
    categories["services"].add_command(vault)
    move_group_commands(
        "bank-request", categories["requests"], admin_subgroups["requests"]
    )
    stock = tree.remove_command("stock")
    if not isinstance(stock, app_commands.Group):
        raise RuntimeError("Cannot find command group 'stock'.")
    categories["market"].add_command(stock)
    move_tree_command("portfolio", categories["market"])
    move_group_commands(
        "market", categories["market"], admin_subgroups["market"]
    )

    credit = tree.remove_command("credit")
    if not isinstance(credit, app_commands.Group):
        raise RuntimeError("Cannot find command group 'credit'.")
    categories["admin"].add_command(credit)

    currency = tree.remove_command("currency")
    if not isinstance(currency, app_commands.Group):
        raise RuntimeError("Cannot find command group 'currency'.")
    public_currency_list = currency.get_command("list")
    if public_currency_list is None:
        raise RuntimeError("Cannot find the currency list command.")
    currency.remove_command("list")
    public_currency_list.name = "currencies"
    categories["savings"].add_command(public_currency_list)
    categories["admin"].add_command(currency)

    tree.remove_command("tier-config")
    for category in categories.values():
        tree.add_command(category)


def register_menu_command_tree(tree: app_commands.CommandTree) -> None:
    ACTION_COMMANDS_BY_PATH.clear()
    ACTION_COMMANDS_BY_CATEGORY.clear()

    for root in tree.get_commands():
        commands = (
            root.walk_commands()
            if isinstance(root, app_commands.Group)
            else [root]
        )
        for command in commands:
            if isinstance(command, app_commands.Group):
                continue
            path = command.qualified_name
            if path in {"help", "language"}:
                continue
            category = path.split()[0]
            ACTION_COMMANDS_BY_PATH[path] = command
            ACTION_COMMANDS_BY_CATEGORY.setdefault(category, []).append(command)


def register_category_commands(tree: app_commands.CommandTree) -> None:
    def make_category_callback(category_name: str):
        async def open_category(interaction: discord.Interaction) -> None:
            language = await get_user_language(interaction.user.id)
            if category_name == "admin" and not has_server_admin_access(
                interaction.user
            ):
                await send_public(
                    interaction,
                    "이 메뉴는 서버 관리자만 사용할 수 있습니다.",
                    language=language,
                )
                return
            await send_public(
                interaction,
                embed=build_category_embed(category_name, language),
                view=CategoryActionView(
                    interaction.user.id, language, category_name
                ),
                language=language,
            )

        return open_category

    descriptions = dict(COMMAND_CATEGORIES)
    for category_name in descriptions:
        previous = tree.remove_command(category_name)
        if not isinstance(previous, app_commands.Group):
            raise RuntimeError(
                f"Cannot find command group {category_name!r} to expose its action picker."
            )
        tree.add_command(
            app_commands.Command(
                name=category_name,
                description=descriptions[category_name],
                callback=make_category_callback(category_name),
            )
        )


organize_command_categories(bot.tree)
register_menu_command_tree(bot.tree)
register_category_commands(bot.tree)
configure_command_registry(bot.tree)


async def main() -> None:
    await bot.start(require_discord_token())


if __name__ == "__main__":
    asyncio.run(main())
