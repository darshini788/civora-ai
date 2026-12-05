import uuid
from ai_assistant.gemini import generate_text
from .department_matcher import match_department


def build_formal_request(citizen_name: str, scheme_name: str, problem_text: str) -> dict:
    dept, channel, subject, portal_url = match_department(problem_text, scheme_name)
    fallback_body = (
        f"Respected Sir/Madam,\n\n"
        f"I am {citizen_name}. Regarding '{scheme_name}', I am submitting the following issue for review:\n"
        f"{problem_text}\n\n"
        f"Kindly check my record/status and share an official update or reference number.\n\n"
        f"Sincerely,\n{citizen_name}"
    )
    prompt = (
        "Write a polite, formal, concise Indian government grievance request letter body (no placeholders in brackets).\n"
        f"Applicant: {citizen_name}\nDepartment: {dept}\nScheme: {scheme_name}\nIssue: {problem_text}"
    )
    letter_body = generate_text(prompt, fallback_body)
    req_id = f"NM-2026-{uuid.uuid4().hex[:5].upper()}"
    return {
        "request_id": req_id,
        "matched_department": dept,
        "channel_info": channel,
        "subject_line": subject,
        "portal_url": portal_url,
        "generated_letter": letter_body,
    }
