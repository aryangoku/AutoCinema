import copy
import json
import threading
import time
import uuid
from pathlib import Path

import httpx
import pytest
from test_runtime import request as api_request

from backend.authoring.gateway import Gateway
from backend.authoring.jobs import JobManager
from backend.authoring.models import Budget, DraftRequest, EvidencePlan, StoryBible, Usage
from backend.authoring.pipeline import Pipeline
from backend.authoring.provider import AuthoringError, OllamaProvider, Reply
from backend.authoring.world import assemble, graph_issues
from backend.compiler.package import load_package
from backend.engine.models import digest
from backend.runtime.api import Runtime

FIXTURE = json.loads(
    (Path(__file__).parent / "fixtures/authoring.json").read_text(encoding="utf-8")
)
BIBLE = StoryBible.model_validate(FIXTURE["bible"])
PLAN = EvidencePlan.model_validate(FIXTURE["plan"])
DRAFT = {"status": "ok", "reason": "", "bible": FIXTURE["bible"]}


class ScriptedProvider:
    identity = "test-v1"
    name = "test"
    model = "scripted"
    live = False
    input_usd_per_million = 0.0
    output_usd_per_million = 0.0

    def __init__(self, *answers):
        self.answers = list(answers)
        self.calls = []

    def generate(self, system, prompt, schema, **kwargs):
        self.calls.append(
            {"system": system, "prompt": json.loads(prompt), "schema": schema, **kwargs}
        )
        if not self.answers:
            raise AssertionError("Unexpected provider call")
        value = self.answers.pop(0)
        if isinstance(value, Exception):
            raise value
        if callable(value):
            return value(kwargs)
        if isinstance(value, Reply):
            return value
        return Reply(
            value if isinstance(value, str) else json.dumps(value),
            Usage(input_tokens=100, output_tokens=120),
        )


def draft_request(**kwargs):
    return DraftRequest(
        request_id=uuid.uuid4().hex,
        premise="The harbor bell falls silent during a relief shipment.",
        **kwargs,
    )


def pipeline(tmp_path, provider, budget=None, previous=None):
    events = []
    gateway = Gateway(provider, budget or Budget(), tmp_path / "cache", threading.Event(), previous)
    return Pipeline(gateway, lambda s, m, d: events.append((s, m, d))), events


def wait(manager):
    manager.worker.join(timeout=15)
    assert not manager.worker.is_alive(), "Authoring worker did not finish"


def test_original_story_compiles_with_frozen_truth_and_redacted_preview(tmp_path):
    provider = ScriptedProvider(DRAFT, FIXTURE["plan"])
    manager = JobManager(tmp_path / "jobs", tmp_path / "worlds", lambda: provider)
    original = draft_request()
    job_id = manager.create(original)["job_id"]
    wait(manager)
    reviewed = manager.get(job_id)
    assert reviewed["status"] == "AWAITING_REVIEW"
    assert reviewed["preview"]["title"] == BIBLE.title
    assert len(provider.calls) == 1
    text = json.dumps(reviewed)
    for private in ("secret_truth", "private_goal", "bible", BIBLE.secret_truth):
        assert private not in text
    assert manager.create(original)["job_id"] == job_id
    manager.compile(job_id)
    wait(manager)
    ready = manager.get(job_id)
    assert ready["status"] == "READY"
    assert ready["usage"]["calls"] == 2  # budget spans review and build
    world, _, report = load_package(tmp_path / "worlds" / ready["build_id"])
    assert world["truth"]["summary"] == BIBLE.secret_truth
    assert report["status"] == "PASS" and len(report["witnesses"]) == 2
    assert manager.compile(job_id)["build_id"] == ready["build_id"]
    manager.close()


