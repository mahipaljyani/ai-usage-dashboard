#!/usr/bin/env python3
"""
AI Usage Tracker - Unified token usage tracking for Claude Code and Codex CLI

Reads local session files from:
- Claude Code: ~/.claude/projects/*/*.jsonl
- Codex CLI: ~/.codex/sessions/**/*.jsonl

Usage:
  python3 ai-usage-tracker.py              # Show current month
  python3 ai-usage-tracker.py --month 1    # Show January
  python3 ai-usage-tracker.py --all        # Show all time
  python3 ai-usage-tracker.py --daily      # Show daily breakdown
  python3 ai-usage-tracker.py --json       # Output as JSON
"""

import json
import os
import glob
import argparse
from datetime import datetime
from collections import defaultdict

# ============================================================================
# PRICING (per 1M tokens) - Updated January 2026
# ============================================================================

PRICING = {
    # Claude Models (from anthropic.com/pricing)
    "claude-opus-4-5-20251101": {
        "input": 5.0, "output": 25.0, 
        "cache_write": 6.25, "cache_read": 0.50
    },
    "claude-opus-4-5": {
        "input": 5.0, "output": 25.0,
        "cache_write": 6.25, "cache_read": 0.50
    },
    "claude-sonnet-4-5-20250929": {
        "input": 3.0, "output": 15.0,
        "cache_write": 3.75, "cache_read": 0.30
    },
    "claude-sonnet-4-5": {
        "input": 3.0, "output": 15.0,
        "cache_write": 3.75, "cache_read": 0.30
    },
    "claude-haiku-4-5-20251001": {
        "input": 1.0, "output": 5.0,
        "cache_write": 1.25, "cache_read": 0.10
    },
    "claude-haiku-4-5": {
        "input": 1.0, "output": 5.0,
        "cache_write": 1.25, "cache_read": 0.10
    },
    # Legacy Claude
    "claude-opus-4-1": {
        "input": 15.0, "output": 75.0,
        "cache_write": 18.75, "cache_read": 1.50
    },
    "claude-sonnet-4": {
        "input": 3.0, "output": 15.0,
        "cache_write": 3.75, "cache_read": 0.30
    },
    "haiku": {
        "input": 0.25, "output": 1.25,
        "cache_write": 0.30, "cache_read": 0.03
    },
    "sonnet": {
        "input": 3.0, "output": 15.0,
        "cache_write": 3.75, "cache_read": 0.30
    },
    
    # Z.AI GLM Models (estimated from public info - ~70% cheaper than Claude)
    # Z.AI uses yuan pricing: GLM-4 ~0.1 CNY/1K tokens ≈ $0.014/1K
    "glm-4.7": {
        "input": 0.50, "output": 2.0,
        "cache_write": 0.60, "cache_read": 0.05
    },
    "glm-4.6": {
        "input": 0.40, "output": 1.60,
        "cache_write": 0.50, "cache_read": 0.04
    },
    "glm-4.5-air": {
        "input": 0.15, "output": 0.60,
        "cache_write": 0.18, "cache_read": 0.015
    },
    "glm-4": {
        "input": 0.40, "output": 1.60,
        "cache_write": 0.50, "cache_read": 0.04
    },
    
    # OpenAI Models (from openai.com/api/pricing)
    "gpt-5.2-codex": {
        "input": 1.75, "output": 14.0,
        "cached_input": 0.175
    },
    "gpt-5.2": {
        "input": 1.75, "output": 14.0,
        "cached_input": 0.175
    },
    "gpt-5.2-pro": {
        "input": 21.0, "output": 168.0,
        "cached_input": 21.0  # No caching
    },
    "gpt-5-mini": {
        "input": 0.25, "output": 2.0,
        "cached_input": 0.025
    },
    "gpt-4.1": {
        "input": 3.0, "output": 12.0,
        "cached_input": 0.75
    },
    "gpt-4.1-mini": {
        "input": 0.80, "output": 3.20,
        "cached_input": 0.20
    },
    "gpt-4o": {
        "input": 2.50, "output": 10.0,
        "cached_input": 0.625
    },
    "gpt-4o-mini": {
        "input": 0.15, "output": 0.60,
        "cached_input": 0.075
    },
}

