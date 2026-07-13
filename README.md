# London Student Accommodation Voice Concierge

## Architecture

One shared **conversation engine** extracts the same four things regardless of
channel: budget, room type, other needs, and readiness to hand off. Each
channel is a thin adapter that feeds turns into that engine and renders the
reply in its own format.

```
                         ┌──────────────────────────┐
                         │   Conversation Engine    │
   Voice (Vapi) ───────► │  (conversation_engine.py)│ ───► Calendar Service
   Slack (Bolt)  ───────►│  - extracts: budget,     │ ───► Slack Service
   Email (IMAP)  ───────►│    room type, needs      │ ───► Email Service
                         │  - decides: handoff?     │
                         └──────────────────────────┘
```

- **Voice**: Vapi assistant (ASR + TTS + Voice LLM) calls our webhook via
  function-calling whenever it needs to log captured info or trigger a
  handoff. Vapi is the fastest path to a genuinely working phone/web voice
  bot — building ASR/TTS/LLM stitching from scratch is not a 2-3 day task.
- **Slack**: Slack Bolt app — DM the bot, same conversation engine drives the
  reply, text-based turn by turn.
- **Email**: IMAP poller reads new mail to a dedicated inbox, runs the same
  engine, replies via SMTP.
- **Handoff**: once budget + room type + needs are captured and the student
  confirms a slot, `calendar_service.py` creates a Google Calendar event with
  the student and expert as attendees (Calendar auto-emails the invite —
  covers the "Email" leg) and `slack_service.py` posts the same appointment
  card into the internal ops Slack channel (covers the "Slack" leg).

## Why this scope, not more

The brief asks for three fully interactive channels. Building three
*independent* full conversational bots in 2-3 days is not realistic. Sharing
one engine across three adapters is the only way to satisfy "voice, email,
Slack" without cutting corners on all three. **Voice is the flagship demo**
— it's the hardest and most impressive to get right, so it gets the most
polish. Email and Slack prove the architecture generalizes.

## Setup

```bash
pip install -r requirements.txt
cp .env.example .env   # fill in your keys
uvicorn app.main:app --reload --port 8000
```

You will need, at minimum:
- `ANTHROPIC_API_KEY` — powers the conversation engine's extraction logic
- `VAPI_API_KEY` + a Vapi assistant configured to call `/webhook/vapi`
- `GOOGLE_CALENDAR_CREDENTIALS` — service account or OAuth for Calendar API
- `SLACK_BOT_TOKEN` — Slack Bolt app with `chat:write` scope
- `EMAIL_IMAP_*` / `EMAIL_SMTP_*` — a dedicated inbox for the email channel

## What still needs YOUR time (not code)

1. Create the Vapi assistant in their dashboard, paste in `vapi_assistant_prompt.md`, point its function-calling webhook at your deployed `/webhook/vapi`.
2. Create a Slack app, install it to a workspace, add the bot token.
3. Set up a Google Cloud service account with Calendar API enabled and share your calendar with it.
4. Deploy somewhere reachable (Vapi needs a public URL) — ngrok for the demo is fine.
5. Record the demo: a live voice call is the centerpiece; Slack and email can be shown as shorter clips.

## Mapping to "What the Bot Must Do"

| Requirement | Where it's handled |
|---|---|
| Budgetary requirements | `conversation_engine.py::extract_needs` — `budget` field |
| Room type preferences | `conversation_engine.py::extract_needs` — `room_type` field |
| Other specific needs | `conversation_engine.py::extract_needs` — `other_needs` field |
| Handoff to human expert | `conversation_engine.py::ready_for_handoff` → `calendar_service.create_appointment` |
| Voice / Email / Slack | `app/channels/` adapters, all calling the same engine |
| Automated calendar management | `calendar_service.py` — creates event, Calendar sends the email invite automatically; `slack_service.py` posts the same event into Slack |
