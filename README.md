# Multi-Agent AI Crew (CrewAI)

A small, beginner-friendly demo of a **multi-agent AI system** built with
[CrewAI](https://docs.crewai.com). Multiple specialized AI agents collaborate,
one after another, to complete a task you type into the terminal.

The system is **generic** — it accepts any kind of task (writing, research,
planning, explanations, etc.) and divides it among the agents automatically.

## How it works

```
Your input (terminal)
        │
        ▼
┌─────────────────────────┐
│  Agent 1  Planner       │  breaks the request into clear steps
└────────────┬────────────┘
             │ plan
             ▼
┌─────────────────────────┐
│  Agent 2  Specialist    │  does the actual work (research / write / compute)
└────────────┬────────────┘
             │ draft
             ▼
┌─────────────────────────┐
│  Agent 3  Reviewer      │  checks, corrects and improves the draft
└────────────┬────────────┘
             │ reviewed work
             ▼
┌─────────────────────────┐
│  Agent 4  Coordinator   │  combines everything into one final answer
└────────────┬────────────┘
             │
             ▼
      FINAL RESULT
```

All four tasks run in **sequential order** (`Process.sequential`). Each task
declares the outputs it needs via `context=[...]`, so CrewAI automatically
passes the previous agents' outputs to the next agent as context.

## Project structure

| File              | Purpose                                             |
| ----------------- | --------------------------------------------------- |
| `main.py`         | Terminal entry point — asks for your task, runs the crew, prints the result |
| `agents.py`       | Defines the 4 specialized agents                    |
| `tasks.py`        | Defines the 4 tasks and how outputs flow between agents |
| `crew.py`         | Assembles the `Crew` with `Process.sequential`      |
| `llm.py`          | Builds the LLM from environment variables           |
| `requirements.txt`| Python dependencies                                  |
| `.env.example`    | Template for your API keys (copy to `.env`)         |

## Setup

1. Install Python **3.10 – 3.13**.

2. Create a virtual environment and install dependencies:

   ```bash
   python -m venv .venv
   # Windows:
   .venv\Scripts\activate
   # macOS / Linux:
   source .venv/bin/activate

   pip install -r requirements.txt
   ```

3. Add your API key:

   ```bash
   cp .env.example .env
   ```

   Then edit `.env` and set `OPENAI_API_KEY`.

   **Option B – Groq (free tier, no payment required):**

   ```dotenv
   GROQ_API_KEY=gsk_...
   LLM_MODEL=llama-3.3-70b-versatile
   ```

   If `GROQ_API_KEY` is set (and `OPENAI_API_KEY` is not), the app
   automatically uses Groq's OpenAI-compatible endpoint.

   You can change the model at any time via `LLM_MODEL` in `.env` —
   no code changes needed.

## Run

```bash
python main.py
```

Example:

```
What would you like the agents to do? Explain the pros and cons of
electric cars vs petrol cars and recommend one for a daily commuter.
```

Each agent logs its progress as it works, and the final combined answer is
printed at the end.

Try different requests to see the agents adapt:

- "Write a 5-day workout plan for a beginner"
- "Summarize the key risks of investing in cryptocurrency"
- "Plan a trip to Japan for 7 days with a $2000 budget"

## How the agents communicate

- The crew runs `Process.sequential`, so tasks execute one at a time in the
  order: plan → work → review → final report.
- In `tasks.py`, tasks 2–4 list `context=[...]` pointing at the tasks whose
  outputs they need. CrewAI injects those outputs into each agent's prompt,
  which is exactly how the plan, draft and review travel down the pipeline.
- The user's original request is passed to the crew via
  `crew.kickoff(inputs={"user_request": ...})` and referenced in task
  descriptions as `{user_request}`.

## Notes

- API keys are never hardcoded — everything is read from `.env`
  (loaded by `python-dotenv`).
- No frontend, no database — just a terminal demo of agent collaboration.
- Costs are tiny: a typical run uses only a few thousand tokens with
  `gpt-4o-mini` (or is free with Groq).