import json
import os
import requests
from dotenv import load_dotenv

load_dotenv()
api_key = os.getenv("OPENROUTERKEY")


def call_ai(data,model="openrouter/free"):
    rdata = dict()
    rdata["model"] = model
    rdata.update(data)
    response = requests.post(
        url="https://openrouter.ai/api/v1/chat/completions",
        headers={
            "Authorization": f"Bearer {api_key}",
        },
        
        data=json.dumps(rdata)
    )
    

    if response.status_code == 200:
        return True,response.json()

    
    print(response.status_code)    
    return False,None
    

message = list()
message.append({"role":"system","content":"You are a system assitant asnwer as one"})

while True:
    ins = input("> " )
    message.append({"role":"user","content":ins})
    success, response = call_ai({"messages":message},model="google/gemma-4-31b-it:free")
    if success:
        output = response["choices"][0]["message"]["content"]
        if output == None:
            print(response)
        print(output,end="\n\n")
        message.append({"role":"assitant","content":output})