def test_schema_failure_receives_real_diagnostic_then_repairs(tmp_path):
    provider = ScriptedProvider({"oops": "ignored"}, DRAFT)
    runner, events = pipeline(tmp_path, provider)
    assert runner.draft(draft_request()) == BIBLE
    repair_context = provider.calls[1]["prompt"]["context"]
    assert any(e["path"] == "status" for e in repair_context["validation_errors"])
    assert any(e[0] == "validation_failed" for e in events)


def test_schema_repairs_stop_after_two_and_never_publish(tmp_path):
    provider = ScriptedProvider({}, {}, {})
    runner, _ = pipeline(tmp_path, provider)
    with pytest.raises(AuthoringError, match="after two repairs"):
        runner.draft(draft_request())
    assert len(provider.calls) == 3
    assert not list((tmp_path / "cache").glob("*.json"))


def test_dependency_cycle_repair_preserves_all_narrative(tmp_path):
    blocked = copy.deepcopy(FIXTURE["plan"])
    blocked["manifest"]["requires"] = ["journal"]
    blocked["journal"]["requires"] = ["manifest"]
    issues = graph_issues(BIBLE, EvidencePlan.model_validate(blocked), 1042)
    fields = issues[0]["fields"]
    provider = ScriptedProvider(blocked, dict.fromkeys(fields, []))
    runner, events = pipeline(tmp_path, provider)
    package, fixed = runner.build(draft_request(), BIBLE, tmp_path / "worlds")
    world, _, report = load_package(package)
    assert report["status"] == "PASS"
    assert world["truth"]["summary"] == BIBLE.secret_truth
    for role, clue in fixed.model_dump().items():
        assert clue["text"] == blocked[role]["text"]
        assert clue["name"] == blocked[role]["name"]
    assert provider.calls[1]["prompt"]["context"]["diagnostics"] == issues
    assert any(e[0] == "repair" for e in events)


def test_optional_unreachable_clue_is_repaired_too(tmp_path):
    blocked = copy.deepcopy(FIXTURE["plan"])
    blocked["archive"]["requires"] = ["archive"]
    issues = graph_issues(BIBLE, EvidencePlan.model_validate(blocked), 1042)
    assert issues and "archive" in issues[0]["fields"]


def test_repair_cannot_modify_frozen_truth(tmp_path):
    blocked = PLAN.model_copy(
        update={"manifest": PLAN.manifest.model_copy(update={"requires": ["manifest"]})}
    )
    provider = ScriptedProvider({"manifest": [], "secret_truth": "Injected replacement"})
    runner, _ = pipeline(tmp_path, provider)
    with pytest.raises(AuthoringError, match="outside the allowed repair"):
        runner.repair_graph(draft_request(), blocked, graph_issues(BIBLE, blocked, 1042))


def test_repaired_graph_must_pass_again(tmp_path):
    blocked = copy.deepcopy(FIXTURE["plan"])
    blocked["manifest"]["requires"] = ["manifest"]
    provider = ScriptedProvider(blocked, {"manifest": ["manifest"]}, {"manifest": ["manifest"]})
    runner, _ = pipeline(tmp_path, provider)
    with pytest.raises(AuthoringError, match="after two repairs"):
        runner.build(draft_request(), BIBLE, tmp_path / "worlds")
    assert not (tmp_path / "worlds").exists()


def test_unsupported_premise_stops_without_evidence_or_fallback(tmp_path):
    provider = ScriptedProvider(
        {"status": "unsupported", "reason": "A spaceship needs a different kit.", "bible": None}
    )
    runner, _ = pipeline(tmp_path, provider)
    with pytest.raises(AuthoringError) as failure:
        runner.draft(draft_request())
    assert failure.value.code == "UNSUPPORTED_PREMISE"
    assert len(provider.calls) == 1


