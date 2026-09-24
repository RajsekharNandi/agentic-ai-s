import json
from datetime import datetime

from pydantic import BaseModel, Field
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import PydanticOutputParser
from langgraph.graph import StateGraph, START, END

from state import TripState
from llm import llm


# ============================================================
# STRUCTURED TRIP REQUEST
# ============================================================

class TripRequest(BaseModel):

    destination: str = Field(
        description="Destination of the trip"
    )

    travelers: int = Field(
        description="Number of travelers"
    )

    duration: int = Field(
        description="Trip duration in days"
    )

    budget: float = Field(
        description="Total trip budget in USD"
    )


parser = PydanticOutputParser(
    pydantic_object=TripRequest
)


# ============================================================
# 1. CLASSIFICATION
# ============================================================

def classifier(state: TripState):

    request = state["raw_request"]

    prompt = f"""
Classify this travel request into exactly one category:

flights
accommodation
itinerary

Request:
{request}

Return only one word.
"""

    response = llm.invoke(prompt)

    category = response.content.strip().lower()

    # Safe fallback
    if category not in [
        "flights",
        "accommodation",
        "itinerary"
    ]:
        category = "itinerary"

    print("\nClassification:", category)

    return {
        "category": category
    }


# ============================================================
# 2. STRUCTURED EXTRACTION
# ============================================================

def extraction(state: TripState):

    request = state["raw_request"]

    prompt = ChatPromptTemplate.from_template(
        """
Extract the travel request into structured data.

Travel request:
{request}

{format_instructions}
"""
    )

    chain = prompt | llm | parser

    result = chain.invoke({
        "request": request,
        "format_instructions":
            parser.get_format_instructions()
    })

    print("\nExtracted Information:")
    print("Destination:", result.destination)
    print("Travelers:", result.travelers)
    print("Duration:", result.duration)
    print("Budget:", result.budget)

    return {
        "destination": result.destination,
        "travelers": result.travelers,
        "duration": result.duration,
        "budget": result.budget
    }


# ============================================================
# 3. BUDGET SCREENING
# ============================================================

def budget_screening(state: TripState):

    travelers = state["travelers"]
    duration = state["duration"]
    budget = state["budget"]

    per_person_per_day = (
        budget / (travelers * duration)
    )

    # These thresholds are implementation choices
    # used to demonstrate the required routing paths.

    if per_person_per_day < 30:

        status = "over_budget"

    elif per_person_per_day < 60:

        status = "tight"

    elif per_person_per_day <= 120:

        status = "borderline"

    else:

        status = "generous"

    print(
        "\nBudget per person per day:",
        round(per_person_per_day, 2)
    )

    print(
        "Budget Screening:",
        status
    )

    return {
        "screening_status": status
    }


# ============================================================
# 4. SUPERVISOR
# ============================================================

def supervisor(state: TripState):

    status = state["screening_status"]

    if status == "generous":

        decision = "premium"

    elif status in [
        "tight",
        "borderline"
    ]:

        decision = "budget"

    else:

        decision = "not_feasible"

    print(
        "Supervisor Decision:",
        decision
    )

    return {
        "supervisor_decision": decision
    }


# ============================================================
# 5. PREMIUM PLANNING
# ============================================================

def premium_planning(state: TripState):

    destination = state["destination"]
    travelers = state["travelers"]
    duration = state["duration"]
    budget = state["budget"]

    prompt = f"""
Create a short premium travel recommendation.

Destination: {destination}
Travelers: {travelers}
Duration: {duration} days
Budget: ${budget}

Include:
- quality accommodation
- comfortable transportation
- premium activities
- food suggestions

Keep the answer below 100 words.
"""

    response = llm.invoke(prompt)

    recommendation = response.content.strip()

    print("\nPremium Planning Agent:")
    print(recommendation)

    return {
        "final_tier": "Premium",
        "specialist_response": recommendation
    }


# ============================================================
# 6. BUDGET PLANNING
# ============================================================

def budget_planning(state: TripState):

    destination = state["destination"]
    travelers = state["travelers"]
    duration = state["duration"]
    budget = state["budget"]

    # Deterministic recommendation.
    # This avoids unnecessary LLM failures during integration.

    recommendation = (
        f"For {destination}, a budget-friendly "
        f"{duration}-day trip for {travelers} travelers "
        f"is recommended. With a total budget of "
        f"${budget:.2f}, choose affordable accommodation, "
        f"local transportation, inexpensive food, and "
        f"low-cost activities. Booking in advance and "
        f"avoiding peak-season prices can help keep "
        f"the trip within budget."
    )

    print("\nBudget Planning Agent:")
    print(recommendation)

    return {
        "final_tier": "Budget",
        "specialist_response": recommendation
    }


# ============================================================
# 7. NOT FEASIBLE
# ============================================================

def not_feasible(state: TripState):

    destination = state["destination"]
    travelers = state["travelers"]
    duration = state["duration"]
    budget = state["budget"]

    recommendation = (
        f"The requested trip to {destination} for "
        f"{travelers} travelers over {duration} days "
        f"is not feasible within the budget of "
        f"${budget:.2f}. Consider increasing the "
        f"budget or reducing the trip duration."
    )

    print("\nNot Feasible:")
    print(recommendation)

    return {
        "final_tier": "Not Feasible",
        "specialist_response": recommendation
    }


