---
name: discord.py voice-state cache
description: Accessing connected guild members' voice states in this bot's discord.py version.
---

In discord.py 2.7.1, `Guild` does not expose a public `voice_states` property. The active voice states are stored in `Guild._voice_states`; resolve user IDs through `guild.get_member()` and ignore entries without a cached member.

**Why:** Accessing `guild.voice_states` raises during `on_ready`, preventing the bot's scheduled tasks from starting.

**How to apply:** Keep the `voice_states` intent enabled. When reconciling currently connected users, read the voice-state cache and resolve members from the guild cache; event handlers can use the `Member` passed to `on_voice_state_update`.
