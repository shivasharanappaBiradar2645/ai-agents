from ollama import Client
import os

client = Client()

messages = [{
    "role": "system",
    "content": (
        "You are a helpful assistant. You have access to tools that can interact with the system. "
        "Use the provided tools when necessary to answer the user's request. "
        "Once you receive the tool's result, provide a natural language answer to the user."
    )
}]

def list_files(directory=None):
    """list content both files and folders"""
    # Fallback to current directory if model passes None or skips it
    if not directory:
        directory = "."

    try:
        return ",".join(os.listdir(directory))
    except Exception as e:
        return f"Error reading directory: {str(e)}"

Handler = {
    "list_files": list_files
}


user = input("> ")
messages.append({
        "role":"user",
        "content": user
    })


maxIteration = 15
ik = 0
while ik < maxIteration:
    ik = ik+ 1
   
    response = client.chat(model="gemmamy",messages=messages,tools=[list_files],think=False)
    
    if (response.message.tool_calls):
        messages.append(response.message)
        for i in response.message.tool_calls:
            toolname = i.function.name
            result = Handler[toolname](**i.function.arguments)
            messages.append({"role":"tool","content":result})

        continue

    res = response.message.content
    messages.append({"role":"assistant","content":res})
    print(res,end="\n\n")

    
    user = input("> ")
    messages.append({
        "role":"user",
        "content": user
    })

            