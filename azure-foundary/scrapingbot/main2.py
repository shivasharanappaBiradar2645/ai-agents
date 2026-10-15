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
DONE_FILE = "done_calls.json"
FIELDS = ["name", "city", "website", "what_they_do", "source_url"]

MAX_STEPS = 2000      # safety cap only
STALE_LIMIT = 40      # calls with no new company before stopping; set None to run until credits die
KEEP_FULL = 10        # older tool outputs get trimmed
RESET_EVERY = 40      # rebuild context from CSV + done calls every N steps
COSTLY = {"maps_search", "exa_search", "scrape_page"}

# ---------- logging ----------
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

# ---------- done-call memory (persists across runs) ----------
def call_key(name, args):
    return name + ":" + json.dumps(args, sort_keys=True).lower()

DONE = dict.fromkeys(json.load(open(DONE_FILE)) if os.path.exists(DONE_FILE) else [])

def remember(key):
    DONE[key] = None
    json.dump(list(DONE), open(DONE_FILE, "w"))

# ---------- quota handling ----------
DEAD = set()   # tools that ran out of credits

class ModelQuota(Exception): pass

QUOTA_WORDS = ("credit", "quota", "insufficient", "payment required",
               "usage limit", "limit exceeded", "plan limit")

def is_quota_error(e):
    code = getattr(e, "status_code", None) or getattr(getattr(e, "response", None), "status_code", None)
    msg = str(e).lower()
    return code == 402 or any(w in msg for w in QUOTA_WORDS)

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
    return {"count": len(s), "last_15_names": [r["name"] for r in s[-15:]]}

FUNCS = {"maps_search": maps_search, "exa_search": exa_search, "scrape_page": scrape_page,
         "save_company": save_company, "list_saved": list_saved}

def fn(name, desc, props):
    return {"type": "function", "name": name, "description": desc,
            "parameters": {"type": "object", "properties": props,
                           "required": list(props), "additionalProperties": False}}

S, I = {"type": "string"}, {"type": "integer"}
TOOLS = [
    fn("maps_search", "Google Maps business search. Returns names, city, website. Costs credits, so make each query count.",
       {"query": S, "max_results": I}),
    fn("exa_search", "Semantic web search. Good for lists, directories, startup roundups.", {"query": S}),
    fn("scrape_page", "Fetch a page as markdown (truncated). Use to read a directory page or verify a company site.", {"url": S}),
    fn("save_company", "Save a verified IT/software company. Fails on duplicates or dead websites.",
       {"name": S, "city": S, "website": S, "what_they_do": S, "source_url": S}),
    fn("list_saved", "See how many companies are saved so far and the most recent names.", {}),
]

def live_tools():
    return [t for t in TOOLS if t["name"] not in DEAD]

INSTRUCTIONS = """Goal: find as many real IT/software companies in Goa, India as you can and save them to the CSV.
Only software, IT services, product or app development firms. No coaching centres, hardware shops, or freelancers.
Never save a company unless you saw evidence of it on a page or search result, and always give the source_url.
Every search and scrape costs credits and exact repeats are rejected, so vary your angles: different towns, niches (web, mobile, ERP, AI, SaaS, BPO, fintech, healthtech), directory and listicle pages, company-site 'about' and 'clients' pages.
Check list_saved before searching more. When your searches stop turning up new companies, write a short summary and stop."""

# ---------- context management ----------
def trim_history(history):
    idx = [i for i, h in enumerate(history)
           if isinstance(h, dict) and h.get("type") == "function_call_output"]
    for i in idx[:-KEEP_FULL]:
        history[i] = {**history[i], "output": "[trimmed]"}

def fresh_history():
    s = saved()
    qs = [k for k in DONE if k.startswith(("maps_search", "exa_search"))][-40:]
    if not s and not qs:
        return [{"role": "user", "content": "Start."}]
    names = ", ".join(r["name"] for r in s[-40:]) or "none"
    return [{"role": "user", "content":
             f"Continuing a run. {len(s)} companies saved so far. Most recent: {names}.\n"
             f"Searches already done (don't repeat): {qs}\n"
             f"Keep going with new angles."}]

