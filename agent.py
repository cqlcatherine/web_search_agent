import subprocess
import requests
import re, json
from dotenv import load_dotenv
import os
import time
from datetime import datetime
# Load environment variables from .env file
load_dotenv()

TAVILY_API_KEY = os.environ["TAVILY_API_KEY"]
# === Config ===
PROJECT_ID = "salesforce-research-internal"
LOCATION_ID = "us-east5"
MODEL_ID = "claude-opus-4-1@20250805"
# MODEL_ID = "claude-sonnet-4@20250514"
# Important: region-specific endpoint (not the global one)
ENDPOINT = (
    f"https://{LOCATION_ID}-aiplatform.googleapis.com/v1/projects/"
    f"{PROJECT_ID}/locations/{LOCATION_ID}/publishers/anthropic/models/{MODEL_ID}:rawPredict"
)

def get_token():
    """Get GCP access token for Vertex AI."""
    return subprocess.check_output(
        ["gcloud", "auth", "print-access-token"]
    ).decode("utf-8").strip()

def call_claude(messages, max_tokens=20000, retries=3, backoff=2):
    """Send a message list to Claude on Vertex AI."""
    body = {
        "anthropic_version": "vertex-2023-10-16",
        "stream": False,
        "max_tokens": max_tokens,
        "messages": messages,
    }

    for attempt in range(retries):
        try:
            resp = requests.post(
                ENDPOINT,
                headers={
                    "Authorization": f"Bearer {get_token()}",
                    "Content-Type": "application/json",
                },
                json=body,
                timeout=(10, 300)  # allow long Opus generations
            )
            print("=== REQUEST BODY ===")
            print(json.dumps(body, indent=2))
            print("=== RESPONSE ===")
            print(resp.text)

            resp.raise_for_status()

            if "opus" in MODEL_ID:
                time.sleep(12)
            return resp.json()

        except requests.exceptions.HTTPError as e:
            if resp.status_code == 429 and attempt < retries - 1:
                wait = backoff ** attempt
                print(f"{e}⚠️ Rate limited (429). Retrying in {wait}s...")
                time.sleep(wait)
                continue
            raise

        except requests.exceptions.ReadTimeout:
            if attempt < retries - 1:
                wait = 60 ** attempt
                print(f"⚠️ Read timeout. Retrying in {wait}s...")
                time.sleep(wait)
                continue
            raise

    # # Debug logs
    # print("=== REQUEST BODY ===")
    # print(json.dumps(body, indent=2))
    # print("=== RESPONSE ===")
    # print(resp.text)

    # resp.raise_for_status()

    # if "opus" in MODEL_ID:
    #     time.sleep(2)
    # return resp.json()
# def call_claude(messages, tools=None, max_tokens=1024):
#     """Send a message list to Claude on Vertex AI."""
#     body = {
#         "anthropic_version": "vertex-2023-10-16",
#         "stream": False,
#         "max_tokens": max_tokens,
#         "messages": messages,
#     }
#     if tools:
#         body["tools"] = [tools]

#     resp = requests.post(
#         ENDPOINT,
#         headers={
#             "Authorization": f"Bearer {get_token()}",
#             "Content-Type": "application/json",
#         },
#         json=body,
#     )
#     print("=== REQUEST BODY ===")
#     print(json.dumps(body, indent=2))
#     print("=== RESPONSE ===")
#     print(resp.text)
USAGE_FILE = "tavily_usage.json"

def load_usage():
    """Load usage data from file (if exists)."""
    if os.path.exists(USAGE_FILE):
        with open(USAGE_FILE, "r") as f:
            return json.load(f)
    return {"calls": 0, "history": []}

def save_usage(data):
    """Save usage data back to file."""
    with open(USAGE_FILE, "w") as f:
        json.dump(data, f, indent=2)

def tavily_search(query: str, max_results: int = 20):
    """Call Tavily API."""
        # Update usage tracking
    usage_data = load_usage()
    usage_data["calls"] += 1
    usage_data["history"].append({
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "query": query,
        "max_results": max_results,
    })
    save_usage(usage_data)


    url = "https://api.tavily.com/search"
    headers = {"Authorization": f"Bearer {TAVILY_API_KEY}"}
    payload = {"query": query, "max_results": max_results}
    print(f"Calling Tavily with query: {query}")   # Debug
    resp = requests.post(url, headers=headers, json=payload)
    print(f"Tavily response status: {resp.status_code}")  # Debug
    resp.raise_for_status()
    result = resp.json()
    print("Tavily returned:", json.dumps(result, indent=2))  # Debug
    return result

# Tavily tool schema for Claude
tavily_tool = {
    "name": "tavily_search",
    "type": "function",
    "description": "Search the web using Tavily",
    "input_schema": {
        "type": "object",
        "properties": {
            "query": {"type": "string", "description": "The web search query"}
        },
        "required": ["query"],
    },
}
def is_search_json(text: str) -> bool:
    return "{\"search\"" in text


