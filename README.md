# 🤖 AI Usage Dashboard

A beautiful, interactive dashboard to track your AI token usage and costs across **Claude Code**, **Codex CLI**, and **Clawdbot**.

![Dashboard Preview](https://img.shields.io/badge/Python-3.8+-blue.svg)
![License](https://img.shields.io/badge/License-MIT-green.svg)

Built with ❤️ by [Mahipal](https://www.linkedin.com/in/mahipal) • Salesforce Developer • AI Enthusiast

---

## ✨ Features

- 📊 **Real-time cost tracking** across multiple AI tools
- 🎨 **Beautiful dark/light mode** toggle
- 📈 **Interactive charts** (daily trends, cost distribution, model breakdown)
- 💰 **Dual currency display** (USD + INR)
- 🌍 **Multiple date filters** (All Time, This Month, Last 30 Days)
- 🎯 **Per-model cost breakdown** with token details
- 📱 **Fully responsive** design
- ⚡ **Fast loading** with fun facts animation
- 🇮🇳 **INR conversion** at current exchange rates

---

## 🚀 Quick Start

### Prerequisites

- Python 3.8 or higher
- macOS, Linux, or Windows with WSL

### Installation

1. **Clone or download** this folder to your Documents:
   ```bash
   # The folder should be at: ~/Documents/ai-usage-dashboard
   ```

2. **Make scripts executable** (macOS/Linux):
   ```bash
   cd ~/Documents/ai-usage-dashboard
   chmod +x serve.py
   ```

3. **Add alias** to your shell (pick your OS below)

---

## 🔧 Setup Aliases

### macOS (zsh)

Add to `~/.zshrc`:
```bash
# AI Usage Dashboard
alias ai-usage='python3 ~/Documents/ai-usage-dashboard/ai-usage-tracker.py'
alias ai-dashboard='python3 ~/Documents/ai-usage-dashboard/serve.py'
```

Then reload:
```bash
source ~/.zshrc
```

### macOS (bash)

Add to `~/.bash_profile`:
```bash
# AI Usage Dashboard
alias ai-usage='python3 ~/Documents/ai-usage-dashboard/ai-usage-tracker.py'
alias ai-dashboard='python3 ~/Documents/ai-usage-dashboard/serve.py'
```

Then reload:
```bash
source ~/.bash_profile
```

### Windows (PowerShell)

Add to your PowerShell profile:
```powershell
# Edit profile
notepad $PROFILE

# Add these lines:
function ai-usage { python3 C:\Users\YourUsername\Documents\ai-usage-dashboard\ai-usage-tracker.py $args }
function ai-dashboard { python3 C:\Users\YourUsername\Documents\ai-usage-dashboard\serve.py $args }
```

Replace `YourUsername` with your actual Windows username.

---

## 📖 Usage

### View CLI Usage Report

```bash
ai-usage                 # Show current month
ai-usage --all           # Show all time
ai-usage --daily         # Show daily breakdown
ai-usage --json          # Output as JSON
```

### Launch Dashboard

```bash
ai-dashboard             # Starts server at http://localhost:8765
ai-dashboard --port 9000 # Custom port
```

The dashboard will **auto-open** in your browser!

---

## 📂 What's Tracked

| Tool | Session Location |
|------|------------------|
| **Claude Code** | `~/.claude/projects/*/*.jsonl` |
| **Codex CLI** | `~/.codex/sessions/**/*.jsonl` |
| **Clawdbot** | `~/.clawdbot/agents/*/sessions/*.jsonl` |

---

## 🎨 Dashboard Features

### Top Cards
- Total spend across all tools
- Individual tool breakdowns (Claude Code, Codex, Clawdbot)
- **USD + INR** display side-by-side
- Token counts

### Charts
- **Daily Cost Trend** - Line chart showing usage over time
- **Cost Distribution** - Donut chart by tool
- **Cost by Model** - Bar chart showing per-model costs

### Tables
- **Model Breakdown** - Detailed cost and token data per model
- **Daily Breakdown** - Day-by-day usage table

---

## 🌐 Currency Conversion

Default USD to INR rate: **91.65**

To change the rate, edit `index.html` and search for:
```javascript
const INR_RATE = 91.65;
```

---

## 🛠️ Troubleshooting

### Port already in use

```bash
# Kill existing server
pkill -f "serve.py"

# Or use a different port
ai-dashboard --port 9000
```

### No data showing

- Make sure you've actually used the AI tools
- Check that session files exist at the locations listed above
- Try `ai-usage --all` to see if there's any historical data

### Charts not displaying

- Make sure you have an internet connection (Chart.js loads from CDN)
- Try refreshing the page
- Check browser console for errors

---

## 📝 File Structure

```
ai-usage-dashboard/
├── serve.py                 # Dashboard server
├── ai-usage-tracker.py      # CLI usage tracker
├── index.html               # Dashboard frontend
└── README.md                # This file
```

---

## 🎯 Customization

### Change default port

Edit `serve.py` and modify:
```python
parser.add_argument("--port", "-p", type=int, default=8765)
```

### Change colors

Edit `index.html` and modify the CSS variables:
```css
:root {
    --color-claude: #d97757;
    --color-codex: #4ade80;
    --color-clawdbot: #60a5fa;
}
```

---

## 🤝 Contributing

Feel free to fork, modify, and use this dashboard for your own AI tracking needs!

---

## 📄 License

MIT License - Free to use and modify

---

## 👨‍💻 Author

**Built by Mahipal**

- 🏢 Salesforce Developer
- 🤖 AI Enthusiast
- 💡 Building tools that make AI usage transparent

*Need Salesforce wizardry? Let's connect!*

---

## 🌟 Star this project if you find it useful!

Made with way too much AI usage 💸☕
