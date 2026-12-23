import os
import json
import time
import logging
from pathlib import Path
from dotenv import load_dotenv
from google import genai
BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")
API_KEY = os.getenv("GEMINI_API_KEY")
if not API_KEY:
    raise RuntimeError("GEMINI_API_KEY is missing.")
client = genai.Client(api_key=API_KEY)
MODEL_NAME = os.getenv(
    "GEMINI_MODEL",
    "gemini-3.5-flash-lite"
)
GOLDEN_DIR = BASE_DIR / "golden_set"
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)
GOLDEN_SET = {
    "resume1.txt": [
        "Python", "FastAPI", "Django",
        "SQL", "MySQL", "Git", "REST API"
    ],
    "resume2.txt": [
        "Java", "Spring Boot", "MySQL",
        "Hibernate", "Git"
    ],
    "resume3.txt": [
        "HTML", "CSS", "JavaScript",
        "Bootstrap", "React"
    ],
    "resume4.txt": [
        "Python", "Django", "PostgreSQL",
        "REST API", "Git"
    ],
    "resume5.txt": [
        "C", "C++", "Data Structures",
        "Algorithms", "OOP"
    ],
    "resume6.txt": [
        "React", "JavaScript", "Node.js",
        "HTML", "CSS"
    ],
    "resume7.txt": [
        "AWS", "Docker", "Kubernetes",
        "Linux", "CI/CD"
    ],
    "resume8.txt": [
        "Python", "Machine Learning",
        "TensorFlow", "NumPy", "Pandas"
    ]
}
def normalize(skill):
    return (
        skill.lower()
        .replace(" ", "")
        .replace(".", "")
        .replace("+", "plus")
        .replace("/", "")
        .replace("-", "")
    )
def call_gemini(prompt):
    for attempt in range(3):
        try:
            response = client.models.generate_content(
                model=MODEL_NAME,
                contents=prompt,
                config={
                    "response_mime_type": "application/json",
                    "temperature": 0
                }
            )
            if not response.text:
                raise ValueError("Empty Gemini response.")
            return json.loads(response.text)
        except Exception as error:
            logger.warning(
                f"Gemini attempt {attempt + 1} failed: "
                f"{type(error).__name__}"
            )
            if attempt == 2:
                raise
            time.sleep(2 ** (attempt + 1))

def analyze_resume(resume_text, improved=False):
    prompt = f"""
You are an expert resume skill extraction system.

Extract technical skills explicitly mentioned in
the resume.

Return ONLY JSON:

{{
    "skills": [
        "Python",
        "FastAPI",
        "SQL"
    ],
    "score": 85
}}

Rules:
- Extract only skills actually present.
- Never invent skills.
- Avoid duplicate skills.
- Include programming languages,
  frameworks, databases and tools.
- Score must be an integer from 0 to 100.
Resume:
{resume_text}
"""
    if improved:

        prompt += """
IMPROVED EXTRACTION INSTRUCTIONS:

- Carefully examine every resume section.
- Extract skills from summary, experience,
  education, projects and technical skills.
- Include every explicitly mentioned technology.
- Do not overlook skills in project descriptions.
- Preserve recognizable skill names.
- Do not add unsupported skills.
- Remove duplicates.
"""
    result = call_gemini(prompt)
    if not isinstance(result.get("skills"), list):
        raise ValueError("Gemini returned invalid skills.")
    if not isinstance(result.get("score"), int):
        raise ValueError("Gemini returned invalid score.")
    return result
def calculate_metrics(expected, predicted):
    expected_set = {
        normalize(skill) for skill in expected
    }
    predicted_set = {
        normalize(skill) for skill in predicted
    }
    true_positive = len(
        expected_set & predicted_set
    )
    false_positive = len(
        predicted_set - expected_set
    )
    false_negative = len(
        expected_set - predicted_set
    )
    precision = (
        true_positive / (true_positive + false_positive)
        if true_positive + false_positive else 0
    )
    recall = (
        true_positive / (true_positive + false_negative)
        if true_positive + false_negative else 0
    )
    accuracy = (
        true_positive / len(expected_set | predicted_set)
        if expected_set | predicted_set else 0
    )
    return precision, recall, accuracy
def evaluate(improved=False):
    total_precision = 0
    total_recall = 0
    total_accuracy = 0
    scores = []
    count = 0
    print("\nStarting evaluation...")
    for filename, expected in GOLDEN_SET.items():
        file_path = GOLDEN_DIR / filename
        if not file_path.exists():
            logger.warning(f"Missing file: {filename}")
            continue
        resume_text = file_path.read_text(
            encoding="utf-8"
        )
        if not resume_text.strip():
            logger.warning(f"Empty resume: {filename}")
            continue
        try:
            result = analyze_resume(
                resume_text,
                improved
            )
            predicted = result["skills"]
            score = result["score"]
            precision, recall, accuracy = calculate_metrics(
                expected,
                predicted
            )
            total_precision += precision
            total_recall += recall
            total_accuracy += accuracy
            scores.append(score)
            count += 1
            print("\nResume:", filename)
            print("Expected:", expected)
            print("Extracted:", predicted)
            print("Precision:", round(precision, 3))
            print("Recall:", round(recall, 3))
            print("Accuracy:", round(accuracy, 3))
            print("Score:", score)
        except Exception as error:
            logger.error(
                f"Evaluation failed for {filename}: {error}"
            )
        time.sleep(1)
    if count == 0:
        print("No resumes were successfully evaluated.")
        return None
    results = {
        "precision": total_precision / count,
        "recall": total_recall / count,
        "accuracy": total_accuracy / count,
        "average_score": sum(scores) / len(scores),
        "evaluated": count
    }
    print("\n========== FINAL RESULTS ==========")
    print("Evaluated:", count)
    print("Precision:", round(results["precision"], 3))
    print("Recall:", round(results["recall"], 3))
    print("Accuracy:", round(results["accuracy"], 3))
    print(
        "Average score:",
        round(results["average_score"], 2)
    )
    return results
if __name__ == "__main__":
    print("\n========== ORIGINAL PROMPT ==========")
    original = evaluate(improved=False)
    print("\n========== IMPROVED PROMPT ==========")
    improved = evaluate(improved=True)
    if original and improved:
        print("\n========== IMPROVEMENT REPORT ==========")
        print(
            "Precision improvement:",
            round(
                improved["precision"] - original["precision"],
                3
            )
        )
        print(
            "Recall improvement:",
            round(
                improved["recall"] - original["recall"],
                3
            )
        )
        print(
            "Accuracy improvement:",
            round(
                improved["accuracy"] - original["accuracy"],
                3
            )
        )
        print(
            "Average score difference:",
            round(
                abs(
                    improved["average_score"]
                    - original["average_score"]
                ),
                2
            )
        )
