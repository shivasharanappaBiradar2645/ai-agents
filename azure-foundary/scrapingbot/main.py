import os, json, csv, time, logging, requests
import datetime as dt
from urllib.parse import urlparse
from dotenv import load_dotenv
from azure.identity import DefaultAzureCredential
from azure.ai.projects import AIProjectClient
from apify_client import ApifyClient
from exa_py import Exa
from firecrawl import Firecrawl

load_dotenv()

client = AIProjectClient(endpoint=os.environ["FOUNDARY_PROJECT_ENDPOINT"],
                         credential=DefaultAzureCredential()).get_openai_client()

MODEL = "gpt-4.1-mini"
apify = ApifyClient(os.environ["APIFY_KEY"])
exa = Exa(os.environ["EXA_KEY"])
fc = Firecrawl(api_key=os.environ["FIRECRAWL_KEY"])

OUTPUT = "companies.csv"
FIELDS = ["name", "city", "website", "what_they_do", "source_url"]
BUDGET = {"maps_search": 4, "exa_search": 15, "scrape_page": 980}  
STALE_LIMIT = 10  
KEEP_FULL = 10    
MAX_STEPS=100

os.makedirs("logs", exist_ok=True)
RUN_ID = dt.datetime.now().strftime("%Y%m%d_%H%M%S")

log = logging.getLogger("agent")
log.setLevel(logging.DEBUG)
fmt = logging.Formatter("%(asctime)s %(levelname)s %(message)s", "%H:%M:%S")
fh = logging.FileHandler(f"logs/run_{RUN_ID}.log", encoding="utf-8")
fh.setLevel(logging.DEBUG); fh.setFormatter(fmt)
ch = logging.StreamHandler()
ch.setLevel(logging.INFO); ch.setFormatter(fmt)
log.addHandler(fh); log.addHandler(ch)

JSONL = open(f"logs/run_{RUN_ID}.jsonl", "a", encoding="utf-8")

def jlog(**kw):
    kw["t"] = dt.datetime.now().isoformat(timespec="seconds")
    JSONL.write(json.dumps(kw, default=str) + "\n"); JSONL.flush()

def short(x, n=300):
    s = x if isinstance(x, str) else json.dumps(x, default=str)
    return s if len(s) <= n else s[:n] + f"...[+{len(s)-n} chars]"

# ---------- helpers ----------
def domain(url):
    return urlparse(url if "//" in url else "//" + url).netloc.lower().removeprefix("www.")

def saved():
    if not os.path.exists(OUTPUT): return []
    return list(csv.DictReader(open(OUTPUT, encoding="utf-8")))

# ---------- tools ----------
def maps_search(query, max_results):
    run = apify.actor("compass/crawler-google-places").call(run_input={
        "searchStringsArray": [query], "maxCrawledPlacesPerSearch": min(max_results, 20)})
    return [{"name": i.get("title"), "city": i.get("city"), "website": i.get("website"),
             "category": i.get("categoryName")}
            for i in apify.dataset(run["defaultDatasetId"]).iterate_items()]

def exa_search(query):
    r = exa.search_and_contents(query, num_results=8, text={"max_characters": 400})
    return [{"title": x.title, "url": x.url, "snippet": x.text} for x in r.results]

def scrape_page(url):
    doc = fc.scrape(url, formats=["markdown"])
    return (doc.markdown or "")[:6000]

