import re
import json
from collections import defaultdict

# path to your raw log file
LOG_FILE = "/Users/q.chen/Work/Research/mas-benchmark/web_agent/sonnet-logs.txt"

# Claude Opus 4.1 pricing (USD per 1K tokens on Vertex AI)
# INPUT_PRICE = 0.015
# OUTPUT_PRICE = 0.075

# Claude sonnet 4 pricing (USD per 1K tokens on Vertex AI)
INPUT_PRICE = 0.003  # $3 / 1,000,000 tokens → $0.003 per 1,000 tokens
OUTPUT_PRICE = 0.015


# Tavily pricing (default Pro plan: $1 per 1000 queries)
TAVILY_COST_PER_CALL = 0.001  # $0.001 per API call

def parse_log_for_claude(log_text):
    # Split into blocks at each "Saved Markdown"
    blocks = re.split(r"📝 Saved Markdown:", log_text)
    usages = {}

    for block in blocks:
        m_idx = re.search(r"(.*?/(\d+)_report_qid_[^ ]+\.md)", block)
        if not m_idx:
            continue

        filename = m_idx.group(1)
        idx = int(m_idx.group(2))

        # Find all usage blocks in this chunk
        matches = re.findall(r'"usage":\s*(\{.*?\})', block, re.DOTALL)
        calls = []
        for m in matches:
            try:
                usage = json.loads(m)
                calls.append(usage)
            except Exception as e:
                print(f"⚠️ Parse error in Query {idx}: {e}")

        usages[idx] = {"filename": filename, "calls": calls}

    return usages


def compute_claude_cost(inp, out):
    return (inp / 1000 * INPUT_PRICE) + (out / 1000 * OUTPUT_PRICE)


def count_tavily_calls(log_text):
    """Count Tavily API calls (1 call = 1 credit)."""
    return len(re.findall(r'Calling Tavily with query:', log_text))


if __name__ == "__main__":
    with open(LOG_FILE) as f:
        log_text = f.read()

    usages = parse_log_for_claude(log_text)

    total_in = total_out = total_cost = 0
    for idx in sorted(usages):
        entry = usages[idx]
        calls = entry["calls"]
        filename = entry["filename"]

        input_sum = sum(b.get("input_tokens", 0) for b in calls)
        output_sum = sum(b.get("output_tokens", 0) for b in calls)
        cost = compute_claude_cost(input_sum, output_sum)

        total_in += input_sum
        total_out += output_sum
        total_cost += cost

        print(f"Query {idx} ({filename}):")
        for j, b in enumerate(calls, 1):
            print(f"   Call {j}: input={b.get('input_tokens',0)}, output={b.get('output_tokens',0)}")
        print(f"   TOTAL : input={input_sum}, output={output_sum}, "
              f"total={input_sum+output_sum}, cost=${cost:.4f}\n")

    print("=" * 60)
    print(f"Total input tokens: {total_in}")
    print(f"Total output tokens: {total_out}")
    print(f"Total estimated Claude cost across {len(usages)} queries: ${total_cost:.4f}")

    # Tavily stats
    tavily_calls = count_tavily_calls(log_text)
    print("-" * 60)
    print(f"Tavily API calls: {tavily_calls}")
    print(f"Tavily credits used: {tavily_calls}")
    print(f"Estimated Tavily cost: ${tavily_calls * TAVILY_COST_PER_CALL:.4f}")