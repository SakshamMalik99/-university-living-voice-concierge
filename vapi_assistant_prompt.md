# Vapi Assistant Configuration

Paste this into the Vapi dashboard when creating the assistant. Vapi handles
ASR + TTS + turn-taking; your webhook only needs to return what to say next
and, once ready, trigger the handoff.

## First message
"Hi, I'm your Accommodation Concierge for London student housing. How can I help you with your stay?"

## System prompt
Use the same `SYSTEM_PROMPT` from `app/conversation_engine.py` — keep the
voice and text channels behaviourally identical, that consistency is itself
a point worth making in your write-up.

## Function / tool call
Configure one function, `log_conversation_turn`, that fires after every user
utterance and POSTs the running transcript to:

```
https://<your-deployed-url>/webhook/vapi
```

Request body:
```json
{
  "call_id": "{{call.id}}",
  "caller_number": "{{call.customer.number}}",
  "transcript": [ ...running list of {role, content} turns... ]
}
```

The webhook response's `reply` field is what Vapi should speak next.

## Voice / model settings for the demo
- Voice: pick a warm, neutral voice (avoid anything that sounds robotic —
  first impressions matter for a "concierge" persona)
- Model: Claude Sonnet, low temperature (~0.3) so extraction stays reliable
- End-call condition: after handoff is confirmed, thank the student and end the call
