import asyncio

from app.services.gemini_service import generate_itinerary


async def main():

    prompt = """
    Return this JSON:
    {
        "message": "Gemini API connected successfully"
    }
    """

    try:
        response = await generate_itinerary(prompt)

        print("Gemini API response:")
        print(response)

    except Exception as e:
        print("Error:", str(e))


asyncio.run(main())
