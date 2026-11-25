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

import socket

import pytest

from skill_workwell_orchestrator import (
    WorkWellOrchestratorSkill,
    create_skill,
)
from skill_workwell_orchestrator.hooks import default_reword

from conftest import event_names, make_skill, reminder_texts


def test_skill_loads_without_any_external_service(tmp_path, monkeypatch):
    def refuse(*args, **kwargs):
        raise AssertionError("the skill tried to open a network connection")

    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)

    skill = make_skill(tmp_path)
    try:
        assert isinstance(skill, WorkWellOrchestratorSkill)
        assert event_names(skill) == ["skill_started"]
    finally:
        skill.shutdown()


def test_create_skill_returns_the_skill(tmp_path):
    skill = create_skill(skill_id="skill-workwell-orchestrator.test2")
    try:
        assert isinstance(skill, WorkWellOrchestratorSkill)
    finally:
        skill.shutdown()


def test_shutdown_is_logged(tmp_path):
    skill = make_skill(tmp_path)
    skill.shutdown()
    assert event_names(skill)[-1] == "skill_stopped"


def test_default_reword_returns_fallback():
    assert default_reword("break_reminder", "fact", "fallback") == "fallback"


def test_reword_defaults_to_fallback(skill):
    assert skill.reword("break_reminder", "fact", "fallback") == "fallback"


def test_no_timed_action_registered_by_default(skill):
    assert skill._timed_actions.names() == []


def test_reword_hook_is_not_called_while_disabled(skill):
    skill.reword_hook = lambda *args: pytest.fail("hook must not be called")
    assert skill.reword("break_reminder", "fact", "fallback") == "fallback"


def test_reword_hook_used_when_enabled(skill):
    calls = []

    def hook(kind, fact, fallback):
        calls.append((kind, fact, fallback))
        return "new text"

    skill.reword_hook = hook
    skill.settings["reword_hook_enabled"] = True
    assert skill.reword("break_reminder", "fact", "fallback") == "new text"
    assert calls == [("break_reminder", "fact", "fallback")]


@pytest.mark.parametrize("result", ["", "   ", None, 5])
def test_reword_hook_unusable_result_gives_fallback(skill, result):
    skill.reword_hook = lambda *args: result
    skill.settings["reword_hook_enabled"] = True
    assert skill.reword("break_reminder", "fact", "fallback") == "fallback"


def test_reword_hook_exception_gives_fallback(skill):
    def hook(*args):
        raise RuntimeError("boom")

    skill.reword_hook = hook
    skill.settings["reword_hook_enabled"] = True
    assert skill.reword("break_reminder", "fact", "fallback") == "fallback"


def test_break_reminder_speaks_reworded_text_when_enabled(skill):
    skill.reword_hook = lambda kind, fact, fallback: "Reworded reminder."
    skill.settings["reword_hook_enabled"] = True
    skill._speak_break_reminder()
    assert skill.said == ["Reworded reminder."]


def test_break_reminder_speaks_default_text_without_hook(skill):
    skill._speak_break_reminder()
    assert len(skill.said) == 1
    assert skill.said[0] in reminder_texts()


def test_invalid_numeric_settings_fall_back_to_defaults(skill):
    skill.settings["hold_seconds"] = "abc"
    skill.settings["step_pause_seconds"] = -4
    skill.settings["neck_rounds"] = 0
    assert skill._number_setting("hold_seconds") == 3
    assert skill._number_setting("step_pause_seconds") == 2
    assert skill._int_setting("neck_rounds") == 3


# --- hooks named in the settings ------------------------------------------

def test_reword_hook_can_be_named_in_the_settings(skill):
    skill.settings["reword_hook_enabled"] = True
    skill.settings["reword_hook"] = "hook_examples:reword"
    assert skill.reword("break_reminder", "fact", "fallback") == \
        "break_reminder: reworded"


@pytest.mark.parametrize("spec", [
    "no_such_module:reword", "hook_examples:missing",
    "hook_examples:NOT_CALLABLE", "not a specification"])
def test_unusable_reword_hook_setting_gives_fallback(skill, spec):
    skill.settings["reword_hook_enabled"] = True
    skill.settings["reword_hook"] = spec
    assert skill.reword("break_reminder", "fact", "fallback") == "fallback"
    assert skill.reword("break_reminder", "fact", "fallback") == "fallback"


def test_named_reword_hook_is_ignored_while_disabled(skill):
    skill.settings["reword_hook"] = "hook_examples:reword"
    assert skill.reword("break_reminder", "fact", "fallback") == "fallback"


def test_timed_actions_named_in_the_settings_are_registered(tmp_path):
    skill = make_skill_with(tmp_path, {
        "timed_actions": [
            {"name": "check_one", "callable": "hook_examples:tick",
             "interval_seconds": 600},
            {"name": "bad_module", "callable": "nope:tick",
             "interval_seconds": 600},
            {"name": "bad_interval", "callable": "hook_examples:tick",
             "interval_seconds": 0},
            {"name": "break_reminder", "callable": "hook_examples:tick",
             "interval_seconds": 600},
            {"callable": "hook_examples:tick", "interval_seconds": 600},
        ]})
    try:
        assert skill._timed_actions.names() == ["check_one"]
        assert skill._timed_actions.interval_seconds("check_one") == 600
        import hook_examples
        hook_examples.CALLS.clear()
        skill._timed_actions.fire_now("check_one")
        assert hook_examples.CALLS == ["tick"]
    finally:
        skill.shutdown()


def make_skill_with(tmp_path, settings):
    from ovos_utils.fakebus import FakeBus
    import conftest
    return WorkWellOrchestratorSkill(
        bus=FakeBus(),
        skill_id=f"skill-workwell-orchestrator.test{next(conftest._counter)}",
        settings={"event_log_path": str(tmp_path / "events.jsonl"),
                  **settings})


def test_skill_declares_offline_operation():
    """OVOS must not wait for a connection before loading the skill."""
    from skill_workwell_orchestrator import WorkWellOrchestratorSkill

    requirements = WorkWellOrchestratorSkill.runtime_requirements
    assert requirements.internet_before_load is False
    assert requirements.network_before_load is False
    assert requirements.requires_internet is False
    assert requirements.requires_network is False
