"""A tiny in-memory knowledge base (swap for a vector store in real projects)."""

KNOWLEDGE_BASE = [
    {
        "id": "kb-stategraph",
        "title": "StateGraph",
        "text": (
            "A StateGraph is the core LangGraph class that defines a workflow as a graph whose nodes "
            "read and update a shared object. You call compile() on it to get a runnable application "
            "that supports invoke and stream."
        ),
    },
    {
        "id": "kb-state",
        "title": "State management",
        "text": (
            "State is a shared typed schema, usually a TypedDict, that every step reads from and "
            "writes partial updates to. Reducers such as operator.add on a field tell LangGraph how "
            "to merge updates, for example appending to a list instead of overwriting it."
        ),
    },
    {
        "id": "kb-nodes",
        "title": "Nodes",
        "text": (
            "Nodes are plain Python functions that take the shared data as input and return a dictionary "
            "with the keys they want to update. Each node should do one focused task such as "
            "retrieval, drafting or validation."
        ),
    },
    {
        "id": "kb-edges",
        "title": "Edges",
        "text": (
            "Edges connect steps and decide which one runs next; a normal edge always leads to a fixed "
            "target. The special START and END constants mark where execution begins and finishes."
        ),
    },
    {
        "id": "kb-conditional",
        "title": "Conditional routing",
        "text": (
            "Conditional edges call a routing function after a step runs and use its returned label to "
            "choose the next step dynamically. This enables branching, retry loops and early exits."
        ),
    },
    {
        "id": "kb-retry",
        "title": "Retry loops",
        "text": (
            "A validation step can send execution back to an earlier step when checks fail, forming a "
            "retry loop. Always keep an attempts counter and a maximum so the loop cannot run forever, "
            "and fall back gracefully when the limit is reached."
        ),
    },
    {
        "id": "kb-orchestration",
        "title": "Workflow orchestration",
        "text": (
            "Workflow orchestration coordinates multiple tasks in a predictable order so each step has "
            "clear inputs and outputs. Structured orchestration makes agents easier to debug, test and "
            "scale than a single free-form prompt."
        ),
    },
    {
        "id": "kb-rag",
        "title": "Retrieval grounding",
        "text": (
            "Retrieval-augmented generation fetches relevant documents first and hands them to the model "
            "so answers are grounded in sources. Citing source ids in the draft lets a validator verify "
            "that claims are supported."
        ),
    },
    {
        "id": "kb-validation",
        "title": "Validation",
        "text": (
            "A validation step checks a generated draft for accuracy, completeness and relevance before "
            "it reaches the user. Typical checks include topic coverage, citation presence and minimum "
            "length, optionally combined with an LLM judge."
        ),
    },
    {
        "id": "kb-checkpoint",
        "title": "Checkpointing",
        "text": (
            "Checkpointers persist state after each step so a graph can resume, replay or pause for "
            "human review. MemorySaver is the simplest in-memory option for development."
        ),
    },
    {
        "id": "kb-agents",
        "title": "AI agents",
        "text": (
            "An AI agent combines a language model with tools and memory so it can decide which action "
            "to take next. Agents become more reliable when their control flow is explicit instead of "
            "left entirely to the model."
        ),
    },
]
