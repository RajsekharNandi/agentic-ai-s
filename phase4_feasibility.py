from langgraph.graph import StateGraph, START, END

from state import TripState
from llm import llm


# ============================================================
# 1. BUDGET SCREENING AGENT
# ============================================================

def budget_screening(state: TripState):

    travelers = state["travelers"]
    duration = state["duration"]
    budget = state["budget"]

    # Calculate available money per person per day
    per_person_per_day = budget / (travelers * duration)

    print("\nBudget per person per day:",
          round(per_person_per_day, 2))

    # Fixed screening rules
    if per_person_per_day < 30:
        status = "over_budget"

    elif per_person_per_day < 60:
        status = "tight"

    elif per_person_per_day <= 120:
        status = "borderline"

    else:
        status = "generous"

    print("Budget Screening:", status)

    return {
        "screening_status": status
    }


# ============================================================
# 2. SUPERVISOR
# ============================================================

def supervisor(state: TripState):

    status = state["screening_status"]

    if status == "generous":
        decision = "premium_planning"

    elif status == "tight":
        decision = "cost_optimization"

    elif status == "borderline":
        decision = "cost_optimization"

    else:
        decision = "not_feasible"

    print("Supervisor Decision:", decision)

    return {
        "supervisor_decision": decision
    }


# ============================================================
# 3. COST OPTIMIZATION AGENT
# ============================================================

def cost_optimization(state: TripState):

    destination = state["destination"]
    travelers = state["travelers"]
    duration = state["duration"]
    budget = state["budget"]

    prompt = f"""
You are a Cost Optimization Agent.

Trip details:

Destination: {destination}
Travelers: {travelers}
Duration: {duration} days
Total Budget: ${budget}

Create a SHORT budget-friendly travel recommendation.

Include:
- affordable accommodation
- economical transportation
- budget activities
- food suggestions

Keep your answer below 150 words.
"""

    response = llm.invoke(prompt)

    recommendation = response.content.strip()

    print("\nCost Optimization Agent:")
    print(recommendation)

    return {
        "final_tier": "Budget",
        "specialist_response": recommendation
    }


# ============================================================
# 4. PREMIUM PLANNING AGENT
# ============================================================

def premium_planning(state: TripState):

    destination = state["destination"]
    travelers = state["travelers"]
    duration = state["duration"]
    budget = state["budget"]

    prompt = f"""
You are a Premium Planning Agent.

Trip details:

Destination: {destination}
Travelers: {travelers}
Duration: {duration} days
Total Budget: ${budget}

Create a SHORT comfortable premium travel recommendation.

Include:
- quality accommodation
- comfortable transportation
- premium activities
- food suggestions

Keep your answer below 150 words.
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
# 5. NOT FEASIBLE AGENT
# ============================================================

def not_feasible(state: TripState):

    destination = state["destination"]
    travelers = state["travelers"]
    duration = state["duration"]
    budget = state["budget"]

    recommendation = (
        f"The trip to {destination} for {travelers} travelers "
        f"over {duration} days is not feasible within the "
        f"budget of ${budget}. "
        f"Consider increasing the budget or reducing the "
        f"trip duration."
    )

    print("\nNot Feasible:")
    print(recommendation)

    return {
        "final_tier": "Not Feasible",
        "specialist_response": recommendation
    }


# ============================================================
# 6. RECOMMENDATION AGENT
# ============================================================

def recommendation_agent(state: TripState):

    destination = state["destination"]
    travelers = state["travelers"]
    duration = state["duration"]
    budget = state["budget"]
    tier = state["final_tier"]

    prompt = f"""
You are the final Travel Recommendation Agent.

Trip:
Destination: {destination}
Travelers: {travelers}
Duration: {duration} days
Budget: ${budget}

Travel Tier:
{tier}

Give a SHORT final recommendation.

Mention:
1. Whether the trip is feasible
2. Suitable travel style
3. One practical suggestion

Keep your answer below 100 words.
"""

    response = llm.invoke(prompt)

    final_recommendation = response.content.strip()

    print("\n==============================")
    print("FINAL RECOMMENDATION")
    print("==============================")
    print(final_recommendation)

    return {
        "specialist_response": final_recommendation
    }


# ============================================================
# 7. ROUTING AFTER SCREENING
# ============================================================

def route_after_screening(state: TripState):

    return "supervisor"


# ============================================================
# 8. ROUTING AFTER SUPERVISOR
# ============================================================

def route_after_supervisor(state: TripState):

    decision = state["supervisor_decision"]

    if decision == "premium_planning":
        return "premium_planning"

    elif decision == "cost_optimization":
        return "cost_optimization"

    else:
        return "not_feasible"


# ============================================================
# 9. CREATE LANGGRAPH
# ============================================================

builder = StateGraph(TripState)

builder.add_node(
    "budget_screening",
    budget_screening
)

builder.add_node(
    "supervisor",
    supervisor
)

builder.add_node(
    "cost_optimization",
    cost_optimization
)

builder.add_node(
    "premium_planning",
    premium_planning
)

builder.add_node(
    "not_feasible",
    not_feasible
)

builder.add_node(
    "recommendation_agent",
    recommendation_agent
)


# START → Budget Screening

builder.add_edge(
    START,
    "budget_screening"
)


# Budget Screening → Supervisor

builder.add_conditional_edges(
    "budget_screening",
    route_after_screening
)


# Supervisor → Specialist

builder.add_conditional_edges(
    "supervisor",
    route_after_supervisor
)


# Cost Optimization → Recommendation

builder.add_edge(
    "cost_optimization",
    "recommendation_agent"
)


# Premium Planning → Recommendation

builder.add_edge(
    "premium_planning",
    "recommendation_agent"
)


# Not Feasible → END

builder.add_edge(
    "not_feasible",
    END
)


# Recommendation → END

builder.add_edge(
    "recommendation_agent",
    END
)


# Compile graph

graph = builder.compile()


# ============================================================
# 10. TEST CASES
# ============================================================

if __name__ == "__main__":

    test_trips = [

        {
            "raw_request": "Luxury trip to Paris",
            "destination": "Paris",
            "travelers": 2,
            "duration": 5,
            "budget": 5000
        },

        {
            "raw_request": "Budget trip to Bali",
            "destination": "Bali",
            "travelers": 2,
            "duration": 6,
            "budget": 900
        },

        {
            "raw_request": "Trip to Dubai",
            "destination": "Dubai",
            "travelers": 4,
            "duration": 7,
            "budget": 2500
        }
    ]


    for trip in test_trips:

        print("\n\n")
        print("========================================")
        print("NEW TRIP")
        print("========================================")

        print("Destination:", trip["destination"])
        print("Travelers:", trip["travelers"])
        print("Duration:", trip["duration"])
        print("Budget:", trip["budget"])

        result = graph.invoke(trip)

        print("\n----------------------------------------")
        print("FINAL TIER:", result.get("final_tier"))
        print("----------------------------------------")