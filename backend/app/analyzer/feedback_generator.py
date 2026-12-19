import json
import logging
import urllib.request
from typing import Dict, List

from backend.app.config import settings

logger = logging.getLogger(__name__)


def _build_prompt(jd_title, jd_text, resume_text, gaps, score) -> str:
    missing_skills = ", ".join(gaps.get("missing_skills", [])) or "None"
    missing_certs = ", ".join(gaps.get("missing_certs", [])) or "None"
    missing_projects = ", ".join(gaps.get("missing_projects", [])) or "None"
    return f"""You are a career coach helping a student improve their resume.
Job Role: {jd_title}
Resume Relevance Score: {score}/100

Job Description (excerpt):
{jd_text[:2500]}

Resume (excerpt):
{resume_text[:2500]}

Gaps identified:
- Missing Skills: {missing_skills}
- Missing Certifications: {missing_certs}
- Missing Project Types: {missing_projects}

Provide 3-5 specific, actionable suggestions for the student to improve their resume
for this role. Be encouraging but direct. Use bullet points."""


def _call_gemini(prompt: str) -> str:
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=settings.gemini_api_key)
    response = client.models.generate_content(
        model=settings.gemini_model,
        contents=prompt,
        config=types.GenerateContentConfig(temperature=0.4),
    )
    usage = getattr(response, "usage_metadata", None)
    if usage:
        logger.info("gemini tokens in=%s out=%s", usage.prompt_token_count, usage.candidates_token_count)
    return response.text.strip()


def _call_ollama(prompt: str) -> str:
    body = json.dumps({
        "model": settings.ollama_model,
        "prompt": prompt,
        "stream": False,
        "options": {"temperature": 0.4},
    }).encode()
    req = urllib.request.Request(
        f"{settings.ollama_base_url}/api/generate",
        data=body,
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=settings.llm_timeout_seconds) as r:
        data = json.loads(r.read())
    logger.info("ollama tokens in=%s out=%s", data.get("prompt_eval_count"), data.get("eval_count"))
    return data["response"].strip()


def generate_feedback(
    jd_title: str,
    jd_text: str,
    resume_text: str,
    gaps: Dict[str, List[str]],
    score: int,
    use_llm: bool = True,
) -> str:
    provider = settings.llm_provider.lower()
    if not use_llm or provider == "template":
        return _template_feedback(gaps, score)
    if provider == "gemini" and not settings.gemini_api_key:
        return _template_feedback(gaps, score)

    prompt = _build_prompt(jd_title, jd_text, resume_text, gaps, score)
    try:
        if provider == "ollama":
            return _call_ollama(prompt)
        return _call_gemini(prompt)
    except Exception:
        # Fall back to the template, but never fail silently again.
        logger.exception("LLM feedback failed (provider=%s); using template", provider)
        return _template_feedback(gaps, score)


def _template_feedback(gaps: Dict[str, List[str]], score: int) -> str:
    lines = [f"Your resume scored {score}/100 for this role. Here's how to improve:"]
    if gaps.get("missing_skills"):
        lines.append(f"- Develop or highlight these skills: {', '.join(gaps['missing_skills'])}.")
    if gaps.get("missing_certs"):
        lines.append(f"- Pursue these certifications: {', '.join(gaps['missing_certs'])}.")
    if gaps.get("missing_projects"):
        lines.append(f"- Add projects demonstrating: {', '.join(gaps['missing_projects'])}.")
    lines.append("- Use clear section headings and quantify achievements with metrics.")
    return "\n".join(lines)
