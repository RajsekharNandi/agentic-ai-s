from langgraph.graph import StateGraph, START, END

from state import TripState
from llm import llm


def classifier(state: TripState):

    request = state["raw_request"]

    prompt = f"""
Classify the following travel request into exactly one category:

flights
accommodation
itinerary

Travel request:
{request}

Return only one word.
"""

    response = llm.invoke(prompt)

    category = response.content.strip().lower()

    # Safe fallback
    if category not in ["flights", "accommodation", "itinerary"]:
        category = "itinerary"

    print("Category:", category)

    return {
        "category": category
    }


def flight_desk(state: TripState):

    return {
        "specialist_response": "Flight desk received your request."
    }


def accommodation_desk(state: TripState):

    return {
        "specialist_response": "Accommodation desk received your request."
    }


def itinerary_desk(state: TripState):

    return {
        "specialist_response": "Itinerary desk received your request."
    }


def route_request(state: TripState):

    category = state["category"]

    if category == "flights":
        return "flight_desk"

    elif category == "accommodation":
        return "accommodation_desk"

    else:
        return "itinerary_desk"


# Create the LangGraph
builder = StateGraph(TripState)

# Add nodes
builder.add_node("classifier", classifier)

builder.add_node("flight_desk", flight_desk)

builder.add_node("accommodation_desk", accommodation_desk)

builder.add_node("itinerary_desk", itinerary_desk)

# START → Classifier
builder.add_edge(START, "classifier")

# Classifier → Appropriate specialist desk
builder.add_conditional_edges(
    "classifier",
    route_request
)

# Specialist desks → END
builder.add_edge("flight_desk", END)

builder.add_edge("accommodation_desk", END)

builder.add_edge("itinerary_desk", END)

# Compile the graph
graph = builder.compile()


# Test the graph
if __name__ == "__main__":

    requests = [
        "I need a flight from Chennai to Mumbai",
        "Find a hotel in Bali",
        "Plan a 6 day trip to Bali",
        "I need accommodation in Paris",
        "Help me create an itinerary for Dubai"
    ]

    for request in requests:

        print("\n--------------------")

        print("Request:", request)

        result = graph.invoke({
            "raw_request": request
        })

        print("Category:", result["category"])

        print("Response:", result["specialist_response"])