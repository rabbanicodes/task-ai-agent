import os
from pathlib import Path
import shutil

# Define the output directory relative to the project root
# Adjust path to find ai_project_generator/core_agents/output/
CURRENT_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = CURRENT_DIR / "output"

def clean_output_directory():
    """
    Removes all files and the directory itself if it exists.
    """
    if OUTPUT_DIR.exists():
        shutil.rmtree(OUTPUT_DIR)
        print(f"Removed output directory: {OUTPUT_DIR}")
    else:
        print(f"Output directory not found: {OUTPUT_DIR}")

if __name__ == "__main__":
    clean_output_directory()