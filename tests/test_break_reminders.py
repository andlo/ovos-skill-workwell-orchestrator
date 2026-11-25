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
from ovos_bus_client.message import Message

from conftest import event_names, read_events, reminder_texts

MESSAGE = Message("test")


def start_reminders(skill, answer):
    skill.answers.append(answer)
    skill.handle_start_break_reminders(MESSAGE)


def test_reminders_start_with_a_number_of_minutes(skill):
    start_reminders(skill, "20")
    assert skill._timed_actions.names() == ["break_reminder"]
    assert skill._timed_actions.interval_seconds("break_reminder") == 1200
    assert skill.said == [
        "Break reminders are set and I will remind you every 20 minutes. "
        "Say stop break reminders anytime to cancel them."
    ]
    started = [e for e in read_events(skill)
               if e["event"] == "break_reminders_started"]
    assert started[0]["interval_minutes"] == 20


def test_question_mentions_the_default(skill):
    start_reminders(skill, "default")
    dialog, data = skill.asked[0]
    assert dialog == "break.interval.question"
    assert data == {"default": "thirty"}
    assert skill._timed_actions.interval_seconds("break_reminder") == 1800


def test_one_minute_reads_every_minute(skill):
    start_reminders(skill, "1")
    assert "I will remind you every minute." in skill.said[0]
    assert "every 1 minutes" not in skill.said[0]


@pytest.mark.parametrize("answer,minutes", [
    ("20", 20), ("twenty", 20), ("forty five", 45), ("default", 30),
    ("the default please", 30), ("every 15 minutes", 15), ("15 minutes.", 15), ("1", 1),
])
def test_interval_answers_that_are_accepted(skill, answer, minutes):
    assert skill._parse_interval(answer, 30) == minutes


@pytest.mark.parametrize("answer", [
    "", None, "banana", "0", "zero", "2000", "never", "   "])
def test_interval_answers_that_are_rejected(skill, answer):
    assert skill._parse_interval(answer, 30) is None


@pytest.mark.parametrize("answer,reason", [
    ("banana", "not_a_number"), (None, "no_answer")])
def test_rejected_answer_does_not_start_reminders(skill, answer, reason):
    start_reminders(skill, answer)
    assert skill._timed_actions.names() == []
    assert skill.said == [
        "I did not catch a number, so I did not start break reminders. "
        "Say start break reminders to try again."
    ]
    events = [e for e in read_events(skill)
              if e["event"] == "break_reminders_not_started"]
    assert events[0]["reason"] == reason
    assert "banana" not in open(skill.log_path, encoding="utf-8").read()


def test_default_interval_follows_the_setting(skill):
    skill.settings["break_interval_default_minutes"] = 45
    start_reminders(skill, "default")
    assert skill._timed_actions.interval_seconds("break_reminder") == 2700
    assert skill.asked[0][1] == {"default": "forty five"}


def test_start_twice_says_already_running_without_asking(skill):
    start_reminders(skill, "20")
    skill.said.clear()
    skill.asked.clear()
    skill.handle_start_break_reminders(MESSAGE)
    assert skill.said == ["Break reminders are already running."]
    assert skill.asked == []


def test_reminder_fires_and_is_scheduled_again(skill):
    start_reminders(skill, "20")
    skill.said.clear()
    skill._timed_actions.fire_now("break_reminder")
    assert len(skill.said) == 1
    assert skill.said[0] in reminder_texts()
    assert "break_reminder_fired" in event_names(skill)
    assert skill._timed_actions.is_registered("break_reminder")


def test_reminder_fires_from_a_real_timer(skill):
    fired = threading.Event()
    skill.add_timed_action("quick", fired.set, 0.05)
    assert fired.wait(timeout=5)
    assert skill.remove_timed_action("quick") is True


def test_stop_cancels_the_reminders(skill):
    start_reminders(skill, "20")
    skill.said.clear()
    skill.handle_stop_break_reminders(MESSAGE)
    assert skill.said == ["Break reminders stopped."]
    assert skill._timed_actions.names() == []
    assert "break_reminders_stopped" in event_names(skill)


def test_stop_when_not_running(skill):
    skill.handle_stop_break_reminders(MESSAGE)
    assert skill.said == ["Break reminders are not currently running."]


def test_a_stopped_reminder_does_not_speak(skill):
    start_reminders(skill, "20")
    action_name = "break_reminder"
    skill._timed_actions.fire_now(action_name)
    skill.handle_stop_break_reminders(MESSAGE)
    skill.said.clear()
    skill._timed_actions.fire_now(action_name)
    assert skill.said == []


def test_reminder_is_skipped_while_an_exercise_runs(skill):
    start_reminders(skill, "20")
    skill.said.clear()
    skill._routine_active = True
    skill._timed_actions.fire_now("break_reminder")
    assert skill.said == []
    skipped = [e for e in read_events(skill)
               if e["event"] == "timed_action_skipped"]
    assert skipped[0]["reason"] == "routine_active"
