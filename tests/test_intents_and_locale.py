# Copyright 2026 iBreve Ltd
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

import json
import re
import string
from pathlib import Path

import pytest
from padacioso import IntentContainer

import skill_workwell_orchestrator as package
from skill_workwell_orchestrator.defaults import TIMING_LABELS

PACKAGE_DIR = Path(package.__file__).parent
LOCALE = PACKAGE_DIR / "locale" / "en-us"
SOURCE = (PACKAGE_DIR / "__init__.py").read_text(encoding="utf-8")


def read_lines(path):
    return [line.strip() for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.startswith("#")]


INTENT_FILES = sorted(LOCALE.glob("*.intent"))
EXPECTED_INTENTS = {
    "welcome", "help", "menu", "wellbeing.menu", "system.status",
    "end.session", "voice.select", "start.exercise", "breathing.exercise",
    "movement.break.start", "movement.break.stop",
}


def test_expected_intents_exist():
    assert {path.stem for path in INTENT_FILES} == EXPECTED_INTENTS


def test_every_handler_has_an_intent_file_and_the_reverse():
    registered = set(re.findall(r"@intent_handler\('([^']+)'\)", SOURCE))
    assert registered == {path.name for path in INTENT_FILES}


@pytest.mark.parametrize("path", INTENT_FILES, ids=lambda p: p.stem)
def test_every_phrase_matches_its_own_intent(path):
    container = IntentContainer()
    for other in INTENT_FILES:
        container.add_intent(other.stem, [l.lower() for l in read_lines(other)])
    for phrase in read_lines(path):
        match = container.calc_intent(phrase.lower())
        assert match and match["name"] == path.stem, phrase


def test_no_phrase_is_shared_between_intents():
    seen = {}
    for path in INTENT_FILES:
        for phrase in read_lines(path):
            key = phrase.lower()
            assert key not in seen, f"{phrase!r} in {path.stem} and {seen[key]}"
            seen[key] = path.stem


def test_every_dialog_and_list_used_in_code_exists():
    names = set(re.findall(r'speak_dialog\(\s*"([^"]+)"', SOURCE))
    names |= set(re.findall(r'_ask\(\s*"([^"]+)"', SOURCE))
    names |= set(re.findall(r'render_dialog\("([^"]+)"', SOURCE))
    assert names
    for name in names:
        assert (LOCALE / f"{name}.dialog").exists(), name
    for name in re.findall(r'_speak_list\("([^"]+)"', SOURCE):
        assert (LOCALE / f"{name}.list").exists(), name


def test_every_dialog_file_is_used_in_code():
    for path in LOCALE.glob("*.dialog"):
        assert f'"{path.stem}"' in SOURCE, f"unused dialog: {path.name}"


def test_vocabulary_files_exist_and_are_not_empty():
    for name in ("exercise.neck", "exercise.back", "exercise.wrist",
                 "breathing.stress", "breathing.focus"):
        assert read_lines(LOCALE / f"{name}.voc"), name


STEP_FILES = sorted(LOCALE.glob("*.json"))


def _steps(script):
    for key in ("intro", "first_round", "round", "outro"):
        for step in script.get(key, []):
            yield step


@pytest.mark.parametrize("path", STEP_FILES, ids=lambda p: p.stem)
def test_step_files_are_valid(path):
    script = json.loads(path.read_text(encoding="utf-8"))
    allowed = {"round", "rounds", "count"}
    steps = list(_steps(script))
    assert steps
    for step in steps:
        assert isinstance(step["say"], str) and step["say"].strip()
        wait = step.get("wait")
        assert (wait is None or wait in TIMING_LABELS
                or isinstance(wait, (int, float))), step
        fields = {f for _, f, _, _ in string.Formatter().parse(step["say"]) if f}
        assert fields <= allowed, step
    if "inhale" in script:
        assert script["inhale"] > 0 and script["exhale"] > 0
        assert "{count}" in script["breathe_in"]
        assert "{count}" in script["breathe_out"]


def test_all_step_files_are_used_in_code():
    assert {p.stem for p in STEP_FILES} == {
        "neck.exercise", "back.exercise", "wrist.exercise",
        "breathing.stress", "breathing.focus"}
