import os
import json
import logging
from openai import OpenAI
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
RESUME_DIR = os.path.join(BASE_DIR, "outputs")
OUTPUT_DIR = os.path.join(BASE_DIR, "matching_outputs")
os.makedirs(OUTPUT_DIR, exist_ok=True)
client = OpenAI()
MODEL = "gpt-4o-mini"
logging.basicConfig(
    filename=os.path.join(OUTPUT_DIR, "matching.log"),
    level=logging.INFO,
    format="%(asctime)s | %(message)s",
    encoding="utf-8"
)
with open(
    os.path.join(BASE_DIR, "job_descriptions.json"),
    encoding="utf-8"
) as file:
    jobs = json.load(file)["jobs"]
with open(
    os.path.join(BASE_DIR, "prompts", "job_matching_v1.txt"),
    encoding="utf-8"
) as file:
    SYSTEM_PROMPT = file.read()
def match_resume(resume, job, run_number):
    messages = [
        {
            "role": "system",
            "content": SYSTEM_PROMPT
        },
        {
            "role": "user",
            "content": json.dumps({
                "resume": resume,
                "job_description": job
            })
        }
    ]
    response = client.chat.completions.create(
        model=MODEL,
        temperature=0,
        response_format={"type": "json_object"},
        messages=messages
    )
    usage = response.usage
    result = json.loads(
        response.choices[0].message.content
    )
    score = result.get("score")
    if (
        not isinstance(score, (int, float))
        or isinstance(score, bool)
        or not 0 <= score <= 100
    ):
        raise ValueError("Score must be between 0 and 100")
    if not isinstance(result.get("matched_skills"), list):
        raise ValueError("matched_skills must be a list")
    if not isinstance(result.get("missing_skills"), list):
        raise ValueError("missing_skills must be a list")
    if not isinstance(result.get("reasoning"), str):
        raise ValueError("reasoning must be a string")
    logging.info(
        "Job: %s | Resume: %s | Run: %s | "
        "Score: %s | Prompt tokens: %s | "
        "Completion tokens: %s | Total tokens: %s",
        job["title"],
        resume.get("candidate_name"),
        run_number,
        score,
        usage.prompt_tokens if usage else 0,
        usage.completion_tokens if usage else 0,
        usage.total_tokens if usage else 0
    )
    return result
def main():
    all_results = {}
    for job in jobs:
        print("\n================================")
        print("JOB:", job["title"])
        print("================================")
        results = []
        for number in range(1, 9):
            filename = f"resume_{number:02d}.json"
            filepath = os.path.join(RESUME_DIR, filename)
            if not os.path.exists(filepath):
                print(f"Missing resume: {filename}")
                continue
            with open(filepath, encoding="utf-8") as file:
                resume = json.load(file)
            print(
                f"\nMatching {filename}: "
                f"{resume.get('candidate_name')}"
            )
            try:
                result1 = match_resume(resume, job, 1)
                result2 = match_resume(resume, job, 2)
                consistent = (
                    result1["score"] == result2["score"]
                )
                candidate_result = {
                    "candidate_name": resume.get("candidate_name"),
                    "resume_file": filename,
                    "run_1": result1,
                    "run_2": result2,
                    "consistent": consistent
                }
                results.append(candidate_result)
                print("Run 1 score:", result1["score"])
                print("Run 2 score:", result2["score"])
                print("Consistent:", consistent)
            except Exception as error:
                logging.exception(
                    "Failed: %s for %s",
                    filename,
                    job["title"]
                )
                print("Error:", error)       
        results.sort(
            key=lambda item: item["run_1"]["score"],
            reverse=True
        )
        for rank, result in enumerate(results, start=1):
            result["rank"] = rank
        all_results[job["title"]] = results
        output_file = os.path.join(
            OUTPUT_DIR,
            job["job_id"] + "_results.json"
        )
        with open(output_file, "w", encoding="utf-8") as file:
            json.dump(results, file, indent=4, ensure_ascii=False)
        print("\nRANKING:", job["title"])
        for result in results:
            print(
                result["rank"],
                result["candidate_name"],
                result["run_1"]["score"]
            )
    with open(
        os.path.join(OUTPUT_DIR, "all_rankings.json"),
        "w",
        encoding="utf-8"
    ) as file:
        json.dump(all_results, file, indent=4, ensure_ascii=False)
    print("\nMatching process completed.")
if __name__ == "__main__":
    main()
