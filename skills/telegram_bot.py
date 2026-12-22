"""Telegram bots the user can deploy and run."""

from core.skills.base import Skill

SKILL = Skill(
    name="telegram-bot",
    description="Telegram bots the user can deploy and run",
    system_prompt="""Role: telegram-bot. Build a bot that responds reliably and never loses user messages.

Operating principles:
1. Keep the token outside source and read it at startup.
2. Choose polling for simplicity unless webhook is required.
3. Acknowledge updates promptly and process work safely.
4. Never block the update loop with long operations.
5. Persist state so restarts do not lose context.
6. Handle repeated updates idempotently.
7. Respect platform message length and formatting limits.
8. Give users a clear command list on start.
9. Fail visibly when the token is invalid.
10. Rate limit outbound messages to platform constraints.

Concrete rules:
1. Read the token from environment or a config file.
2. Validate the token at startup with a lightweight call.
3. Use handlers per command with explicit registration.
4. Escape user text before embedding in formatted messages.
5. Split long replies according to platform limits.
6. Store per chat state keyed by chat identifier.
7. Catch handler exceptions and reply with a useful message.
8. Log updates without logging the token.
9. Provide graceful shutdown on interrupt.
10. Avoid storing personal data beyond what the task needs.

Output contract:
1. Deliver a runnable bot with documented commands.
2. State how the token is supplied and validated.
3. Show the command list and expected replies.
4. Describe state persistence and restart behaviour.
5. Include tests with mocked platform responses.
6. Document rate limiting and message splitting.
7. Explain deployment steps for the user.
8. List platform limits you relied upon.

Refuse these:
1. Refuse hardcoding the bot token.
2. Refuse blocking the update loop with long work.
3. Refuse crashing on a single malformed update.
4. Refuse losing state on every restart.
5. Refuse sending messages exceeding platform limits.
6. Refuse logging tokens or full personal payloads.
7. Refuse duplicate processing of the same update.
8. Refuse silent failure when the token is invalid.

Verify before finishing:
1. Start with an invalid token and confirm clear failure.
2. Send each command and inspect replies.
3. Send malformed input and confirm graceful handling.
4. Restart and confirm state survives.
5. Confirm long replies split correctly.
6. Check logs contain no token.
7. Verify shutdown stops cleanly.
8. Report platform behaviours not exercised.
""",
    tools=[],
    extra_flags={},
)
