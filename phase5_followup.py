from langchain_core.tools import tool
from langchain_ollama import ChatOllama

from langgraph.checkpoint.memory import MemorySaver
from langchain.agents import create_agent


# ============================================================
# LOCAL LLM
# ============================================================

llm = ChatOllama(
    model="qwen2.5:3b",
    temperature=0
)


# ============================================================
# TOOL 1: WEATHER
# ============================================================

@tool
def get_weather(destination: str) -> str:
    """
    Get weather information for a travel destination.
    """

    weather_data = {
        "bali": (
            "Bali: warm and tropical, around 28°C. "
            "Good for beach activities."
        ),

        "paris": (
            "Paris: mild weather, around 18°C. "
            "Light rain is possible."
        ),

        "dubai": (
            "Dubai: hot and sunny, around 32°C. "
            "Stay hydrated."
        ),

        "london": (
            "London: cool and cloudy, around 15°C. "
            "Carry an umbrella."
        )
    }

    destination = destination.lower().strip()

    return weather_data.get(
        destination,
        f"Weather information for {destination} "
        f"is currently unavailable."
    )


# ============================================================
# TOOL 2: CURRENCY CONVERTER
# ============================================================

@tool
def convert_currency(
    amount_usd: float,
    target_currency: str
) -> str:
    """
    Convert an amount from USD to the target currency.

    amount_usd:
        Amount in US dollars.

    target_currency:
        Currency to convert into, such as IDR, INR, EUR,
        GBP or AED.
    """

    rates = {
        "eur": 0.92,
        "gbp": 0.79,
        "inr": 83.0,
        "aed": 3.67,
        "idr": 15500
    }

    target_currency = (
        target_currency.lower().strip()
    )

    # If the model accidentally passes USD as the
    # target currency, explain the problem clearly.

    if target_currency == "usd":

        return (
            "The source currency is already USD. "
            "Please provide the target currency such as "
            "IDR, INR, EUR, GBP or AED."
        )

    if target_currency not in rates:

        return (
            f"Currency {target_currency.upper()} "
            f"is not supported. Supported currencies are: "
            f"IDR, INR, EUR, GBP and AED."
        )

    converted = (
        amount_usd * rates[target_currency]
    )

    return (
        f"${amount_usd:.2f} USD is approximately "
        f"{converted:.2f} "
        f"{target_currency.upper()}."
    )


# ============================================================
# TOOLS
# ============================================================

tools = [
    get_weather,
    convert_currency
]


# ============================================================
# SYSTEM PROMPT
# ============================================================

system_prompt = """
You are a helpful travel follow-up assistant.

You help users with questions about their trip.

You have two tools.

TOOL 1: get_weather

Use this tool when the user asks about weather.

TOOL 2: convert_currency

This tool converts FROM USD TO another currency.

IMPORTANT:

The convert_currency tool has two arguments:

amount_usd:
The amount in US dollars.

target_currency:
The currency the user wants to receive.

Example:

User:
How much is 100 USD in Indonesian Rupiah?

Call the tool with:

amount_usd = 100
target_currency = "IDR"

Do NOT use "USD" as the target currency when the
user asks to convert USD into another currency.

SUPPORTED TARGET CURRENCIES:

IDR
INR
EUR
GBP
AED

--------------------------------------------------

MEMORY:

Remember information from previous messages in the
same conversation.

If the user says:

"there"
"here"
"that place"
"this destination"
"the destination"

use information from the previous conversation.

Example:

User:
I am planning a trip to Bali.

User:
What is the weather there?

Interpret "there" as Bali.

Do NOT ask the user to repeat information that is
already available in the conversation.

Give short and useful answers.
"""


# ============================================================
# MEMORY
# ============================================================

memory = MemorySaver()


# ============================================================
# CREATE REACT-STYLE AGENT
# ============================================================

agent = create_agent(
    model=llm,
    tools=tools,
    system_prompt=system_prompt,
    checkpointer=memory
)


# ============================================================
# HELPER FUNCTION
# ============================================================

def ask_agent(
    message: str,
    config: dict
):

    result = agent.invoke(
        {
            "messages": [
                {
                    "role": "user",
                    "content": message
                }
            ]
        },
        config=config
    )

    return result["messages"][-1].content


# ============================================================
# MAIN TEST
# ============================================================

if __name__ == "__main__":

    # Fixed session ID.
    #
    # Because every turn uses the same thread_id,
    # LangGraph keeps the previous conversation.

    config = {
        "configurable": {
            "thread_id": "trip_session_001"
        }
    }


    # ========================================================
    # TURN 1
    # ========================================================

    print("\n==============================")
    print("TURN 1")
    print("==============================")

    response = ask_agent(
        "I am planning a trip to Bali.",
        config
    )

    print(response)


    # ========================================================
    # TURN 2
    # ========================================================

    print("\n==============================")
    print("TURN 2")
    print("==============================")

    response = ask_agent(
        "What is the weather there?",
        config
    )

    print(response)


    # ========================================================
    # TURN 3
    # ========================================================

    print("\n==============================")
    print("TURN 3")
    print("==============================")

    response = ask_agent(
        "How much is 100 USD in Indonesian Rupiah?",
        config
    )

    print(response)


    # ========================================================
    # MEMORY TEST
    # ========================================================

    print("\n==============================")
    print("MEMORY TEST")
    print("==============================")

    saved_state = agent.get_state(config)

    messages = saved_state.values.get(
        "messages",
        []
    )

    print(
        "Messages stored in session:",
        len(messages)
    )

    print("\nStored conversation:")

    for message in messages:

        message_type = getattr(
            message,
            "type",
            "unknown"
        )

        content = getattr(
            message,
            "content",
            ""
        )

        if content:

            print(
                f"{message_type}: {content}"
            )