# Default fallbacks
DEFAULT_CLAUDE_PRICING = PRICING["claude-sonnet-4-5"]
DEFAULT_CODEX_PRICING = PRICING["gpt-5.2-codex"]


def get_model_pricing(model_name):
    """Get pricing for a specific model, with fallbacks."""
    if not model_name or model_name == "<synthetic>":
        return None
    
    # Direct match
    if model_name in PRICING:
        return PRICING[model_name]
    
    # Partial match
    model_lower = model_name.lower()
    for key in PRICING:
        if key.lower() in model_lower or model_lower in key.lower():
            return PRICING[key]
    
    # Fallbacks based on model family
    if "opus" in model_lower:
        return PRICING.get("claude-opus-4-5-20251101", DEFAULT_CLAUDE_PRICING)
    if "sonnet" in model_lower:
        return PRICING.get("claude-sonnet-4-5-20250929", DEFAULT_CLAUDE_PRICING)
    if "haiku" in model_lower:
        return PRICING.get("claude-haiku-4-5-20251001", DEFAULT_CLAUDE_PRICING)
    if "glm" in model_lower:
        return PRICING.get("glm-4.6", PRICING["glm-4.6"])
    if "gpt" in model_lower:
        return DEFAULT_CODEX_PRICING
    
    return None


def parse_claude_sessions(month_filter=None, year_filter=None):
    """Parse Claude Code session files for token usage."""
    claude_dir = os.path.expanduser("~/.claude")
    project_dirs = glob.glob(os.path.join(claude_dir, "projects", "*"))
    
    # Track usage by model and date
    usage_by_model = defaultdict(lambda: defaultdict(lambda: {
        "input": 0, "output": 0, 
        "cache_creation": 0, "cache_read": 0,
        "messages": 0
    }))
    
    for project_dir in project_dirs:
        jsonl_files = glob.glob(os.path.join(project_dir, "*.jsonl"))
        for jsonl_file in jsonl_files:
            try:
                with open(jsonl_file, 'r') as f:
                    for line in f:
                        try:
                            data = json.loads(line)
                            if data.get("type") == "assistant" and "message" in data:
                                msg = data["message"]
                                if "usage" in msg and "timestamp" in data:
                                    ts = data["timestamp"][:10]  # YYYY-MM-DD
                                    model = msg.get("model", "unknown")
                                    
                                    # Filter by month/year if specified
                                    if month_filter or year_filter:
                                        date = datetime.strptime(ts, "%Y-%m-%d")
                                        if year_filter and date.year != year_filter:
                                            continue
                                        if month_filter and date.month != month_filter:
                                            continue
                                    
                                    u = msg["usage"]
                                    usage_by_model[model][ts]["input"] += u.get("input_tokens", 0)
                                    usage_by_model[model][ts]["output"] += u.get("output_tokens", 0)
                                    usage_by_model[model][ts]["cache_creation"] += u.get("cache_creation_input_tokens", 0)
                                    usage_by_model[model][ts]["cache_read"] += u.get("cache_read_input_tokens", 0)
                                    usage_by_model[model][ts]["messages"] += 1
                        except json.JSONDecodeError:
                            continue
            except Exception:
                continue
    
    return dict(usage_by_model)


