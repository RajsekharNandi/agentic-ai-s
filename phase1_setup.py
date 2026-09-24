from langgraph.graph import StateGraph, START, END
from state import TripState


def start_node(state: TripState):
    print("Trip Planning Concierge Started")

    return {
        "raw_request": state["raw_request"]
    }


builder = StateGraph(TripState)

builder.add_node("start", start_node)

builder.add_edge(START, "start")
builder.add_edge("start", END)

graph = builder.compile()


if __name__ == "__main__":

    result = graph.invoke({
        "raw_request": "I want to travel to Bali for 6 days."
    })

    print(result)