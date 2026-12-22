
import json
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
OUTPUT_DIR = os.path.join(BASE_DIR, "matching_outputs")
RESUME_DIR = os.path.join(BASE_DIR, "outputs")

os.makedirs(OUTPUT_DIR, exist_ok=True)

JOBS = {
    "Python Developer": {
        "required_skills": ["Python", "SQL", "Git"],
        "preferred_skills": ["JavaScript", "HTML", "CSS"],
        "role_keywords": ["Python Developer"],
    },
    "Data Analyst": {
        "required_skills": ["Python", "SQL"],
        "preferred_skills": ["Excel", "Statistics", "Data Visualization"],
        "role_keywords": ["Data Analyst"],
    }
}


def match_resume(resume, job):
    skills = [
        item["skill"].lower()
        for item in resume.get("skills", [])
    ]

    required = job["required_skills"]
    preferred = job["preferred_skills"]

    matched = [
        skill for skill in required + preferred
        if skill.lower() in skills
    ]

    missing = [
        skill for skill in required + preferred
        if skill.lower() not in skills
    ]

    required_score = (
        sum(s.lower() in skills for s in required)
        / len(required) * 70
    )

    preferred_score = (
        sum(s.lower() in skills for s in preferred)
        / len(preferred) * 20
    )

    experience_score = (
        min(resume.get("years_of_experience", 0) / 5, 1) * 10
    )

    score = round(
        required_score + preferred_score + experience_score
    )

    return {
        "candidate_name": resume["candidate_name"],
        "score": score,
        "matched_skills": matched,
        "missing_skills": missing,
        "reasoning": (
            f"Matched {len(matched)} skills. "
            f"Experience: {resume.get('years_of_experience', 0)} years."
        )
    }


all_results = {}

for job_name, job in JOBS.items():
    results = []

    for filename in sorted(os.listdir(RESUME_DIR)):
        if not filename.endswith(".json"):
            continue

        path = os.path.join(RESUME_DIR, filename)

        with open(path, encoding="utf-8") as f:
            resume = json.load(f)

        results.append(match_resume(resume, job))

    results.sort(key=lambda x: x["score"], reverse=True)

    all_results[job_name] = results

    print("\n==============================")
    print("JOB:", job_name)
    print("==============================")

    for rank, result in enumerate(results, 1):
        print(
            f"{rank}. {result['candidate_name']} "
            f"- {result['score']}/100"
        )

    output_file = os.path.join(
        OUTPUT_DIR,
        job_name.lower().replace(" ", "_") + "_results.json"
    )

    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=4)


with open(
    os.path.join(OUTPUT_DIR, "all_rankings.json"),
    "w",
    encoding="utf-8"
) as f:
    json.dump(all_results, f, indent=4)

print("\nOffline matching completed successfully!")
