# GitHubDriven

## Overview
GitHubDriven is an automated portfolio manager and technical documentation generator. Leveraging Google Gemini and Groq, it scans your GitHub repositories to automatically generate professional READMEs, update descriptions (About), standardize repository names, and rank your projects based on technical complexity.

## Tech Stack
- **Languages**: Python 3.10+
- **APIs**: GitHub REST API (PyGithub), Google GenAI SDK, Groq SDK
- **Environment**: `python-dotenv` for credential management
- **Execution**: Native Python scripts for CLI automation

## Architecture & Features
1. **Dual-Mode Processing**: 
   - *Deep Scan (`generate_about.py`)*: Parses the entire codebase, truncates large files to avoid API token limits, and writes complete Markdown documentation.
   - *Audit Mode (`audit_portfolio.py`)*: Lightweight scan (README/About only) to rank repositories, evaluate visibility (Public/Private), and standardize names to PascalCase.
2. **Dynamic LLM Engine**: Automatically fetches the latest `gemini-3` model from Google's API during startup.
3. **Fail-Safe Fallback**: Implements a circuit breaker that bypasses Google's API during 503 Outages and seamlessly routes the payload to Groq (Llama 3.3 70B).
4. **Automated Version Control**: Interacts directly with the GitHub API to update repository metadata and commit README files without manual git operations.

## Quick Setup

```bash
# Clone the repo
git clone [https://github.com/joaosens/GitHubDriven.git](https://github.com/joaosens/GitHubDriven.git)
cd GitHubDriven

# Create a virtual environment
python -m venv .venv 
source .venv/bin/activate  # On Windows use: .venv\Scripts\activate

# Install dependencies
pip install PyGithub google-genai groq python-dotenv

# Set environment variables
# Create a .env file and add your tokens:
# GITHUB_TOKEN=ghp_...
# GEMINI_API_KEY=AIzaSy...
# GROQ_API_KEY=gsk_...

# Run the documentation generator
python generate_about.py

# Run the portfolio auditor & ranker
python audit_portfolio.py
```

License
MIT License
