import PyPDF2
import os

# ── Skill categories ────────────────────────────────────────────────────────
KNOWN_SKILLS = {
    "Programming Languages": ["python", "java", "c++", "c#", "javascript", "typescript",
                               "ruby", "php", "swift", "kotlin", "go", "rust", "r"],
    "Web Technologies":      ["html", "css", "react", "angular", "vue", "node.js", "django",
                               "flask", "spring", "bootstrap", "jquery", "rest api"],
    "Database":              ["sql", "mysql", "postgresql", "mongodb", "sqlite", "oracle",
                               "redis", "firebase"],
    "Data Science / AI":     ["machine learning", "deep learning", "tensorflow", "keras",
                               "pytorch", "scikit-learn", "pandas", "numpy", "matplotlib",
                               "nlp", "computer vision", "data analysis"],
    "Cloud / DevOps":        ["aws", "azure", "gcp", "docker", "kubernetes", "ci/cd",
                               "jenkins", "git", "github", "linux"],
    "Soft Skills":           ["communication", "teamwork", "leadership", "problem solving",
                               "time management", "critical thinking"],
}

IMPORTANT_MISSING_SUGGESTIONS = {
    "git":            "Add version control experience (Git/GitHub) – highly valued by employers.",
    "sql":            "Include database skills like SQL or any RDBMS.",
    "python":         "Python is in high demand – highlight it if you know it.",
    "communication":  "Mention soft skills such as communication & teamwork.",
    "docker":         "Cloud/DevOps skills like Docker or AWS can boost your profile.",
    "machine learning": "AI/ML knowledge is a great addition for tech roles.",
}


def extract_text(filepath):
    """Extract plain text from a PDF file."""
    text = ""
    try:
        with open(filepath, "rb") as f:
            reader = PyPDF2.PdfReader(f)
            for page in reader.pages:
                page_text = page.extract_text()
                if page_text:
                    text += page_text + "\n"
    except Exception as e:
        text = f"[Error reading PDF: {e}]"
    return text


def analyze_resume(text):
    """
    Analyze extracted resume text.
    Returns a dict with:
      - found_skills   : {category: [skill, ...]}
      - missing_skills : [skill, ...]
      - suggestions    : [str, ...]
      - word_count     : int
    """
    lower_text = text.lower()

    found_skills = {}
    all_found_flat = []

    for category, skills in KNOWN_SKILLS.items():
        found = [s for s in skills if s in lower_text]
        if found:
            found_skills[category] = found
            all_found_flat.extend(found)

    # Missing important skills
    missing = [s for s in IMPORTANT_MISSING_SUGGESTIONS if s not in all_found_flat]

    # Build suggestions
    suggestions = []
    for skill in missing:
        suggestions.append(IMPORTANT_MISSING_SUGGESTIONS[skill])

    word_count = len(text.split())

    if word_count < 200:
        suggestions.append("Your resume seems very short. Aim for at least 300–500 words.")
    if word_count > 1000:
        suggestions.append("Your resume is quite long. Keep it concise (1–2 pages recommended).")
    if not any(kw in lower_text for kw in ["project", "experience", "internship"]):
        suggestions.append("Add a Projects or Experience section to stand out.")
    if not any(kw in lower_text for kw in ["education", "degree", "university", "college"]):
        suggestions.append("Include an Education section with your degree details.")

    if not suggestions:
        suggestions.append("Great resume! Keep it updated with your latest projects and skills.")

    return {
        "found_skills":  found_skills,
        "missing_skills": [IMPORTANT_MISSING_SUGGESTIONS[s][:40] + "…" for s in missing],
        "suggestions":   suggestions,
        "word_count":    word_count,
    }