def call_model(history):
    for attempt in range(4):
        try:
            return client.responses.create(model=MODEL, instructions=INSTRUCTIONS,
                                           input=history, tools=live_tools())
        except Exception as e:
            if is_quota_error(e):
                raise ModelQuota(str(e))
            code = getattr(e, "status_code", None)
            if code in (429, 500, 502, 503, 504) and attempt < 3:
                wait = 5 * 2 ** attempt
                log.warning(f"model error {code}, retrying in {wait}s")
                time.sleep(wait); continue
            raise

# ---------- main loop ----------
tool_calls = {k: 0 for k in FUNCS}
tool_errors = {k: 0 for k in FUNCS}
tokens_in = tokens_out = 0
t_start = time.time()
stale = 0
stop_reason = "step cap"
step = 0

log.info(f"run {RUN_ID} model={MODEL} max_steps={MAX_STEPS} stale_limit={STALE_LIMIT} "
         f"already_done={len(DONE)} already_saved={len(saved())}")
history = fresh_history()

try:
    for step in range(MAX_STEPS):
        if step and step % RESET_EVERY == 0:
            history = fresh_history()
            log.info(f"[{step}] context reset")
        trim_history(history)

        t0 = time.time()
        try:
            resp = call_model(history)
        except ModelQuota as e:
            stop_reason = f"model quota exhausted: {short(str(e), 200)}"
            log.error(stop_reason); break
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
            key = call_key(c.name, args)

            if c.name in DEAD:
                result = {"error": "this tool is out of credits and unavailable"}; err = "dead"
            elif c.name in COSTLY and key in DONE:
                result = {"error": "exact repeat of an earlier call, not run. Try a different query or URL."}
                err = "duplicate"
            else:
                tool_calls[c.name] += 1
                try:
                    result = FUNCS[c.name](**args)
                    if c.name in COSTLY: remember(key)
                except Exception as e:
                    if is_quota_error(e):
                        DEAD.add(c.name)
                        log.error(f"[{step}] {c.name} OUT OF CREDITS: {short(str(e), 300)}")
                        result = {"error": "out of credits, tool disabled for the rest of the run"}
                    else:
                        log.exception(f"[{step}] {c.name} raised")
                        result = {"error": str(e)}
                    err = repr(e)

            if isinstance(result, dict) and "error" in result and not err:
                err = result["error"]
            if err: tool_errors[c.name] += 1

            secs = time.time() - t1
            out = json.dumps(result, default=str)
            log.info(f"[{step}] RESULT {c.name} {secs:.1f}s {'ERR ' + short(str(err), 100) if err else 'ok'} | {short(out, 200)}")
            log.debug(f"[{step}] FULL RESULT {c.name}: {short(out, 3000)}")
            jlog(ev="tool", step=step, tool=c.name, args=args, secs=round(secs, 2),
                 error=err, result_chars=len(out), result=short(out, 1000))

            if c.name == "save_company":
                stale = 0 if isinstance(result, dict) and result.get("ok") else stale + 1
            else:
                stale += 1
            history.append({"type": "function_call_output", "call_id": c.call_id, "output": out[:8000]})

        if COSTLY <= DEAD:
            stop_reason = "all discovery tools out of credits"
            log.warning(stop_reason); break
        if STALE_LIMIT and stale >= STALE_LIMIT:
            stop_reason = f"stale ({STALE_LIMIT} calls, no new company)"
            log.warning(f"Stopping: {stop_reason}"); break

except KeyboardInterrupt:
    stop_reason = "interrupted (Ctrl+C)"
    log.warning(stop_reason)

# ---------- run summary ----------
n = len(saved())
log.info("=" * 60)
log.info(f"stop reason : {stop_reason}")
log.info(f"companies   : {n} saved")
log.info(f"time        : {time.time()-t_start:.0f}s over {step+1} steps")
log.info(f"tokens      : in={tokens_in} out={tokens_out}")
log.info(f"tool calls  : {tool_calls}")
log.info(f"tool errors : {tool_errors}")
log.info(f"dead tools  : {sorted(DEAD) or 'none'}")
jlog(ev="summary", stop=stop_reason, saved=n, steps=step+1, tokens_in=tokens_in,
     tokens_out=tokens_out, tool_calls=tool_calls, tool_errors=tool_errors, dead=sorted(DEAD))