import json

import httpx
import pytest

from backend.research.copywriting import (
    ContentBrief, OpenAIContentWriter, SourceReference, VerifiedFact, validate_content_draft,
)


SOURCE = SourceReference("fed-release", "Federal Reserve", "https://www.federalreserve.gov/release",
                         "2026-12-11T07:00:00Z")
FACT = VerifiedFact("claim-rate", "The Federal Reserve published a policy statement.", ("fed-release",))


def valid_output():
    return {
        "content_angle": "Explain what the statement says",
        "feed_headline": "What changed in the Fed statement?",
        "feed_subheadline": "Facts first. Market view second.",
        "feed_points": ["The statement was published.", "The source is the Federal Reserve."],
        "feed_takeaway": "Read the official statement before drawing conclusions.",
        "interpretation_label": "Market view",
        "story_headline": "Fed update",
        "story_support": "What matters in the statement?",
        "story_takeaway": "Separate the release from market reaction.",
        "story_cta": "Follow VFX FOREX for clear market explainers.",
        "caption": "A clear breakdown of the latest official release. Educational content only.",
        "hashtags": ["#VFXForex", "#ForexEducation", "#CentralBanks", "#Macro", "#Trading"],
        "pinned_comment": "Which part should we explain next?",
        "poll_question": "What do you watch first?",
        "poll_options": ["Policy wording", "Market reaction"],
        "source_ids_used": ["fed-release"],
        "claim_ids_used": ["claim-rate"],
        "language_variants": {
            "tanglish": {"feed_headline": "Fed update enna solluthu?", "story_headline": "Fed update", "caption": "Simple ah breakdown."},
            "english": {"feed_headline": "What changed at the Fed?", "story_headline": "Fed update", "caption": "A clear market explainer."},
            "hindi": {"feed_headline": "फेड के बयान में क्या बदला?", "story_headline": "फेड अपडेट", "caption": "आसान भाषा में समझें।"},
        },
    }


def brief():
    return ContentBrief("Federal Reserve policy statement", "tanglish", (FACT,), (SOURCE,))


def test_valid_draft_keeps_three_language_variants_and_source_ids():
    draft = validate_content_draft(valid_output(), brief())
    assert draft.primary_language == "tanglish"
    assert set(draft.language_variants) == {"tanglish", "english", "hindi"}
    assert draft.source_ids_used == ("fed-release",)


def test_draft_rejects_invented_source_and_claim_ids():
    data = valid_output()
    data["source_ids_used"] = ["made-up-source"]
    with pytest.raises(ValueError, match="source ID"):
        validate_content_draft(data, brief())

    data = valid_output()
    data["claim_ids_used"] = ["made-up-claim"]
    with pytest.raises(ValueError, match="claim ID"):
        validate_content_draft(data, brief())


def test_brief_rejects_facts_without_source_provenance():
    bad = ContentBrief("Policy statement", "english",
                       (VerifiedFact("c1", "A fact", ("unknown",)),), (SOURCE,))
    with pytest.raises(ValueError, match="unknown source"):
        bad.validate()


def test_unverified_topic_requires_reviewed_evergreen_flag():
    bad = ContentBrief("Forex basics", "english", (), (), reviewed_evergreen=False)
    with pytest.raises(ValueError, match="reviewed evergreen"):
        bad.validate()


def test_evergreen_brief_is_allowed_without_news_sources():
    data = valid_output()
    data["source_ids_used"] = []
    data["claim_ids_used"] = []
    draft = validate_content_draft(data, ContentBrief(
        "Position sizing basics", "english", (), (), reviewed_evergreen=True
    ))
    assert draft.topic == "Position sizing basics"


def test_openai_writer_uses_responses_api_and_bearer_auth():
    output = valid_output()

    def handler(request):
        assert request.url.path == "/v1/responses"
        assert request.headers["Authorization"] == "Bearer secret"
        body = json.loads(request.content)
        assert body["model"] == "gpt-6.2-astra"
        return httpx.Response(200, json={"output": [{
            "type": "message", "content": [{"type": "output_text", "text": json.dumps(output)}]
        }]})

    client = httpx.Client(transport=httpx.MockTransport(handler), follow_redirects=False)
    try:
        draft = OpenAIContentWriter("secret", client=client).generate(brief())
        assert draft.feed_headline == output["feed_headline"]
    finally:
        client.close()


def test_writer_requires_api_key_and_rejects_non_json_output():
    with pytest.raises(RuntimeError, match="OPENAI_API_KEY"):
        OpenAIContentWriter(None).generate(brief())

    def handler(request):
        return httpx.Response(200, json={"output": [{
            "type": "message", "content": [{"type": "output_text", "text": "not json"}]
        }]})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    try:
        with pytest.raises(ValueError, match="valid JSON"):
            OpenAIContentWriter("secret", client=client).generate(brief())
    finally:
        client.close()

def test_writer_accepts_json_fenced_response():
    output = valid_output()

    def handler(request):
        return httpx.Response(200, json={"output": [{
            "type": "message",
            "content": [{"type": "output_text", "text": " ```json\n" + json.dumps(output) + "\n``` "}]
        }]})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    try:
        assert OpenAIContentWriter("secret", client=client).generate(brief()).topic == brief().topic
    finally:
        client.close()


def test_model_cannot_return_non_string_provenance_ids():
    data = valid_output()
    data["source_ids_used"] = [{"invented": "id"}]
    with pytest.raises(ValueError, match="list of strings"):
        validate_content_draft(data, brief())
