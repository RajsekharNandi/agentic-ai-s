import json
from datetime import datetime


# ============================================================
# SAMPLE SESSION DATA
# ============================================================

session_data = {

    "classification": {
        "category": "itinerary"
    },

    "extracted_request": {
        "destination": "Bali",
        "travelers": 2,
        "duration": 6,
        "budget": 900
    },

    "feasibility": {
        "screening_status": "borderline",
        "supervisor_decision": "cost_optimization",
        "final_tier": "Budget"
    },

    "recommendation": (
        "The trip is feasible within the given budget. "
        "A budget-friendly travel plan is recommended with "
        "affordable accommodation, local transportation, "
        "and low-cost activities."
    ),

    "followup_conversation": [
        {
            "role": "user",
            "message": "I am planning a trip to Bali."
        },
        {
            "role": "assistant",
            "message": (
                "Great! I can help you plan your Bali trip."
            )
        },
        {
            "role": "user",
            "message": "What is the weather there?"
        },
        {
            "role": "assistant",
            "message": (
                "Bali is warm and tropical, around 28°C."
            )
        },
        {
            "role": "user",
            "message": "How much is 100 USD in Indonesian Rupiah?"
        },
        {
            "role": "assistant",
            "message": (
                "$100 USD is approximately 1,550,000 IDR."
            )
        }
    ],

    "session_information": {
        "session_id": "trip_session_001",
        "created_at": datetime.now().isoformat()
    }
}


# ============================================================
# SAVE JSON REPORT
# ============================================================

output_file = "sample_session_report.json"


with open(output_file, "w", encoding="utf-8") as file:

    json.dump(
        session_data,
        file,
        indent=4,
        ensure_ascii=False
    )


# ============================================================
# DISPLAY RESULT
# ============================================================

print("\n==============================")
print("SESSION REPORT CREATED")
print("==============================")

print("File:", output_file)

print("\nReport contents:")

print(
    json.dumps(
        session_data,
        indent=4,
        ensure_ascii=False
    )
)