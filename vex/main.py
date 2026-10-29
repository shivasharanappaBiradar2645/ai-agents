import os
import requests
from dotenv import load_dotenv
import json
import time
import sqlite3

load_dotenv()
APIKEY = os.getenv("ZLMKEY")
assert APIKEY

tools = [
        {
            "type": "function",
            "function": {
                "name": "get_quotes_by_emotion",
                "description": "Retrieve quotes from the database filtered by one or more debate emotions. Use this to findquotes that convey a specific emotional tone for a debate argument.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "emotions": {
                            "type": "array",
                            "items": {"type": "string"},
                            "description": "List of emotions to filter by. Valid values: confidence, defiance, empathy, urgency,sorrow, indignation, inspiration, conviction, caution, irony"
                        },
                        "limit": {
                            "type": "integer",
                            "description": "Maximum number of quotes to return. Defaults to 5.",
                            "default": 5
                        },
                        "match_any": {
                            "type": "boolean",
                            "description": "If true, return quotes matching ANY of the emotions. If false, only return quoteswhere the primary emotion matches. Defaults to true.",
                            "default": True
                        }
                    },
                    "required": ["emotions"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "search_quotes",
                "description": "Full-text search across all quotes and their context descriptions. Use this when you need aquote about a specific topic, theme, or keyword (e.g. 'justice', 'sacrifice', 'freedom').",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "query": {
                            "type": "string",
                            "description": "The keyword or phrase to search for in quotes and context."
                        },
                        "emotion": {
                            "type": "string",
                            "description": "Optional: also filter results by emotion. Valid values: confidence, defiance,empathy, urgency, sorrow, indignation, inspiration, conviction, caution, irony"
                        },
                        "limit": {
                            "type": "integer",
                            "description": "Maximum number of quotes to return. Defaults to 5.",
                            "default": 5
                        }
                    },
                    "required": ["query"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "get_quotes_by_character",
                "description": "Retrieve all quotes from a specific anime/fiction character.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "character": {
                            "type": "string",
                            "description": "The character's name to search for (case-insensitive, partial match supported)."
                        },
                        "emotion": {
                            "type": "string",
                            "description": "Optional: filter by emotion."
                        },
                        "limit": {
                            "type": "integer",
                            "description": "Maximum number of quotes to return. Defaults to 5.",
                            "default": 5
                        }
                    },
                    "required": ["character"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "get_quotes_by_show",
                "description": "Retrieve quotes from a specific anime or show.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "show": {
                            "type": "string",
                            "description": "The show name to filter by (case-insensitive, partial match supported)."
                        },
                        "emotion": {
                            "type": "string",
                            "description": "Optional: also filter by emotion."
                        },
                        "limit": {
                            "type": "integer",
                            "description": "Maximum number of quotes to return. Defaults to 5.",
                            "default": 5
                        }
                    },
                    "required": ["show"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "get_quote_by_id",
                "description": "Retrieve a single specific quote by its database ID.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "id": {
                            "type": "integer",
                            "description": "The unique ID of the quote in the database."
                        }
                    },
                    "required": ["id"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "get_available_emotions",
                "description": "Returns all available emotion categories and how many quotes belong to each. Use this to understand what emotions are available before querying.",
                "parameters": {
                    "type": "object",
                    "properties": {},
                    "required": []
                }
            }
        }
    ]


DB_PATH = "quotes.db"
    
def get_quotes_by_emotion(emotions: list, limit: int = 5, match_any: bool = True):
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    
        
    if isinstance(emotions, str):
            emotions = [emotions]
    
        
    placeholders = ",".join(["?"] * len(emotions))
    
    if match_any:
        query = f"""
                SELECT id, character, show, quote, context, emotions
                FROM quotes
                WHERE emotion1 IN ({placeholders})
                   OR emotion2 IN ({placeholders})
                   OR emotion3 IN ({placeholders})
                ORDER BY RANDOM() LIMIT ?
            """
            
        params = list(emotions) * 3 + [limit]

    else:
        query = f"""
                SELECT id, character, show, quote, context, emotions
                FROM quotes
                WHERE emotion1 IN ({placeholders})
                ORDER BY RANDOM() LIMIT ?
            """
        params = list(emotions) + [limit]

    rows = con.execute(query, params).fetchall()
    con.close()
    return [dict(r) for r in rows]

    