def test_cache_is_validated_and_identity_scoped(tmp_path):
    first = ScriptedProvider(DRAFT, FIXTURE["plan"])
    runner, _ = pipeline(tmp_path, first)
    request = draft_request()
    bible = runner.draft(request)
    package, _ = runner.build(request, bible, tmp_path / "worlds")
    cached, _ = pipeline(tmp_path, ScriptedProvider())
    assert cached.draft(request) == bible
    assert cached.build(request, bible, tmp_path / "worlds")[0] == package
    assert cached.gateway.ledger.data["cache_hits"] == 2
    assert cached.gateway.ledger.data["calls"] == 0
    newer = ScriptedProvider(DRAFT)
    newer.identity = "test-v2"
    changed, _ = pipeline(tmp_path, newer)
    changed.draft(request)
    assert len(newer.calls) == 1
    for path in (tmp_path / "cache").glob("*.json"):
        path.write_text('{"value": {}, "hash": "bad"}', encoding="utf-8")
    repaired, _ = pipeline(tmp_path, ScriptedProvider(DRAFT))
    assert repaired.draft(request) == bible
    assert repaired.gateway.ledger.data["calls"] == 1


def test_hash_valid_but_schema_invalid_cache_does_not_bypass_gate(tmp_path):
    provider = ScriptedProvider(DRAFT)
    runner, _ = pipeline(tmp_path, provider)
    runner.gateway.save_cache("key", {"unexpected": True})
    assert runner.gateway.cached("key") == {"unexpected": True}
    request = draft_request()
    runner.draft(request)
    path = next(p for p in (tmp_path / "cache").glob("*.json") if p.stem != "key")
    path.write_text(json.dumps({"value": {}, "hash": digest({})}), encoding="utf-8")
    next_run, _ = pipeline(tmp_path, ScriptedProvider(DRAFT))
    assert next_run.draft(request) == BIBLE
    assert next_run.gateway.ledger.data["calls"] == 1


@pytest.mark.parametrize(
    "budget", [Budget(max_calls=1), Budget(max_total_tokens=500), Budget(max_seconds=0.001)]
)
def test_budgets_prevent_unbounded_requests(tmp_path, budget):
    provider = ScriptedProvider(DRAFT, FIXTURE["plan"])
    runner, _ = pipeline(tmp_path, provider, budget)
    if budget.max_seconds < 1:
        time.sleep(0.01)
    with pytest.raises(AuthoringError) as failure:
        bible = runner.draft(draft_request())
        runner.build(draft_request(), bible, tmp_path / "worlds")
    assert failure.value.code == "BUDGET_EXHAUSTED"
    assert len(provider.calls) <= 1


def test_paid_provider_cannot_cross_zero_spend_budget(tmp_path):
    provider = ScriptedProvider(DRAFT)
    provider.input_usd_per_million = 1.0
    runner, _ = pipeline(tmp_path, provider)
    with pytest.raises(AuthoringError) as failure:
        runner.draft(draft_request())
    assert failure.value.code == "BUDGET_EXHAUSTED"
    assert not provider.calls


@pytest.mark.parametrize("rate", [float("nan"), float("inf"), -1.0])
def test_invalid_provider_pricing_rejected(tmp_path, rate):
    provider = ScriptedProvider()
    provider.input_usd_per_million = rate
    with pytest.raises(AuthoringError):
        pipeline(tmp_path, provider)


def test_transient_retry_retains_uncertain_usage_reservation(tmp_path):
    provider = ScriptedProvider(AuthoringError("TIMEOUT", "Timeout", retryable=True), DRAFT)
    runner, _ = pipeline(tmp_path, provider)
    assert runner.draft(draft_request()) == BIBLE
    usage = runner.gateway.ledger.snapshot()
    assert usage["calls"] == 2 and usage["uncertain_calls"] == 1
    assert usage["output_tokens"] == 1800 + 120


def test_output_truncation_is_not_cached_or_published(tmp_path):
    provider = ScriptedProvider(Reply("{}", Usage(input_tokens=1, output_tokens=1800), False))
    runner, _ = pipeline(tmp_path, provider)
    with pytest.raises(AuthoringError) as failure:
        runner.draft(draft_request())
    assert failure.value.code == "OUTPUT_LIMIT"
    assert not list((tmp_path / "cache").glob("*.json"))


