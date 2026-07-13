"""
Entry point. Three webhooks, one engine.

- POST /webhook/vapi   -> called by Vapi during a live voice call (function-calling)
- POST /webhook/slack  -> Slack Events API, DM messages to the bot
- (email has no webhook — see email_poller.py, run as a separate scheduled process)
"""

from fastapi import FastAPI, Request
from app.conversation_engine import process_turn
from app.calendar_service import create_appointment
from app.slack_service import post_appointment_card

app = FastAPI()

# naive in-memory store keyed by contact id — swap for Redis/DB before real use
TRANSCRIPTS: dict[str, list[dict]] = {}


def handle_handoff(lead, student_name: str):
    """Shared handoff logic every channel calls once a lead is ready."""
    event = create_appointment(
        student_email=lead.contact if "@" in lead.contact else "unknown@student.com",
        student_name=student_name,
        slot_iso=lead.preferred_slot,
        lead_summary=f"Budget: {lead.budget} | Room type: {lead.room_type} | Needs: {lead.other_needs}",
    )
    post_appointment_card(
        student_name=student_name,
        lead_summary=f"Budget: {lead.budget} | Room type: {lead.room_type} | Needs: {lead.other_needs}",
        event_link=event.get("htmlLink", ""),
        slot_iso=lead.preferred_slot,
    )
    return event


@app.post("/webhook/vapi")
async def vapi_webhook(request: Request):
    """
    Vapi sends function-call events here mid-call. Expected payload shape
    (simplified — check Vapi's current docs for the exact envelope):
      { "call_id": "...", "transcript": [{"role": "...", "content": "..."}],
        "caller_number": "+44..." }
    """
    payload = await request.json()
    call_id = payload["call_id"]
    transcript = payload["transcript"]
    caller = payload.get("caller_number", call_id)

    reply, lead = process_turn(transcript, channel="voice", contact=caller)

    if lead.ready_for_handoff:
        handle_handoff(lead, student_name=payload.get("caller_name", "Student"))

    # Vapi expects the assistant's next spoken line back
    return {"reply": reply, "lead": lead.to_dict()}


@app.post("/webhook/slack")
async def slack_webhook(request: Request):
    payload = await request.json()
    event = payload.get("event", {})
    if event.get("type") != "message" or "bot_id" in event:
        return {"ok": True}  # ignore non-message / bot-echo events

    user_id = event["user"]
    text = event["text"]

    history = TRANSCRIPTS.setdefault(user_id, [])
    history.append({"role": "user", "content": text})

    reply, lead = process_turn(history, channel="slack", contact=user_id)
    history.append({"role": "assistant", "content": reply})

    if lead.ready_for_handoff:
        handle_handoff(lead, student_name=user_id)

    # actually sending the reply back to the user's DM is one more Slack
    # `chat_postMessage` call — omitted here since slack_service.py already
    # shows the pattern
    return {"ok": True}
