"""Explicit offline recording used only by the Godot creator acceptance test."""

import json
from pathlib import Path
from threading import Event
from typing import Any

from backend.authoring.models import Usage
from backend.authoring.provider import Reply


class FixtureProvider:
    name = "offline-test-fixture"
    model = "authored-fixture-v1"
    identity = model
    live = False
    input_usd_per_million = 0.0
    output_usd_per_million = 0.0

    def generate(
        self,
        system: str,
        prompt: str,
        schema: dict[str, Any],
        *,
        seed: int,
        max_tokens: int,
        timeout: float,
        cancel: Event,
    ) -> Reply:
        path = Path(__file__).resolve().parents[1] / "tests/fixtures/authoring.json"
        fixture = json.loads(path.read_text(encoding="utf-8"))
        value = (
            {"status": "ok", "reason": "", "bible": fixture["bible"]}
            if schema.get("title") == "StoryDraft"
            else fixture["plan"]
        )
        return Reply(json.dumps(value), Usage(input_tokens=100, output_tokens=100))