def test_cancellation_prevents_calls(tmp_path):
    runner, _ = pipeline(tmp_path, ScriptedProvider())
    runner.gateway.cancel.set()
    with pytest.raises(AuthoringError) as failure:
        runner.draft(draft_request())
    assert failure.value.code == "CANCELLED"


def test_busy_cancel_retry_and_idempotency(tmp_path):
    entered = threading.Event()

    def block(kwargs):
        entered.set()
        assert kwargs["cancel"].wait(5)
        raise AuthoringError("CANCELLED", "Generation cancelled.")

    provider = ScriptedProvider(block, DRAFT)
    manager = JobManager(tmp_path / "jobs", tmp_path / "worlds", lambda: provider)
    original = draft_request()
    job_id = manager.create(original)["job_id"]
    assert entered.wait(3)
    assert manager.create(original)["job_id"] == job_id
    with pytest.raises(AuthoringError) as conflict:
        manager.create(
            original.model_copy(update={"premise": "A different premise about the lighthouse."})
        )
    assert conflict.value.code == "REQUEST_CONFLICT"
    with pytest.raises(AuthoringError) as busy:
        manager.create(draft_request())
    assert busy.value.code == "BUSY"
    manager.cancel(job_id)
    wait(manager)
    assert manager.get(job_id)["status"] == "CANCELLED"
    retry_id = uuid.uuid4().hex
    retried = manager.retry(job_id, retry_id)
    assert manager.retry(job_id, retry_id)["job_id"] == retried["job_id"]
    wait(manager)
    assert manager.get(retried["job_id"])["status"] == "AWAITING_REVIEW"
    manager.close()


def test_restart_preserves_review_and_marks_inflight_interrupted(tmp_path):
    manager = JobManager(tmp_path / "jobs", tmp_path / "worlds", lambda: ScriptedProvider(DRAFT))
    job_id = manager.create(draft_request())["job_id"]
    wait(manager)
    manager.close()
    restored = JobManager(
        tmp_path / "jobs", tmp_path / "worlds", lambda: ScriptedProvider(FIXTURE["plan"])
    )
    assert restored.get(job_id)["status"] == "AWAITING_REVIEW"
    restored.compile(job_id)
    wait(restored)
    assert restored.get(job_id)["status"] == "READY"
    restored.close()
    path = tmp_path / "jobs" / (job_id + ".json")
    record = json.loads(path.read_text(encoding="utf-8"))
    record["status"] = "BUILDING"
    path.write_text(json.dumps(record), encoding="utf-8")
    interrupted = JobManager(tmp_path / "jobs", tmp_path / "worlds")
    assert interrupted.get(job_id)["error"]["code"] == "INTERRUPTED"
    interrupted.close()


def test_creator_api_auth_privacy_compile_and_play(tmp_path):
    provider = ScriptedProvider(DRAFT, FIXTURE["plan"])
    runtime = Runtime(tmp_path, authoring_factory=lambda: provider)
    try:
        body = draft_request().model_dump()
        assert api_request(runtime, "/creator/jobs", body, token=False).status_code == 401
        assert (
            api_request(runtime, "/creator/jobs", body, origin="https://example.com").status_code
            == 403
        )
        created = api_request(runtime, "/creator/jobs", body)
        assert created.status_code == 202
        job_id = created.json()["job_id"]
        wait(runtime.creator)
        preview = api_request(runtime, f"/creator/jobs/{job_id}").json()
        assert BIBLE.secret_truth not in json.dumps(preview)
        assert preview["status"] == "AWAITING_REVIEW"
        assert api_request(runtime, f"/creator/jobs/{job_id}/compile", {}).status_code == 202
        wait(runtime.creator)
        ready = api_request(runtime, f"/creator/jobs/{job_id}").json()
        started = api_request(runtime, "/start", {"build_id": ready["build_id"]})
        assert started.status_code == 200
        assert started.json()["world_title"] == BIBLE.title
        assert BIBLE.secret_truth not in started.text
        assert api_request(runtime, "/start", {"build_id": "../bad"}).status_code == 422
        assert api_request(runtime, "/creator/jobs/missing").status_code == 404
        assert api_request(runtime, "/creator/jobs").json()["jobs"][0]["job_id"] == job_id
    finally:
        runtime.close()


