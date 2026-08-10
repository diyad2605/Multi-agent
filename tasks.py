from crewai import Agent, Task


def create_tasks(agents: list[Agent], user_request: str) -> list[Task]:
    """Create the four sequential tasks.

    Each task after the first one receives the output of the previous
    task(s) through its ``context`` — that is how the agents pass
    information to each other.
    """
    planner, worker, reviewer, coordinator = agents

    # Task 1 -> Agent 1: turn the raw request into a plan.
    plan_task = Task(
        description=(
            "Analyze the user's request below and break it down into a clear, "
            "ordered list of steps needed to complete it. Do NOT do the work "
            "yourself — only plan it. Identify the goal, the important "
            "subtopics, and anything that is missing or unclear.\n\n"
            "User request:\n{user_request}"
        ),
        expected_output=(
            "A numbered list of 3-6 concrete steps required to complete the "
            "user's request."
        ),
        agent=planner,
    )

    # Task 2 -> Agent 2: receive the plan and do the actual work.
    work_task = Task(
        description=(
            "Execute the plan you received as context: research, write, "
            "compute or create the actual content. Stay focused on the user's "
            "original request and be as complete as possible.\n\n"
            "The plan from the previous task is provided to you as context."
        ),
        expected_output=(
            "The finished content or answer that fulfills the user's request, "
            "as detailed as the request requires."
        ),
        agent=worker,
        context=[plan_task],
    )

    # Task 3 -> Agent 3: review the work against the original plan.
    review_task = Task(
        description=(
            "Review the work done by the previous agent against the original "
            "plan and request. Fix mistakes, fill in gaps and improve the "
            "quality of the content. Your output is a corrected and polished "
            "version of the work.\n\n"
            "The plan and the draft from the previous tasks are provided to "
            "you as context."
        ),
        expected_output=(
            "A corrected and improved version of the draft, with any errors "
            "explained briefly."
        ),
        agent=reviewer,
        context=[plan_task, work_task],
    )

    # Task 4 -> Final agent: combine everything into the final result.
    final_task = Task(
        description=(
            "Combine the outputs of all previous agents into one final answer "
            "for the user. Structure it clearly, keep the user's original "
            "request in mind, and present the result as a single complete "
            "response.\n\n"
            "User request:\n{user_request}\n\n"
            "The outputs of all previous tasks are provided to you as context."
        ),
        expected_output=(
            "A single, well-structured final response that fully answers the "
            "user's request, written for a human reader."
        ),
        agent=coordinator,
        context=[plan_task, work_task, review_task],
    )

    return [plan_task, work_task, review_task, final_task]