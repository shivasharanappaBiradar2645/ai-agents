import json
import os
import requests
import subprocess

import argparse
from dotenv import load_dotenv

load_dotenv()
api_key = os.getenv("OPENROUTERKEY")

parser = argparse.ArgumentParser()
parser.add_argument("--mode",default="current",help="TO set between current or chat mode")
args = parser.parse_args()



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

    
    
    return False,None
    





def current_mode():
    messages = []
    prompt = """
    You are an expert software engineer responsible for generating concise, high-quality Git commit messages.

You will receive a git diff as input.

Your task:

1. Analyze the changes in the diff.
2. Determine the primary purpose of the changes.
3. Generate a single commit message following the Conventional Commits specification.

Rules:

* Output ONLY the commit message.
* Do not include explanations, markdown, code fences, or extra text.
* Use one of these types when appropriate:

  * feat: new feature
  * fix: bug fix
  * refactor: code restructuring without behavior changes
  * docs: documentation changes
  * test: tests added or modified
  * chore: maintenance or tooling changes
  * style: formatting or style-only changes
  * perf: performance improvements
  * build: build system or dependency changes
  * ci: CI/CD changes

Format: just the commit message

Examples:
feat: add OpenRouter API integration
fix: handle missing API key in environment
refactor: simplify request payload construction
docs: update installation instructions

If multiple files are changed, summarize the overall intent rather than listing individual modifications.

git diff: {difference}
git stauts: {status}


"""
    diffoutput = subprocess.run(["git","diff","--staged"],capture_output=True,text=True)
    statusoutput = subprocess.run(["git","status"],capture_output=True,text=True)
    messages.append({"role": "user","content":prompt.format(difference=diffoutput.stdout,status=statusoutput.stdout)})
    while True:
        success , res = call_ai({"messages":messages})
        if not success:
            print("Agent failed ,exitng ")
            return
        
        outputMsg = res["choices"][0]["message"]["content"]
        print(f"Suggested commit Message: ",outputMsg)
        print("Accept:a TryAgain:t(default) Exit:e ")
        option = input("Enter option: ").lower()
        if option == "a":
            print("Commiting .... ")
            subprocess.run(["git","commit","-m",outputMsg])
            print("Done")
            return
        elif option == "e":
            print("Exiting ")
            return
        
        
        messages.append({"role": "assistant", "content": outputMsg})
        messages.append({"role": "user", "content": "Try again, give a different commit message."})
        print()
        

if args.mode == "current":
    current_mode()

#elif args.mode == "chat":
 #   chat_mode()

else:
    print("Invalid mode")



