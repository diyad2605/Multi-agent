from crewai import Agent, Crew, Process, Task


def build_crew(agents: list[Agent], tasks: list[Task]) -> Crew:
    """Assemble the crew. Sequential process: tasks run one after another
    and each task hands its output to the next one automatically."""
    return Crew(
        agents=agents,
        tasks=tasks,
        process=Process.sequential,
    )