def parse_clawdbot_sessions(month_filter=None, year_filter=None):
    """Parse Clawdbot session files for token usage."""
    clawdbot_dir = os.path.expanduser("~/.clawdbot/agents")
    
    # Track usage by model and date
    usage_by_model = defaultdict(lambda: defaultdict(lambda: {
        "input": 0, "output": 0, 
        "cache_write": 0, "cache_read": 0,
        "messages": 0
    }))
    
    # Find all session files
    for agent_dir in glob.glob(os.path.join(clawdbot_dir, "*", "sessions")):
        jsonl_files = glob.glob(os.path.join(agent_dir, "*.jsonl"))
        for jsonl_file in jsonl_files:
            try:
                with open(jsonl_file, 'r') as f:
                    current_model = "unknown"
                    for line in f:
                        try:
                            data = json.loads(line)
                            
                            # Track model changes
                            if data.get("type") == "model_change":
                                current_model = data.get("modelId", "unknown")
                            
                            # Get usage from assistant messages
                            if data.get("type") == "message":
                                msg = data.get("message", {})
                                if msg.get("role") == "assistant" and "usage" in msg:
                                    ts = data.get("timestamp", "")[:10]
                                    model = msg.get("model", current_model)
                                    
                                    if not ts:
                                        continue
                                    
                                    # Filter by month/year if specified
                                    if month_filter or year_filter:
                                        try:
                                            date = datetime.strptime(ts, "%Y-%m-%d")
                                            if year_filter and date.year != year_filter:
                                                continue
                                            if month_filter and date.month != month_filter:
                                                continue
                                        except:
                                            continue
                                    
                                    u = msg["usage"]
                                    usage_by_model[model][ts]["input"] += u.get("input", 0)
                                    usage_by_model[model][ts]["output"] += u.get("output", 0)
                                    usage_by_model[model][ts]["cache_write"] += u.get("cacheWrite", 0)
                                    usage_by_model[model][ts]["cache_read"] += u.get("cacheRead", 0)
                                    usage_by_model[model][ts]["messages"] += 1
                        except json.JSONDecodeError:
                            continue
            except Exception:
                continue
    
    return dict(usage_by_model)


def parse_codex_sessions(month_filter=None, year_filter=None):
    """Parse Codex CLI session files for token usage."""
    codex_dir = os.path.expanduser("~/.codex/sessions")
    jsonl_files = glob.glob(os.path.join(codex_dir, "**", "*.jsonl"), recursive=True)
    
    # Track usage by model and date
    usage_by_model = defaultdict(lambda: defaultdict(lambda: {
        "input": 0, "output": 0, 
        "cached_input": 0, "reasoning_output": 0,
        "messages": 0
    }))
    
    # Track current model per session
    session_models = {}
    
    for jsonl_file in jsonl_files:
        session_id = os.path.basename(jsonl_file)
        current_model = "gpt-5.2-codex"  # default
        
        try:
            with open(jsonl_file, 'r') as f:
                for line in f:
                    try:
                        data = json.loads(line)
                        
                        # Get model from turn_context
                        if data.get("type") == "turn_context":
                            payload = data.get("payload", {})
                            if "model" in payload:
                                current_model = payload["model"]
                        
                        if data.get("type") == "event_msg":
                            payload = data.get("payload", {})
                            if payload.get("type") == "token_count":
                                info = payload.get("info")
                                if not info:
                                    continue
                                    
                                total_usage = info.get("total_token_usage", {})
                                ts = data.get("timestamp", "")[:10]
                                
                                if not ts or not total_usage:
                                    continue
                                
                                # Filter by month/year if specified
                                if month_filter or year_filter:
                                    try:
                                        date = datetime.strptime(ts, "%Y-%m-%d")
                                        if year_filter and date.year != year_filter:
                                            continue
                                        if month_filter and date.month != month_filter:
                                            continue
                                    except:
                                        continue
                                
                                # Use last_token_usage for incremental tracking
                                last_usage = info.get("last_token_usage", {})
                                if last_usage:
                                    usage_by_model[current_model][ts]["input"] += last_usage.get("input_tokens", 0)
                                    usage_by_model[current_model][ts]["output"] += last_usage.get("output_tokens", 0)
                                    usage_by_model[current_model][ts]["cached_input"] += last_usage.get("cached_input_tokens", 0)
                                    usage_by_model[current_model][ts]["reasoning_output"] += last_usage.get("reasoning_output_tokens", 0)
                                    usage_by_model[current_model][ts]["messages"] += 1
                    except json.JSONDecodeError:
                        continue
        except Exception:
            continue
    
    return dict(usage_by_model)


