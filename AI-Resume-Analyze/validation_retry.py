
import os
import json
import logging

from openai import OpenAI
from pydantic import ValidationError

from resume_model import ResumeData


# ---------------------------------
# Configuration
# ---------------------------------

client = OpenAI()

MODEL_NAME = "gpt-4o-mini"
MAX_RETRIES = 3

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

LOG_DIR = os.path.join(BASE_DIR, "logs")
os.makedirs(LOG_DIR, exist_ok=True)

LOG_FILE = os.path.join(LOG_DIR, "validation_attempts.log")


# ---------------------------------
# Logging configuration
# ---------------------------------

logging.basicConfig(
    filename=LOG_FILE,
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    encoding="utf-8",
    force=True
)


# ---------------------------------
# System prompt
# ---------------------------------

SYSTEM_PROMPT = """
You are an expert resume information extraction assistant.

Extract candidate information from the supplied resume.

Return only valid JSON with these fields:

{
    "candidate_name": "string or null",
    "skills": [
        {
            "skill": "string",
            "evidence": "string or null"
        }
    ],
    "years_of_experience": "number or null",
    "education": [],
    "strengths": [],
    "gaps": []
}

Rules:
1. Never invent facts.
2. Use null for missing candidate name or experience.
3. Skills must contain at least one supported skill.
4. Experience must be between 0 and 50.
5. Include evidence from the original resume.
6. Return JSON only.
"""


# ---------------------------------
# Validation and retry function
# ---------------------------------

def validate_resume(resume_text):

    # Empty resume check
    if not resume_text or not resume_text.strip():

        logging.warning(
            "Resume rejected before API call | "
            "Reason: Empty resume | Tokens: 0"
        )

        return {
            "success": False,
            "error": "Resume is empty. No text available for extraction.",
            "attempts": 0,
            "data": None
        }

    messages = [
        {
            "role": "system",
            "content": SYSTEM_PROMPT
        },
        {
            "role": "user",
            "content": f"Extract information from this resume:\n\n{resume_text}"
        }
    ]

    last_error = None

    for attempt in range(1, MAX_RETRIES + 1):

        print(f"\nAttempt {attempt}:")

        try:

            response = client.chat.completions.create(
                model=MODEL_NAME,
                temperature=0,
                response_format={
                    "type": "json_object"
                },
                messages=messages
            )

            # Record API token usage
            usage = response.usage

            prompt_tokens = (
                usage.prompt_tokens if usage else 0
            )

            completion_tokens = (
                usage.completion_tokens if usage else 0
            )

            total_tokens = (
                usage.total_tokens if usage else 0
            )

            raw_output = response.choices[0].message.content

            # Parse and validate using Pydantic
            try:

                validated_data = ResumeData.model_validate_json(
                    raw_output
                )

                logging.info(
                    "Attempt %s | SUCCESS | "
                    "Prompt tokens: %s | "
                    "Completion tokens: %s | "
                    "Total tokens: %s",
                    attempt,
                    prompt_tokens,
                    completion_tokens,
                    total_tokens
                )

                print("Validation successful!")

                return {
                    "success": True,
                    "attempts": attempt,
                    "data": validated_data.model_dump()
                }

            except ValidationError as error:

                last_error = str(error)

                logging.warning(
                    "Attempt %s | VALIDATION ERROR | "
                    "Prompt tokens: %s | "
                    "Completion tokens: %s | "
                    "Total tokens: %s | Error: %s",
                    attempt,
                    prompt_tokens,
                    completion_tokens,
                    total_tokens,
                    last_error
                )

                print("Validation error:")
                print(last_error)

                # Send the error back to the model
                messages.append({
                    "role": "assistant",
                    "content": raw_output
                })

                messages.append({
                    "role": "user",
                    "content": (
                        "Your previous JSON failed Pydantic validation.\n"
                        f"Validation error:\n{last_error}\n\n"
                        "Correct the JSON using the original resume. "
                        "Do not invent facts. Return valid JSON only."
                    )
                })

        except Exception as error:

            logging.exception(
                "Attempt %s | API OR PROCESSING ERROR | "
                "Token usage unavailable or incomplete",
                attempt
            )

            print(f"API or processing error: {error}")

            return {
                "success": False,
                "error": str(error),
                "attempts": attempt,
                "data": None
            }

    # All attempts failed
    logging.error(
        "All %s attempts failed | Last error: %s",
        MAX_RETRIES,
        last_error
    )

    return {
        "success": False,
        "error": "Validation failed after 3 attempts.",
        "details": last_error,
        "attempts": MAX_RETRIES,
        "data": None
    }


# ---------------------------------
# Test cases
# ---------------------------------

if __name__ == "__main__":

    # Test 1: Messy resume
    messy_resume = """
    NAME: Arun Kumar

    Python Developer

    Skills: Python, SQL, Git, HTML, CSS.

    Education: Bachelor's Degree in Computer Science.

    Experience: 2 years.

    Worked on software development projects.
    """

    print("\n========== MESSY RESUME TEST ==========")

    result1 = validate_resume(messy_resume)

    print(json.dumps(result1, indent=4))
    empty_resume = ""
    print("\n========== EMPTY RESUME TEST ==========")
    result2 = validate_resume(empty_resume)
    print(json.dumps(result2, indent=4))
