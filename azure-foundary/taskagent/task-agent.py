import os, json
from dotenv import load_dotenv
from azure.identity import DefaultAzureCredential
from azure.ai.projects import AIProjectClient

load_dotenv()

Fclient = AIProjectClient(endpoint=os.environ["FOUNDARY_PROJECT_ENDPOINT"],
                         credential=DefaultAzureCredential(),)

client = Fclient.get_openai_client()

MODEL = "gpt-4.1-mini"
DB = "tasks.json"


def load():
    return json.load(open(DB)) if os.path.exists(DB) else []

def save(tasks):
    json.dump(tasks, open(DB, "w"), indent=2)

def add_task(title, due=None):
    tasks = load()
    t = {"id": len(tasks) + 1, "title": title, "due": due, "done": False}
    tasks.append(t); save(tasks)
    return t

def list_tasks(include_done=False):
    return [t for t in load() if include_done or not t["done"]]

def complete_task(id):
    tasks = load()
    for t in tasks:
        if t["id"] == id:
            t["done"] = True; save(tasks); return t
    return {"error": f"no task with id {id}"}

FUNCS = {"add_task": add_task, "list_tasks": list_tasks, "complete_task": complete_task}

TOOLS = [
    {"type": "function", "name": "add_task",
     "description": "Add a new task to the user's list.",
     "parameters": {"type": "object",
        "properties": {"title": {"type": "string"},
                       "due": {"type": ["string", "null"], "description": "Due date, YYYY-MM-DD, if the user gave one"}},
        "required": ["title", "due"], "additionalProperties": False}},
    {"type": "function", "name": "list_tasks",
     "description": "List tasks. Pending only unless include_done is true.",
     "parameters": {"type": "object",
        "properties": {"include_done": {"type": "boolean"}},
        "required": ["include_done"], "additionalProperties": False}},
    {"type": "function", "name": "complete_task",
     "description": "Mark a task done by its numeric id. List tasks first if you don't know the id.",
     "parameters": {"type": "object",
        "properties": {"id": {"type": "integer"}},
        "required": ["id"], "additionalProperties": False}},
]

INSTRUCTIONS = "You are a terse task manager. Use the tools for every change or lookup. Never invent task ids."

history = []

def turn(user_text):
    history.append({"role": "user", "content": user_text})
    while True:
        resp = client.responses.create(
            model=MODEL, instructions=INSTRUCTIONS, input=history, tools=TOOLS)
        history.extend(resp.output)               
        calls = [i for i in resp.output if i.type == "function_call"]
        if not calls:
            return resp.output_text               
        for c in calls:
            result = FUNCS[c.name](**json.loads(c.arguments))
            history.append({"type": "function_call_output",
                            "call_id": c.call_id,
                            "output": json.dumps(result)})

while True:
    q = input("> ")
    if q in ("quit", "exit"): break
    print("bot>", turn(q))