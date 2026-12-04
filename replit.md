# ROBELLANK 은행 봇

Discord 서버에서 가상 통화·계좌와 길드 가상주식 시장을 운영하는 한국어 슬래시 명령 봇입니다.

## Run & Operate

- `pnpm --filter @workspace/api-server run dev` — run the API server (port 8080)
- `uv run python main.py` — run the active ROBELLANK Discord bank bot
- `pnpm run typecheck` — full typecheck across all packages
- `pnpm run build` — typecheck + build all packages
- `pnpm --filter @workspace/api-spec run codegen` — regenerate API hooks and Zod schemas from the OpenAPI spec
- `pnpm --filter @workspace/db run push` — push DB schema changes (dev only)
- Required env: `DATABASE_URL` and `DISCORD_TOKEN` or `DISCORD_BOT_TOKEN`
- Optional env: `DISCORD_GUILD_ID` — remove any legacy server-specific command copies from this server; slash commands are synced globally to avoid duplicates
- DisHost: choose Python 3.11+, set `main.py` as the startup file, and upload `main.py`, `localization.py`, and `requirements.txt`. Set the Discord token and PostgreSQL `DATABASE_URL` in the host's environment settings.

## Stack

- pnpm workspaces, Node.js 24, TypeScript 5.9
- API: Express 5
- DB: PostgreSQL + Drizzle ORM
- Validation: Zod (`zod/v4`), `drizzle-zod`
- API codegen: Orval (from OpenAPI spec)
- Build: esbuild (CJS bundle)

## Where things live

- `main.py` and `localization.py` — active Python Discord bot commands, bank and market operations, and Korean/English replies
- `artifacts/robellank-bankbot` — separate TypeScript bot package; the configured `ROBELLANK Bank Bot` workflow runs `main.py`
- `lib/db/src/schema/index.ts` — PostgreSQL schema for accounts, currencies, transactions, loans, stocks, orders, evaluations, and news
- `artifacts/api-server` — shared API scaffold, separate from the Discord bot process

## Architecture decisions

- Discord gateway bot runs as a dedicated console workflow; it does not depend on the API server process.
- Market scores and user-entered evidence are stored separately from the trading ledger; unpublished evaluations can be corrected before publication.
- Buy order funds are escrowed; open orders are refunded when cancelled or at the daily market close.
- Guild stocks are found by unique display name rather than ticker; trades and holdings remain linked by immutable internal stock IDs, and stock listings carry a user-facing description.
- Discord tier roles are assigned manually by server administrators; the bot must never grant or change roles. For guilds with at least 25 human members, administrators may manually assign Platinum to the guild leader. New bank accounts start at 50 credit points.
- Character levels are submitted by users and verified and assigned by administrators; leaderboard levels remain administrator-entered.
- Game currency is verified by an administrator in-game and then issued to the bank through the confirmed mint action in `/admin`; users do not self-register currency balances.

## Product

- Server-scoped bank accounts, wallet/deposit balances, transfers, currency exchange, daily interest, approval-based loans, and transaction history.
- Credit loans are available from Gold: 2,500 Bells per credit point, plus 25,000 Bells at Platinum and above.
- Separate server-scoped BP balances: +50 per user chat message, +25 per complete voice minute, +1,000 for daily attendance, and 1,000 BP converts to 1 Bell. Lottery, black/white, and Go Stop wagers share a 15-starts-per-KST-day cap.
- Guild stock listings tracked by name, detailed issuer descriptions and quotes, user-to-user limit orders, portfolios, 7.5% sell fees, daily score-based price changes, and -10%~+10% random changes for stocks without an evaluation.
- Administrator controls for currencies, account freezes, money supply, loans, listings, share issuance, scoring, and announcements.

## User preferences

- Normal bot replies default to Korean. Slash command names remain English; command explanations in bot menus, forms, and `/help` follow each user's saved language. Discord's native slash-command picker descriptions follow each user's Discord client locale. Category action menus omit the category prefix from displayed action names while retaining the full command path internally. `/help` lists every top-level command and menu action with its description, split across pages when needed.
- Expose six top-level category commands (`/profile`, `/services`, `/requests`, `/savings`, `/market`, `/admin`) plus `/help` and `/language`; each category command opens its own action picker. `/services` combines loans and bank storage; `/market` combines stock trading and market announcements. Do not add `/bank`, `/menu`, or slash-command autocomplete. Keep administrator actions under `/admin` with permission checks.
- The investment system is a guild virtual-stock exchange based on the supplied ROBELLANK operating rules, not fixed-term investment products.

## Gotchas

- Currency rates and interest are defined as values per one unit of currency; interest accrues daily at 00:00 Asia/Seoul.
- Administrative bank and market commands require Administrator, Manage Server, or an `Admin`/`관리자` role.
- To deliver a user-to-user stock market, accounts need to be registered and initial shares need to be assigned to a holder who can place sell orders.

## Pointers

- See the `pnpm-workspace` skill for workspace structure, TypeScript setup, and package details
