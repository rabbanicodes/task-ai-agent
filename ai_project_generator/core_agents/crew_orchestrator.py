import json
import time
import requests
import os
import sys
from pathlib import Path
from pydantic import ValidationError

# Relative import setup (assuming this is run from Django/Task App context)
try:
    from ai_project_generator.pydantic_models import PROJECT_PLAN_SCHEMA_JSON, ProjectPlan
    from ai_project_generator.agent_definitions.coordinator import COORDINATOR_PROMPT
    from ai_project_generator.agent_definitions.backend_engineer import BACKEND_ENGINEER_PROMPT
    from ai_project_generator.agent_definitions.frontend_engineer import FRONTEND_ENGINEER_PROMPT
except ImportError:
    print("Error: Ensure core project structure is in place before running Django.")
    sys.exit(1)

# --- Gemini Configuration ---
GEMINI_API_KEY = "YOUR_GEMINI_API_KEY"
GEMINI_MODEL = "gemini-2.5-flash-preview-05-20"
GEMINI_URL_BASE = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent"

# --- File Paths ---
BASE_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = BASE_DIR / "output"

# --- System Prompt Construction ---
SYSTEM_INSTRUCTION = f"""
You are a highly specialized AI Crew composed of the following three distinct agents.
Your goal is to work together to analyze the user's project brief and return a single, structured JSON object containing the complete project plan and initial code implementation.

{COORDINATOR_PROMPT}
{BACKEND_ENGINEER_PROMPT}
{FRONTEND_ENGINEER_PROMPT}

## Strict Output Instruction:
You MUST ONLY return a JSON object that strictly adheres to the provided JSON schema. 
Do not include any natural language introduction, conclusion, or markdown formatting outside of the JSON structure itself.
"""

# --- Helper: Strip Markdown & Keep Only JSON ---
def extract_clean_json(text: str) -> str:
    if not text:
        return "{}"
    text = text.strip()
    if text.startswith("```"):
        lines = text.split("\n")
        if lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].startswith("```"):
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    if "{" in text and "}" in text:
        text = text[text.find("{"):text.rfind("}") + 1]
    return text

# --- Normalize Language & Task Fields ---
def normalize_task(task: dict) -> dict:
    language_map = {
        "Python": "python",
        "Javascript": "javascript",
        "JavaScript": "javascript",
        "JSX": "jsx",
        "SQL": "sql",
        "Markdown": "markdown",
        "CSS": "markdown",  # Map CSS to markdown for validation
    }
    raw_lang = task.get("code_snippet_language") or task.get("language") or "python"
    normalized_lang = language_map.get(raw_lang.strip(), "python")
    return {
        "task_description": task.get("task_description") or task.get("task_name") or "No description",
        "code_snippet_language": normalized_lang,
        "code_snippet": task.get("code_snippet") or task.get("code") or "",
        "task_file_name": task.get("task_file_name") or task.get("filename") or "task.py",
    }

def save_code_files(plan: ProjectPlan):
    if not OUTPUT_DIR.exists():
        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        print(f"Created output directory: {OUTPUT_DIR}")

    for file in OUTPUT_DIR.glob('*'):
        if file.is_file():
            os.remove(file)

    all_tasks = plan.backend_tasks_and_logic + plan.frontend_tasks_and_ui
    print(f"Saving {len(all_tasks)} generated files...")

    for i, task in enumerate(all_tasks):
        filename = task.task_file_name
        file_path = OUTPUT_DIR / filename

        if not task.code_snippet.strip():
            print(f"  [SKIPPED] Task {i+1} has no content.")
            continue

        content = task.code_snippet.strip()
        if content.startswith("```"):
            lines = content.split("\n")
            if len(lines) > 1:
                if lines[-1].strip() == "```":
                    content = "\n".join(lines[1:-1]).strip()
                else:
                    content = "\n".join(lines[1:]).strip()
            else:
                content = ""

        try:
            with open(file_path, "w", encoding="utf-8") as f:
                f.write(content)
            print(f"  [FILE SAVED] {filename}")
        except IOError as e:
            print(f"  [ERROR] Failed to save {filename}: {e}")

def generate_project_plan(brief: str) -> dict:
    gemini_url = f"{GEMINI_URL_BASE}?key={GEMINI_API_KEY}"
    user_query = f"**PROJECT BRIEF TO DECOMPOSE:** '{brief}'"

    payload = {
        "contents": [{"parts": [{"text": user_query}]}],
        "systemInstruction": {"parts": [{"text": SYSTEM_INSTRUCTION}]},
        "generationConfig": {
            "responseMimeType": "application/json",
        },
    }

    max_retries = 2
    for attempt in range(max_retries):
        try:
            if GEMINI_API_KEY == "YOUR_GEMINI_API_KEY":
                raise ConnectionError("API Key missing. Please set GEMINI_API_KEY.")

            print("-" * 50)
            print(f"Attempt {attempt+1}: Sending Payload to Gemini API")
            print(json.dumps(payload, indent=2))
            print("-" * 50)

            response = requests.post(
                gemini_url,
                headers={"Content-Type": "application/json"},
                data=json.dumps(payload),
                timeout=180
            )
            response.raise_for_status()
            result = response.json()

            json_text = (
                result.get("candidates", [{}])[0]
                .get("content", {})
                .get("parts", [{}])[0]
                .get("text")
            )

            if not json_text:
                error_msg = result.get("candidates", [{}])[0].get("finishReason") or "Empty response."
                raise ValueError(f"Gemini generation failed: {error_msg}")

            json_text = extract_clean_json(json_text)
            parsed_data = json.loads(json_text)

            # Normalize all task languages
            parsed_data["backend_tasks_and_logic"] = [
                normalize_task(t) for t in parsed_data.get("backend_tasks_and_logic", [])
            ]
            parsed_data["frontend_tasks_and_ui"] = [
                normalize_task(t) for t in parsed_data.get("frontend_tasks_and_ui", [])
            ]

            # Validate via Pydantic
            project_plan_obj = ProjectPlan(**parsed_data)
            save_code_files(project_plan_obj)

            return parsed_data

        except (requests.exceptions.RequestException, ValidationError, json.JSONDecodeError, ValueError) as e:
            if attempt == max_retries - 1:
                print(f"API request failed after {max_retries} attempts. Error: {type(e).__name__}: {e}")
                raise

            delay = 2 ** attempt
            print(f"Error: {e}. Retrying in {delay} sec...")
            time.sleep(delay)

    raise ConnectionError("Failed to generate project plan after retries.")
