import re
import os
import logging
from pathlib import Path

# Optional imports with fallbacks
try:
    import PyPDF2
    HAS_PYPDF2 = True
except ImportError:
    HAS_PYPDF2 = False

try:
    from docx import Document
    HAS_DOCX = True
except ImportError:
    HAS_DOCX = False

try:
    import pdfplumber
    HAS_PDFPLUMBER = True
except ImportError:
    HAS_PDFPLUMBER = False

logger = logging.getLogger(__name__)

# ==================================================
# DOMAIN-BASED SKILLS (ATS KEYWORDS) - IMPROVED
# ==================================================
DOMAIN_SKILLS = {
    "django": [
        "python", "django", "rest api", "api", "postgresql",
        "mysql", "html", "css", "javascript", "git", "drf",
        "orm", "celery", "asynchronous"
    ],
    "web": [
        "html", "css", "javascript", "bootstrap", "tailwind",
        "react", "vue", "angular", "typescript", "webpack", "node.js"
    ],
    "app": [
        "flutter", "dart", "android", "ios", "kotlin", "swift",
        "firebase", "react native", "mobile"
    ],
    "ml": [
        "python", "machine learning", "deep learning", "tensorflow",
        "pytorch", "scikit-learn", "pandas", "numpy", "nlp"
    ],
    "data": [
        "sql", "python", "pandas", "numpy", "power bi", "tableau",
        "excel", "apache spark", "hadoop", "analytics"
    ]
}

# ==================================================
# STEP 1: EXTRACT TEXT FROM RESUME (ROBUST)
# ==================================================
def extract_text_from_resume(file_path):
    """
    Extract text from PDF, DOCX, or TXT files with error handling.
    Tries multiple libraries for PDFs.
    """
    if not os.path.exists(file_path):
        logger.error(f"File not found: {file_path}")
        return ""
    
    try:
        file_ext = Path(file_path).suffix.lower()
        
        if file_ext == ".pdf":
            return _extract_pdf_text(file_path)
        
        elif file_ext == ".docx":
            return _extract_docx_text(file_path)
        
        elif file_ext in [".txt", ".text"]:
            return _extract_txt_text(file_path)
        
        else:
            logger.warning(f"Unsupported file format: {file_ext}")
            return ""
    
    except Exception as e:
        logger.error(f"Error extracting text from {file_path}: {str(e)}")
        return ""


def _extract_pdf_text(file_path):
    """Extract text from PDF using available library."""
    text = ""
    
    # Try pdfplumber first (more reliable)
    if HAS_PDFPLUMBER:
        try:
            import pdfplumber
            with pdfplumber.open(file_path) as pdf:
                for page in pdf.pages:
                    text += page.extract_text() or ""
            return text.strip()
        except Exception as e:
            logger.warning(f"pdfplumber failed: {str(e)}")
    
    # Fallback to PyPDF2
    if HAS_PYPDF2:
        try:
            with open(file_path, "rb") as f:
                reader = PyPDF2.PdfReader(f)
                for page in reader.pages:
                    text += page.extract_text() or ""
            return text.strip()
        except Exception as e:
            logger.warning(f"PyPDF2 failed: {str(e)}")
    
    logger.error("No PDF extraction library available (install pdfplumber or PyPDF2)")
    return ""


def _extract_docx_text(file_path):
    """Extract text from DOCX file."""
    if not HAS_DOCX:
        logger.error("python-docx not installed. Install with: pip install python-docx")
        return ""
    
    try:
        from docx import Document
        doc = Document(file_path)
        return '\n'.join([p.text for p in doc.paragraphs])
    except Exception as e:
        logger.error(f"Error extracting DOCX: {str(e)}")
        return ""


def _extract_txt_text(file_path):
    """Extract text from TXT file."""
    try:
        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
            return f.read().strip()
    except Exception as e:
        logger.error(f"Error extracting TXT: {str(e)}")
        return ""


