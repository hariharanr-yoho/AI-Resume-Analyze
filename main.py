import os
import io
import json
import time
import logging
from pathlib import Path
from dotenv import load_dotenv
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from pypdf import PdfReader
from docx import Document
from google import genai
BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")
API_KEY = os.getenv("GEMINI_API_KEY")
if not API_KEY:
    raise RuntimeError(
        "GEMINI_API_KEY is missing. Check your .env file."
    )
client = genai.Client(api_key=API_KEY)
MODEL_NAME = os.getenv(
    "GEMINI_MODEL",
    "gemini-3.5-flash-lite"
)
INPUT_RATE = float(
    os.getenv("INPUT_RATE_PER_MILLION", "0.30")
)
OUTPUT_RATE = float(
    os.getenv("OUTPUT_RATE_PER_MILLION", "2.50")
)
MAX_FILE_SIZE = 5 * 1024 * 1024
MAX_TEXT_LENGTH = 100000
MAX_RETRIES = 2
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)
app = FastAPI(
    title="Resume Analyzer API",
    description="Resume Analyzer using Google Gemini AI",
    version="3.0.0"
)
ALLOWED_TYPES = {
    "application/pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "text/plain"
}
def extract_text(content, content_type):
    if content_type == "application/pdf":
        reader = PdfReader(io.BytesIO(content))
        if reader.is_encrypted:
            raise ValueError(
                "Encrypted PDFs are not supported."
            )
        return "\n".join(
            page.extract_text() or ""
            for page in reader.pages
        )
    elif content_type == "text/plain":
        return content.decode("utf-8-sig")
    elif content_type == (
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    ):
        document = Document(io.BytesIO(content))
        return "\n".join(
            paragraph.text
            for paragraph in document.paragraphs
        )
    raise ValueError("Unsupported file format")
def validate_result(result):
    if not isinstance(result, dict):
        raise ValueError("Invalid JSON structure.")
    score = result.get("score")
    if (
        isinstance(score, bool)
        or not isinstance(score, int)
        or not 0 <= score <= 100
    ):
        raise ValueError("Invalid score.")
    if not isinstance(
        result.get("candidate_name"), str
    ):
        raise ValueError("Invalid candidate name.")
    if not isinstance(
        result.get("matched_skills"), list
    ):
        raise ValueError("Invalid matched skills.")
    if not isinstance(
        result.get("missing_skills"), list
    ):
        raise ValueError("Invalid missing skills.")
    if not isinstance(
        result.get("reasoning"), str
    ):
        raise ValueError("Invalid reasoning.")
    if not all(
        isinstance(x, str)
        for x in result["matched_skills"]
    ):
        raise ValueError("Invalid matched skill values.")
    if not all(
        isinstance(x, str)
        for x in result["missing_skills"]
    ):
        raise ValueError("Invalid missing skill values.")
    return result
def call_gemini(prompt):
    last_error = None
    for attempt in range(MAX_RETRIES + 1):
        try:
            logger.info(
                f"Gemini attempt {attempt + 1}"
            )
            response = client.models.generate_content(
                model=MODEL_NAME,
                contents=prompt,
                config={
                    "response_mime_type": "application/json",
                    "temperature": 0.2
                }
            )
            if not response.text:
                raise ValueError(
                    "Gemini returned an empty response."
                )
            result = json.loads(response.text)
            return validate_result(result), response
        except json.JSONDecodeError as e:
            last_error = e
            logger.warning(
                f"Invalid JSON on attempt {attempt + 1}"
            )
        except Exception as e:
            last_error = e
            logger.error(
                f"Gemini error: {type(e).__name__}"
            )
        if attempt < MAX_RETRIES:
            time.sleep(1)
    logger.error(
        f"All Gemini attempts failed: {type(last_error).__name__}"
    )
    raise HTTPException(
        status_code=502,
        detail="Gemini analysis failed. Please try again."
    )
@app.get("/health")
def health():
    return {
        "status": "healthy",
        "message": "Resume Analyzer API is running",
        "model": MODEL_NAME
    }
