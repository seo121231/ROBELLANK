---
name: Admin currency settings
description: Project rule for keeping currency setup and updates concise without resetting omitted values.
---

Keep currency creation and settings updates in one administrator action. When updating an existing currency, only supplied fields change; omitted fields remain unchanged. New currencies use the established defaults.

**Why:** The currency value and rate commands overlapped with the existing create/update action. Removing the duplicate menu choices should not remove partial-update behavior or reset unrelated settings.

**How to apply:** Preserve partial updates and creation defaults when changing currency administration. Keep base-currency selection and deactivation separate because they have distinct market and safety behavior.
