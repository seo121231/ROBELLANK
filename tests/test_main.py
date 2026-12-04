import unittest
import ast
import os
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import main
from localization import translate_message


class FakeConnection:
    def __init__(self):
        self.language = None
        self.execute_args = None
        self.execute_calls = []
        self.fetch_rows = []
        self.fetch_query = None
        self.fetch_args = None
        self.fetchrow_result = None
        self.fetchrow_query = None
        self.fetchrow_args = None

    async def fetchval(self, query, user_id):
        self.fetch_user_id = user_id
        return self.language

    async def execute(self, query, *args):
        self.execute_args = args
        self.execute_calls.append((query, *args))
        if len(args) >= 2:
            self.language = args[1]

    async def fetchrow(self, query, *args):
        self.fetchrow_query = query
        self.fetchrow_args = args
        return self.fetchrow_result

    async def fetch(self, query, *args):
        self.fetch_query = query
        self.fetch_args = args
        return self.fetch_rows

    def transaction(self):
        return FakeTransaction()


class FakeTransaction:
    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, traceback):
        return False


class FakeAcquire:
    def __init__(self, connection):
        self.connection = connection

    async def __aenter__(self):
        return self.connection

    async def __aexit__(self, exc_type, exc, traceback):
        return False


class FakePool:
    def __init__(self):
        self.connection = FakeConnection()

    def acquire(self):
        return FakeAcquire(self.connection)


