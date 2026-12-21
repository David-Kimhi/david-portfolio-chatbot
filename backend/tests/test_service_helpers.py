from backend.app.services.rag import blend_embedding, build_prompt, build_fallback_prompt


def test_prompt_helpers_shape_the_context_cleanly():
    prompt = build_prompt("What is David's experience with FastAPI?", ["Source one", "Source two"])
    assert '<source id="1">\nSource one\n</source>' in prompt
    assert '<source id="2">\nSource two\n</source>' in prompt
    assert "<visitor_question>\nWhat is David's experience with FastAPI?\n</visitor_question>" in prompt


def test_blend_embedding_normalizes_follow_up_context():
    blended = blend_embedding([1.0, 0.0], [0.0, 1.0])
    assert len(blended) == 2
    assert round(sum(value * value for value in blended), 6) == 1.0


def test_fallback_prompt_mentions_unrelated_questions():
    prompt = build_fallback_prompt("What is the weather today?")
    assert "couldn't find anything related" in prompt
    assert "What is the weather today?" in prompt