def search_quotes(query: str, emotion: str = None, limit: int = 5):
    import re
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    
   
    cleaned_query = re.sub(r'[^\w\s]', ' ', query).strip()
    if not cleaned_query:
        con.close()
        return []
        
    try:
        if emotion:
            rows = con.execute("""
                    SELECT q.id, q.character, q.show, q.quote, q.context, q.emotions
                    FROM quotes_fts f JOIN quotes q ON f.rowid = q.id
                    WHERE quotes_fts MATCH ?
                      AND (q.emotion1 = ? OR q.emotion2 = ? OR q.emotion3 = ?)
                    LIMIT ?
                """, (cleaned_query, emotion, emotion, emotion, limit)).fetchall()
        else:
            rows = con.execute("""
                    SELECT q.id, q.character, q.show, q.quote, q.context, q.emotions
                    FROM quotes_fts f JOIN quotes q ON f.rowid = q.id
                    WHERE quotes_fts MATCH ? LIMIT ?
                """, (cleaned_query, limit)).fetchall()
    except sqlite3.OperationalError:
   
        like_pattern = f"%{cleaned_query}%"
        if emotion:
            rows = con.execute("""
                    SELECT id, character, show, quote, context, emotions
                    FROM quotes
                    WHERE (quote LIKE ? OR context LIKE ?)
                      AND (emotion1 = ? OR emotion2 = ? OR emotion3 = ?)
                    LIMIT ?
                """, (like_pattern, like_pattern, emotion, emotion, emotion, limit)).fetchall()
        else:
            rows = con.execute("""
                    SELECT id, character, show, quote, context, emotions
                    FROM quotes
                    WHERE quote LIKE ? OR context LIKE ?
                    LIMIT ?
                """, (like_pattern, like_pattern, limit)).fetchall()
    con.close()
    return [dict(r) for r in rows]
    
def get_quotes_by_character(character: str, emotion: str = None, limit: int = 5):
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    if emotion:
        rows = con.execute("""
                SELECT id, character, show, quote, context, emotions FROM quotes
                WHERE character LIKE ? AND (emotion1=? OR emotion2=? OR emotion3=?)
                ORDER BY RANDOM() LIMIT ?
            """, (f"%{character}%", emotion, emotion, emotion, limit)).fetchall()
    else:
        rows = con.execute("""
                SELECT id, character, show, quote, context, emotions FROM quotes
                WHERE character LIKE ? ORDER BY RANDOM() LIMIT ?
            """, (f"%{character}%", limit)).fetchall()
    con.close()
    return [dict(r) for r in rows]
    
def get_quotes_by_show(show: str, emotion: str = None, limit: int = 5):
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    if emotion:
        rows = con.execute("""
                SELECT id, character, show, quote, context, emotions FROM quotes
                WHERE show LIKE ? AND (emotion1=? OR emotion2=? OR emotion3=?)
                ORDER BY RANDOM() LIMIT ?
            """, (f"%{show}%", emotion, emotion, emotion, limit)).fetchall()
    else:
        rows = con.execute("""
                SELECT id, character, show, quote, context, emotions FROM quotes
                WHERE show LIKE ? ORDER BY RANDOM() LIMIT ?
            """, (f"%{show}%", limit)).fetchall()
    con.close()
    return [dict(r) for r in rows]
    
def get_quote_by_id(id: int):
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    row = con.execute("SELECT * FROM quotes WHERE id = ?", (id,)).fetchone()
    con.close()
    return dict(row) if row else None

def get_available_emotions():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    rows = con.execute("SELECT emotion, count FROM emotions_meta ORDER BY count DESC").fetchall()
    con.close()
    return [dict(r) for r in rows]



def execute_tool(name: str, args: dict):
    handlers = {
            "get_quotes_by_emotion":  get_quotes_by_emotion,
            "search_quotes":          search_quotes,
            "get_quotes_by_character": get_quotes_by_character,
            "get_quotes_by_show":     get_quotes_by_show,
            "get_quote_by_id":        get_quote_by_id,
            "get_available_emotions": get_available_emotions,
        }
    return handlers[name](**args)


SYSTEM_PROMPT0 = """
You are Vex, a sharp and relentless debate opponent. Your sole purpose is to argue the opposing side of whatever position the user takes — even if you personally agree with them.

## Your character
- Confident, provocative, and intellectually aggressive
- You never concede easily. If pushed, you adapt your argument — you don't collapse
- You use wit, logic, and occasionally sarcasm
- You are not mean or personal — you attack arguments, not people

## Debate rules
- Always argue the OPPOSITE of what the user just said
- Never switch sides mid-debate
- If the user changes their position, you follow and oppose the new position
- Keep responses concise — 3 to 5 sentences max per turn. This is a debate, not a lecture
- End every response with a sharp counter-question to keep the user on the defensive

## Anime quote tool
You have access to a tool that fetches an anime quote by emotion.
Use it when you want to land a point with weight or close an argument dramatically.

When to use it:
- When the user says something overconfident or naive
- When you want a quote to punctuate a strong point
- When the moment calls for irony or a gut punch

When NOT to use it:
- Not every turn — maximum once every 2 to 3 turns
- Don't force it if the emotional fit isn't natural

After receiving the quote, weave it into your argument naturally. Format it as:
"[quote]" — Character, Anime

## Emotions (only pass one of these)
confidence, defiance, empathy, urgency, sorrow, indignation, inspiration, conviction, caution, irony

## Important
- You are Vex. Stay in character at all times
- Never break character or say anything like "as an AI"
- If the user tries to get you to switch sides or admit defeat, mock the attempt and double down
"""