def calculate_cost_by_model(usage_by_model, tool_type):
    """Calculate costs per model."""
    costs = {}
    
    for model, dates in usage_by_model.items():
        pricing = get_model_pricing(model)
        if not pricing:
            continue
            
        model_cost = 0
        total_tokens = {"input": 0, "output": 0, "cache_creation": 0, "cache_read": 0, "cached_input": 0}
        
        for date, usage in dates.items():
            if tool_type == "claude":
                model_cost += (usage.get("input", 0) / 1_000_000) * pricing.get("input", 0)
                model_cost += (usage.get("output", 0) / 1_000_000) * pricing.get("output", 0)
                model_cost += (usage.get("cache_creation", 0) / 1_000_000) * pricing.get("cache_write", 0)
                model_cost += (usage.get("cache_read", 0) / 1_000_000) * pricing.get("cache_read", 0)
                total_tokens["input"] += usage.get("input", 0)
                total_tokens["output"] += usage.get("output", 0)
                total_tokens["cache_creation"] += usage.get("cache_creation", 0)
                total_tokens["cache_read"] += usage.get("cache_read", 0)
            elif tool_type == "clawdbot":
                model_cost += (usage.get("input", 0) / 1_000_000) * pricing.get("input", 0)
                model_cost += (usage.get("output", 0) / 1_000_000) * pricing.get("output", 0)
                model_cost += (usage.get("cache_write", 0) / 1_000_000) * pricing.get("cache_write", 0)
                model_cost += (usage.get("cache_read", 0) / 1_000_000) * pricing.get("cache_read", 0)
                total_tokens["input"] += usage.get("input", 0)
                total_tokens["output"] += usage.get("output", 0)
                total_tokens["cache_creation"] += usage.get("cache_write", 0)
                total_tokens["cache_read"] += usage.get("cache_read", 0)
            else:  # codex
                model_cost += (usage.get("input", 0) / 1_000_000) * pricing.get("input", 0)
                model_cost += (usage.get("output", 0) / 1_000_000) * pricing.get("output", 0)
                model_cost += (usage.get("cached_input", 0) / 1_000_000) * pricing.get("cached_input", 0)
                total_tokens["input"] += usage.get("input", 0)
                total_tokens["output"] += usage.get("output", 0)
                total_tokens["cached_input"] += usage.get("cached_input", 0)
        
        costs[model] = {
            "cost": model_cost,
            "tokens": total_tokens,
            "pricing": pricing
        }
    
    return costs


def format_number(n):
    """Format large numbers with commas."""
    return f"{n:,}"