def run_agent(user_prompt: str, max_searches: int = 10):
    print(f"Running on model {MODEL_ID}")

    system_prompt = (
        "You are an expert research analyst tasked with generating comprehensive, well-structured research reports. "
        "You are also a research assistant with access to a web search API (Tavily). "
        "When asked about recent, up-to-date, or factual information, you must always call Tavily instead of answering from memory. "
        "To call Tavily, reply only with JSON in the format: {\"search\": \"query\"}. "
        "If you already have enough information, stop calling Tavily and instead "
        "output a plain text research report with numbered citations and a reference list. "
        "Do not mix JSON and text in the same response.\n\n"
    )

    messages = [
        {"role": "user", "content": [{"type": "text", "text": system_prompt}]},
        {"role": "user", "content": [{"type": "text", "text": user_prompt}]},
    ]

    all_results = []  # collect every Tavily response

    # ---- Phase 1: iterative searching ----
    for step in range(max_searches):
        result = call_claude(messages)
        if "content" not in result:
            print("Unexpected response:", result)
            return {"full_report": None, "raw": result}

        text_blocks = [b["text"] for b in result["content"] if b["type"] == "text"]
        text_output = "\n".join(text_blocks).strip()
        print(f"\n🤖 Claude (step {step+1}):\n{text_output}\n")

        # If Claude produced a search JSON
        if is_search_json(text_output):
            search_query = None
            matches = re.findall(r"\{.*?\}", text_output, re.DOTALL)
            for m in matches:
                try:
                    obj = json.loads(m)
                    if "search" in obj:
                        search_query = obj["search"]
                        break
                except json.JSONDecodeError:
                    continue

            if not search_query:
                print("⚠️ Could not parse search JSON, stopping.")
                return {"full_report": None, "raw": result}

            print(f"🔎 Tavily query: {search_query}")
            tavily_result = tavily_search(search_query)
            all_results.append(tavily_result)

            # Feed the new results back into conversation
            messages.append({
                "role": "user",
                "content": [{"type": "text", "text": f"Search results:\n{json.dumps(tavily_result, indent=2)}"}],
            })
            continue

        # If Claude outputs text instead of JSON → don’t accept, force Phase 2
        else:
            print("🟡 Claude tried to generate a report early. Forcing Phase 2 with all accumulated results...")
            break  # exit loop into Phase 2

    # ---- Phase 2: Synthesis with ALL results ----
    print("⚠️ Reached max searches. Forcing final synthesis.")

    messages.append({
        "role": "user",
        "content": [{"type": "text", "text": f"All search results:\n{json.dumps(all_results, indent=2)}"}],
    })

    messages.append({
        "role": "user",
        "content": [{
            "type": "text",
            "text": (
                "You now have the collected search results. Do not call Tavily again. "
                "Do not return JSON. Only output a plain text research report.\n\n"
                "Now write a full report with numbered in-text citations and a reference list. "
                "Citation & Reference Rules:\n"
                "- Always insert numbered in-text citations in square brackets immediately after the relevant sentence or claim (e.g., [1], [2], [3]).\n"
                "- Always include a numbered reference list at the end of the response.\n"
                "- The numbering in the reference list must exactly match the in-text citations.\n"
                "- References must use the metadata provided in the Tavily results (title + URL)."
            )
        }]
    })

    # Retry loop for Phase 2
    for attempt in range(3):
        result = call_claude(messages)
        if "content" not in result:
            print("Unexpected Phase 2 response:", result)
            return {"full_report": None, "raw": result}

        text_blocks = [b["text"] for b in result["content"] if b["type"] == "text"]
        final_text = "\n".join(text_blocks).strip()

        if not is_search_json(final_text):
            print("\n🤖 Claude (Final Report):\n", final_text)
            return {"full_report": final_text, "raw": result}

        print(f"⚠️ Phase 2 attempt {attempt+1}: got JSON instead of report. Retrying...")
        messages.append({
            "role": "user",
            "content": [{"type": "text", "text": "STOP. Do not return JSON. Only output the final report now."}]
        })

    print("❌ Failed to get final report after retries.")
    return {"full_report": None, "raw": result}

# # =====================
# # Agent loop
# # =====================
# def run_agent(user_prompt: str):
#     # Start conversation
#     messages = [{"role": "user", "content": [{"type": "text", "text": user_prompt}]}]

#     # First Claude call
#     result = call_claude(messages, tools=tavily_tool)

#     if "predictions" not in result:
#         return result

#     content = result["predictions"][0]["content"]

#     # Look for tool_use
#     for block in content:
#         if block["type"] == "tool_use" and block["name"] == "tavily_search":
#             query = block["input"]["query"]
#             print(f"🔎 Claude requested Tavily search: {query}")
#             tavily_result = tavily_search(query)

#             # Append Tavily results as tool response
#             messages.append({
#                 "role": "tool",
#                 "name": "tavily_search",
#                 "content": str(tavily_result),
#             })

#             # Call Claude again with search results
#             result = call_claude(messages, tools=tavily_tool)

#     return result

if __name__ == "__main__":
    result = run_agent("Find 5 recent papers that improve upon GRPO for LLM reasoning")

    if "predictions" in result:
        content = result["predictions"][0]["content"]
        print("\n🤖 Claude:\n")
        for block in content:
            if block["type"] == "text":
                print(block["text"])
    else:
        print(json.dumps(result, indent=2))