import io
import re
import logging

try:
    import pdfplumber
    HAS_PDFPLUMBER = True
except ImportError:
    HAS_PDFPLUMBER = False

try:
    from docx import Document
    HAS_DOCX = True
except ImportError:
    HAS_DOCX = False

logger = logging.getLogger(__name__)

DOMAIN_KEYWORDS = {
    'web_development': ['django', 'flask', 'react', 'javascript', 'html', 'css', 'rest api', 'api', 'template', 'node.js'],
    'mobile_development': ['android', 'ios', 'flutter', 'react native', 'kotlin', 'swift'],
    'data_science': ['machine learning', 'deep learning', 'tensorflow', 'pytorch', 'pandas', 'numpy', 'scikit-learn', 'nlp'],
    'devops': ['aws', 'docker', 'kubernetes', 'ci/cd', 'jenkins', 'ansible', 'terraform'],
    'database': ['sql', 'mysql', 'postgresql', 'mongodb', 'redis', 'sqlite', 'oracle']
}

def extract_text_from_pdf(file_obj):
    """Extract text from PDF using pdfplumber."""
    text = []
    try:
        if not HAS_PDFPLUMBER:
            logger.warning("pdfplumber not installed")
            return ""
        
        with pdfplumber.open(file_obj) as pdf:
            for page in pdf.pages:
                page_text = page.extract_text() or ''
                text.append(page_text)
        return '\n'.join(text)
    except Exception as e:
        logger.error(f"Error extracting PDF: {str(e)}")
        return ""

def extract_text_from_docx(file_obj):
    """Extract text from DOCX file."""
    try:
        if not HAS_DOCX:
            logger.warning("python-docx not installed")
            return ""
        
        from docx import Document
        doc = Document(file_obj)
        paragraphs = [p.text for p in doc.paragraphs]
        return '\n'.join(paragraphs)
    except Exception as e:
        logger.error(f"Error extracting DOCX: {str(e)}")
        return ""

def extract_text_from_txt(file_obj):
    """Extract text from TXT file."""
    try:
        return file_obj.read().decode(errors='replace')
    except Exception as e:
        logger.error(f"Error extracting TXT: {str(e)}")
        return ""

def extract_resume_text(uploaded_file):
    """Extract text from any resume format."""
    try:
        name = uploaded_file.name.lower()
        if name.endswith('.pdf'):
            return extract_text_from_pdf(uploaded_file)
        elif name.endswith('.docx'):
            return extract_text_from_docx(uploaded_file)
        else:
            return extract_text_from_txt(uploaded_file)
    except Exception as e:
        logger.error(f"Error extracting resume text: {str(e)}")
        return ""

def detect_domain_from_text(text):
    """
    Detect domain from resume text using keyword matching with word boundaries.
    Avoids false positives by using regex word boundaries.
    
    Returns: domain slug string or 'general' if none matched
    """
    if not text:
        return 'general'
    
    text_lower = text.lower()
    scores = {domain: 0 for domain in DOMAIN_KEYWORDS.keys()}
    
    for domain, keywords in DOMAIN_KEYWORDS.items():
        for kw in keywords:
            # Use word boundaries to avoid substring matches
            # E.g., 'api' won't match 'capital', 'sql' won't match 'consult'
            pattern = r'\b' + re.escape(kw) + r'\b'
            try:
                matches = len(re.findall(pattern, text_lower))
                scores[domain] += matches
            except re.error:
                logger.warning(f"Invalid regex pattern for keyword: {kw}")
                continue
    
    best = max(scores.items(), key=lambda kv: kv[1])
    
    if best[1] == 0:
        return 'general'
    
    return best[0]