# ==================================================
# STEP 2: CLEAN & NORMALIZE TEXT
# ==================================================
def clean_text(text):
    """Clean and normalize text for processing."""
    text = text.lower()
    text = re.sub(r"\s+", " ", text)   # remove extra spaces
    text = re.sub(r"[^a-z0-9\s\.\+\#\-]", "", text)  # remove special chars but keep some tech symbols
    return text.strip()


# ==================================================
# STEP 3: EXTRACT SKILLS (DOMAIN-AWARE, WITH WORD BOUNDARIES)
# ==================================================
def extract_skills(text, domain):
    """
    Extract skills using word boundaries to avoid false positives.
    E.g., 'sql' won't match 'consult', 'api' won't match 'capital'
    """
    domain = domain.lower()
    skills = DOMAIN_SKILLS.get(domain, [])
    found_skills = []
    
    for skill in skills:
        # Use word boundaries for exact matches
        # Replace spaces with word boundary for multi-word skills
        pattern = r'\b' + re.escape(skill) + r'\b'
        if re.search(pattern, text):
            found_skills.append(skill)
    
    return list(set(found_skills))  # remove duplicates


# ==================================================
# STEP 4: EXTRACT EXPERIENCE (IMPROVED)
# ==================================================
def extract_experience_years(text):
    """
    Extract total years of experience from resume text.
    More robust patterns to avoid false positives.
    """
    # Patterns: "3 years", "5+ years", "2 yrs", "experience of 3 years"
    patterns = [
        r"(\d+)\+?\s+years\s+(?:of\s+)?(?:experience|expertise)",
        r"(\d+)\+?\s+yrs",
        r"experience\s+of\s+(\d+)\s+years",
        r"(\d+)\s+years\s+(?:of\s+)?(?:experience|work)",
    ]
    
    years = []
    for pattern in patterns:
        matches = re.findall(pattern, text)
        for match in matches:
            try:
                year_val = int(match)
                # Filter unrealistic values (0-60 years)
                if 0 < year_val <= 60:
                    years.append(year_val)
            except (ValueError, TypeError):
                pass
    
    # Return max experience found, or 0
    return max(years) if years else 0


# ==================================================
# STEP 5: MAIN PARSER (CALLED FROM VIEWS)
# ==================================================
def parse_resume(file_path, domain):
    """
    Parse resume and extract skills + experience.
    Returns dict with skills, matched count, and years of experience.
    """
    try:
        raw_text = extract_text_from_resume(file_path)
        
        if not raw_text:
            logger.warning(f"No text extracted from {file_path}")
            return {
                "skills": [],
                "matched_skills": 0,
                "total_required_skills": len(DOMAIN_SKILLS.get(domain.lower(), [])),
                "experience_years": 0,
                "error": "Could not extract text from resume"
            }
        
        cleaned_text = clean_text(raw_text)
        skills = extract_skills(cleaned_text, domain)
        experience_years = extract_experience_years(cleaned_text)
        
        return {
            "skills": skills,
            "matched_skills": len(skills),
            "total_required_skills": len(DOMAIN_SKILLS.get(domain.lower(), [])),
            "experience_years": experience_years,
            "error": None
        }
    
    except Exception as e:
        logger.error(f"Error parsing resume: {str(e)}")
        return {
            "skills": [],
            "matched_skills": 0,
            "total_required_skills": 0,
            "experience_years": 0,
            "error": str(e)
        }


# ==================================================
# STEP 6: ATS SCORE CALCULATION (IMPROVED)
# ==================================================
def calculate_ats_score(parsed_data):
    """
    Calculate ATS score based on skill matches and experience.
    Returns percentage (0-100).
    """
    if parsed_data.get("error"):
        return 0.0
    
    total = parsed_data.get("total_required_skills", 0)
    matched = parsed_data.get("matched_skills", 0)
    
    if total == 0:
        return 0.0
    
    # Base score from skills (70% weight)
    skill_score = (matched / total) * 70
    
    # Bonus from experience (30% weight) - 1 point per year (capped at 30)
    experience_bonus = min(parsed_data.get("experience_years", 0) * 3, 30)
    
    total_score = skill_score + experience_bonus
    
    return round(min(total_score, 100), 2)  # Cap at 100