import os
import pymupdf
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
RESUME_FOLDER = os.path.join(BASE_DIR, "resumes")
os.makedirs(RESUME_FOLDER, exist_ok=True)
samples = [
    ("resume_01.pdf", "Arun Kumar", "Python Developer"),
    ("resume_02.pdf", "Priya Sharma", "Data Analyst"),
    ("resume_03.pdf", "Rahul Das", "Java Developer"),
    ("resume_04.pdf", "Sneha Rao", "Web Developer"),
    ("resume_05.txt", "Kiran Patel", "ML Engineer"),
    ("resume_06.txt", "Divya Singh", "Software Tester"),
    ("resume_07.txt", "Vikram Nair", "Cloud Engineer"),
    ("resume_08.txt", "Meera Joshi", "UI UX Designer")
]
for filename, name, role in samples:
    content = f"""
RESUME
Name: {name}
Email: candidate@example.com
Professional Summary:
Experienced {role} with practical project knowledge.
Education:
Bachelor's Degree in Computer Science.
Technical Skills:
Python, SQL, HTML, CSS, JavaScript, Git.
Work Experience:
Two years of professional experience.
Projects:
Developed and maintained software applications.
"""
    path = os.path.join(RESUME_FOLDER, filename)
    if filename.endswith(".pdf"):
        doc = pymupdf.open()
        page = doc.new_page()
        page.insert_textbox(
            pymupdf.Rect(50, 50, 550, 750),
            content,
            fontsize=11
        )
        doc.save(path)
        doc.close()
    else:
        with open(path, "w", encoding="utf-8") as file:
            file.write(content)
    print("Created:", filename)
print("\nAll 8 resumes generated successfully!")
