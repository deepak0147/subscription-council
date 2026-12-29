# Subscription Council

Ask one question and get answers from **Claude, ChatGPT and Gemini** at the same time, using the subscriptions you already have. No API keys needed.

The models then review each other without knowing who wrote what, and one of them turns the best parts into a final answer.

![A question answered by the council, with each model's response time and plan usage in the side panel](docs/screenshot.png)

*The usage figures in this screenshot are examples.*

## Features

- **One final answer**, with every model's own answer and review one click away
- **Response times**, showing who was fastest and how far behind the others were
- **Plan usage** for each subscription, and when each limit resets
- **Your choice of models**, including which ones take part and who writes the final answer
- **Web search** for questions about current events
- **Follow-up questions** and a history saved only on your computer
- **Demo mode**, to try the interface without any accounts

## How it works

1. **Answer:** each model answers on its own and can search the web.
2. **Review:** each model ranks the other answers, which are labelled only "Response A", "Response B" and so on. With three models, nobody ranks their own.
3. **Final answer:** the model you pick as chair combines the answers and reviews into one.

If a model fails, the others carry on. If the chair fails, another member takes over.

The app never asks for your passwords, cookies or tokens. It runs each company's official command-line tool, and that tool handles its own sign-in.

## Quick start

You need:

- macOS or Linux (tested on macOS)
- Python 3.10 or newer
- Node.js 20.19+ or 22.12+

Download or clone this repository, open a terminal in its folder, and try the demo:

```bash
./start.sh --demo
```

Open <http://localhost:5180>. The first start takes a little longer because it installs what the app needs. Press Ctrl+C to stop.

### Connect your accounts

Install and sign in to the tools you want to use. One is enough to start, but reviews need at least two.

| Model | Account | Install | Sign in |
| --- | --- | --- | --- |
| Claude | Paid Claude plan | `curl -fsSL https://claude.ai/install.sh \| bash` | `claude auth login` |
| ChatGPT | ChatGPT plan | `npm install -g @openai/codex` | `codex login` |
| Gemini | Personal Google account | `curl -fsSL https://antigravity.google/cli/install.sh \| bash` | `agy login` |

Then start the app without demo mode:

```bash
./start.sh
```

## Settings

Choose models and the chair in the side panel. These optional environment variables cover the rest:

| Variable | Purpose | Default |
| --- | --- | --- |
| `COUNCIL_CLAUDE_MODEL` | Claude model used for "Default model" | Chosen by the tool |
| `COUNCIL_CHATGPT_MODEL` | ChatGPT model used for "Default model" | Chosen by the tool |
| `COUNCIL_GEMINI_MODEL` | Gemini model used for "Default model" | Chosen by the tool |
| `COUNCIL_TIMEOUT` | Seconds to wait for each model call | `240` |
| `COUNCIL_DATA_DIR` | Where conversations are saved | `data/conversations` |

For example: `COUNCIL_TIMEOUT=120 ./start.sh`

## Before you use it

- **Personal use only.** Run it on your own computer with your own accounts. Don't host it for other people or share accounts.
- **Check the terms.** Each provider has its own rules about using a subscription from scripts, and they can change: [Anthropic](https://code.claude.com/docs/en/legal-and-compliance), [OpenAI](https://learn.chatgpt.com/docs/auth), [Google](https://antigravity.google/docs/faq).
- **It uses your plan limits.** One question to three models makes seven model calls.
- **Your question goes to every model you tick.** The models also see each other's answers.
- **Conversations are saved unencrypted** in `data/`, which git ignores.
- **These are coding tools.** The app runs them in an empty temporary folder with restrictions. Claude can only search and read the web. The ChatGPT and Gemini tools are sandboxed, but may still be able to read files on your computer.
- **Models make mistakes.** Agreement between them is not proof, so check anything important.

## Troubleshooting

| Problem | What to do |
| --- | --- |
| `command not found` after installing a tool | Open a new terminal window and try again. |
| A model shows as not connected | Run its sign-in command, then press **Check again** in the side panel. |
| Address or port already in use | Another copy is probably running. Stop it with Ctrl+C. The app uses ports 5180 and 8010. |
| Answers are slow | Pick a smaller model, or untick the slowest one. |
| "Usage isn't available" | The app couldn't read that tool's usage, often because the tool changed. Questions still work. |

## Architecture

```mermaid
flowchart LR
    UI[React website] -->|/api| API[main.py]
    API --> Council[council.py]
    API --> Store[storage.py]
    Store --> Files[(JSON files)]
    Council --> P[providers/]
    P --> Claude[claude]
    P --> Codex[codex]
    P --> Agy[agy]
```

| Part | Responsibility | Pattern |
| --- | --- | --- |
| `backend/providers/base.py` | The interface every model implements | Strategy |
| `backend/providers/cli.py` | Shared steps for running a command-line tool | Template Method |
| `backend/providers/registry.py` | Creates the list of models | Factory |
| `backend/council.py` | The three steps, with no web or command-line code | Service |
| `backend/storage.py` | Saves and loads conversations | Repository |
| `backend/main.py` | Web API and live updates | |
| `frontend/src/` | The website | |

**To add a model,** write one class in `backend/providers/` and list it in `registry.py`.

The server listens only on your own computer and doesn't accept requests from other websites.

## Development

Run `./start.sh --demo` once to install everything, then:

```bash
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m pytest
npm --prefix frontend run lint
```

The tests use fake command-line tools, so they need no accounts and don't touch your plan limits.

## Credits

Inspired by [karpathy/llm-council](https://github.com/karpathy/llm-council), which introduced the idea of an LLM council with anonymous peer review and runs it through OpenRouter.

This is an independent project, not affiliated with Anthropic, OpenAI or Google.