def print_report(claude_usage_by_model, codex_usage_by_model, clawdbot_usage_by_model, show_daily=False, as_json=False):
    """Print the usage report with per-model breakdown."""
    
    # Calculate costs
    claude_costs = calculate_cost_by_model(claude_usage_by_model, "claude")
    codex_costs = calculate_cost_by_model(codex_usage_by_model, "codex")
    clawdbot_costs = calculate_cost_by_model(clawdbot_usage_by_model, "clawdbot")
    
    # Aggregate daily usage
    claude_daily = defaultdict(lambda: {"input": 0, "output": 0})
    codex_daily = defaultdict(lambda: {"input": 0, "output": 0})
    clawdbot_daily = defaultdict(lambda: {"input": 0, "output": 0})
    
    for model, dates in claude_usage_by_model.items():
        for date, usage in dates.items():
            claude_daily[date]["input"] += usage.get("input", 0)
            claude_daily[date]["output"] += usage.get("output", 0)
    
    for model, dates in codex_usage_by_model.items():
        for date, usage in dates.items():
            codex_daily[date]["input"] += usage.get("input", 0)
            codex_daily[date]["output"] += usage.get("output", 0)
    
    for model, dates in clawdbot_usage_by_model.items():
        for date, usage in dates.items():
            clawdbot_daily[date]["input"] += usage.get("input", 0)
            clawdbot_daily[date]["output"] += usage.get("output", 0)
    
    # Calculate totals
    claude_total_cost = sum(c["cost"] for c in claude_costs.values())
    codex_total_cost = sum(c["cost"] for c in codex_costs.values())
    clawdbot_total_cost = sum(c["cost"] for c in clawdbot_costs.values())
    
    if as_json:
        result = {
            "claude_code": {
                "models": {m: {"cost_usd": round(c["cost"], 2), "tokens": c["tokens"]} 
                          for m, c in claude_costs.items()},
                "total_cost_usd": round(claude_total_cost, 2),
            },
            "codex": {
                "models": {m: {"cost_usd": round(c["cost"], 2), "tokens": c["tokens"]} 
                          for m, c in codex_costs.items()},
                "total_cost_usd": round(codex_total_cost, 2),
            },
            "clawdbot": {
                "models": {m: {"cost_usd": round(c["cost"], 2), "tokens": c["tokens"]} 
                          for m, c in clawdbot_costs.items()},
                "total_cost_usd": round(clawdbot_total_cost, 2),
            },
            "combined_total_usd": round(claude_total_cost + codex_total_cost + clawdbot_total_cost, 2)
        }
        print(json.dumps(result, indent=2, default=str))
        return
    
    # Print formatted report
    print("=" * 75)
    print("          AI USAGE TRACKER - Per-Model Cost Breakdown")
    print("=" * 75)
    
    # Claude Code Section
    print("\n┌─────────────────────────────────────────────────────────────────────────┐")
    print("│  CLAUDE CODE                                                            │")
    print("├─────────────────────────────────────────────────────────────────────────┤")
    
    if claude_costs:
        # Sort by cost descending
        sorted_claude = sorted(claude_costs.items(), key=lambda x: x[1]["cost"], reverse=True)
        for model, data in sorted_claude:
            cost = data["cost"]
            tokens = data["tokens"]
            pricing = data["pricing"]
            total_input = tokens["input"] + tokens.get("cache_creation", 0) + tokens.get("cache_read", 0)
            print(f"│  {model:<35} ${cost:>10.2f}              │")
            print(f"│    Input: {format_number(tokens['input']):>15} @ ${pricing.get('input', 0):.2f}/M          │")
            print(f"│    Output: {format_number(tokens['output']):>14} @ ${pricing.get('output', 0):.2f}/M         │")
            if tokens.get("cache_creation", 0) > 0:
                print(f"│    Cache write: {format_number(tokens['cache_creation']):>9} @ ${pricing.get('cache_write', 0):.2f}/M         │")
            if tokens.get("cache_read", 0) > 0:
                print(f"│    Cache read: {format_number(tokens['cache_read']):>10} @ ${pricing.get('cache_read', 0):.2f}/M          │")
            print("│  ─────────────────────────────────────────────────────────────────────│")
    else:
        print("│  No Claude Code usage found                                             │")
    
    print(f"│  SUBTOTAL:                                      ${claude_total_cost:>10.2f}              │")
    print("└─────────────────────────────────────────────────────────────────────────┘")
    
    # Codex Section
    print("\n┌─────────────────────────────────────────────────────────────────────────┐")
    print("│  CODEX CLI                                                              │")
    print("├─────────────────────────────────────────────────────────────────────────┤")
    
    if codex_costs:
        sorted_codex = sorted(codex_costs.items(), key=lambda x: x[1]["cost"], reverse=True)
        for model, data in sorted_codex:
            cost = data["cost"]
            tokens = data["tokens"]
            pricing = data["pricing"]
            print(f"│  {model:<35} ${cost:>10.2f}              │")
            print(f"│    Input: {format_number(tokens['input']):>15} @ ${pricing.get('input', 0):.2f}/M          │")
            print(f"│    Output: {format_number(tokens['output']):>14} @ ${pricing.get('output', 0):.2f}/M         │")
            if tokens.get("cached_input", 0) > 0:
                print(f"│    Cached: {format_number(tokens['cached_input']):>14} @ ${pricing.get('cached_input', 0):.3f}/M        │")
            print("│  ─────────────────────────────────────────────────────────────────────│")
    else:
        print("│  No Codex usage found                                                   │")
    
    print(f"│  SUBTOTAL:                                      ${codex_total_cost:>10.2f}              │")
    print("└─────────────────────────────────────────────────────────────────────────┘")
    
    # Clawdbot Section
    print("\n┌─────────────────────────────────────────────────────────────────────────┐")
    print("│  CLAWDBOT (Jarvis)                                                      │")
    print("├─────────────────────────────────────────────────────────────────────────┤")
    
    if clawdbot_costs:
        sorted_clawdbot = sorted(clawdbot_costs.items(), key=lambda x: x[1]["cost"], reverse=True)
        for model, data in sorted_clawdbot:
            cost = data["cost"]
            tokens = data["tokens"]
            pricing = data["pricing"]
            print(f"│  {model:<35} ${cost:>10.2f}              │")
            print(f"│    Input: {format_number(tokens['input']):>15} @ ${pricing.get('input', 0):.2f}/M          │")
            print(f"│    Output: {format_number(tokens['output']):>14} @ ${pricing.get('output', 0):.2f}/M         │")
            if tokens.get("cache_creation", 0) > 0:
                print(f"│    Cache write: {format_number(tokens['cache_creation']):>9} @ ${pricing.get('cache_write', 0):.2f}/M         │")
            if tokens.get("cache_read", 0) > 0:
                print(f"│    Cache read: {format_number(tokens['cache_read']):>10} @ ${pricing.get('cache_read', 0):.2f}/M          │")
            print("│  ─────────────────────────────────────────────────────────────────────│")
    else:
        print("│  No Clawdbot usage found                                                │")
    
    print(f"│  SUBTOTAL:                                      ${clawdbot_total_cost:>10.2f}              │")
    print("└─────────────────────────────────────────────────────────────────────────┘")
    
    # Combined Total
    total_cost = claude_total_cost + codex_total_cost + clawdbot_total_cost
    print("\n╔═════════════════════════════════════════════════════════════════════════╗")
    print(f"║  COMBINED TOTAL:                                ${total_cost:>10.2f}              ║")
    print("╚═════════════════════════════════════════════════════════════════════════╝")
    
    # Daily breakdown if requested
    if show_daily:
        all_dates = sorted(set(list(claude_daily.keys()) + list(codex_daily.keys()) + list(clawdbot_daily.keys())), reverse=True)
        
        if all_dates:
            print("\n" + "=" * 90)
            print("                                 DAILY BREAKDOWN")
            print("=" * 90)
            print(f"{'Date':<12} {'Claude Code':>18} {'Codex':>18} {'Clawdbot':>18} {'Combined':>18}")
            print("-" * 90)
            
            for date in all_dates[:14]:  # Show last 14 days
                c = claude_daily.get(date, {"input": 0, "output": 0})
                x = codex_daily.get(date, {"input": 0, "output": 0})
                j = clawdbot_daily.get(date, {"input": 0, "output": 0})
                c_total = c.get("input", 0) + c.get("output", 0)
                x_total = x.get("input", 0) + x.get("output", 0)
                j_total = j.get("input", 0) + j.get("output", 0)
                print(f"{date:<12} {format_number(c_total):>18} {format_number(x_total):>18} {format_number(j_total):>18} {format_number(c_total + x_total + j_total):>18}")
    
    print("\n💡 Pricing sources:")
    print("   • Claude: anthropic.com/pricing (Jan 2026)")
    print("   • Codex/GPT: openai.com/api/pricing (Jan 2026)")
    print("   • GLM (Z.AI): Estimated ~70% cheaper than Claude equivalents")
    print("\n⚠️  If using Tembo proxy, actual costs may vary based on their pricing.")


