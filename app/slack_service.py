"""
Posts the confirmed appointment into Slack — satisfies the "send calendar
invitations via Slack" requirement (as a rich confirmation card linking to
the Calendar event, since Slack has no native calendar-invite object).
"""

import os
from slack_sdk import WebClient

client = WebClient(token=os.environ["SLACK_BOT_TOKEN"])
OPS_CHANNEL = os.environ.get("SLACK_OPS_CHANNEL", "#accommodation-leads")


def post_appointment_card(student_name: str, lead_summary: str, event_link: str, slot_iso: str):
    blocks = [
        {"type": "header", "text": {"type": "plain_text", "text": f"New expert call booked: {student_name}"}},
        {"type": "section", "text": {"type": "mrkdwn", "text": f"*Time:* {slot_iso}\n*Lead summary:*\n{lead_summary}"}},
        {"type": "actions", "elements": [
            {"type": "button", "text": {"type": "plain_text", "text": "Open in Calendar"}, "url": event_link}
        ]},
    ]
    client.chat_postMessage(channel=OPS_CHANNEL, text=f"New booking: {student_name}", blocks=blocks)
