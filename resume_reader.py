import pymupdf 
import re
import os
import tiktoken
def clean_text(text):
    """Clean extracted resume text."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(
        r"(?im)^\s*(?:page\s*)?\d+\s*(?:of\s*\d+)?\s*$",
        "",
        text
    )
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()
def read_resume(path):
    """
    Read PDF or TXT resume and return cleaned text.
    Handles invalid, empty, and scanned documents.
    """
    if not os.path.exists(path):
        raise FileNotFoundError(f"File not found: {path}")
    extension = os.path.splitext(path)[1].lower()
    if extension == ".pdf":
        text = ""
        try:
            with pymupdf.open(path) as document:
                if document.is_encrypted:
                    raise ValueError("PDF is password protected.")
                for page in document:
                    text += page.get_text() + "\n"
        except Exception as error:
            raise ValueError(f"Unable to read PDF: {error}")
        if not text.strip():
            raise ValueError(
                "Error - no text found (scanned or empty PDF)"
            )
    elif extension == ".txt":
        try:
            with open(path, "r", encoding="utf-8-sig") as file:
                text = file.read()
        except UnicodeDecodeError:
            raise ValueError("Text file encoding is not supported.")
        if not text.strip():
            raise ValueError("Error - empty text file.")
    else:
        raise ValueError("Unsupported file format. Use PDF or TXT.")
    cleaned_text = clean_text(text)
    if not cleaned_text:
        raise ValueError("Error - no usable text found.")
    return cleaned_text
def count_tokens(text):
    """Count tokens using the GPT-compatible tokenizer."""
    encoding = tiktoken.get_encoding("cl100k_base")
    return len(encoding.encode(text))
def analyze_resume(path):
    filename = os.path.basename(path)
    try:
        text = read_resume(path)
        characters = len(text)
        tokens = count_tokens(text)
        print(
            f"{filename}: "
            f"{characters} characters, "
            f"{tokens} tokens"
        )
    except (FileNotFoundError, ValueError) as error:
        print(f"{filename}: Error - {error}")
if __name__ == "__main__":
    import os
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    resume_folder = os.path.join(
        BASE_DIR,
        "AI-Resume-Analyze",
        "resumes"
    )
    print("Reading resumes from:", resume_folder)
    for filename in sorted(os.listdir(resume_folder)):
        if filename.lower().endswith((".pdf", ".txt")):
            path = os.path.join(resume_folder, filename)
            analyze_resume(path)
