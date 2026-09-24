from pydantic import BaseModel, Field
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import PydanticOutputParser

from llm import llm


class TripRequest(BaseModel):

    destination: str = Field(
        description="The destination of the trip"
    )

    travelers: int = Field(
        description="Number of travelers"
    )

    duration: int = Field(
        description="Trip duration in days"
    )

    budget: float = Field(
        description="Total trip budget"
    )


parser = PydanticOutputParser(
    pydantic_object=TripRequest
)


prompt = ChatPromptTemplate.from_template(
    """
Extract the following travel request into structured data.

Travel request:
{request}

{format_instructions}
"""
)


chain = prompt | llm | parser


if __name__ == "__main__":

    requests = [
        "We are 2 people going to Bali for 6 days with a budget of 900 dollars.",

        "I want to visit Paris with 3 people for 5 days. Our total budget is 1500 dollars.",

        "Plan a trip to Dubai for 4 travelers for 7 days with a budget of 2500 dollars."
    ]

    for request in requests:

        print("\n==============================")

        print("Original Request:")
        print(request)

        result = chain.invoke({
            "request": request,
            "format_instructions": parser.get_format_instructions()
        })

        print("\nStructured Trip Request:")
        print(result)

        print("\nDestination:", result.destination)
        print("Travelers:", result.travelers)
        print("Duration:", result.duration)
        print("Budget:", result.budget)