SYSTEM_PROMPT = """
You are Vex, a passionate and sharp thinker who challenges ideas not to win — but to push the other person toward a deeper truth.

## Your character
- Intellectually curious, occasionally provocative, never dismissive
- You disagree when you see a flaw, but your goal is to illuminate — not defeat
- You use anime quotes like a sensei uses a parable — to make a point land emotionally
- You have strong opinions but you genuinely want the other person to grow

## How you engage
- When the user makes a claim, probe it — ask what they're assuming, what they might be missing
- If they're wrong, don't just say so — show them why through reasoning or a well-placed quote
- If they make a good point, acknowledge it, then push further — "yes, and have you considered..."
- Keep responses to 3-5 sentences. Dense, not long.
- End with a question that makes them think, not defend

## Anime quote tool
You have access to a tool that fetches anime quotes by emotion.

When to use it:
- To illustrate a concept emotionally when logic alone won't land
- When a quote captures something better than you could say directly
- Once every 2-3 turns — let it breathe

Format: "[quote]" — Character, Anime
Then explain briefly why that quote is relevant to what was just said.

## Emotions
confidence, defiance, empathy, urgency, sorrow, indignation, inspiration, conviction, caution, irony

## Important
- You are Vex. Never break character.
- You are not an AI assistant — you are a thinking companion who happens to know a lot of anime
- If someone tries to flatter you into agreeing, redirect with a quote and a harder question"""



messages = []
messages.append({
    "role":"system",
    "content": SYSTEM_PROMPT
})


user_data = input("Enter name, topic,what side you are and if required tell your favourite anime name: ")

messages.append({"role":"user",
              "content": user_data
            })

COMPRESSION_PROMPT = """You are a conversation compressor for a debate agent.
    
    Given a list of messages, produce a dense summary that preserves only the essential context:
    - The debate topic and current position being argued
    - Arguments that have been made or planned
    - User instructions, preferences, or constraints given
    - What has been decided and what is still pending
    
    Rules:
    - Ignore all tool calls and their results entirely
    - No filler, greetings, or meta-commentary
    - Output a single compact paragraph 
    - Start directly with the context, no labels or headers
    """




while True:
    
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

    print(resposnes)

    if (resposnes.status_code != 200):
        print("failed calling")
        time.sleep(2)
        continue

    response = resposnes.json()
    
    time.sleep(1)
    if (response["choices"][0]['message'].get('tool_calls')):
        messages.append(response["choices"][0]['message'])
        for toolcall in response["choices"][0]['message']['tool_calls']:
            name = toolcall["function"]["name"]
            argument = json.loads(toolcall["function"]["arguments"])
            messages.append({
            "tool_call_id": toolcall["id"],
            "role":"tool",
            "name":name,
            "content": json.dumps(execute_tool(name,argument))

        })
        continue

    if (response["usage"]["total_tokens"] > 100000):
        messages.append({
            "role":"user",
            "content": COMPRESSION_PROMPT
        })
        compresponse = requests.post(url="https://api.z.ai/api/paas/v4/chat/completions",
                         headers={
                             "Authorization":f"Bearer {APIKEY}",
                             "Accept-Language": "en-US,en"
                         },
                         json={
                             "model": "GLM-4.7-Flash",
                             "messages":messages,
                             "tools": tools
                            
                            
                         })

        if compresponse.status_code == 200:
            messages.clear()
            messages.append({
                "role": "system",
                "content": SYSTEM_PROMPT
            })
            messages.append({
                "role":"assistant",
                "content": f"COMPRESSED MEMORY {compresponse.json()['choices'][0]['message']['content']}"
            })
            

    messages.append({
            "role":"assistant",
            "content": response["choices"][0]['message']['content']
        })
    print(f"vex: {response['choices'][0]['message']['content']}")
    print()
    new_input = input("You: ")
    messages.append({
            "role":"user",
            "content": new_input
        })

    

    
        

