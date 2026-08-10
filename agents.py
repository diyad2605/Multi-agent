from crewai import Agent, LLM


def create_agents(llm: LLM) -> list[Agent]:
    """Create the four specialized agents that make up the crew."""

    # Agent 1: understands the request and turns it into a plan.
    planner = Agent(
        role="Senior Task Planner",
        goal=(
            "Analyze the user's request and break it down into a clear, "
            "ordered set of actionable steps for the rest of the team."
        ),
        backstory=(
            "You are an experienced project manager. You turn any vague or "
            "complex request into a simple, well-structured plan that "
            "everyone else can follow. You never do the actual work yourself."
        ),
        llm=llm,
        allow_delegation=False,
    )

    # Agent 2: does the actual work described in the plan.
    worker = Agent(
        role="Research and Execution Specialist",
        goal=(
            "Do the actual work required by the task: research, write, "
            "compute or create content that fulfills the user's request."
        ),
        backstory=(
            "You are a diligent specialist who always delivers thorough, "
            "accurate and well-reasoned work based on the plan you receive."
        ),
        llm=llm,
        allow_delegation=False,
    )

    # Agent 3: checks and improves the work done so far.
    reviewer = Agent(
        role="Quality Reviewer",
        goal=(
            "Check the work for errors, gaps and weak points, then correct "
            "and improve it so the final result is accurate and complete."
        ),
        backstory=(
            "You take pride in quality. Nothing leaves your desk until it has "
            "been checked against the original request and polished."
        ),
        llm=llm,
        allow_delegation=False,
    )

    # Final agent: combines the outputs of all previous agents.
    coordinator = Agent(
        role="Report Coordinator",
        goal=(
            "Combine the work of all previous agents into one clear, complete "
            "and well-structured final answer for the user."
        ),
        backstory=(
            "You are the last stop in the pipeline. You merge every piece of "
            "information you receive into a single coherent result written in "
            "plain language for the user."
        ),
        llm=llm,
        allow_delegation=False,
    )

    return [planner, worker, reviewer, coordinator]