#!/usr/bin/env python3
"""
AI Usage Dashboard Server
Serves the dashboard HTML and provides JSON API for usage data.

Usage:
  python3 serve.py              # Start server on port 8765
  python3 serve.py --port 9000  # Custom port
"""

import http.server
import socketserver
import json
import os
import sys
import argparse
import webbrowser
from urllib.parse import urlparse, parse_qs
from datetime import datetime

# Add parent directory to path to import the tracker
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Import functions from the main tracker
tracker_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'ai-usage-tracker.py')
import importlib.util
spec = importlib.util.spec_from_file_location("tracker", tracker_path)
tracker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tracker)


class DashboardHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        self.directory = os.path.dirname(os.path.abspath(__file__))
        super().__init__(*args, directory=self.directory, **kwargs)
    
    def do_GET(self):
        try:
            parsed = urlparse(self.path)
            
            if parsed.path == '/api/usage':
                self.handle_api_usage(parsed)
            elif parsed.path == '/' or parsed.path == '/index.html':
                self.serve_dashboard()
            else:
                super().do_GET()
        except (BrokenPipeError, ConnectionResetError):
            pass  # Client disconnected, ignore
        except Exception as e:
            print(f"[ERROR] {e}")
            try:
                if not self.headers_sent:
                    self.send_error(500, f"Internal error: {str(e)}")
            except:
                pass
    
    def log_message(self, format, *args):
        """Custom log format - suppress common errors"""
        msg = args[0] if args else ""
        if "BrokenPipeError" not in msg and "broken pipe" not in msg.lower():
            print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}")
    
    def handle_api_usage(self, parsed):
        """Handle /api/usage endpoint"""
        params = parse_qs(parsed.query)
        
        # Parse query params
        month_filter = None
        year_filter = None
        
        if 'month' in params:
            month_filter = int(params['month'][0])
        if 'year' in params:
            year_filter = int(params['year'][0])
        if 'range' in params:
            range_val = params['range'][0]
            if range_val == 'all':
                month_filter = None
                year_filter = None
            elif range_val == 'current':
                now = datetime.now()
                month_filter = now.month
                year_filter = now.year
            elif range_val == 'last30':
                month_filter = None
                year_filter = None
        
        # If no params, default to all time
        if month_filter is None and year_filter is None and 'range' not in params:
            month_filter = None
            year_filter = None
        
        # Get usage data
        claude_usage = tracker.parse_claude_sessions(month_filter, year_filter)
        codex_usage = tracker.parse_codex_sessions(month_filter, year_filter)
        clawdbot_usage = tracker.parse_clawdbot_sessions(month_filter, year_filter)
        
        # Calculate costs
        claude_costs = tracker.calculate_cost_by_model(claude_usage, "claude")
        codex_costs = tracker.calculate_cost_by_model(codex_usage, "codex")
        clawdbot_costs = tracker.calculate_cost_by_model(clawdbot_usage, "clawdbot")
        
        # Build daily aggregates
        daily_data = {}
        
        for model, dates in claude_usage.items():
            for date, usage in dates.items():
                if date not in daily_data:
                    daily_data[date] = {"claude": {"input": 0, "output": 0, "cost": 0}, 
                                        "codex": {"input": 0, "output": 0, "cost": 0},
                                        "clawdbot": {"input": 0, "output": 0, "cost": 0}}
                daily_data[date]["claude"]["input"] += usage.get("input", 0)
                daily_data[date]["claude"]["output"] += usage.get("output", 0)
                pricing = tracker.get_model_pricing(model)
                if pricing:
                    daily_data[date]["claude"]["cost"] += (usage.get("input", 0) / 1_000_000) * pricing.get("input", 0)
                    daily_data[date]["claude"]["cost"] += (usage.get("output", 0) / 1_000_000) * pricing.get("output", 0)
                    daily_data[date]["claude"]["cost"] += (usage.get("cache_creation", 0) / 1_000_000) * pricing.get("cache_write", 0)
                    daily_data[date]["claude"]["cost"] += (usage.get("cache_read", 0) / 1_000_000) * pricing.get("cache_read", 0)
        
        for model, dates in codex_usage.items():
            for date, usage in dates.items():
                if date not in daily_data:
                    daily_data[date] = {"claude": {"input": 0, "output": 0, "cost": 0}, 
                                        "codex": {"input": 0, "output": 0, "cost": 0},
                                        "clawdbot": {"input": 0, "output": 0, "cost": 0}}
                daily_data[date]["codex"]["input"] += usage.get("input", 0)
                daily_data[date]["codex"]["output"] += usage.get("output", 0)
                pricing = tracker.get_model_pricing(model)
                if pricing:
                    daily_data[date]["codex"]["cost"] += (usage.get("input", 0) / 1_000_000) * pricing.get("input", 0)
                    daily_data[date]["codex"]["cost"] += (usage.get("output", 0) / 1_000_000) * pricing.get("output", 0)
                    daily_data[date]["codex"]["cost"] += (usage.get("cached_input", 0) / 1_000_000) * pricing.get("cached_input", 0)
        
        for model, dates in clawdbot_usage.items():
            for date, usage in dates.items():
                if date not in daily_data:
                    daily_data[date] = {"claude": {"input": 0, "output": 0, "cost": 0}, 
                                        "codex": {"input": 0, "output": 0, "cost": 0},
                                        "clawdbot": {"input": 0, "output": 0, "cost": 0}}
                daily_data[date]["clawdbot"]["input"] += usage.get("input", 0)
                daily_data[date]["clawdbot"]["output"] += usage.get("output", 0)
                pricing = tracker.get_model_pricing(model)
                if pricing:
                    daily_data[date]["clawdbot"]["cost"] += (usage.get("input", 0) / 1_000_000) * pricing.get("input", 0)
                    daily_data[date]["clawdbot"]["cost"] += (usage.get("output", 0) / 1_000_000) * pricing.get("output", 0)
                    daily_data[date]["clawdbot"]["cost"] += (usage.get("cache_write", 0) / 1_000_000) * pricing.get("cache_write", 0)
                    daily_data[date]["clawdbot"]["cost"] += (usage.get("cache_read", 0) / 1_000_000) * pricing.get("cache_read", 0)
        
        # Calculate totals
        claude_total = sum(c["cost"] for c in claude_costs.values())
        codex_total = sum(c["cost"] for c in codex_costs.values())
        clawdbot_total = sum(c["cost"] for c in clawdbot_costs.values())
        
        # Calculate total tokens
        claude_tokens = {"input": 0, "output": 0, "cache_write": 0, "cache_read": 0}
        codex_tokens = {"input": 0, "output": 0, "cached_input": 0}
        clawdbot_tokens = {"input": 0, "output": 0, "cache_write": 0, "cache_read": 0}
        
        for c in claude_costs.values():
            for k, v in c["tokens"].items():
                if k in claude_tokens:
                    claude_tokens[k] += v
        
        for c in codex_costs.values():
            for k, v in c["tokens"].items():
                if k in codex_tokens:
                    codex_tokens[k] += v
        
        for c in clawdbot_costs.values():
            for k, v in c["tokens"].items():
                if k in clawdbot_tokens:
                    clawdbot_tokens[k] += v
        
        response = {
            "generated_at": datetime.now().isoformat(),
            "filter": {
                "month": month_filter,
                "year": year_filter
            },
            "summary": {
                "total_cost": round(claude_total + codex_total + clawdbot_total, 2),
                "claude_code": {
                    "cost": round(claude_total, 2),
                    "tokens": claude_tokens
                },
                "codex": {
                    "cost": round(codex_total, 2),
                    "tokens": codex_tokens
                },
                "clawdbot": {
                    "cost": round(clawdbot_total, 2),
                    "tokens": clawdbot_tokens
                }
            },
            "by_model": {
                "claude_code": {m: {"cost": round(c["cost"], 4), "tokens": c["tokens"]} 
                               for m, c in claude_costs.items()},
                "codex": {m: {"cost": round(c["cost"], 4), "tokens": c["tokens"]} 
                          for m, c in codex_costs.items()},
                "clawdbot": {m: {"cost": round(c["cost"], 4), "tokens": c["tokens"]} 
                             for m, c in clawdbot_costs.items()}
            },
            "daily": {date: {
                "claude": {"input": d["claude"]["input"], "output": d["claude"]["output"], "cost": round(d["claude"]["cost"], 4)},
                "codex": {"input": d["codex"]["input"], "output": d["codex"]["output"], "cost": round(d["codex"]["cost"], 4)},
                "clawdbot": {"input": d["clawdbot"]["input"], "output": d["clawdbot"]["output"], "cost": round(d["clawdbot"]["cost"], 4)},
                "total_cost": round(d["claude"]["cost"] + d["codex"]["cost"] + d["clawdbot"]["cost"], 4)
            } for date, d in sorted(daily_data.items())}
        }
        
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.end_headers()
        try:
            self.wfile.write(json.dumps(response, indent=2).encode())
        except (BrokenPipeError, ConnectionResetError):
            pass  # Client closed connection
    
    def serve_dashboard(self):
        """Serve the dashboard HTML"""
        html_path = os.path.join(self.directory, 'index.html')
        try:
            with open(html_path, 'rb') as f:
                content = f.read()
            self.send_response(200)
            self.send_header('Content-Type', 'text/html')
            self.end_headers()
            try:
                self.wfile.write(content)
            except (BrokenPipeError, ConnectionResetError):
                pass
        except FileNotFoundError:
            self.send_error(404, "Dashboard not found")


def main():
    parser = argparse.ArgumentParser(description="AI Usage Dashboard Server")
    parser.add_argument("--port", "-p", type=int, default=8765, help="Port to serve on")
    parser.add_argument("--no-browser", "-n", action="store_true", help="Don't open browser automatically")
    args = parser.parse_args()
    
    # Allow port reuse to avoid "Address already in use" errors
    socketserver.TCPServer.allow_reuse_address = True
    
    with socketserver.TCPServer(("", args.port), DashboardHandler) as httpd:
        url = f"http://localhost:{args.port}"
        print(f"\n🚀 AI Usage Dashboard running at {url}")
        print("   Press Ctrl+C to stop\n")
        
        if not args.no_browser:
            webbrowser.open(url)
        
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\n\n👋 Dashboard stopped")
            sys.exit(0)


if __name__ == "__main__":
    main()
