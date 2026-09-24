from typing import TypedDict, Optional, Any


class TripState(TypedDict, total=False):

    raw_request: str

    category: str

    destination: str
    travelers: int
    duration: int
    budget: float

    screening_status: str
    supervisor_decision: str
    final_tier: str

    specialist_response: str

    messages: list

    followup_messages: list

    final_report: dict