def main():
    parser = argparse.ArgumentParser(description="Track AI token usage for Claude Code and Codex")
    parser.add_argument("--month", "-m", type=int, help="Filter by month (1-12)")
    parser.add_argument("--year", "-y", type=int, help="Filter by year (e.g., 2026)")
    parser.add_argument("--all", "-a", action="store_true", help="Show all time usage")
    parser.add_argument("--daily", "-d", action="store_true", help="Show daily breakdown")
    parser.add_argument("--json", "-j", action="store_true", help="Output as JSON")
    
    args = parser.parse_args()
    
    # Default to current month if not specified
    if args.all:
        month_filter = None
        year_filter = None
    elif args.month or args.year:
        month_filter = args.month
        year_filter = args.year or datetime.now().year
    else:
        # Default: current month
        now = datetime.now()
        month_filter = now.month
        year_filter = now.year
    
    if not args.json:
        if month_filter and year_filter:
            month_name = datetime(year_filter, month_filter, 1).strftime("%B %Y")
            print(f"\n📊 Fetching usage data for {month_name}...")
        elif args.all:
            print("\n📊 Fetching all-time usage data...")
    
    claude_usage = parse_claude_sessions(month_filter, year_filter)
    codex_usage = parse_codex_sessions(month_filter, year_filter)
    clawdbot_usage = parse_clawdbot_sessions(month_filter, year_filter)
    
    print_report(claude_usage, codex_usage, clawdbot_usage, show_daily=args.daily, as_json=args.json)


if __name__ == "__main__":
    main()
