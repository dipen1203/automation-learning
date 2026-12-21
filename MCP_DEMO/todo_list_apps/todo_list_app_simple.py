from mcp.server import MCPServer
from dotenv import load_dotenv
import json, os

load_dotenv()

mcp = MCPServer("ToDoListSimple")

TASK_File = "/home/dipin/automation-learning/MCP_DEMO/todo_list_apps/todo_tasks.json"

def load_tasks():
    if not os.path.exists(TASK_File):
        with open(TASK_File, "w") as f:
            json.dump([], f)
    with open(TASK_File, "r") as f:
        return json.load(f)

def save_tasks(tasks):
    with open(TASK_File, "w") as f:
        json.dump(tasks, f, indent=2)

tasks = load_tasks()  # <-- Changed from 'task' to 'tasks'
next_id = max([t["id"] for t in tasks], default=0) + 1 if tasks else 1

@mcp.tool()
def add_task(task: str) -> str:
    """Add a new task to the to-do list."""
    global next_id
    new_task = {"id": next_id, "task": task, "completed": False}
    tasks.append(new_task)  # <-- Changed from 'task.append' to 'tasks.append'
    save_tasks(tasks)       # <-- Changed from 'save_tasks(task)' to 'save_tasks(tasks)'
    next_id += 1
    return f"Task added: {new_task['id']}. {task}"

# add_task("Go for trekking")


@mcp.tool()
def complete_task(task_id: int) -> str:
    """Mark a task as completed."""
    for task in tasks:
        if task["id"] == task_id:
            if task["completed"]:
                return f"Task {task_id} is already completed."
            task["completed"] = True
            save_tasks(tasks)  # <-- Changed from 'save_tasks(task)' to 'save_tasks(tasks)'
            return f"Task {task_id} marked as completed."
    return f"Task {task_id} not found."

@mcp.tool()
def list_tasks() -> str:
    """List all tasks in the to-do list."""
    if not tasks:
        return "Your to-do list is empty."
    result = []
    for t in tasks:
        status = "✓" if t["completed"] else "✗"
        result.append(f"{t['id']}. {t['task']} [{status}]")
    return "\n".join(result)


if __name__ == "__main__":
    mcp.run()
