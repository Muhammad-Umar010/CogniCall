"""Realtime voice WebSocket protocol event types."""

# Client → server
SESSION_START = "session.start"
AUDIO_INPUT = "audio.input"
AUDIO_END = "audio.end"
BARGE_IN = "barge_in"
SESSION_END = "session.end"
PING = "ping"

# Server → client
SESSION_STARTED = "session.started"
TRANSCRIPT_PARTIAL = "transcript.partial"
TRANSCRIPT_FINAL = "transcript.final"
RESPONSE_START = "response.start"
RESPONSE_TEXT_DELTA = "response.text.delta"
RESPONSE_END = "response.end"
AUDIO_OUTPUT = "audio.output"
TOOL_START = "tool.start"
TOOL_RESULT = "tool.result"
ERROR = "error"
PONG = "pong"
SESSION_ENDED = "session.ended"
