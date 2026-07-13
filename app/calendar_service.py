"""
Creates the expert appointment once a lead is ready for handoff.
Google Calendar auto-emails the invite to both attendees — this is what
satisfies the "send calendar invitations via Email" requirement without
writing your own email-sending code for this step.
"""

import os
import datetime
from google.oauth2 import service_account
from googleapiclient.discovery import build

SCOPES = ["https://www.googleapis.com/auth/calendar"]
EXPERT_EMAIL = os.environ.get("EXPERT_EMAIL", "expert@universityliving.com")


def _get_service():
    creds = service_account.Credentials.from_service_account_file(
        os.environ["GOOGLE_CALENDAR_CREDENTIALS"], scopes=SCOPES
    )
    return build("calendar", "v3", credentials=creds)


def create_appointment(student_email: str, student_name: str, slot_iso: str, lead_summary: str) -> dict:
    """
    slot_iso: ISO 8601 start time, e.g. "2026-07-15T15:00:00+01:00"
    Returns the created event (includes htmlLink for the Slack card).
    """
    service = _get_service()
    start = datetime.datetime.fromisoformat(slot_iso)
    end = start + datetime.timedelta(minutes=30)

    event = {
        "summary": f"London Accommodation Consult — {student_name}",
        "description": f"Auto-scheduled by the Voice Concierge.\n\nLead summary:\n{lead_summary}",
        "start": {"dateTime": start.isoformat()},
        "end": {"dateTime": end.isoformat()},
        "attendees": [{"email": student_email}, {"email": EXPERT_EMAIL}],
        "reminders": {"useDefault": True},
    }

    created = service.events().insert(
        calendarId="primary", body=event, sendUpdates="all"  # triggers the email invite
    ).execute()
    return created