def transport_for(chunks, status=200):
    def handle(request):
        if request.url.path == "/api/tags":
            return httpx.Response(
                200, json={"models": [{"name": "mistral:latest", "digest": "testhash"}]}
            )
        body = json.loads(request.content)
        assert body["stream"] is True and body["format"] == {"type": "object"}
        return httpx.Response(status, text="\n".join(json.dumps(c) for c in chunks))

    return httpx.MockTransport(handle)


def generate(provider, cancel=None):
    return provider.generate(
        "system",
        "prompt",
        {"type": "object"},
        seed=1,
        max_tokens=300,
        timeout=5,
        cancel=cancel or threading.Event(),
    )


def test_ollama_stream_collects_usage_and_records_model_identity():
    provider = OllamaProvider(
        transport=transport_for(
            [
                {"response": '{"ok":', "done": False},
                {
                    "response": "true}",
                    "done": True,
                    "done_reason": "stop",
                    "prompt_eval_count": 12,
                    "eval_count": 6,
                },
            ]
        )
    )
    reply = generate(provider)
    assert json.loads(reply.text) == {"ok": True}
    assert reply.usage == Usage(input_tokens=12, output_tokens=6)
    assert reply.complete and provider.identity.endswith(":testhash")


@pytest.mark.parametrize(
    "chunks,status,code",
    [
        ([], 503, "PROVIDER_HTTP"),
        ([], 200, "INCOMPLETE_RESPONSE"),
        ([["bad"]], 200, "INVALID_PROVIDER_RESPONSE"),
        ([{"done": True}], 200, "INVALID_PROVIDER_RESPONSE"),
        ([{"error": "private provider details"}], 200, "PROVIDER_RESPONSE"),
    ],
)
def test_ollama_failures_are_typed_and_sanitized(chunks, status, code):
    provider = OllamaProvider(transport=transport_for(chunks, status))
    with pytest.raises(AuthoringError) as failure:
        generate(provider)
    assert failure.value.code == code
    assert "private provider details" not in failure.value.message


@pytest.mark.parametrize(
    "url",
    ["https://127.0.0.1", "http://evil.example", "http://user@localhost", "http://localhost/path"],
)
def test_ollama_only_connects_to_local_loopback(url):
    with pytest.raises(AuthoringError) as failure:
        OllamaProvider(endpoint=url)
    assert failure.value.code == "CONFIGURATION"


def test_model_text_remains_data_and_cannot_select_assets():
    data = BIBLE.model_dump()
    data["title"] = "<script>alert(1)</script>"
    world = assemble(StoryBible.model_validate(data), PLAN, 1042)
    assert world["title"] == data["title"]
    assert all("script" not in entry["asset_id"] for entry in world["asset_manifest"])


def test_blank_premise_is_rejected_before_provider_use():
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        DraftRequest(request_id=uuid.uuid4().hex, premise=" " * 30)


def test_provider_unavailable_is_durable_and_does_not_break_existing_game(tmp_path):
    def unavailable():
        raise AuthoringError("PROVIDER_UNAVAILABLE", "Start Ollama, then retry.")

    runtime = Runtime(tmp_path, authoring_factory=unavailable)
    try:
        before = runtime.start(False)
        job_id = runtime.creator.create(draft_request())["job_id"]
        wait(runtime.creator)
        failed = runtime.creator.get(job_id)
        assert failed["status"] == "FAILED"
        assert failed["error"]["code"] == "PROVIDER_UNAVAILABLE"
        assert runtime.view() == before
    finally:
        runtime.close()