# ============================================================
# 8. ROUTING AFTER SUPERVISOR
# ============================================================

def route_after_supervisor(state: TripState):

    decision = state["supervisor_decision"]

    if decision == "premium":

        return "premium_planning"

    elif decision == "budget":

        return "budget_planning"

    else:

        return "not_feasible"


# ============================================================
# 9. FINAL RECOMMENDATION
# ============================================================

def recommendation(state: TripState):

    destination = state["destination"]
    tier = state["final_tier"]
    recommendation_text = state["specialist_response"]

    final_text = (
        f"Trip to {destination}\n"
        f"Travel Tier: {tier}\n\n"
        f"{recommendation_text}"
    )

    print("\n==============================")
    print("FINAL RECOMMENDATION")
    print("==============================")

    print(final_text)

    return {
        "specialist_response": final_text
    }


# ============================================================
# 10. SESSION REPORT
# ============================================================

def create_report(state: TripState):

    report = {

        "classification": {
            "category": state["category"]
        },

        "extracted_request": {

            "destination":
                state["destination"],

            "travelers":
                state["travelers"],

            "duration":
                state["duration"],

            "budget":
                state["budget"]
        },

        "feasibility": {

            "screening_status":
                state["screening_status"],

            "supervisor_decision":
                state["supervisor_decision"],

            "final_tier":
                state["final_tier"]
        },

        "recommendation":
            state["specialist_response"],

        "followup_conversation":
            state.get(
                "followup_messages",
                []
            ),

        "session_information": {

            "created_at":
                datetime.now().isoformat()
        }
    }

    filename = "integration_session_report.json"

    with open(
        filename,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            report,
            file,
            indent=4,
            ensure_ascii=False
        )

    print("\n==============================")
    print("SESSION REPORT")
    print("==============================")

    print(
        "Saved:",
        filename
    )

    return {
        "final_report": report
    }


# ============================================================
# BUILD GRAPH
# ============================================================

builder = StateGraph(TripState)


builder.add_node(
    "classifier",
    classifier
)

builder.add_node(
    "extraction",
    extraction
)

builder.add_node(
    "budget_screening",
    budget_screening
)

builder.add_node(
    "supervisor",
    supervisor
)

builder.add_node(
    "premium_planning",
    premium_planning
)

builder.add_node(
    "budget_planning",
    budget_planning
)

builder.add_node(
    "not_feasible",
    not_feasible
)

builder.add_node(
    "recommendation",
    recommendation
)

builder.add_node(
    "create_report",
    create_report
)


# ============================================================
# GRAPH EDGES
# ============================================================

builder.add_edge(
    START,
    "classifier"
)

builder.add_edge(
    "classifier",
    "extraction"
)

builder.add_edge(
    "extraction",
    "budget_screening"
)

builder.add_edge(
    "budget_screening",
    "supervisor"
)

builder.add_conditional_edges(
    "supervisor",
    route_after_supervisor
)

builder.add_edge(
    "premium_planning",
    "recommendation"
)

builder.add_edge(
    "budget_planning",
    "recommendation"
)

builder.add_edge(
    "not_feasible",
    "recommendation"
)

builder.add_edge(
    "recommendation",
    "create_report"
)

builder.add_edge(
    "create_report",
    END
)


# ============================================================
# COMPILE GRAPH
# ============================================================

graph = builder.compile()


# ============================================================
# TEST THREE COMPLETE TRIPS
# ============================================================

if __name__ == "__main__":

    trips = [

        # ----------------------------------------------------
        # SCENARIO 1: GENEROUS / PREMIUM
        # ----------------------------------------------------

        (
            "Plan a luxury trip to Paris for "
            "2 people for 5 days with a budget "
            "of 5000 dollars."
        ),

        # ----------------------------------------------------
        # SCENARIO 2: BORDERLINE / BUDGET
        # ----------------------------------------------------

        (
            "Plan a trip to Bali for "
            "2 people for 6 days with a budget "
            "of 900 dollars."
        ),

        # ----------------------------------------------------
        # SCENARIO 3: OVER-BUDGET / NOT FEASIBLE
        # ----------------------------------------------------

        (
            "Plan a trip to Dubai for "
            "4 people for 7 days with a budget "
            "of 500 dollars."
        )
    ]


    for number, request in enumerate(
        trips,
        start=1
    ):

        print("\n\n")

        print(
            "########################################"
        )

        print(
            f"SCENARIO {number}"
        )

        print(
            "########################################"
        )

        print("\nUser Request:")

        print(request)

        result = graph.invoke({

            "raw_request":
                request

        })

        print(
            "\n----------------------------------------"
        )

        print(
            "SCENARIO COMPLETED"
        )

        print(
            "----------------------------------------"
        )

        print(
            "Category:",
            result["category"]
        )

        print(
            "Destination:",
            result["destination"]
        )

        print(
            "Final Tier:",
            result["final_tier"]
        )