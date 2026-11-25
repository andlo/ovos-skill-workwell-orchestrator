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

import threading

import pytest

from conftest import event_names, read_events, utterance_message
from ovos_bus_client.message import Message

MESSAGE = Message("test")


def run_exercise(skill, answer):
    skill.answers.append(answer)
    skill.handle_start_exercise(MESSAGE)


def run_breathing(skill, answer):
    skill.answers.append(answer)
    skill.handle_breathing_exercise(MESSAGE)


@pytest.mark.parametrize("answer,region,closing", [
    ("neck", "neck", "Well done. Neck exercise complete."),
    ("my back please", "back", "Well done. Back exercise complete."),
    ("wrist", "wrist", None),
    ("hands", "wrist", None),
])
def test_exercise_runs_to_completion(skill, answer, region, closing):
    run_exercise(skill, answer)
    assert skill.said[0].lower().startswith(f"starting {region} exercise")
    if closing:
        assert skill.said[-1] == closing
    else:
        assert skill.said[-1].startswith("Well done. You completed the wrist")
    names = event_names(skill)
    assert "exercise_started" in names and "exercise_completed" in names
    assert skill._routine_active is False
    assert skill._exercise_flow_active is False


@pytest.mark.parametrize("region,expected", [
    ("neck", 46), ("back", 40), ("wrist", 37)])
def test_default_exercise_timing(skill, region, expected):
    run_exercise(skill, region)
    assert sum(skill.sleeps) == pytest.approx(expected)


def test_exercise_timing_follows_the_settings(skill):
    skill.settings["hold_seconds"] = 5
    skill.settings["step_pause_seconds"] = 1
    skill.settings["neck_rounds"] = 2
    run_exercise(skill, "neck")
    # intro: 2 steps; per round: 4 pauses and 2 holds
    assert sum(skill.sleeps) == pytest.approx(2 * 1 + 2 * (4 * 1 + 2 * 5))
    assert [t for t in skill.said if t.startswith("Round")] == [
        "Round one. Slowly tilt your head to the right.",
        "Round two. Tilt to the right.",
    ]


def test_wrist_count_timing_follows_the_settings(skill):
    skill.settings["count_seconds"] = 1
    run_exercise(skill, "wrist")
    assert sum(skill.sleeps) == pytest.approx(9 * 1 + 5 * 2)


def test_neck_round_texts(skill):
    run_exercise(skill, "neck")
    assert [t for t in skill.said if t.startswith("Round")] == [
        "Round one. Slowly tilt your head to the right.",
        "Round two. Tilt to the right.",
        "Round three. Tilt to the right.",
    ]


def test_unknown_region_is_not_started_and_text_is_not_logged(skill):
    run_exercise(skill, "elbow")
    assert skill.said == [
        "I didn't catch that. Please say, start exercise, again and then "
        "say neck, back, or wrist."
    ]
    events = read_events(skill)
    assert "exercise_started" not in [e["event"] for e in events]
    assert "elbow" not in open(skill.log_path, encoding="utf-8").read()


def test_no_answer_is_handled(skill):
    skill.handle_start_exercise(MESSAGE)
    assert "exercise_region_not_recognized" in event_names(skill)


def test_exercise_does_not_start_twice_at_once(skill):
    release = threading.Event()
    asked = threading.Event()

    def blocking_get_response(dialog="", data=None, **kwargs):
        asked.set()
        release.wait(timeout=5)
        return "neck"

    skill.get_response = blocking_get_response
    first = threading.Thread(target=skill.handle_start_exercise, args=(MESSAGE,))
    first.start()
    assert asked.wait(timeout=5)
    assert skill._exercise_flow_active is True

    skill.handle_start_exercise(MESSAGE)
    assert skill.said == ["I'm already waiting for you to say neck, back, or wrist."]

    release.set()
    first.join(timeout=5)
    assert not first.is_alive()
    assert skill.said[1].startswith("Starting neck exercise")
    assert skill._exercise_flow_active is False


def test_exercise_flow_flag_is_reset_after_an_error(skill):
    skill._runner.run_exercise = lambda *args: (_ for _ in ()).throw(
        RuntimeError("boom"))
    skill.answers.append("neck")
    with pytest.raises(RuntimeError):
        skill.handle_start_exercise(MESSAGE)
    assert skill._exercise_flow_active is False
    assert skill._routine_active is False


@pytest.mark.parametrize("answer,mode,expected_total", [
    ("reduce stress", "stress", 50),
    ("concentration", "focus", 44),
])
def test_breathing_runs_to_completion_with_default_timing(
        skill, answer, mode, expected_total):
    run_breathing(skill, answer)
    assert skill.said[-1] == "Well done!"
    assert sum(skill.sleeps) == pytest.approx(expected_total)
    assert f"breathing_started" in event_names(skill)
    assert f"breathing_completed" in event_names(skill)
    started = [e for e in read_events(skill) if e["event"] == "breathing_started"]
    assert started[0]["mode"] == mode
    assert skill._routine_active is False


def test_breathing_counts_follow_the_pattern(skill):
    run_breathing(skill, "stress")
    assert skill.said.count("Breathe in for 4.") == 3
    assert skill.said.count("And now breathe out for 6.") == 3
    assert skill.said.count("One more time.") == 1
    assert skill.said.count("Now the final round.") == 1
    assert skill.said[0].startswith("Let's do three rounds")


def test_breathing_rounds_setting(skill):
    skill.settings["breathing_rounds"] = 2
    run_breathing(skill, "focus")
    assert skill.said[0].startswith("Let's do two rounds")
    assert skill.said.count("Breathe in for 4.") == 2
    assert "One more time. Stay relaxed and focused." not in skill.said
    assert skill.said.count("Now the final round.") == 1


def test_breathing_unknown_option(skill):
    run_breathing(skill, "banana")
    assert skill.said == ["I did not catch that. Please say stress, or concentration."]
    assert "breathing_option_not_recognized" in event_names(skill)
    assert "banana" not in open(skill.log_path, encoding="utf-8").read()
