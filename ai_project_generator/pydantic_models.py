import json
from pydantic import BaseModel, Field, conlist, constr, ConfigDict
from typing import List, Dict, Any

# -------------------------------
# Pydantic Data Models
# -------------------------------

class CodeSnippetTask(BaseModel):
    """
    Represents a single code snippet task for the AI Crew.
    """
    # Prevent 'title' field in JSON schema to avoid Gemini 400 errors
    model_config = ConfigDict(title=None, populate_by_name=True)

    task_description: str = Field(
        ..., description="A short, clear description of the technical task "
                         "(e.g., 'Setup React router' or 'Implement User model')."
    )
    code_snippet_language: constr(pattern="^(python|javascript|jsx|sql|markdown)$") = Field(
        ..., description="The programming language of the code snippet "
                         "(e.g., 'python', 'javascript', 'jsx', 'sql', 'markdown')."
    )
    code_snippet: str = Field(
        ..., description="The complete, runnable code for this specific task."
    )
    task_file_name: str = Field(
        ..., description="The suggested filename for this code snippet "
                         "(e.g., 'UserRoutes.jsx', 'schema.py', 'tasks.js')."
    )


class ProjectPlan(BaseModel):
    """
    Represents the full AI Crew project plan.
    """
    model_config = ConfigDict(title=None, populate_by_name=True)

    project_title: str = Field(
        ..., description="A concise, descriptive title for the project derived from the brief."
    )
    coordinator_plan: str = Field(
        ..., description="The Coordinator Agent's high-level strategy and architectural summary."
    )
    backend_tasks_and_logic: conlist(CodeSnippetTask, min_length=2, max_length=10) = Field(
        ..., description="A list of concrete tasks and code snippets assigned to the Backend Agent."
    )
    frontend_tasks_and_ui: conlist(CodeSnippetTask, min_length=2, max_length=10) = Field(
        ..., description="A list of concrete tasks and code snippets assigned to the Frontend Agent."
    )


# -------------------------------
# JSON Schema for Gemini API
# -------------------------------
PROJECT_PLAN_SCHEMA_JSON = json.dumps(ProjectPlan.model_json_schema())


# -------------------------------
# Normalization Helpers
# -------------------------------

def normalize_task(task: Dict[str, Any]) -> Dict[str, Any]:
    """
    Maps Gemini API output keys to our Pydantic model keys.
    Handles cases where keys are 'task_name', 'code', 'filename', etc.
    """
    return {
        "task_description": task.get("task_description") or task.get("task_name") or "No description",
        "code_snippet_language": task.get("code_snippet_language") or task.get("language") or "python",
        "code_snippet": task.get("code_snippet") or task.get("code") or "",
        "task_file_name": task.get("task_file_name") or task.get("filename") or "task.py",
    }


def normalize_project_plan(parsed_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Normalize the entire project plan so it is compatible with ProjectPlan model.
    """
    parsed_data["backend_tasks_and_logic"] = [
        normalize_task(t) for t in parsed_data.get("backend_tasks_and_logic", [])
    ]
    parsed_data["frontend_tasks_and_ui"] = [
        normalize_task(t) for t in parsed_data.get("frontend_tasks_and_ui", [])
    ]
    return parsed_data
