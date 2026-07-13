"""
Shared conversation engine used by all three channels (voice, email, Slack).

Each channel adapter maintains its own transcript (list of {role, content}
turns) and calls `process_turn` after every new user message. The engine
returns a reply to send back on that channel, plus a structured `Lead`
object once enough information has been captured.

Keeping this logic channel-agnostic is the whole point: it's the one piece
of "real" product thinking in this repo, and it's what lets three channels
exist without three separate bots.
"""

import json
import os
from dataclasses import dataclass, field, asdict
from typing import Optional
from anthropic import Anthropic

client = Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])

SYSTEM_PROMPT = """You are the University Living Accommodation Concierge for London \
student housing. Your job in every conversation, regardless of channel, is to:

1. Greet the student and understand they're looking for London student accommodation.
2. Capture their BUDGET (a number or range, in GBP per week or month — ask which if unclear).
3. Capture their ROOM TYPE preference (studio, shared flat, en-suite, private room, etc).
4. Capture any OTHER SPECIFIC NEEDS (pet-friendly, gym, near a tube station, accessibility, etc).
5. Once you have all three, confirm them back to the student and offer to schedule a call
   with a human accommodation expert who can send curated property matches.
6. If the student agrees, ask for a preferred day/time window for the call.

Keep responses short and natural — this will often be spoken aloud (voice channel).
Do not make up property listings or prices. You are a qualifier, not a booking engine.

After each of your replies, you will also be asked to output structured data about what
you've learned so far. Never skip that step."""

EXTRACTION_INSTRUCTION = """Given the conversation so far, output ONLY a JSON object \
(no other text) with this exact shape:

{
  "budget": string or null,
  "room_type": string or null,
  "other_needs": string or null,
  "preferred_slot": string or null,
  "ready_for_handoff": boolean
}

"ready_for_handoff" is true only if budget, room_type are both known AND the student
has agreed to a call AND a preferred_slot has been given."""


@dataclass
class Lead:
    channel: str
    contact: str  # phone number, email address, or Slack user id
    budget: Optional[str] = None
    room_type: Optional[str] = None
    other_needs: Optional[str] = None
    preferred_slot: Optional[str] = None
    ready_for_handoff: bool = False

    def to_dict(self):
        return asdict(self)


def generate_reply(transcript: list[dict]) -> str:
    """transcript: [{"role": "user"|"assistant", "content": "..."}]"""
    resp = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=300,
        system=SYSTEM_PROMPT,
        messages=transcript,
    )
    return "".join(block.text for block in resp.content if block.type == "text")


def extract_lead_state(transcript: list[dict], channel: str, contact: str) -> Lead:
    resp = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=300,
        system=EXTRACTION_INSTRUCTION,
        messages=transcript,
    )
    raw = "".join(block.text for block in resp.content if block.type == "text")
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        data = {}
    return Lead(
        channel=channel,
        contact=contact,
        budget=data.get("budget"),
        room_type=data.get("room_type"),
        other_needs=data.get("other_needs"),
        preferred_slot=data.get("preferred_slot"),
        ready_for_handoff=bool(data.get("ready_for_handoff", False)),
    )


def process_turn(transcript: list[dict], channel: str, contact: str) -> tuple[str, Lead]:
    """Single entry point every channel adapter calls."""
    reply = generate_reply(transcript)
    transcript_with_reply = transcript + [{"role": "assistant", "content": reply}]
    lead = extract_lead_state(transcript_with_reply, channel, contact)
    return reply, lead