def save_company(name, city, website, what_they_do, source_url):
    if not website:
        return {"error": "website required"}
    d = domain(website)
    if any(domain(r["website"]) == d for r in saved() if r["website"]):
        return {"error": f"{d} already saved"}
    try:
        ok = requests.get(website if "//" in website else "https://" + website,
                          timeout=8, headers={"User-Agent": "Mozilla/5.0"}).status_code < 400
    except requests.RequestException:
        ok = False
    if not ok:
        return {"error": "website did not load, not saved"}
    new = not os.path.exists(OUTPUT)
    with open(OUTPUT, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        if new: w.writeheader()
        w.writerow(dict(name=name, city=city, website=website,
                        what_they_do=what_they_do, source_url=source_url))
    return {"ok": True, "total_saved": len(saved())}

def list_saved():
    s = saved()
    return {"count": len(s), "last_15_names": [r["name"] for r in s[-15:]]}  # CHANGED: capped

FUNCS = {"maps_search": maps_search, "exa_search": exa_search, "scrape_page": scrape_page,
         "save_company": save_company, "list_saved": list_saved}

def fn(name, desc, props):
    return {"type": "function", "name": name, "description": desc,
            "parameters": {"type": "object", "properties": props,
                           "required": list(props), "additionalProperties": False}}

S, I = {"type": "string"}, {"type": "integer"}
TOOLS = [
    fn("maps_search", "Google Maps business search. Returns names, city, website. EXPENSIVE, very few calls allowed.",
       {"query": S, "max_results": I}),
    fn("exa_search", "Semantic web search. Good for lists, directories, startup roundups.", {"query": S}),
    fn("scrape_page", "Fetch a page as markdown (truncated). Use to read a directory page or verify a company site.", {"url": S}),
    fn("save_company", "Save a verified IT/software company. Fails on duplicates or dead websites.",
       {"name": S, "city": S, "website": S, "what_they_do": S, "source_url": S}),
    fn("list_saved", "See how many companies are saved so far and the most recent names.", {}),
]

INSTRUCTIONS = """Goal: find as many real IT/software companies in Goa, India as you can and save them to the CSV.
Only software, IT services, product or app development firms. No coaching centres, hardware shops, or freelancers.
Never save a company unless you saw evidence of it on a page or search result, and always give the source_url.
Tool budgets are limited, so vary your queries: different towns, niches (web, mobile, ERP, AI, SaaS, BPO), and directory or listicle pages.
Check list_saved before searching more. When your searches stop turning up new companies, write a short summary and stop."""

def trim_history(history):
    """Replace old tool outputs with a stub, keep the last KEEP_FULL in full."""
    idx = [i for i, h in enumerate(history)
           if isinstance(h, dict) and h.get("type") == "function_call_output"]
    for i in idx[:-KEEP_FULL]:
        history[i] = {**history[i], "output": "[trimmed]"}

# ---------- main loop ----------
tool_calls = {k: 0 for k in FUNCS}
tool_errors = {k: 0 for k in FUNCS}
tokens_in = tokens_out = 0
t_start = time.time()
stale = 0
stop_reason = "step cap"
step = 0

log.info(f"run {RUN_ID} model={MODEL} budgets={BUDGET} max_steps={MAX_STEPS} stale_limit={STALE_LIMIT}")
history = [{"role": "user", "content": "Start."}]


for step in range(MAX_STEPS):
    trim_history(history)
    t0 = time.time()
    try:
        resp = client.responses.create(model=MODEL, instructions=INSTRUCTIONS,
                                       input=history, tools=TOOLS)
    except Exception as e:
        log.exception(f"[{step}] model call failed")
        stop_reason = f"model error: {e}"; break

    u = getattr(resp, "usage", None)
    ti, to = getattr(u, "input_tokens", 0) or 0, getattr(u, "output_tokens", 0) or 0
    tokens_in += ti; tokens_out += to
    log.debug(f"[{step}] model {time.time()-t0:.1f}s tokens in={ti} out={to} history_items={len(history)}")
    jlog(ev="model", step=step, secs=round(time.time()-t0, 2), tokens_in=ti, tokens_out=to)

    history.extend(resp.output)
    calls = [i for i in resp.output if i.type == "function_call"]

    if resp.output_text:
        log.debug(f"[{step}] model said: {short(resp.output_text, 500)}")

    if not calls:
        log.info(f"DONE: {resp.output_text}")
        stop_reason = "model finished"; break

    for c in calls:
        args = json.loads(c.arguments)
        log.info(f"[{step}] CALL {c.name} {short(args, 200)}")
        t1 = time.time()
        err = None
        if c.name in BUDGET and BUDGET[c.name] <= 0:
            result = {"error": "budget exhausted for this tool"}; err = "budget"
            log.warning(f"[{step}] {c.name} budget exhausted")
        else:
            if c.name in BUDGET: BUDGET[c.name] -= 1
            tool_calls[c.name] += 1
            try:
                result = FUNCS[c.name](**args)
            except Exception as e:
                result = {"error": str(e)}; err = repr(e)
                log.exception(f"[{step}] {c.name} raised")
        if isinstance(result, dict) and "error" in result and not err:
            err = result["error"]
        if err: tool_errors[c.name] += 1

        secs = time.time() - t1
        out = json.dumps(result, default=str)
        log.info(f"[{step}] RESULT {c.name} {secs:.1f}s {'ERR ' + short(str(err), 100) if err else 'ok'} | {short(out, 200)}")
        log.debug(f"[{step}] FULL RESULT {c.name}: {short(out, 3000)}")
        jlog(ev="tool", step=step, tool=c.name, args=args, secs=round(secs, 2),
             error=err, result_chars=len(out), result=short(out, 1000),
             budget_left=BUDGET.get(c.name))

        if c.name == "save_company":
            stale = 0 if isinstance(result, dict) and result.get("ok") else stale + 1
        else:
            stale += 1
        history.append({"type": "function_call_output", "call_id": c.call_id, "output": out[:8000]})

    if stale >= STALE_LIMIT:
        stop_reason = f"stale ({STALE_LIMIT} calls, no new company)"
        log.warning(f"Stopping: {stop_reason}"); break

# ---------- run summary ----------
n = len(saved())
log.info("=" * 60)
log.info(f"stop reason : {stop_reason}")
log.info(f"companies   : {n} saved")
log.info(f"time        : {time.time()-t_start:.0f}s over {step+1} steps")
log.info(f"tokens      : in={tokens_in} out={tokens_out}")
log.info(f"tool calls  : {tool_calls}")
log.info(f"tool errors : {tool_errors}")
log.info(f"budget left : {BUDGET}")
jlog(ev="summary", stop=stop_reason, saved=n, steps=step+1, tokens_in=tokens_in,
     tokens_out=tokens_out, tool_calls=tool_calls, tool_errors=tool_errors)