
import json

from resume_model import ResumeData


# Simulated model responses
responses = [
    {
        "candidate_name": "Arun Kumar",
        "skills": [
            {"skill": "Python", "evidence": "Skills: Python"}
        ],
        "years_of_experience": 60,
        "education": [],
        "strengths": [],
        "gaps": []
    },
    {
        "candidate_name": "Arun Kumar",
        "skills": [
            {"skill": "Python", "evidence": "Skills: Python"}
        ],
        "years_of_experience": 2,
        "education": ["Bachelor's Degree in Computer Science"],
        "strengths": ["Practical project knowledge"],
        "gaps": []
    }
]


for attempt, response in enumerate(responses, start=1):

    print(f"\nAttempt {attempt}:")

    raw_json = json.dumps(response)

    try:
        result = ResumeData.model_validate_json(raw_json)

        print("Validation successful!")
        print(result.model_dump_json(indent=4))
        break

    except Exception as error:
        print("Validation error:")
        print(error)
