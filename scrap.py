import zai
import os
from dotenv import load_dotenv

load_dotenv()

client = zai.ZaiClient(api_key=os.getenv("ZLMKEY"))


messages = []

while True:
    user = input("> ")
    messages.append({"role":"user","content":user})
    response = client.chat.completions.create(
        model="glm-4.5-flash",
        messages=messages,
        stream=False
    )
    messages.append({
        "role":"assistant",
        "content": response.choices[0].message.content
    })
    print(response.choices[0].message.content)