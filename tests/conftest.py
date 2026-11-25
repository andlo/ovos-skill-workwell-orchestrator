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

import itertools
import json
import os
import tempfile

# Keep configuration and skill data of the tests out of the user's folders.
_TMP = tempfile.mkdtemp(prefix="workwell-tests-")
os.environ["XDG_CONFIG_HOME"] = os.path.join(_TMP, "config")
os.environ["XDG_DATA_HOME"] = os.path.join(_TMP, "data")

import pytest  # noqa: E402
from ovos_bus_client.message import Message  # noqa: E402
from ovos_utils.fakebus import FakeBus  # noqa: E402

from skill_workwell_orchestrator import WorkWellOrchestratorSkill  # noqa: E402

_counter = itertools.count(1)

# Skills in the tests are shut down explicitly; skip the shutdown that the
# framework would otherwise run again when the interpreter exits.
WorkWellOrchestratorSkill.__del__ = lambda self: None


def make_skill(tmp_path):
    """Create a skill on a fake message bus with recording stand-ins.

    * ``skill.said``: texts passed to ``speak``
    * ``skill.sleeps``: waits requested instead of sleeping
    * ``skill.asked`` / ``skill.answers``: questions asked and the queue of
      answers returned by ``get_response``
    """
    log_path = str(tmp_path / "events.jsonl")
    skill = WorkWellOrchestratorSkill(
        bus=FakeBus(),
        skill_id=f"skill-workwell-orchestrator.test{next(_counter)}",
        settings={"event_log_path": log_path})
    skill.said = []
    skill.sleeps = []
    skill.asked = []
    skill.answers = []

    skill.speak = lambda text, *args, **kwargs: skill.said.append(text)
    skill._sleep = lambda seconds: skill.sleeps.append(seconds)

    def get_response(dialog="", data=None, **kwargs):
        skill.asked.append((dialog, data))
        return skill.answers.pop(0) if skill.answers else None

    skill.get_response = get_response
    skill.log_path = log_path
    skill.settings["event_log_path"] = log_path
    return skill


@pytest.fixture
def skill(tmp_path):
    instance = make_skill(tmp_path)
    yield instance
    instance.shutdown()


def read_events(skill):
    if not os.path.exists(skill.log_path):
        return []
    with open(skill.log_path, encoding="utf-8") as log_file:
        return [json.loads(line) for line in log_file if line.strip()]


def event_names(skill):
    return [entry["event"] for entry in read_events(skill)]


def utterance_message(text):
    return Message("recognizer_loop:utterance", {"utterances": [text]})


def reminder_texts():
    """All reminder texts in the dialog file. One of them is spoken."""
    path = os.path.join(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__))), "skill_workwell_orchestrator",
        "locale", "en-us", "break.reminder.dialog")
    with open(path, encoding="utf-8") as handle:
        return [line.strip() for line in handle
                if line.strip() and not line.startswith("#")]
