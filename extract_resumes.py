import os
import json
import pymupdf
from openai import OpenAI
from jsonschema import validate, ValidationError
BASE_DIR = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "AI-Resume-Analyze"
)
RESUME_DIR = os.path.join(BASE_DIR, "resumes")
OUTPUT_DIR = os.path.join(BASE_DIR, "outputs")
os.makedirs(OUTPUT_DIR, exist_ok=True)
client = OpenAI()
with open(
    os.path.join(BASE_DIR, "resume_schema.json"),
    "r",
    encoding="utf-8"
) as file:
    schema = json.load(file)
with open(
    os.path.join(BASE_DIR, "prompts", "resume_extraction_v1.txt"),
    "r",
    encoding="utf-8"
) as file:
    system_prompt = file.read()
def read_resume(path):
    """Extract text from PDF or TXT."""
    extension = os.path.splitext(path)[1].lower()
    if extension == ".pdf":
        with pymupdf.open(path) as document:
            text = "\n".join(
                page.get_text() for page in document
            )
    elif extension == ".txt":
        with open(path, "r", encoding="utf-8") as file:
            text = file.read()
    else:
        raise ValueError("Unsupported file format")
    if not text.strip():
        raise ValueError("No text found in resume")
    return text
def extract_information(resume_text):
    """Extract candidate information using AI."""
    response = client.chat.completions.create(
        model="gpt-4o-mini",
        temperature=0,
        response_format={"type": "json_object"},
        messages=[
            {
                "role": "system",
                "content": system_prompt
            },
            {
                "role": "user",
                "content": (
                    "Extract candidate information from this "
                    "resume. Return valid JSON.\n\n"
                    f"RESUME TEXT:\n{resume_text}"
                )
            }
        ]
    )
    result = json.loads(
        response.choices[0].message.content
    )
    validate(instance=result, schema=schema)
    return result
def process_all_resumes():
    for filename in sorted(os.listdir(RESUME_DIR)):
        if not filename.lower().endswith((".pdf", ".txt")):
            continue
        path = os.path.join(RESUME_DIR, filename)
        print(f"\nProcessing: {filename}")
        try:
            resume_text = read_resume(path)
            extracted_data = extract_information(resume_text)
            output_filename = (
                os.path.splitext(filename)[0] + ".json"
            )
            output_path = os.path.join(
                OUTPUT_DIR, output_filename
            )
            with open(
                output_path,
                "w",
                encoding="utf-8"
            ) as file:
                json.dump(
                    extracted_data,
                    file,
                    indent=4,
                    ensure_ascii=False
                )
            print("Extraction successful!")
            print(json.dumps(extracted_data, indent=4))
        except (
            ValueError,
            ValidationError,
            json.JSONDecodeError
        ) as error:
            print(f"Extraction error: {error}")
        except Exception as error:
            print(f"API or processing error: {error}")
if __name__ == "__main__":
    process_all_resumes()
