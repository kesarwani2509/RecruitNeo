"""One upload without a jd_id must not trigger one LLM call per job description."""
import backend.app.analyzer.feedback_generator as fg


def test_use_llm_false_never_calls_llm(monkeypatch):
    def boom(prompt):
        raise AssertionError("LLM should not be called")
    monkeypatch.setattr(fg, "_call_gemini", boom)
    monkeypatch.setattr(fg, "_call_ollama", boom)
    monkeypatch.setattr(fg.settings, "gemini_api_key", "x")
    out = fg.generate_feedback("Role", "jd", "cv", {"missing_skills": ["sql"]}, 50, use_llm=False)
    assert "sql" in out


def test_ollama_provider_used(monkeypatch):
    monkeypatch.setattr(fg.settings, "llm_provider", "ollama")
    monkeypatch.setattr(fg, "_call_ollama", lambda p: "from-ollama")
    assert fg.generate_feedback("Role", "jd", "cv", {}, 50) == "from-ollama"