@app.post("/analyze")
async def analyze_resume(
    job_description: str = Form(...),
    resume: UploadFile = File(None),
    resume_text: str = Form(None)
):
    if not job_description.strip():
        raise HTTPException(
            status_code=400,
            detail="Job description cannot be empty."
        )
    if len(job_description) > MAX_TEXT_LENGTH:
        raise HTTPException(
            status_code=413,
            detail="Job description is too long."
        )
    has_file = bool(
        resume and resume.filename
    )
    has_text = bool(
        resume_text and resume_text.strip()
    )
    if not has_file and not has_text:
        raise HTTPException(
            status_code=400,
            detail="Upload a resume or provide resume_text."
        )
    if has_file and has_text:
        raise HTTPException(
            status_code=400,
            detail="Provide either a resume file or resume_text, not both."
        )
    if has_file:
        if resume.content_type not in ALLOWED_TYPES:
            raise HTTPException(
                status_code=415,
                detail="Only PDF, DOCX and TXT files are supported."
            )
        content = await resume.read(
            MAX_FILE_SIZE + 1
        )
        if len(content) > MAX_FILE_SIZE:
            raise HTTPException(
                status_code=413,
                detail="File size exceeds the 5 MB limit."
            )
        if not content:
            raise HTTPException(
                status_code=400,
                detail="Uploaded resume is empty."
            )
        if (
            resume.content_type == "application/pdf"
            and not content.startswith(b"%PDF-")
        ):
            raise HTTPException(
                status_code=400,
                detail="Invalid PDF file."
            )
        if (
            resume.content_type ==
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
            and not content.startswith(b"PK")
        ):
            raise HTTPException(
                status_code=400,
                detail="Invalid DOCX file."
            )
        try:
            resume_content = extract_text(
                content,
                resume.content_type
            )
        except Exception:
            raise HTTPException(
                status_code=400,
                detail="Unable to extract text from resume."
            )
    else:
        resume_content = resume_text.strip()
    if not resume_content.strip():
        raise HTTPException(
            status_code=400,
            detail="Resume contains no readable text."
        )
    if len(resume_content) > MAX_TEXT_LENGTH:
        raise HTTPException(
            status_code=413,
            detail="Resume text is too long."
        )
    prompt = f"""
You are an expert resume evaluator.
Compare the candidate resume with the job description.
Return ONLY valid JSON in this exact format:
{{
    "candidate_name": "Candidate name",
    "score": 85,
    "matched_skills": [
        "Python",
        "FastAPI"
    ],
    "missing_skills": [
        "Docker",
        "AWS"
    ],
    "reasoning": "Explain why the candidate matches or does not match the job."
}}
Rules:
- Score must be an integer between 0 and 100.
- Do not invent candidate experience.
- Only include skills supported by the resume.
- Identify missing required skills.
- If the candidate name is unavailable, return "Not specified".
- Evaluate fairly based on the job requirements.
- Include all relevant technical skills explicitly mentioned in the resume.
- Do not confuse tools with programming languages.
RESUME:
{resume_content}
JOB DESCRIPTION:
{job_description}
"""
    result, response = call_gemini(prompt)
    usage = response.usage_metadata
    input_tokens = (
        usage.prompt_token_count or 0
        if usage else 0
    )
    output_tokens = (
        usage.candidates_token_count or 0
        if usage else 0
    )
    total_tokens = (
        usage.total_token_count or 0
        if usage else 0
    )
    input_cost = (
        input_tokens * INPUT_RATE / 1_000_000
    )
    output_cost = (
        output_tokens * OUTPUT_RATE / 1_000_000
    )
    estimated_cost = input_cost + output_cost
    logger.info("Resume analysis successful")
    return {
        "candidate_name": result["candidate_name"],
        "score": result["score"],
        "matched_skills": result["matched_skills"],
        "missing_skills": result["missing_skills"],
        "reasoning": result["reasoning"],
        "token_usage": {
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "total_tokens": total_tokens
        },
        "estimated_cost_usd": round(
            estimated_cost, 8
        )
    }
