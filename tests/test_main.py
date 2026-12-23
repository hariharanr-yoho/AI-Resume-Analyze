import io
import json
import pytest
from fastapi.testclient import TestClient
from unittest.mock import patch, MagicMock
from main import app
client = TestClient(app)
SUCCESS_RESPONSE = {
    "candidate_name": "Rahul Kumar",
    "score": 85,
    "matched_skills": [
        "Python",
        "FastAPI",
        "SQL"
    ],
    "missing_skills": [
        "AWS"
    ],
    "reasoning": "Good Python development skills."
}
@patch("main.client.models.generate_content")
def test_successful_analysis(mock_gemini):
    mock_response = MagicMock()
    mock_response.text = json.dumps(SUCCESS_RESPONSE)
    mock_response.usage_metadata = None
    mock_gemini.return_value = mock_response
    response = client.post(
        "/analyze",
        data={
            "job_description": "Python Developer"
        },
        files={
            "resume": (
                "resume.txt",
                b"Python FastAPI SQL Git",
                "text/plain"
            )
        }
    )
    assert response.status_code == 200
    result = response.json()
    assert result["candidate_name"] == "Rahul Kumar"
    assert result["score"] == 85
    assert "Python" in result["matched_skills"]
    mock_gemini.assert_called_once()
@patch("main.client.models.generate_content")
def test_invalid_json_then_success(mock_gemini):
    invalid_response = MagicMock()
    invalid_response.text = "Invalid JSON"
    invalid_response.usage_metadata = None
    valid_response = MagicMock()
    valid_response.text = json.dumps(SUCCESS_RESPONSE)
    valid_response.usage_metadata = None
    mock_gemini.side_effect = [
        invalid_response,
        valid_response
    ]
    response = client.post(
        "/analyze",
        data={
            "job_description": "Python Developer"
        },
        files={
            "resume": (
                "resume.txt",
                b"Python FastAPI SQL",
                "text/plain"
            )
        }
    )
    assert response.status_code == 200
    assert mock_gemini.call_count == 2
    assert response.json()["score"] == 85
def test_empty_resume():
    response = client.post(
        "/analyze",
        data={
            "job_description": "Python Developer"
        },
        files={
            "resume": (
                "empty.txt",
                b"",
                "text/plain"
            )
        }
    )
    assert response.status_code == 400
    assert "empty" in response.json()["detail"].lower()
def test_wrong_file_type():
    response = client.post(
        "/analyze",
        data={
            "job_description": "Python Developer"
        },
        files={
            "resume": (
                "resume.jpg",
                b"fake image content",
                "image/jpeg"
            )
        }
    )
    assert response.status_code == 415
    assert "PDF, DOCX and TXT" in response.json()["detail"]
def test_invalid_pdf():
    response = client.post(
        "/analyze",
        data={
            "job_description": "Python Developer"
        },
        files={
            "resume": (
                "resume.pdf",
                b"This is not a PDF",
                "application/pdf"
            )
        }
    )
    assert response.status_code == 400
    assert "Invalid PDF" in response.json()["detail"]
def test_missing_resume():
    response = client.post(
        "/analyze",
        data={
            "job_description": "Python Developer"
        }
    )
    assert response.status_code == 400
def test_empty_job_description():
    response = client.post(
        "/analyze",
        data={
            "job_description": "   "
        },
        files={
            "resume": (
                "resume.txt",
                b"Python FastAPI",
                "text/plain"
            )
        }
    )
    assert response.status_code == 400
    assert "empty" in response.json()["detail"].lower()
@patch("main.client.models.generate_content")
def test_gemini_failure(mock_gemini):
    mock_gemini.side_effect = Exception(
        "Gemini service unavailable"
    )
    response = client.post(
        "/analyze",
        data={
            "job_description": "Python Developer"
        },
        files={
            "resume": (
                "resume.txt",
                b"Python FastAPI SQL",
                "text/plain"
            )
        }
    )
    assert response.status_code == 502

@patch("main.client.models.generate_content")
def test_invalid_gemini_score(mock_gemini):
    invalid_result = SUCCESS_RESPONSE.copy()
    invalid_result["score"] = 150
    mock_response = MagicMock()
    mock_response.text = json.dumps(invalid_result)
    mock_response.usage_metadata = None
    mock_gemini.return_value = mock_response
    response = client.post(
        "/analyze",
        data={
            "job_description": "Python Developer"
        },
        files={
            "resume": (
                "resume.txt",
                b"Python FastAPI SQL",
                "text/plain"
            )
        }
    )
    assert response.status_code == 502
def test_health_check():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"