class BankBotHelpersTest(unittest.IsolatedAsyncioTestCase):
    def test_discord_token_is_validated_before_startup(self):
        with patch.dict(
            os.environ,
            {
                "DISCORD_TOKEN": "  primary-test-token  ",
                "DISCORD_BOT_TOKEN": "secondary-test-token",
            },
        ):
            with self.assertLogs(main.logger, level="INFO") as captured:
                self.assertEqual(main.require_discord_token(), "primary-test-token")
            self.assertIn("DISCORD_TOKEN", captured.output[0])
            self.assertNotIn("primary-test-token", captured.output[0])

        with patch.dict(
            os.environ,
            {"DISCORD_TOKEN": "   ", "DISCORD_BOT_TOKEN": "  fallback-test-token  "},
        ):
            self.assertEqual(main.require_discord_token(), "fallback-test-token")

        with patch.dict(
            os.environ,
            {"DISCORD_TOKEN": "", "DISCORD_BOT_TOKEN": ""},
        ):
            with self.assertRaisesRegex(
                RuntimeError, "DISCORD_TOKEN or DISCORD_BOT_TOKEN is missing"
            ):
                main.require_discord_token()

    def test_discord_guild_id_is_optional_and_validated(self):
        with patch.dict(os.environ, {"DISCORD_GUILD_ID": ""}):
            self.assertIsNone(main.configured_discord_guild_id())

        with patch.dict(os.environ, {"DISCORD_GUILD_ID": "123456789012345678"}):
            self.assertEqual(
                main.configured_discord_guild_id(), 123456789012345678
            )

        for value in ("not-a-server-id", "0", "-12"):
            with self.subTest(value=value), patch.dict(
                os.environ, {"DISCORD_GUILD_ID": value}
            ):
                with self.assertRaises(RuntimeError):
                    main.configured_discord_guild_id()

    async def test_setup_clears_guild_command_copies_before_global_sync(self):
        class RecordingTree:
            def __init__(self):
                self.cleared_guild_ids = []
                self.synced_guild_ids = []

            async def set_translator(self, translator):
                self.translator = translator

            def clear_commands(self, *, guild=None):
                self.cleared_guild_ids.append(guild.id if guild else None)

            async def sync(self, *, guild=None):
                self.synced_guild_ids.append(guild.id if guild else None)
                return []

        bot = main.BankBot()
        tree = RecordingTree()
        bot.tree = tree

        with (
            patch.object(main, "DATABASE_URL", "postgres://test"),
            patch.object(main, "configured_discord_guild_id", return_value=123456789),
            patch.object(main.asyncpg, "create_pool", new=AsyncMock(return_value=object())),
        ):
            await bot.setup_hook()

        self.assertEqual(tree.cleared_guild_ids, [123456789])
        self.assertEqual(tree.synced_guild_ids, [123456789, None])

    async def test_command_tree_acknowledges_before_database_tier_sync(self):
        events = []

        async def defer():
            events.append("defer")

        async def sync_tier(*args):
            events.append("sync")

        interaction = SimpleNamespace(
            response=SimpleNamespace(is_done=lambda: False, defer=AsyncMock(side_effect=defer)),
            guild_id=123456789,
            user=SimpleNamespace(id=123456, bot=False, roles=[]),
        )

        with (
            patch.object(main, "tier_for", return_value="gold"),
            patch.object(main, "sync_tier", new=AsyncMock(side_effect=sync_tier)) as tier_sync,
        ):
            allowed = await main.bot.tree.interaction_check(interaction)

        self.assertTrue(allowed)
        self.assertEqual(events, ["defer", "sync"])
        interaction.response.defer.assert_awaited_once()
        tier_sync.assert_awaited_once_with("123456789", "123456", "gold")

    def test_normalizes_stock_names_without_tickers(self):
        self.assertEqual(main.normalize_name("  Café   Market "), "café   market")

    def test_tier_thresholds_follow_role_order(self):
        self.assertTrue(main.tier_at_least("silver", "bronze"))
        self.assertTrue(main.tier_at_least("vip", "ace"))
        self.assertFalse(main.tier_at_least("gold", "platinum"))
        self.assertFalse(main.tier_at_least("unknown", "silver"))

    def test_credit_loan_limit_uses_twenty_five_hundred_bell_per_point(self):
        self.assertEqual(main.credit_loan_limit(50, 0), 125_000)
        self.assertEqual(main.credit_loan_limit(100, 0), 250_000)
        self.assertEqual(main.credit_loan_limit(50), 150_000)
        self.assertEqual(main.credit_loan_limit(50, 25_000), 150_000)

    def test_guild_leader_role_does_not_override_manually_assigned_tier(self):
        member = SimpleNamespace(
            id=900002,
            guild=SimpleNamespace(owner_id=900001),
            roles=[SimpleNamespace(id=int(main.GUILD_LEADER_ROLE_ID), name="길드장")],
        )

        self.assertEqual(main.tier_for(member), "bronze")
        self.assertTrue(main.is_ally_guild_master(member))
        self.assertFalse(main.intents.members)

    def test_tier_overview_embed_matches_the_requested_summary_layout(self):
        settings = {
            "platinum_loan_bonus": 25_000,
            "vip_deposit_rate_bonus": 0.05,
        }

        embed = main.build_tier_overview_embed(
            tier_key="gold",
            credit_score=55,
            credit_limit=137_500,
            loan_used=25_000,
            stored=6,
            storage_limit=20,
            settings=settings,
            language="ko",
        )

        field_text = "\n".join(
            f"{field.name}\n{field.value}" for field in embed.fields
        )
        self.assertEqual(len(embed.fields), 7)
        self.assertIn("**등급:** 골드", embed.description)
        self.assertIn("**신용 점수:** 55점", embed.description)
        self.assertIn("**가능한 신용 대출:** 112,500벨", embed.description)
        self.assertIn("**보관함:** 6/20개", embed.description)
        self.assertIn("캐릭터 Lv.150+", field_text)
        self.assertIn("실버 혜택, 신용점수 1점당", field_text)
        self.assertIn("신용대출 한도 25,000벨 추가", field_text)
        self.assertNotIn("혜택 +", field_text)
        self.assertIn("VIP 라운지", field_text)
        self.assertIn("골드, 현재 등급", field_text)
        self.assertNotIn("·", embed.title + embed.description + field_text)

        english = main.build_tier_overview_embed(
            tier_key="gold",
            credit_score=55,
            credit_limit=137_500,
            loan_used=25_000,
            stored=6,
            storage_limit=20,
            settings=settings,
            language="en",
        )
        self.assertIn("**Tier:** Gold", english.description)
        english_field_text = "\n".join(
            f"{field.name}\n{field.value}" for field in english.fields
        )
        self.assertNotIn("·", english.title + english.description + english_field_text)
        self.assertTrue(
            any(
                field.name == "Platinum"
                and "25,000 Bell credit-limit bonus" in field.value
                for field in english.fields
            )
        )
        self.assertIn("Silver benefits, credit loans", english_field_text)
        self.assertNotIn("benefits +", english_field_text)

    def test_bp_level_thresholds_follow_the_supplied_cumulative_formula(self):
        self.assertEqual(main.bp_required_for_level(0), 0)
        self.assertEqual(main.bp_required_for_level(1), 13)
        self.assertEqual(main.bp_required_for_level(2), 50)
        self.assertEqual(main.bp_required_for_level(3), 113)
        self.assertEqual(main.bp_level_for_lifetime_earned(12), 0)
        self.assertEqual(main.bp_level_for_lifetime_earned(13), 1)
        self.assertEqual(main.bp_level_for_lifetime_earned(49), 1)
        self.assertEqual(main.bp_level_for_lifetime_earned(50), 2)
        self.assertEqual(main.bp_level_for_lifetime_earned(113), 3)

    def test_bp_lottery_and_black_white_probability_edges_and_rounding(self):
        self.assertEqual(main.lottery_payout(100, 44), (0, "0배"))
        self.assertEqual(main.lottery_payout(100, 45), (150, "1.5배"))
        self.assertEqual(main.lottery_payout(100, 74), (150, "1.5배"))
        self.assertEqual(main.lottery_payout(100, 75), (200, "2배"))
        self.assertEqual(main.lottery_payout(100, 99), (200, "2배"))
        self.assertEqual(main.bp_payout(1, "1.5"), 2)
        self.assertEqual(main.black_white_payout(50, "black", 0), (100, True))
        self.assertEqual(main.black_white_payout(50, "black", 1), (0, False))

    def test_go_stop_uses_49_percent_success_and_doubles_the_payout(self):
        self.assertTrue(main.bp_go_stop_wins(0))
        self.assertTrue(main.bp_go_stop_wins(48))
        self.assertFalse(main.bp_go_stop_wins(49))
        self.assertFalse(main.bp_go_stop_wins(99))
        self.assertEqual(main.bp_payout(125, main.BP_GO_STOP_MULTIPLIER), 250)
        with self.assertRaises(ValueError):
            main.bp_go_stop_wins(100)

    def test_active_voice_member_lookup_excludes_bots_and_unavailable_members(self):
        human = SimpleNamespace(id=101, bot=False)
        bot_member = SimpleNamespace(id=102, bot=True)
        channels = {
            101: SimpleNamespace(id=501),
            102: SimpleNamespace(id=502),
            103: SimpleNamespace(id=503),
        }
        members = {101: human, 102: bot_member}
        guild = SimpleNamespace(
            _voice_states={
                user_id: SimpleNamespace(channel=channel)
                for user_id, channel in channels.items()
            },
            get_member=members.get,
        )

        self.assertEqual(main.active_voice_members(guild), {"101": "501"})

    def test_full_loan_repayment_credit_changes_follow_due_date(self):
        now = main.datetime.now(main.UTC)
        self.assertEqual(main.completed_loan_credit_delta(None, now), 3)
        self.assertEqual(main.completed_loan_credit_delta(now, now), 3)
        self.assertEqual(
            main.completed_loan_credit_delta(now + main.timedelta(days=1), now), 4
        )
        self.assertEqual(
            main.completed_loan_credit_delta(now - main.timedelta(days=1), now), 0
        )

    def test_nonzero_opinion_score_requires_all_seven_submissions(self):
        main.validate_market_opinion_score(0, 0, 0)
        main.validate_market_opinion_score(3, 7, 7)
        with self.assertRaisesRegex(ValueError, "모두의 의견"):
            main.validate_market_opinion_score(1, 7, 6)

    def test_fraud_adjustment_matches_policy(self):
        self.assertEqual(main.CREDIT_ADJUSTMENTS["fraud"][1], -20)

    def test_stock_sell_fee_is_seven_point_five_percent_rounded_to_nearest_bell(self):
        self.assertEqual(main.calculate_stock_sell_fee(10_000), 750)
        self.assertEqual(main.calculate_stock_sell_fee(6), 0)
        self.assertEqual(main.calculate_stock_sell_fee(7), 1)
        self.assertEqual(main.calculate_stock_sell_fee(200), 15)

    def test_character_level_flow_has_user_request_and_admin_review_commands(self):
        request = main.ACTION_COMMANDS_BY_PATH["profile level-request"]
        status = main.ACTION_COMMANDS_BY_PATH["profile level-request-status"]
        review = main.ACTION_COMMANDS_BY_PATH["admin tier-level"]
        queue = main.ACTION_COMMANDS_BY_PATH["admin tier-requests"]
        reject = main.ACTION_COMMANDS_BY_PATH["admin tier-request-reject"]

        self.assertEqual([item.name for item in request.parameters], ["level", "evidence"])
        self.assertFalse(request.checks)
        self.assertFalse(status.parameters)
        self.assertTrue(review.checks)
        self.assertTrue(queue.checks)
        self.assertTrue(reject.checks)
        self.assertIn("profile level-request", main.ACTION_COMMANDS_BY_PATH)

    async def test_member_can_submit_one_character_level_request(self):
        pool = FakePool()
        pool.connection.fetchrow_result = {"id": 44}
        interaction = SimpleNamespace(user=SimpleNamespace(id=123, bot=False))

        async def run_safe_command(_interaction, action):
            await action()

        with (
            patch.object(main, "pool", pool, create=True),
            patch.object(main, "require_guild", return_value="987"),
            patch.object(main, "safe_command", new=run_safe_command),
            patch.object(main, "send_private", new=AsyncMock()) as send_private,
        ):
            await main.request_character_level.callback(
                interaction, 80, "  in-game screenshot  "
            )

        self.assertIn("INSERT INTO bank_tier_level_requests", pool.connection.fetchrow_query)
        self.assertEqual(pool.connection.fetchrow_args, ("987", "123", 80, "in-game screenshot"))
        send_private.assert_awaited_once_with(
            interaction,
            "캐릭터 레벨 신청 #44을 접수했습니다. 신청 레벨 80. 관리자가 확인 후 지정합니다.",
        )

    async def test_admin_can_only_assign_levels_for_a_pending_request(self):
        pool = FakePool()
        pool.connection.fetchrow_result = {"id": 44, "requested_level": 80}
        interaction = SimpleNamespace(user=SimpleNamespace(id=999))
        member = SimpleNamespace(id=123, bot=False)
        progress = {
            "used_commands": set(),
            "bank_transactions": 0,
            "bell_savings": 0,
        }

        async def run_safe_command(_interaction, action):
            await action()

        with (
            patch.object(main, "pool", pool, create=True),
            patch.object(main, "require_guild", return_value="987"),
            patch.object(main, "safe_command", new=run_safe_command),
            patch.object(main, "load_member_tier_progress", new=AsyncMock(return_value=progress)),
            patch.object(main, "sync_tier", new=AsyncMock()) as sync_tier,
            patch.object(main, "send_private", new=AsyncMock()) as send_private,
        ):
            await main.tier_level.callback(interaction, member, 78, 25)

        self.assertIn("status='pending'", pool.connection.fetchrow_query)
        self.assertEqual(len(pool.connection.execute_calls), 2)
        self.assertIn("bank_tier_member_progress", pool.connection.execute_calls[0][0])
        self.assertIn("status='approved'", pool.connection.execute_calls[1][0])
        sync_tier.assert_awaited_once_with("987", "123", "bronze")
        send_private.assert_awaited_once()
        self.assertIn("신청 80 → 확인 78", send_private.await_args.args[1])

    async def test_admin_cannot_assign_a_character_level_without_a_request(self):
        pool = FakePool()
        interaction = SimpleNamespace(user=SimpleNamespace(id=999))
        member = SimpleNamespace(id=123, bot=False)

        async def run_safe_command(_interaction, action):
            await action()

        with (
            patch.object(main, "pool", pool, create=True),
            patch.object(main, "require_guild", return_value="987"),
            patch.object(main, "safe_command", new=run_safe_command),
        ):
            with self.assertRaisesRegex(ValueError, "처리 대기 중인 캐릭터 레벨 신청"):
                await main.tier_level.callback(interaction, member, 78, 25)

        self.assertEqual(pool.connection.execute_calls, [])

    async def test_buy_and_sell_commands_share_stock_order_submission(self):
        interaction = SimpleNamespace(user=SimpleNamespace(id=123))
        order_result = {
            "stock": {"name": "테스트"},
            "order_id": 7,
            "filled": 2,
            "remaining": 3,
        }

        with (
            patch.object(main, "require_guild", return_value="guild"),
            patch.object(
                main, "place_order", new=AsyncMock(return_value=order_result)
            ) as place_order,
            patch.object(main, "send_private", new=AsyncMock()) as send_private,
        ):
            for side, action in (("buy", "매수"), ("sell", "매도")):
                with self.subTest(side=side):
                    await main._submit_stock_order(
                        interaction, "테스트", 5, 100, side
                    )

                    place_order.assert_awaited_with(
                        "guild", "123", "테스트", side, 5, 100
                    )
                    send_private.assert_awaited_with(
                        interaction,
                        f"**테스트** · {action} 주문 #7\n"
                        "5주 · 지정가 100 · 체결 2주 · 대기 3주",
                    )
                    place_order.reset_mock()
                    send_private.reset_mock()

    def test_tier_detection_accepts_role_names_and_uses_highest_tier(self):
        member = SimpleNamespace(
            roles=[
                SimpleNamespace(id=900001, name="브론즈 등급"),
                SimpleNamespace(id=900002, name="⭐ Gold Tier"),
                SimpleNamespace(id=900003, name="VIP"),
            ]
        )

        self.assertEqual(main.tier_for(member), "vip")
        self.assertEqual(
            main.tier_for(SimpleNamespace(roles=[SimpleNamespace(id=900004, name="플래티넘")])),
            "platinum",
        )

    def test_bracketed_tier_tags_use_lowercase_except_uppercase_vip(self):
        member = SimpleNamespace(
            roles=[
                SimpleNamespace(id=900011, name="Member [bronze]"),
                SimpleNamespace(id=900012, name="Rank [silver]"),
                SimpleNamespace(id=900013, name="Tier [gold]"),
                SimpleNamespace(id=900014, name="[platinum]"),
                SimpleNamespace(id=900015, name="[ace]"),
            ]
        )
        uppercase_vip = SimpleNamespace(
            roles=[SimpleNamespace(id=900016, name="Special [VIP]")]
        )
        lowercase_vip_with_legacy_id = SimpleNamespace(
            roles=[
                SimpleNamespace(
                    id=int(main.TIER_ROLE["vip"]),
                    name="Special [vip]",
                )
            ]
        )

        self.assertEqual(main.tier_for(member), "ace")
        self.assertEqual(
            main.tier_for(
                SimpleNamespace(
                    roles=[SimpleNamespace(id=900017, name="[platinum]")]
                )
            ),
            "platinum",
        )
        self.assertEqual(main.tier_for(uppercase_vip), "vip")
        self.assertEqual(main.tier_for(lowercase_vip_with_legacy_id), "bronze")

    def test_evaluation_score_ranges(self):
        self.assertEqual(main.evaluation_change_range(0), (0, 0))
        self.assertEqual(main.evaluation_change_range(5), (1, 2))
        self.assertEqual(main.evaluation_change_range(-5), (-2, -1))
        self.assertEqual(main.evaluation_change_range(50), (18, 20))
        self.assertEqual(main.evaluation_change_range(-50), (-20, -18))
        with self.assertRaises(ValueError):
            main.evaluation_change_range(51)

    def test_guild_consensus_scores_have_equal_40_over_n_weight(self):
        self.assertEqual(main.calculate_guild_consensus_score([40, -20], 4), 5)
        self.assertEqual(main.calculate_guild_consensus_score([1], 2), 1)
        self.assertEqual(main.calculate_guild_consensus_score([], 0), 0)
        command = main.ACTION_COMMANDS_BY_PATH["market guild-score"]
        self.assertEqual(
            [parameter.name for parameter in command.parameters],
            ["representing_stock", "target_stock", "score", "evidence"],
        )
        self.assertFalse(command.checks)
        with self.assertRaises(ValueError):
            main.calculate_guild_consensus_score([40, 0], 1)
        with self.assertRaises(ValueError):
            main.calculate_guild_consensus_score([41], 1)

    async def test_guild_consensus_counts_only_unanimous_representative_pairs(self):
        class SequenceConnection:
            def __init__(self):
                self.responses = [
                    [
                        {"voter_stock_id": 10, "discord_user_id": "a"},
                        {"voter_stock_id": 10, "discord_user_id": "b"},
                        {"voter_stock_id": 11, "discord_user_id": "c"},
                        {"voter_stock_id": 11, "discord_user_id": "d"},
                    ],
                    [
                        {"voter_stock_id": 10, "discord_user_id": "a", "score": 40},
                        {"voter_stock_id": 10, "discord_user_id": "b", "score": 40},
                        {"voter_stock_id": 11, "discord_user_id": "c", "score": 20},
                        {"voter_stock_id": 11, "discord_user_id": "d", "score": -20},
                    ],
                ]

            async def fetch(self, *_args):
                return self.responses.pop(0)

        summary = await main.load_guild_score_summary(
            SequenceConnection(), "guild", 99, "2026-11-20"
        )

        self.assertEqual(summary, {
            "base_score": 20,
            "eligible_guild_count": 2,
            "consensus_guild_count": 1,
        })

    def test_unscored_market_changes_allow_both_ten_percent_bounds(self):
        with patch("main.random.randint", side_effect=[-10, 10]) as choose_change:
            self.assertEqual(main.unscored_market_change(), -10)
            self.assertEqual(main.unscored_market_change(), 10)

        self.assertEqual(choose_change.call_args_list[0].args, (-10, 10))
        self.assertEqual(choose_change.call_args_list[1].args, (-10, 10))
        self.assertEqual(main.market_price_after_change(1_000, -10), 900)
        self.assertEqual(main.market_price_after_change(1_000, 10), 1_100)
        self.assertEqual(main.market_price_after_change(1, -10), 1)

    def test_unscored_market_rows_are_labeled_as_random_movements(self):
        row = {
            "created_by": "system",
            "evidence": main.UNSCORED_MARKET_EVIDENCE,
            "name": "테스트 종목",
            "old_price": 1_000,
            "new_price": 1_050,
            "change_percent": 5,
            "final_score": 0,
        }
        self.assertTrue(main.is_unscored_market_evaluation(row))
        self.assertIn("점수 미등록 · 무작위 변동", main.market_report_line(row))

    def test_eight_top_level_commands_are_category_action_pickers(self):
        commands = {
            command.name: command.to_dict(main.bot.tree)
            for command in main.bot.tree.get_commands()
        }
        expected_commands = {
            *(name for name, _ in main.COMMAND_CATEGORIES),
            "language",
            "help",
        }
        self.assertEqual(set(commands), expected_commands)
        self.assertEqual(len(commands), 8)
        self.assertEqual(
            {name for name, _ in main.COMMAND_CATEGORIES},
            {"profile", "services", "requests", "savings", "market", "admin"},
        )
        self.assertTrue({"loan", "storage", "stocks"}.isdisjoint(commands))
        self.assertTrue(
            all(
                not isinstance(command, main.app_commands.Group)
                for command in main.bot.tree.get_commands()
            )
        )
        self.assertTrue(
            all(
                not command.parameters
                for command in main.bot.tree.get_commands()
                if command.name != "language"
            )
        )
        self.assertEqual(
            len(main.bot.tree.get_command("language").parameters), 1
        )
        self.assertEqual(
            set(main.ACTION_COMMANDS_BY_CATEGORY),
            {name for name, _ in main.COMMAND_CATEGORIES},
        )
        self.assertIn("stock table", {
            command.qualified_name.removeprefix("market ")
            for command in main.ACTION_COMMANDS_BY_CATEGORY["market"]
        })
        self.assertIn("news", {
            command.name for command in main.ACTION_COMMANDS_BY_CATEGORY["market"]
        })
        self.assertIsNone(main.bot.tree.get_command("bank"))
        self.assertIsNone(main.bot.tree.get_command("menu"))
        self.assertIsNotNone(main.get_command_by_path("market stock buy"))
        self.assertIsNotNone(main.get_command_by_path("services loan request"))
        self.assertIsNotNone(main.get_command_by_path("services vault list"))
        self.assertIsNotNone(main.get_command_by_path("market stock list"))
        self.assertIsNotNone(main.get_command_by_path("market portfolio"))
        self.assertIsNotNone(main.get_command_by_path("savings transfer"))
        self.assertIsNotNone(main.get_command_by_path("admin market create"))
        self.assertIsNotNone(main.get_command_by_path("market news"))
        with self.assertRaisesRegex(ValueError, "Command path is not registered"):
            main.get_command_by_path("market create")

    def test_stock_creation_command_is_available_under_admin_market(self):
        command = main.ACTION_COMMANDS_BY_PATH.get("admin market create")

        self.assertIsNotNone(command)
        self.assertEqual(
            [parameter.name for parameter in command.parameters],
            ["name", "description", "price", "initial_shares", "holder", "reason"],
        )
        self.assertIn(command, main.ACTION_COMMANDS_BY_CATEGORY["admin"])

    def test_documented_core_features_have_registered_commands(self):
        required_paths = {
            "profile register",
            "profile balance",
            "profile bp",
            "profile attendance",
            "profile lottery",
            "profile black-white",
            "profile go-stop",
            "profile history",
            "profile level-request",
            "profile level-request-status",
            "savings currencies",
            "savings transfer",
            "savings exchange",
            "savings deposit",
            "savings convert-bp",
            "services loan request",
            "services loan repay",
            "admin loan approve",
            "services vault list",
            "services vault history",
            "admin storage add",
            "requests submit",
            "admin requests update",
            "market stock list",
            "market stock quote",
            "market stock buy",
            "market stock sell",
            "market stock cancel",
            "market portfolio",
            "admin market create",
            "admin market evaluate",
            "admin market publish",
            "market guild-score",
            "admin tier-level",
            "admin tier-requests",
            "admin tier-request-reject",
            "market news",
            "admin currency create",
            "admin currency setrate",
            "admin mint",
            "admin freeze",
            "admin supply",
        }

        self.assertTrue(required_paths.issubset(main.ACTION_COMMANDS_BY_PATH))

    def test_category_commands_are_registered_and_menu_commands_are_removed(self):
        profile = main.bot.tree.get_command("profile")
        menu = main.bot.tree.get_command("menu")
        bank = main.bot.tree.get_command("bank")
        language_selector = main.bot.tree.get_command("language")

        self.assertIsNotNone(profile)
        self.assertEqual(profile.parameters, [])
        self.assertIsNone(menu)
        self.assertIsNone(bank)
        self.assertIsNotNone(language_selector)
        self.assertEqual(len(language_selector.parameters), 1)
        self.assertEqual(
            {choice.value for choice in language_selector.parameters[0].choices},
            {"ko", "en"},
        )

    def test_category_action_picker_only_contains_selected_category(self):
        view = main.CategoryActionView(123456, "ko", "profile")
        action_select = view.children[0]

        self.assertEqual(
            {option.label for option in action_select.options},
            {
                command.qualified_name.removeprefix("profile ").replace("-", " ")
                for command in main.ACTION_COMMANDS_BY_CATEGORY["profile"]
            },
        )
        self.assertIn("balance", {option.label for option in action_select.options})
        self.assertNotIn(
            "profile balance", {option.label for option in action_select.options}
        )
        self.assertTrue(
            all(
                option.value.startswith("profile ")
                for option in action_select.options
            )
        )
        buttons = [
            item
            for item in view.children
            if isinstance(item, main.discord.ui.Button)
        ]
        self.assertEqual(len(buttons), 1)
        self.assertEqual(buttons[0].label, "실행")

        english_view = main.CategoryActionView(123456, "en", "profile")
        english_buttons = [
            item
            for item in english_view.children
            if isinstance(item, main.discord.ui.Button)
        ]
        self.assertEqual(len(english_buttons), 1)
        self.assertEqual(english_buttons[0].label, "Run")

    def test_direct_slash_commands_resolve_without_menu_shortcuts(self):
        paths = [
            "profile balance",
            "market stock list",
            "market portfolio",
        ]
        paths.extend(
            [
                "savings transfer",
                "savings deposit",
                "savings exchange",
                "market stock buy",
                "market stock sell",
            ]
        )
        for path in paths:
            with self.subTest(path=path):
                self.assertIsNotNone(main.get_command_by_path(path).callback)

        for action, fields in main.BankActionModal.FORM_FIELDS.items():
            modal = main.BankActionModal(123456, action)
            self.assertEqual(set(modal.inputs), {field[0] for field in fields})
            self.assertLessEqual(len(modal.children), 5)
        evaluation = main.CommandActionModal(
            123456, main.get_command_by_path("admin market evaluate")
        )
        self.assertEqual(len(evaluation.children), 5)
        next_page = main.CommandActionModal(
            123456,
            main.get_command_by_path("admin market evaluate"),
            values={
                "stock": "Example",
                "content": 1,
                "activity": 1,
                "membership": 1,
                "events": 1,
            },
        )
        self.assertEqual(len(next_page.children), 4)
        adjustment = main.ACTION_COMMANDS_BY_PATH["admin credit adjust"]
        choice_view = main.ChoiceActionView(
            123456,
            adjustment,
            [parameter for parameter in adjustment.parameters if parameter.choices],
        )
        self.assertEqual(len(choice_view.children[0].options), 16)

    def test_every_exposed_action_has_a_callable_handler(self):
        self.assertGreater(len(main.ACTION_COMMANDS_BY_PATH), 0)
        for path, command in main.ACTION_COMMANDS_BY_PATH.items():
            with self.subTest(path=path):
                self.assertTrue(callable(command.callback))

    def test_member_target_actions_open_discord_user_selectors(self):
        target_commands = [
            command
            for command in main.ACTION_COMMANDS_BY_PATH.values()
            if any(
                parameter.type == main.discord.AppCommandOptionType.user
                for parameter in command.parameters
            )
        ]
        self.assertGreaterEqual(len(target_commands), 10)
        for command in target_commands:
            with self.subTest(path=command.qualified_name):
                view = main.MemberSelectView(
                    123456, command=command, language="ko"
                )
                self.assertIsInstance(view.children[0], main.discord.ui.UserSelect)

    async def test_member_selection_prefills_target_fields_before_forms(self):
        selected_member = SimpleNamespace(id=654321, display_name="Selected User")
        response = SimpleNamespace(send_modal=AsyncMock())
        interaction = SimpleNamespace(
            user=SimpleNamespace(id=123456),
            response=response,
        )
        command = main.ACTION_COMMANDS_BY_PATH["admin freeze"]
        view = main.MemberSelectView(
            123456, command=command, language="ko"
        )

        await view.accept_member(interaction, selected_member)

        response.send_modal.assert_awaited_once()
        modal = response.send_modal.await_args.args[0]
        self.assertIsInstance(modal, main.CommandActionModal)
        self.assertIs(modal.values["user"], selected_member)
        self.assertEqual(set(modal.inputs), {"reason"})
        self.assertEqual(
            modal.inputs["reason"].to_component_dict()["label"],
            "사유",
        )

    async def test_transfer_uses_selected_member_instead_of_typed_username(self):
        selected_member = SimpleNamespace(id=654321, display_name="Selected User")
        response = SimpleNamespace(send_modal=AsyncMock())
        interaction = SimpleNamespace(
            user=SimpleNamespace(id=123456),
            response=response,
        )
        view = main.MemberSelectView(
            123456,
            command=main.ACTION_COMMANDS_BY_PATH["savings transfer"],
            action="transfer",
            language="ko",
        )

        await view.accept_member(interaction, selected_member)

        modal = response.send_modal.await_args.args[0]
        self.assertIsInstance(modal, main.BankActionModal)
        self.assertIs(modal.initial_values["user"], selected_member)
        self.assertEqual(set(modal.inputs), {"currency", "amount"})

    def test_native_stock_command_descriptions_follow_the_saved_language(self):
        command = main.ACTION_COMMANDS_BY_PATH["admin market create"]

        self.assertRegex(main.localized_command_description(command, "ko"), r"[가-힣]")
        self.assertNotRegex(main.localized_command_description(command, "en"), r"[가-힣]")

    async def test_action_modal_parses_choices_and_enforces_numeric_ranges(self):
        evaluation = main.get_command_by_path("admin market evaluate")
        modal = main.CommandActionModal(123456, evaluation)
        score_parameter = next(
            parameter for parameter in evaluation.parameters if parameter.name == "content"
        )
        self.assertEqual(
            await modal.parse_value(SimpleNamespace(), score_parameter, "5"),
            5,
        )
        with self.assertRaises(ValueError):
            await modal.parse_value(SimpleNamespace(), score_parameter, "7")

        rumor = main.get_command_by_path("admin market rumor")
        kind_parameter = next(
            parameter for parameter in rumor.parameters if parameter.name == "kind"
        )
        choice = await modal.parse_value(
            SimpleNamespace(), kind_parameter, "Unverified rumor"
        )
        self.assertEqual(choice.value, "fake_information")

    async def test_admin_actions_allow_server_managers_and_admin_roles(self):
        command = main.ACTION_COMMANDS_BY_PATH["admin mint"]
        regular_user = SimpleNamespace(
            guild_permissions=SimpleNamespace(
                administrator=False, manage_guild=False
            ),
            roles=[],
        )
        admin_user = SimpleNamespace(
            guild_permissions=SimpleNamespace(
                administrator=True, manage_guild=False
            ),
            roles=[],
        )
        server_manager = SimpleNamespace(
            guild_permissions=SimpleNamespace(
                administrator=False, manage_guild=True
            ),
            roles=[],
        )
        admin_role_user = SimpleNamespace(
            guild_permissions=SimpleNamespace(
                administrator=False, manage_guild=False
            ),
            roles=[SimpleNamespace(id=900005, name="서버 관리자")],
        )

        with self.assertRaisesRegex(ValueError, "서버 관리자"):
            await main.require_action_permission(
                SimpleNamespace(user=regular_user), command
            )
        await main.require_action_permission(SimpleNamespace(user=admin_user), command)
        await main.require_action_permission(
            SimpleNamespace(user=server_manager), command
        )
        await main.require_action_permission(
            SimpleNamespace(user=admin_role_user), command
        )
        for allowed_user in (admin_user, server_manager, admin_role_user):
            self.assertTrue(
                await command.checks[0](SimpleNamespace(user=allowed_user))
            )
        self.assertFalse(
            await command.checks[0](SimpleNamespace(user=regular_user))
        )

    def test_help_lists_commands_with_descriptions_across_pages(self):
        entries = main.build_help_entries("ko")
        page_count = (
            len(entries) + main.HELP_PAGE_SIZE - 1
        ) // main.HELP_PAGE_SIZE
        displayed_entries = [
            line
            for page in range(page_count)
            for line in main.build_help_embed("ko", page).description.splitlines()
        ]

        self.assertEqual(displayed_entries, entries)
        self.assertIn(
            "`/profile` → `balance` — 지갑·예금 잔액을 확인합니다",
            entries,
        )
        self.assertTrue(
            any(
                entry.startswith("`/services` → `vault history` — ")
                and "보관 기록" in entry
                for entry in entries
            )
        )
        self.assertTrue(any(entry.startswith("`/help` — ") for entry in entries))
        self.assertTrue(
            all(
                len(main.build_help_embed("ko", page).description) <= 4096
                for page in range(page_count)
            )
        )
        self.assertEqual(len(main.HelpView(123456, "ko").children), 2)

    async def test_vault_history_shows_recent_records_for_current_user(self):
        pool = FakePool()
        created_at = main.datetime(2026, 11, 18, 11, 30, tzinfo=main.UTC)
        pool.connection.fetch_rows = [
            {
                "item_name": "철광석",
                "quantity": 4,
                "operation": "add",
                "reason": "게임 내 확인 완료",
                "actor_discord_user_id": "654321",
                "created_at": created_at,
            }
        ]
        interaction = SimpleNamespace(
            user=SimpleNamespace(id=123456),
            guild_id=987654321,
        )
        command = main.get_command_by_path("services vault history")

        with (
            patch.object(main, "pool", pool, create=True),
            patch.object(
                main, "get_user_language", AsyncMock(return_value="ko")
            ),
            patch.object(main, "send_public", new=AsyncMock()) as send_public,
        ):
            await command.callback(interaction)

        self.assertEqual(pool.connection.fetch_args, ("987654321", "123456"))
        self.assertIn("target_discord_user_id", pool.connection.fetch_query)
        self.assertIn("LIMIT 10", pool.connection.fetch_query)
        content = send_public.await_args.args[1]
        self.assertIn("철광석 4개", content)
        self.assertIn("입고", content)
        self.assertIn("게임 내 확인 완료", content)
        self.assertIn("<@654321>", content)

    def test_registered_command_descriptions_and_choices_are_english(self):
        commands = [
            *main.bot.tree.get_commands(),
            *main.ACTION_COMMANDS_BY_PATH.values(),
        ]
        for command in commands:
            self.assertNotRegex(command.name, r"[가-힣]")
            self.assertNotRegex(command.description, r"[가-힣]")
            if isinstance(command, main.app_commands.Group):
                continue
            for parameter in command.parameters:
                self.assertNotRegex(parameter.name, r"[가-힣]")
                self.assertNotRegex(parameter.description, r"[가-힣]")
                for choice in parameter.choices:
                    self.assertNotRegex(choice.name, r"[가-힣]")

    async def test_discord_korean_locale_translates_command_and_option_descriptions(
        self,
    ):
        translator = main.BankCommandTranslator()
        command = main.bot.tree.get_command("profile")
        command_context = main.app_commands.TranslationContext(
            main.app_commands.TranslationContextLocation.command_description,
            command,
        )
        translated_command = await translator.translate(
            main.app_commands.locale_str(command.description),
            main.discord.Locale.korean,
            command_context,
        )

        self.assertEqual(
            translated_command,
            main.localized_command_description(command, "ko"),
        )
        self.assertRegex(translated_command, r"[가-힣]")
        self.assertIsNone(
            await translator.translate(
                main.app_commands.locale_str(command.description),
                main.discord.Locale.american_english,
                command_context,
            )
        )

        command = main.ACTION_COMMANDS_BY_PATH["savings transfer"]
        parameter = command.parameters[0]
        parameter_context = main.app_commands.TranslationContext(
            main.app_commands.TranslationContextLocation.parameter_description,
            parameter,
        )
        translated_parameter = await translator.translate(
            main.app_commands.locale_str(parameter.description),
            main.discord.Locale.korean,
            parameter_context,
        )

        self.assertEqual(
            translated_parameter,
            main.localized_parameter_description(command, parameter, "ko"),
        )
        self.assertRegex(translated_parameter, r"[가-힣]")

    def test_all_registered_command_and_parameter_korean_descriptions_exist(self):
        for path, descriptions in main.COMMAND_DESCRIPTION_COPIES.items():
            with self.subTest(command=path):
                self.assertRegex(descriptions["ko"], r"[가-힣]")

        for key, descriptions in main.COMMAND_PARAMETER_DESCRIPTION_COPIES.items():
            with self.subTest(parameter=key):
                self.assertRegex(descriptions["ko"], r"[가-힣]")

    def test_tier_benefits_use_one_command_and_select_menu(self):
        command = main.ACTION_COMMANDS_BY_PATH["admin tier-benefits"]
        credit = main.ACTION_COMMANDS_BY_PATH["admin credit set"].parent

        self.assertIsNotNone(command)
        self.assertFalse(isinstance(command, main.app_commands.Group))
        self.assertIn("admin credit set", main.ACTION_COMMANDS_BY_PATH)
        self.assertIn("admin credit adjust", main.ACTION_COMMANDS_BY_PATH)

        settings = {
            "platinum_loan_bonus": 100_000,
            "vip_deposit_rate_bonus": 1.5,
            "bronze_storage_limit": 0,
            "silver_storage_limit": 10,
            "gold_storage_limit": 20,
            "platinum_storage_limit": 30,
            "ace_storage_limit": 40,
            "vip_storage_limit": 50,
            "loan_term_days": 30,
            "loan_extension_days": 7,
            "loan_extension_limit": 2,
        }
        view = main.TierSettingsView(123456, "987654", settings)
        options = view.children[0].options
        self.assertEqual(len(options), 10)
        self.assertIn("loan_extension", {option.value for option in options})

    def test_tier_setting_values_are_validated(self):
        self.assertEqual(
            main.parse_tier_setting_value("vip_deposit_rate_bonus", "2.5"), 2.5
        )
        self.assertEqual(
            main.parse_tier_setting_value("gold_storage_limit", "500"), 500
        )
        for key, raw in (
            ("vip_deposit_rate_bonus", "101"),
            ("gold_storage_limit", "-1"),
            ("loan_term_days", "3651"),
            ("loan_extension_limit", "11"),
        ):
            with self.subTest(key=key, raw=raw):
                with self.assertRaises(ValueError):
                    main.parse_tier_setting_value(key, raw)

    def test_account_card_uses_gold_embed_and_groups_each_currency(self):
        user = SimpleNamespace(
            display_name="Slayer",
            display_avatar=SimpleNamespace(url="https://example.com/avatar.png"),
        )
        rows = [
            {
                "name": "bell",
                "symbol": "B",
                "is_base": True,
                "wallet": 588_000,
                "deposit": 28_000,
            },
            {
                "name": "branch",
                "symbol": "BR",
                "is_base": False,
                "wallet": 803,
                "deposit": 0,
            },
        ]

        embed = main.build_account_embed(user, rows, False, "en")

        self.assertEqual(embed.color.value, main.BANK_GOLD)
        self.assertEqual(embed.title, "Slayer's Account")
        self.assertEqual(embed.thumbnail.url, "https://example.com/avatar.png")
        self.assertEqual(len(embed.fields), 2)
        self.assertIn("Wallet", embed.fields[0].value)
        self.assertIn("588,000 B", embed.fields[0].value)
        self.assertNotIn("────────", embed.fields[0].value)
        self.assertNotIn("------", embed.fields[0].value)
        self.assertIn("Savings", embed.fields[0].value)
        self.assertIn("28,000 B", embed.fields[0].value)
        self.assertIn("803 BR", embed.fields[1].value)
        self.assertFalse(embed.fields[0].inline)

    def test_account_card_stays_within_discord_embed_limits(self):
        user = SimpleNamespace(
            display_name="Slayer",
            display_avatar=SimpleNamespace(url="https://example.com/avatar.png"),
        )
        rows = [
            {
                "name": f"currency-{index}-" + "n" * 500,
                "symbol": "S" * 500,
                "is_base": index == 0,
                "wallet": 2_147_483_647,
                "deposit": 2_147_483_647,
            }
            for index in range(26)
        ]

        embed = main.build_account_embed(user, rows, False, "en")

        self.assertEqual(len(embed.fields), 25)
        self.assertLessEqual(len(embed.fields[0].name), 256)
        self.assertLessEqual(len(embed.fields[0].value), 1024)
        self.assertLessEqual(len(embed), 6000)
        self.assertIn("2 more currencies omitted", embed.fields[-1].value)

    def test_english_market_report_translates_system_generated_evidence(self):
        message = (
            "오늘 가상주식 시세 발표\n"
            "**종목 A** · 1,000 → 1,100 (+10%) · 점수 미등록 · 무작위 변동\n"
            "점수 미등록 종목에 하루 -10%~+10% 무작위 변동을 적용했습니다."
        )

        translated = translate_message(message, "en")

        self.assertIn("Today's virtual stock prices", translated)
        self.assertIn("Unscored · random movement", translated)
        self.assertIn("A random daily price movement of -10% to +10%", translated)

    def test_single_row_account_summaries_translate_without_newlines(self):
        loan = translate_message(
            "#12 신용 · 원금 100 · 남은 원리금 105 · 일 1% · pending",
            "en",
        )
        currency = translate_message(
            "**벨** (BELL) · 환전가치 1 · 기본재화 · 일 예금 0% · 일 대출 0%",
            "en",
        )

        self.assertIn("Credit · principal 100 · remaining balance 105", loan)
        self.assertIn("exchange value 1 · base currency · daily deposit 0%", currency)

    def test_english_admin_confirmation_results_preserve_reason_and_amount(self):
        result = translate_message(
            "지급 완료: <@123456> · 1,000 BELL · 사유: verified",
            "en",
        )

        self.assertEqual(
            result,
            "Granted 1,000 BELL for <@123456>. Reason: verified",
        )

    def test_language_setting_translates_known_messages_and_keeps_korean(self):
        original = "계좌가 없습니다. `/profile`에서 계좌 기능을 선택하세요."
        self.assertEqual(
            translate_message(original, "en"),
            "You do not have an account. Open `/profile` and select the account action first.",
        )
        self.assertEqual(translate_message(original, "ko"), original)

    def test_stock_order_summary_uses_concise_english_copy(self):
        message = (
            "**테스트** · 매수 주문 #7\n"
            "5주 · 지정가 100 · 체결 2주 · 대기 3주"
        )
        self.assertEqual(
            translate_message(message, "en"),
            "**테스트** · Buy order #7\n"
            "5 shares · limit 100 · filled 2 · open 3",
        )

    def test_unknown_english_response_is_not_silently_left_in_korean(self):
        translated = translate_message("이 문구에는 아직 번역이 없습니다.", "en")
        self.assertTrue(translated.startswith("English translation unavailable"))
        self.assertIn("이 문구에는 아직 번역이 없습니다.", translated)

    async def test_language_preference_is_saved_per_discord_user(self):
        pool = FakePool()

        with patch.object(main, "pool", pool, create=True):
            await main.set_user_language(123456, "en")
            language = await main.get_user_language(123456)

        self.assertEqual(language, "en")
        self.assertEqual(pool.connection.execute_args, ("123456", "en"))
        self.assertEqual(pool.connection.fetch_user_id, "123456")

    async def test_language_command_saves_the_selected_preference(self):
        pool = FakePool()
        interaction = SimpleNamespace(
            user=SimpleNamespace(id=123456),
        )

        with (
            patch.object(main, "pool", pool, create=True),
            patch.object(main, "send_public", new=AsyncMock()) as send_public,
        ):
            await main.bot.tree.get_command("language").callback(
                interaction,
                main.app_commands.Choice(name="English", value="en"),
            )
            saved_language = await main.get_user_language(123456)

        self.assertEqual(saved_language, "en")
        send_public.assert_awaited_once_with(
            interaction, "Your bot language is now English.", language="en"
        )

    async def test_each_category_command_opens_its_own_action_picker(self):
        user = SimpleNamespace(
            id=123456,
            guild_permissions=SimpleNamespace(
                administrator=True, manage_guild=False
            ),
            roles=[],
        )
        for category, _ in main.COMMAND_CATEGORIES:
            interaction = SimpleNamespace(user=user)
            with (
                patch.object(
                    main, "get_user_language", AsyncMock(return_value="ko")
                ),
                patch.object(main, "send_public", new=AsyncMock()) as send_public,
            ):
                await main.bot.tree.get_command(category).callback(interaction)

            send_public.assert_awaited_once()
            view = send_public.await_args.kwargs["view"]
            self.assertIsInstance(view, main.CategoryActionView)
            self.assertEqual(view.category, category)

    async def test_admin_category_picker_rejects_non_admins(self):
        interaction = SimpleNamespace(
            user=SimpleNamespace(
                id=123456,
                guild_permissions=SimpleNamespace(
                    administrator=False, manage_guild=False
                ),
                roles=[],
            )
        )
        with (
            patch.object(main, "get_user_language", AsyncMock(return_value="ko")),
            patch.object(main, "send_public", new=AsyncMock()) as send_public,
        ):
            await main.bot.tree.get_command("admin").callback(interaction)

        send_public.assert_awaited_once_with(
            interaction,
            "이 메뉴는 서버 관리자만 사용할 수 있습니다.",
            language="ko",
        )

    def test_category_menu_paginates_without_truncating_admin_actions(self):
        commands = main.ACTION_COMMANDS_BY_CATEGORY["admin"]
        self.assertEqual(main.CATEGORY_PAGE_SIZE, 25)
        page_count = (
            len(commands) + main.CATEGORY_PAGE_SIZE - 1
        ) // main.CATEGORY_PAGE_SIZE

        displayed_paths = []
        for page in range(page_count):
            embed = main.build_category_page_embed("admin", "ko", page)
            self.assertLessEqual(len(embed.description), main.MESSAGE_CHUNK_LIMIT)
            displayed_paths.extend(
                "admin " + line.split(" — ", 1)[0]
                for line in embed.description.splitlines()
            )

        self.assertEqual(set(displayed_paths), {command.qualified_name for command in commands})
        admin_view = main.CategoryActionView(123456, "ko", "admin")
        self.assertTrue(any(isinstance(item, main.discord.ui.Button) for item in admin_view.children))
        self.assertEqual(
            len(admin_view.children[0].options),
            25,
        )

    async def test_all_public_command_replies_use_the_saved_language(self):
        pool = FakePool()
        response = SimpleNamespace(
            is_done=lambda: False,
            send_message=AsyncMock(),
        )
        interaction = SimpleNamespace(
            user=SimpleNamespace(id=123456),
            response=response,
        )
        source = "계좌가 없습니다. `/profile`에서 계좌 기능을 선택하세요."

        with patch.object(main, "pool", pool, create=True):
            await main.set_user_language(123456, "en")
            await main.send_public(interaction, source)

        message = response.send_message.await_args.kwargs
        self.assertNotIn("content", message)
        self.assertEqual(
            message["embed"].description,
            "You do not have an account. Open `/profile` and select the account action first.",
        )
        self.assertEqual(message["embed"].color.value, main.BANK_GOLD)

    async def test_send_public_does_not_pass_an_empty_view(self):
        pool = FakePool()
        response = SimpleNamespace(
            is_done=lambda: False,
            send_message=AsyncMock(),
        )
        interaction = SimpleNamespace(
            user=SimpleNamespace(id=123456),
            response=response,
        )

        with patch.object(main, "pool", pool, create=True):
            await main.send_public(interaction, "정수를 입력하세요.")

        message_options = response.send_message.await_args.kwargs
        self.assertNotIn("content", message_options)
        self.assertEqual(message_options["embed"].description, "정수를 입력하세요.")
        self.assertEqual(message_options["embed"].color.value, main.BANK_GOLD)
        self.assertNotIn("view", message_options)
        self.assertFalse(message_options["ephemeral"])

    async def test_long_public_messages_are_split_without_dropping_text(self):
        text = ("긴 공지 문장을 충분히 반복합니다.\n" * 180).rstrip()
        response = SimpleNamespace(
            is_done=lambda: False,
            send_message=AsyncMock(),
        )
        followup = SimpleNamespace(send=AsyncMock())
        interaction = SimpleNamespace(
            user=SimpleNamespace(id=123456),
            response=response,
            followup=followup,
        )

        await main.send_public(interaction, text, language="ko")

        sent_chunks = [
            response.send_message.await_args.kwargs["embed"].description,
            *[
                call.kwargs["embed"].description
                for call in followup.send.await_args_list
            ],
        ]
        self.assertGreater(len(sent_chunks), 1)
        self.assertTrue(
            all(len(chunk) <= main.MESSAGE_CHUNK_LIMIT for chunk in sent_chunks)
        )
        self.assertEqual("".join(sent_chunks), text)

    async def test_send_public_recolors_existing_embeds_gold(self):
        response = SimpleNamespace(
            is_done=lambda: False,
            send_message=AsyncMock(),
        )
        interaction = SimpleNamespace(
            user=SimpleNamespace(id=123456),
            response=response,
        )
        existing = main.discord.Embed(description="Stock quote", color=0x207E66)

        with patch.object(main, "get_user_language", AsyncMock(return_value="en")):
            await main.send_public(interaction, embed=existing)

        sent_embed = response.send_message.await_args.kwargs["embed"]
        self.assertEqual(sent_embed.description, "Stock quote")
        self.assertEqual(sent_embed.color.value, main.BANK_GOLD)

    async def test_private_opinion_notice_uses_gold_embed(self):
        recipient = SimpleNamespace(send=AsyncMock())

        await main.send_gold_dm(recipient, "의견 제출 대상으로 선정되었습니다.")

        message = recipient.send.await_args.kwargs
        self.assertEqual(message["embed"].description, "의견 제출 대상으로 선정되었습니다.")
        self.assertEqual(message["embed"].color.value, main.BANK_GOLD)
        mentions = message["allowed_mentions"]
        self.assertFalse(mentions.everyone)
        self.assertFalse(mentions.users)
        self.assertFalse(mentions.roles)
        self.assertFalse(mentions.replied_user)

    def test_bot_does_not_send_ephemeral_interaction_messages(self):
        source = ast.parse(Path(main.__file__).read_text())
        ephemeral_true_calls = []
        for node in ast.walk(source):
            if not isinstance(node, ast.Call):
                continue
            if not isinstance(node.func, ast.Attribute):
                continue
            if node.func.attr not in {"send_message", "send"}:
                continue
            for keyword in node.keywords:
                if (
                    keyword.arg == "ephemeral"
                    and isinstance(keyword.value, ast.Constant)
                    and keyword.value.value is True
                ):
                    ephemeral_true_calls.append(node.lineno)

        self.assertEqual(ephemeral_true_calls, [])

    def test_market_channel_accepts_text_input_and_is_admin_only(self):
        channel_command = main.ACTION_COMMANDS_BY_PATH["admin market channel"]
        channel_parameter = channel_command.parameters[0]

        self.assertEqual(
            channel_parameter.type, main.discord.AppCommandOptionType.string
        )
        self.assertIsNone(channel_parameter._Parameter__parent.autocomplete)
        self.assertTrue(
            channel_command.description.startswith(main.ADMIN_DESCRIPTION_PREFIX)
        )
        self.assertEqual(len(channel_command.checks), 1)

    async def test_base_currency_uses_bell_b_and_normalizes_old_label(self):
        class CurrencyConnection:
            def __init__(self, results):
                self.results = list(results)
                self.calls = []

            async def fetchrow(self, query, *args):
                self.calls.append((query, args))
                return self.results.pop(0)

        legacy = {
            "id": 17,
            "name": "벨",
            "symbol": "벨",
            "exchange_value": 1,
            "deposit_rate": 0.2,
            "loan_rate": 0,
            "is_base": True,
            "active": True,
        }
        canonical = {**legacy, "name": "bell", "symbol": "B"}
        conn = CurrencyConnection([legacy, canonical])

        result = await main.base_currency(conn, "123")

        self.assertEqual((result["id"], result["name"], result["symbol"]), (17, "bell", "B"))
        self.assertIn("NOT EXISTS", conn.calls[1][0])
        self.assertEqual(conn.calls[1][1], (17, "bell", "B"))

    async def test_new_guild_base_currency_defaults_to_bell_b(self):
        class CurrencyConnection:
            def __init__(self, result):
                self.results = [None, result]
                self.calls = []

            async def fetchrow(self, query, *args):
                self.calls.append((query, args))
                return self.results.pop(0)

        canonical = {
            "id": 17,
            "name": "bell",
            "symbol": "B",
            "exchange_value": 1,
            "deposit_rate": 0.2,
            "loan_rate": 0,
            "is_base": True,
            "active": True,
        }
        conn = CurrencyConnection(canonical)

        result = await main.base_currency(conn, "123")

        self.assertEqual((result["name"], result["symbol"]), ("bell", "B"))
        self.assertIn("VALUES ($1,'bell','B'", conn.calls[1][0])

    async def test_get_currency_accepts_bell_name_symbol_and_legacy_alias(self):
        pool = FakePool()
        pool.connection.fetchrow_result = {
            "id": 17,
            "name": "bell",
            "symbol": "B",
            "exchange_value": 1,
            "deposit_rate": 0.2,
            "loan_rate": 0,
            "is_base": True,
            "active": True,
        }

        for search in ("bell", "B", "벨"):
            with self.subTest(search=search):
                currency = await main.get_currency(pool.connection, "123", search)
                self.assertEqual(currency["name"], "bell")

        query = pool.connection.fetchrow_query
        self.assertIn("upper(symbol)=upper($2)", query)
        self.assertIn("lower($2) IN ('bell','벨')", query)

    async def test_currency_autocomplete_finds_bell_by_name_or_symbol(self):
        pool = FakePool()
        pool.connection.fetch_rows = [{"name": "bell", "symbol": "B"}]
        interaction = SimpleNamespace(
            guild_id=123,
            user=SimpleNamespace(id=456),
            locale=main.discord.Locale.korean,
        )

        with patch.object(main, "pool", pool, create=True):
            choices = await main.currency_autocomplete(interaction, "B")

        self.assertEqual(
            [(choice.name, choice.value) for choice in choices],
            [("Bell · B", "bell")],
        )
        self.assertEqual(pool.connection.fetch_args, ("123", "B"))
        self.assertIn("symbol ILIKE", pool.connection.fetch_query)

    async def test_credit_loan_autocomplete_accepts_bell_and_b(self):
        pool = FakePool()
        pool.connection.fetch_rows = [{"name": "bell", "symbol": "B"}]
        interaction = SimpleNamespace(
            guild_id=123,
            user=SimpleNamespace(id=456),
            locale=main.discord.Locale.korean,
        )

        with patch.object(main, "pool", pool, create=True):
            choices = await main.credit_loan_currency_autocomplete(interaction, "bell")

        self.assertEqual(
            [(choice.name, choice.value) for choice in choices],
            [("Bell · B", "bell")],
        )
        self.assertIn("lower(name) IN ('bell','벨')", pool.connection.fetch_query)
        self.assertEqual(pool.connection.fetch_args, ("123", "bell"))

    async def test_order_autocomplete_only_suggests_the_current_users_open_orders(self):
        pool = FakePool()
        pool.connection.fetch_rows = [
            {
                "id": 17,
                "name": "Alpha",
                "side": "buy",
                "remaining": 3,
                "limit_price": 200,
            }
        ]
        interaction = SimpleNamespace(
            guild_id=123,
            user=SimpleNamespace(id=456),
            locale=main.discord.Locale.korean,
        )

        with patch.object(main, "pool", pool, create=True):
            choices = await main.order_id_autocomplete(interaction, 17)

        self.assertEqual(choices[0].value, 17)
        self.assertIn("#17 · Alpha · 매수", choices[0].name)
        self.assertEqual(pool.connection.fetch_args, ("123", "456", "17"))
        self.assertIn("a.discord_user_id=$2", pool.connection.fetch_query)
        self.assertIn("o.status IN ('open','partial')", pool.connection.fetch_query)

    async def test_admin_loan_autocomplete_only_suggests_pending_credit_loans(self):
        pool = FakePool()
        pool.connection.fetch_rows = [
            {
                "id": 27,
                "loan_type": "credit",
                "principal": 5000,
                "collateral_item": None,
                "discord_user_id": "987654321",
            }
        ]
        interaction = SimpleNamespace(
            guild_id=123,
            user=SimpleNamespace(
                id=456,
                guild_permissions=SimpleNamespace(
                    administrator=True, manage_guild=False
                ),
                roles=[],
            ),
            guild=None,
            locale=main.discord.Locale.american_english,
        )

        with patch.object(main, "pool", pool, create=True):
            choices = await main.pending_credit_loan_autocomplete(interaction, "")

        self.assertEqual(choices[0].value, 27)
        self.assertIn("987654321", choices[0].name)
        self.assertIn("l.status='pending' AND l.loan_type='credit'", pool.connection.fetch_query)

    async def test_market_publish_autocomplete_includes_delisted_pending_evaluations(self):
        pool = FakePool()
        pool.connection.fetch_rows = [
            {"name": "Alpha", "current_price": 120, "listed": False}
        ]
        interaction = SimpleNamespace(
            guild_id=123,
            user=SimpleNamespace(
                id=456,
                guild_permissions=SimpleNamespace(
                    administrator=True, manage_guild=False
                ),
                roles=[],
            ),
            locale=main.discord.Locale.american_english,
        )

        with patch.object(main, "pool", pool, create=True):
            choices = await main.market_publish_stock_autocomplete(interaction, "")

        self.assertIn("Alpha · 120 · delisted", choices[0].name)
        self.assertIn("e.evaluation_date=$2", pool.connection.fetch_query)
        self.assertIn("e.status='pending'", pool.connection.fetch_query)
        self.assertNotIn("::date", pool.connection.fetch_query)

    async def test_admin_autocomplete_does_not_expose_data_to_regular_members(self):
        pool = FakePool()
        interaction = SimpleNamespace(
            guild_id=123,
            user=SimpleNamespace(
                id=456,
                guild_permissions=SimpleNamespace(
                    administrator=False, manage_guild=False
                ),
                roles=[],
            ),
        )

        with patch.object(main, "pool", pool, create=True):
            choices = await main.pending_loan_autocomplete(interaction, "")

        self.assertEqual(choices, [])
        self.assertIsNone(pool.connection.fetch_query)

    def test_hidden_action_forms_do_not_need_autocomplete(self):
        for path, command in main.ACTION_COMMANDS_BY_PATH.items():
            with self.subTest(path=path):
                for parameter in command.parameters:
                    self.assertIsNone(parameter._Parameter__parent.autocomplete)

    def test_admin_commands_are_labeled_and_restricted_in_discord(self):
        admin_root = main.bot.tree.get_command("admin")
        mint = main.ACTION_COMMANDS_BY_PATH["admin mint"]
        credit = main.ACTION_COMMANDS_BY_PATH["admin credit set"].parent
        credit_adjust = main.ACTION_COMMANDS_BY_PATH["admin credit adjust"]
        benefits = main.ACTION_COMMANDS_BY_PATH["admin tier-benefits"]

        self.assertTrue(mint.description.startswith(main.ADMIN_DESCRIPTION_PREFIX))
        self.assertIsNotNone(admin_root)
        self.assertIsNone(admin_root.default_permissions)
        self.assertIsNone(credit.default_permissions)
        self.assertTrue(mint.checks)
        self.assertTrue(
            credit_adjust.description.startswith(main.ADMIN_DESCRIPTION_PREFIX)
        )
        self.assertTrue(benefits.description.startswith(main.ADMIN_DESCRIPTION_PREFIX))

    def test_admin_actions_have_single_currency_deactivation_and_combined_collateral_flow(self):
        currency_remove = main.ACTION_COMMANDS_BY_PATH["admin currency remove"]
        market_relist = main.ACTION_COMMANDS_BY_PATH["admin market relist"]
        approve = main.ACTION_COMMANDS_BY_PATH["admin loan approve"]
        collateral = main.ACTION_COMMANDS_BY_PATH["admin loan collateral"]

        self.assertTrue(currency_remove.checks)
        self.assertTrue(market_relist.checks)
        self.assertTrue(approve.checks)
        self.assertEqual([parameter.name for parameter in approve.parameters], ["loan_id", "verified_value"])
        self.assertEqual([parameter.name for parameter in collateral.parameters], ["loan_id", "action", "reason"])
        self.assertEqual(
            {choice.value for choice in collateral.parameters[1].choices},
            {"return", "seize"},
        )
        self.assertNotIn("admin currency delete", main.ACTION_COMMANDS_BY_PATH)
        self.assertNotIn("admin loan collateral-approve", main.ACTION_COMMANDS_BY_PATH)
        self.assertNotIn("admin loan collateral-return", main.ACTION_COMMANDS_BY_PATH)
        self.assertIn(market_relist, main.ACTION_COMMANDS_BY_CATEGORY["admin"])

    def test_every_admin_only_action_is_nested_under_admin(self):
        admin_only = [
            command
            for command in main.ACTION_COMMANDS_BY_PATH.values()
            if command.checks
        ]

        self.assertGreater(len(admin_only), 20)
        self.assertTrue(
            all(command.qualified_name.startswith("admin ") for command in admin_only)
        )
        self.assertFalse(main.ACTION_COMMANDS_BY_PATH["market news"].checks)
        self.assertFalse(
            main.ACTION_COMMANDS_BY_PATH["services loan request"].checks
        )

    def test_currency_removal_and_relisting_confirmations_are_translated(self):
        currency_message = (
            "재화 `가지`를 사용 중지합니다. "
            "잔액과 거래 기록은 보존됩니다. 사유: 운영 종료"
        )
        relist_message = (
            "다음 종목을 다시 상장합니다: `테스트 주식`. "
            "기존 보유 주식과 거래 기록은 보존됩니다. 사유: 운영 재개"
        )

        self.assertEqual(
            translate_message(currency_message, "en"),
            "Disable currency 가지? Balances and transaction history will be preserved. Reason: 운영 종료",
        )
        self.assertEqual(
            translate_message(relist_message, "en"),
            "Relist 테스트 주식? Existing holdings and trade history will be preserved. Reason: 운영 재개",
        )
        self.assertEqual(
            translate_message(
                "재화 `가지`를 사용 중지했습니다. 사유: 운영 종료",
                "en",
            ),
            "Disabled currency 가지. Reason: 운영 종료",
        )

    def test_stock_supply_cannot_exceed_the_database_integer_limit(self):
        main.validate_share_supply(2_147_483_646, 1)
        with self.assertRaisesRegex(ValueError, "2,147,483,647"):
            main.validate_share_supply(2_147_483_647, 1)

    def test_user_facing_platinum_tier_spelling_is_correct(self):
        self.assertEqual(main.TIER_NAME["platinum"], "플래티넘")
        self.assertEqual(
            translate_message(
                "은행 의뢰는 플래티넘 등급 이상부터 이용할 수 있습니다.", "en"
            ),
            "Bank requests are available to Platinum tier and above.",
        )

    async def test_confirmation_button_rechecks_admin_permission(self):
        action = AsyncMock(return_value="executed")
        view = main.ConfirmActionView(123456, action)
        interaction = SimpleNamespace(
            user=SimpleNamespace(
                id=123456,
                guild_permissions=SimpleNamespace(
                    administrator=False, manage_guild=False
                ),
                roles=[],
            ),
            response=SimpleNamespace(edit_message=AsyncMock()),
        )

        with patch.object(main, "get_user_language", AsyncMock(return_value="ko")):
            await view.children[0].callback(interaction)

        action.assert_not_awaited()
        self.assertEqual(
            interaction.response.edit_message.await_args.kwargs["embed"].description,
            "관리자 권한이 확인되지 않아 실행하지 않았습니다.",
        )

    async def test_confirmation_button_shows_action_validation_errors(self):
        async def reject_action():
            raise ValueError("기본재화는 사용 중지할 수 없습니다.")

        view = main.ConfirmActionView(123456, reject_action)
        interaction = SimpleNamespace(
            user=SimpleNamespace(
                id=123456,
                guild_permissions=SimpleNamespace(
                    administrator=True, manage_guild=False
                ),
                roles=[],
            ),
            response=SimpleNamespace(edit_message=AsyncMock()),
        )

        with patch.object(main, "get_user_language", AsyncMock(return_value="ko")):
            await view.children[0].callback(interaction)

        self.assertEqual(
            interaction.response.edit_message.await_args.kwargs["embed"].description,
            "기본재화는 사용 중지할 수 없습니다.",
        )


if __name__ == "__main__":
    unittest.main()
