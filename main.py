import os
import sys

from crewai import Process
from dotenv import load_dotenv

from agents import create_agents
from crew import build_crew
from llm import get_llm
from tasks import create_tasks


def ask_user_for_task() -> str:
    print("=" * 60)
    print("MULTI-AGENT AI CREW (CrewAI)")
    print("=" * 60)
    request = input("\nWhat would you like the agents to do? ").strip()
    if not request:
        print("No input provided. Exiting.")
        sys.exit(1)
    return request


def main() -> None:
    load_dotenv()

    if not os.getenv("OPENAI_API_KEY") and not os.getenv("GROQ_API_KEY"):
        print(
            "No API key found.\n"
            "Copy .env.example to .env and set OPENAI_API_KEY "
            "(or GROQ_API_KEY for the Groq option), then run again."
        )
        sys.exit(1)

    user_request = ask_user_for_task()

    llm = get_llm()
    agents = create_agents(llm)
    tasks = create_tasks(agents, user_request)
    crew = build_crew(agents, tasks)

    print(f"\nCrew running: {len(agents)} agents, {Process.sequential} process.\n")

    result = crew.kickoff(inputs={"user_request": user_request})

    raw = result.raw if hasattr(result, "raw") else str(result)

    print("\n" + "=" * 60)
    print("FINAL RESULT")
    print("=" * 60)
    print(raw.strip())


if __name__ == "__main__":
    main()