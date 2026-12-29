"""One module per NHL API endpoint: its URL, and the few fields the loader reads.

The models here check a response and steer the load. They never reshape what is
stored: raw tables keep the body exactly as received.
"""

WEB = "https://api-web.nhle.com/v1"

# ADR 0001: a game counts as finished in either state.
FINISHED_STATES = {"FINAL", "OFF"}
