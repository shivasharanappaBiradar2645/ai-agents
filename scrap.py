import os, asyncio, cognee
from dotenv import load_dotenv

load_dotenv()

async def main():
    await cognee.serve(
        url=os.environ["COGNEE_ENDPOINT"],
        api_key=os.environ["COGNEE_API_KEY"],
    )


    results = await cognee.recall(query_text="Who is the ceo of megalon?")
    print(results)

    await cognee.disconnect()

asyncio.run(main())
