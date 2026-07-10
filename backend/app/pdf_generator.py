import os
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from app.config import settings

def clean_text(text: str) -> str:
    if not isinstance(text, str):
        return str(text)
    replacements = {
        '\u2018': "'", '\u2019': "'",
        '\u201c': '"', '\u201d': '"',
        '\u2013': '-', '\u2014': '-',
        '\u2026': '...', '\u00a0': ' ',
    }
    for k, v in replacements.items():
        text = text.replace(k, v)
    return text.encode('ascii', 'xmlcharrefreplace').decode('ascii')

def generate_pdf_document(filename: str, title: str, elements_data: list) -> str:
    file_path = os.path.join(settings.STATIC_DIR, "downloads", filename)
    doc = SimpleDocTemplate(
        file_path,
        pagesize=letter,
        rightMargin=40,
        leftMargin=40,
        topMargin=40,
        bottomMargin=40
    )

    styles = getSampleStyleSheet()
    
    # Custom professional styles
    title_style = ParagraphStyle(
        'DocTitle',
        parent=styles['Heading1'],
        fontName='Helvetica-Bold',
        fontSize=22,
        leading=26,
        textColor=colors.HexColor('#1F2833'),
        spaceAfter=15
    )
    
    heading_style = ParagraphStyle(
        'DocHeading',
        parent=styles['Heading2'],
        fontName='Helvetica-Bold',
        fontSize=15,
        leading=18,
        textColor=colors.HexColor('#45A29E'),
        spaceBefore=12,
        spaceAfter=6
    )

    body_style = ParagraphStyle(
        'DocBody',
        parent=styles['BodyText'],
        fontName='Helvetica',
        fontSize=10.5,
        leading=14.5,
        textColor=colors.HexColor('#333333'),
        spaceAfter=8
    )

    bullet_style = ParagraphStyle(
        'DocBullet',
        parent=styles['Bullet'],
        fontName='Helvetica',
        fontSize=10,
        leading=14,
        textColor=colors.HexColor('#333333'),
        leftIndent=15,
        firstLineIndent=-10,
        spaceAfter=5
    )

    story = []
    
    # Header block
    story.append(Paragraph(title, title_style))
    story.append(Spacer(1, 10))
    
    # Draw simple divider line
    divider = Table([['']], colWidths=[530])
    divider.setStyle(TableStyle([
        ('LINEBELOW', (0,0), (-1,-1), 1.5, colors.HexColor('#45A29E')),
        ('BOTTOMPADDING', (0,0), (-1,-1), 0),
        ('TOPPADDING', (0,0), (-1,-1), 0),
    ]))
    story.append(divider)
    story.append(Spacer(1, 15))

    for item in elements_data:
        type_ = item.get("type")
        content = item.get("content")
        
        if type_ == "heading":
            story.append(Paragraph(clean_text(content), heading_style))
        elif type_ == "body":
            story.append(Paragraph(clean_text(content), body_style))
        elif type_ == "bullet":
            story.append(Paragraph(f"&bull; {clean_text(content)}", bullet_style))
        elif type_ == "spacer":
            story.append(Spacer(1, content))
            
    doc.build(story)
    return file_path

def generate_summary_pdf(video_id: str, summary_data: dict) -> str:
    filename = f"summary_{video_id}.pdf"
    elements = []
    
    elements.append({"type": "heading", "content": "Executive Summary"})
    elements.append({"type": "body", "content": summary_data.get("tldr", "")})
    elements.append({"type": "spacer", "content": 10})
    
    elements.append({"type": "heading", "content": "Key Bullet Points"})
    for pt in summary_data.get("bullet_points", []):
        elements.append({"type": "bullet", "content": pt})
        
    elements.append({"type": "spacer", "content": 10})
    elements.append({"type": "heading", "content": "Important Highlights"})
    for kp in summary_data.get("key_points", []):
        elements.append({"type": "bullet", "content": kp})
        
    return generate_pdf_document(filename, "Video Study Summary", elements)

def generate_notes_pdf(video_id: str, notes_data: dict) -> str:
    filename = f"notes_{video_id}.pdf"
    elements = []
    
    sections = notes_data.get("sections", [])
    for sec in sections:
        elements.append({"type": "heading", "content": sec.get("title", "Section")})
        for bullet in sec.get("content", []):
            elements.append({"type": "bullet", "content": bullet})
        elements.append({"type": "spacer", "content": 8})
        
    return generate_pdf_document(filename, "Structured Study Notes", elements)

def generate_quiz_pdf(video_id: str, quiz_data: list) -> str:
    filename = f"quiz_{video_id}.pdf"
    elements = []
    
    elements.append({"type": "heading", "content": "Interactive Practice Quiz"})
    elements.append({"type": "spacer", "content": 5})
    
    for i, q in enumerate(quiz_data, 1):
        elements.append({"type": "body", "content": f"<b>Q{i}. {q.get('question')}</b>"})
        options = q.get("options", [])
        for opt in options:
            elements.append({"type": "bullet", "content": opt})
        elements.append({"type": "spacer", "content": 10})
        
    elements.append({"type": "spacer", "content": 15})
    elements.append({"type": "heading", "content": "Answer Key"})
    for i, q in enumerate(quiz_data, 1):
        elements.append({"type": "body", "content": f"<b>Q{i} Answer:</b> {q.get('answer')}"})
        
    return generate_pdf_document(filename, "Practice Evaluation Quiz", elements)
