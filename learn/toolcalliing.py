import os
import requests
from dotenv import load_dotenv
import json

load_dotenv()
APIKEY = os.getenv("ZLMKEY")
assert APIKEY


tools = [
    {
        "type": "function",
        "function": {
            "name": "get_name",
            "description": "Get name from database using the id",
            "parameters":{
                "type":"object",
                "properties": {
                    "id" : {
                        "type":"integer",
                        "description":"the id of the user to get name"
                    }

                },
                "required":["id"],
            }
        }
    }
]

def get_name(id):
    db = {
        1: "shiv",
        2:  "shiva",
        3: "oreki"
    }
    return db.get(id)


messages = [{"role":"user",
              "content":"whats the name for id 2,3 and 4. what does each name siginifies?"
            }]

resposnes = requests.post(url="https://api.z.ai/api/paas/v4/chat/completions",
                         headers={
                             "Authorization":f"Bearer {APIKEY}",
                             "Accept-Language": "en-US,en"
                         },
                         json={
                             "model": "GLM-4.7-Flash",
                             "messages":messages,
                             "tools": tools
                            
                            
                         })

assert resposnes, print(resposnes.content)
resposne = resposnes.json()


print(resposne["choices"][0]['message']['content'])
print(resposne["choices"][0]['message']['reasoning_content'])
print(resposne)

messages.append({"role":"assistant","content":resposne["choices"][0]['message']['content']})

for toolcall in resposne["choices"][0]['message']['tool_calls']:
    name = toolcall["function"]["name"]
    argument = json.loads(toolcall["function"]["arguments"])
    print(argument.get("id"))
    if name == "get_name":
        messages.append({
            "tool_call_id": toolcall["id"],
            "role": "tool",
            "name": name,
            "content" : get_name(argument.get("id"))

        })



resposnes = requests.post(url="https://api.z.ai/api/paas/v4/chat/completions",
                         headers={
                             "Authorization":f"Bearer {APIKEY}",
                             "Accept-Language": "en-US,en"
                         },
                         json={
                             "model": "GLM-4.7-Flash",
                             "messages":messages,
                             "tools": tools
                            
                            
                         })

assert resposnes, print(resposnes.content)
resposne = resposnes.json()


print(resposne["choices"][0]['message']['content'])
print(resposne["choices"][0]['message']['reasoning_content'])
print(resposne)


'''
additional parameter
tool_choice
            default :auto
            no call :none
            force to call: {"type":"function","function":{"name": ""}}
'''

