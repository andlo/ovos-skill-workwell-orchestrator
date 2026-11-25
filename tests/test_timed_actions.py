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
import time

from skill_workwell_orchestrator.timed_actions import TimedActionManager
from conftest import event_names, read_events

RETRY = 20


class Recorder:
    """Builds a manager whose timers are recorded instead of started."""

    def __init__(self, question_open=False, routine_active=False):
        self.lock = threading.Lock()
        self.events = []
        self.scheduled = []
        self.state = {"question": question_open, "routine": routine_active}

        class Log:
            def info(self, *args, **kwargs):
                pass

            def exception(self, *args, **kwargs):
                pass

        self.manager = TimedActionManager(
            lock=self.lock,
            question_open=lambda: self.state["question"],
            routine_active=lambda: self.state["routine"],
            retry_seconds=lambda: RETRY,
            log_event=lambda event, **data: self.events.append((event, data)),
            log=Log(),
        )
        self.manager._schedule = lambda action, delay: self.scheduled.append(
            (action.name, delay))


def test_action_runs_and_is_scheduled_after_its_interval():
    rec = Recorder()
    calls = []
    rec.manager.add("a", lambda: calls.append("a"), 600)
    rec.scheduled.clear()
    rec.manager.fire_now("a")
    assert calls == ["a"]
    assert rec.scheduled == [("a", 600)]
    assert rec.lock.locked() is False


def test_two_actions_due_together_run_one_after_the_other():
    rec = Recorder()
    running = []
    overlap = []
    started = threading.Event()

    def make(name):
        def callback():
            running.append(name)
            if len(running) > 1:
                overlap.append(True)
            started.set()
            time.sleep(0.2)
            running.remove(name)
        return callback

    rec.manager.add("a", make("a"), 600)
    rec.manager.add("b", make("b"), 600)
    rec.scheduled.clear()

    first = threading.Thread(target=rec.manager.fire_now, args=("a",))
    first.start()
    assert started.wait(timeout=5)
    rec.manager.fire_now("b")  # becomes due while "a" holds the lock
    first.join(timeout=5)

    assert overlap == []
    assert ("timed_action_deferred", {"which": "b", "reason": "busy"}) in rec.events
    # "b" did not run and is retried after the retry delay;
    # "a" is scheduled again after its normal interval.
    assert ("b", RETRY) in rec.scheduled
    assert ("a", 600) in rec.scheduled

    ran_b = []
    rec.manager._actions["b"].callback = lambda: ran_b.append(True)
    rec.manager.fire_now("b")  # the retry, now that the lock is free
    assert ran_b == [True]
    assert ("b", 600) in rec.scheduled


def test_action_is_deferred_while_a_question_is_open():
    rec = Recorder(question_open=True)
    calls = []
    rec.manager.add("a", lambda: calls.append("a"), 600)
    rec.scheduled.clear()
    rec.manager.fire_now("a")
    assert calls == []
    assert rec.events == [
        ("timed_action_deferred", {"which": "a", "reason": "question_open"})]
    assert rec.scheduled == [("a", RETRY)]
    assert rec.lock.locked() is False

    rec.state["question"] = False
    rec.scheduled.clear()
    rec.manager.fire_now("a")  # the retry after the question closed
    assert calls == ["a"]
    assert rec.scheduled == [("a", 600)]


def test_action_is_skipped_while_a_routine_runs():
    rec = Recorder(routine_active=True)
    calls = []
    rec.manager.add("a", lambda: calls.append("a"), 600)
    rec.scheduled.clear()
    rec.manager.fire_now("a")
    assert calls == []
    assert rec.events == [
        ("timed_action_skipped", {"which": "a", "reason": "routine_active"})]
    assert rec.scheduled == [("a", 600)]
    assert rec.lock.locked() is False


def test_failing_callback_releases_the_lock_and_is_scheduled_again():
    rec = Recorder()

    def failing():
        raise RuntimeError("boom")

    rec.manager.add("a", failing, 600)
    rec.scheduled.clear()
    rec.manager.fire_now("a")
    assert rec.lock.locked() is False
    assert rec.scheduled == [("a", 600)]


def test_removed_action_neither_runs_nor_is_scheduled():
    rec = Recorder()
    calls = []
    rec.manager.add("a", lambda: calls.append("a"), 600)
    old_action = rec.manager._actions["a"]
    assert rec.manager.remove("a") is True
    assert rec.manager.remove("a") is False
    rec.scheduled.clear()
    rec.manager._fire(old_action)
    assert calls == []
    assert rec.scheduled == []


def test_adding_the_same_name_replaces_the_action():
    rec = Recorder()
    calls = []
    rec.manager.add("a", lambda: calls.append("old"), 600)
    rec.manager.add("a", lambda: calls.append("new"), 300)
    assert rec.manager.names() == ["a"]
    assert rec.manager.interval_seconds("a") == 300
    rec.manager.fire_now("a")
    assert calls == ["new"]


def test_remove_all():
    rec = Recorder()
    rec.manager.add("a", lambda: None, 60)
    rec.manager.add("b", lambda: None, 60)
    rec.manager.remove_all()
    assert rec.manager.names() == []


# --- the same rules, through the skill -------------------------------------

def test_break_reminder_waits_for_an_open_question(skill):
    """A reminder that is due while the skill waits for an answer is deferred."""
    skill.add_timed_action("custom", lambda: skill.said.append("custom"), 600)
    release = threading.Event()
    asked = threading.Event()

    def blocking_get_response(dialog="", data=None, **kwargs):
        asked.set()
        release.wait(timeout=5)
        return "neck"

    skill.get_response = blocking_get_response
    from ovos_bus_client.message import Message
    worker = threading.Thread(
        target=skill.handle_start_exercise, args=(Message("test"),))
    worker.start()
    assert asked.wait(timeout=5)

    skill._timed_actions.fire_now("custom")      # due while the question is open
    assert "custom" not in skill.said
    deferred = [e for e in read_events(skill)
                if e["event"] == "timed_action_deferred"]
    assert deferred[0] == {**deferred[0], "which": "custom",
                           "reason": "question_open"}

    release.set()
    worker.join(timeout=5)
    skill._timed_actions.fire_now("custom")      # the retry
    assert "custom" in skill.said


def test_custom_timed_action_uses_the_shared_lock(skill):
    started = threading.Event()
    release = threading.Event()

    def slow():
        started.set()
        release.wait(timeout=5)

    skill.add_timed_action("slow", slow, 600)
    skill.add_timed_action("other", lambda: skill.said.append("other"), 600)
    worker = threading.Thread(
        target=skill._timed_actions.fire_now, args=("slow",))
    worker.start()
    assert started.wait(timeout=5)
    skill._timed_actions.fire_now("other")
    assert skill.said == []
    release.set()
    worker.join(timeout=5)
    assert "timed_action_deferred" in event_names(skill)
