"""A transcript line that only QUOTES a text: the agent's own words, a tool's output, a Telegram message.

    quotes(line) -> bool     liveness.marker_age_s: a quoted tick marker is not a tick, so a dead
                             schedule does not look fresh because somebody mentioned it
"""
QUOTED = ('"type":"assistant"', '"type":"tool_result"', "[Telegram inbound")


def quotes(line: str) -> bool:
    return any(s in line for s in QUOTED)
