import os
import io
import json
import uuid
import asyncio
import logging
from pathlib import Path
from dotenv import load_dotenv
from fastapi import FastAPI, UploadFile, File, HTTPException
from pypdf import PdfReader
from docx import Document
from google import genai
from google.genai import errors as genai_errors
BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")
API_KEY = os.getenv("GEMINI_API_KEY")
if not API_KEY:
    raise RuntimeError("GEMINI_API_KEY is missing in .env")
MODEL_NAME = os.getenv(
    "GEMINI_MODEL",
    "gemini-3.5-flash-lite"
)
client = genai.Client(
    api_key=API_KEY,
    http_options={"timeout": 30000}
)
TOKEN_LIMIT = 10000
MAX_FILE_SIZE = 5 * 1024 * 1024
TIMEOUT = 30
MAX_RETRIES = 2
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)
app = FastAPI(
    title="Resume Analyzer - Task 2",
    description="Error Handling and Timeouts using Gemini AI",
    version="3.0.0"
)
@app.get("/health")
def health():
    return {
        "status": "healthy",
        "message": "Resume Analyzer API is running",
        "model": MODEL_NAME
    }
def validate_resume_tokens(resume_text):
    token_response = client.models.count_tokens(
        model=MODEL_NAME,
        contents=resume_text
    )
    token_count = token_response.total_tokens
    logger.info(
        f"Resume token count: {token_count}"
    )
    if token_count > TOKEN_LIMIT:
        raise HTTPException(
            status_code=413,
            detail="Resume is too large. Please upload a shorter resume."
        )
    return token_count
def extract_resume_text(content, content_type):
    if content_type == "application/pdf":
        reader = PdfReader(io.BytesIO(content))
        if reader.is_encrypted:
            raise ValueError("Encrypted PDF")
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
    raise HTTPException(
        status_code=415,
        detail="Only PDF, DOCX and TXT files are supported."
    )
async def call_gemini(prompt, request_id):
    for attempt in range(MAX_RETRIES + 1):
        try:
            logger.info(
                f"Gemini attempt {attempt + 1}: {request_id}"
            )
            response = await asyncio.wait_for(
                asyncio.to_thread(
                    client.models.generate_content,
                    model=MODEL_NAME,
                    contents=prompt,
                    config={
                        "response_mime_type": "application/json",
                        "temperature": 0.2
                    }
                ),
                timeout=TIMEOUT
            )
            if not response.text:
                raise ValueError("Empty Gemini response")
            result = json.loads(response.text)
            if not isinstance(result, dict):
                raise ValueError("Invalid JSON structure")
            if (
                isinstance(result.get("score"), bool)
                or not isinstance(result.get("score"), int)
                or not 0 <= result["score"] <= 100
            ):
                raise ValueError("Invalid score")
            if not isinstance(result.get("candidate_name"), str):
                raise ValueError("Invalid candidate name")
            if not isinstance(result.get("matched_skills"), list):
                raise ValueError("Invalid matched skills")
            if not isinstance(result.get("missing_skills"), list):
                raise ValueError("Invalid missing skills")
            if not isinstance(result.get("reasoning"), str):
                raise ValueError("Invalid reasoning")
            if not all(
                isinstance(x, str)
                for x in result["matched_skills"]
            ):
                raise ValueError("Invalid matched skill values")
            if not all(
                isinstance(x, str)
                for x in result["missing_skills"]
            ):
                raise ValueError("Invalid missing skill values")
            return result
        except asyncio.TimeoutError:
            logger.error(
                f"Gemini timeout: {request_id}"
            )
            if attempt == MAX_RETRIES:
                raise HTTPException(
                    status_code=503,
                    detail="AI service is taking too long. Please try again."
                )
        except json.JSONDecodeError:
            logger.error(
                f"Invalid JSON returned by Gemini: {request_id}"
            )
            if attempt == MAX_RETRIES:
                raise HTTPException(
                    status_code=502,
                    detail="AI returned an invalid response. Please try again."
                )
        except genai_errors.APIError as e:
            status_code = getattr(e, "code", None)
            logger.error(
                f"Gemini API error {status_code}: {request_id}"
            )
            if status_code == 429:
                if attempt == MAX_RETRIES:
                    raise HTTPException(
                        status_code=503,
                        detail="AI service is busy. Please try again later."
                    )
            elif status_code is not None and status_code >= 500:
                if attempt == MAX_RETRIES:
                    raise HTTPException(
                        status_code=502,
                        detail="AI service is temporarily unavailable. Please try again."
                    )
            else:
                if attempt == MAX_RETRIES:
                    raise HTTPException(
                        status_code=502,
                        detail="Unable to process your request right now."
                    )
        except ValueError as e:
            logger.error(
                f"Invalid Gemini response: {request_id}: {e}"
            )
            if attempt == MAX_RETRIES:
                raise HTTPException(
                    status_code=502,
                    detail="AI returned an invalid response. Please try again."
                )
        except Exception as e:
            logger.error(
                f"Unexpected Gemini error: {request_id}: {type(e).__name__}"
            )
            if attempt == MAX_RETRIES:
                raise HTTPException(
                    status_code=502,
                    detail="Unable to process your request right now."
                )
        if attempt < MAX_RETRIES:
            await asyncio.sleep(1)
    raise HTTPException(
        status_code=502,
        detail="Unable to process your request."
    )
@app.post("/analyze")
async def analyze_resume(
    resume: UploadFile = File(...)
):
    request_id = str(uuid.uuid4())
    logger.info(
        f"Request started: {request_id}"
    )
    try:
        allowed_types = {
            "application/pdf",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            "text/plain"
        }
        if resume.content_type not in allowed_types:
            raise HTTPException(
                status_code=415,
                detail="Only PDF, DOCX and TXT files are supported."
            )
        content = await resume.read(MAX_FILE_SIZE + 1)
        if len(content) > MAX_FILE_SIZE:
            raise HTTPException(
                status_code=413,
                detail="File exceeds the 5 MB limit."
            )
        if not content:
            raise HTTPException(
                status_code=400,
                detail="Uploaded resume is empty."
            )
        try:
            resume_text = extract_resume_text(
                content,
                resume.content_type
            )
        except HTTPException:
            raise
        except Exception:
            raise HTTPException(
                status_code=400,
                detail="Unable to extract text from resume."
            )
        if not resume_text.strip():
            raise HTTPException(
                status_code=400,
                detail="Resume contains no readable text."
            )
        try:
            token_count = validate_resume_tokens(
                resume_text
            )
        except HTTPException:
            raise
        except Exception as e:
            logger.error(
                f"Token counting failed: {request_id}: {type(e).__name__}"
            )
            raise HTTPException(
                status_code=502,
                detail="Unable to validate resume size. Please try again."
            )
        prompt = f"""
{{
    "candidate_name": "Candidate name",
    "score": 85,
    "matched_skills": ["Python", "FastAPI"],
    "missing_skills": ["AWS"],
    "reasoning": "Explain the resume analysis."
}}
{resume_text}
"""
        result = await call_gemini(
            prompt,
            request_id
        )
        logger.info(
            f"Request successful: {request_id}"
        )
        return {
            "request_id": request_id,
            "token_count": token_count,
            "result": result
        }
    except HTTPException:
        logger.warning(
            f"Request rejected: {request_id}"
        )
        raise
    except Exception as e:
        logger.exception(
            f"Request failed: {request_id}"
        )
        raise HTTPException(
            status_code=502,
            detail="Unable to process your resume. Please try again."
        )
