# Copyright 2026 Andreas Lorensen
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

"""The illustrations: step files, bus messages and the OVOS GUI."""

import glob
import json
import os
import subprocess
import sys

import pytest
from ovos_bus_client.message import Message

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PACKAGE = os.path.join(ROOT, "skill_workwell_orchestrator")
IMAGES = os.path.join(PACKAGE, "gui", "images")
MESSAGE = Message("test")


def named_images(script):
    """Every image a step file names."""
    names = [script[key] for key in ("image_rest", "image_in", "image_out")
             if key in script]
    for key in ("intro", "first_round", "round", "outro"):
        names += [step["image"] for step in script.get(key, [])
                  if "image" in step]
    return names


def step_files():
    return sorted(glob.glob(os.path.join(PACKAGE, "locale", "*", "*.json")))


@pytest.mark.parametrize("path", step_files())
def test_every_named_image_exists(path):
    with open(path, encoding="utf-8") as handle:
        script = json.load(handle)
    for name in named_images(script):
        assert os.path.isfile(os.path.join(IMAGES, name)), (path, name)


def test_every_image_is_used():
    used = set()
    for path in step_files():
        with open(path, encoding="utf-8") as handle:
            used.update(named_images(json.load(handle)))
    on_disk = {os.path.basename(p) for p in glob.glob(os.path.join(IMAGES, "*.svg"))}
    assert on_disk == used


def test_images_match_the_generator(tmp_path):
    subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "make_images.py"),
                    str(tmp_path)], check=True, capture_output=True)
    for made in tmp_path.glob("*.svg"):
        with open(os.path.join(IMAGES, made.name), encoding="utf-8") as handle:
            assert handle.read() == made.read_text(), made.name


@pytest.fixture
def screen(skill):
    """Record bus messages and GUI calls of the skill."""
    record = {"steps": [], "ends": [], "shown": [], "released": 0}
    skill.bus.on("workwell.step", lambda m: record["steps"].append(m.data))
    skill.bus.on("workwell.routine.end", lambda m: record["ends"].append(m.data))
    skill.gui.show_image = lambda url, **kwargs: record["shown"].append(url)

    def release():
        record["released"] += 1
    skill.gui.release = release
    return record


def test_exercise_shows_its_images_in_order(skill, screen):
    skill.answers.append("neck")
    skill.handle_start_exercise(MESSAGE)
    shown = [os.path.basename(url) for url in screen["shown"]]
    assert shown[:4] == ["neck_center.svg", "neck_tilt_right.svg",
                         "neck_center.svg", "neck_tilt_left.svg"]
    assert all(url.startswith("file://") for url in screen["shown"])
    assert screen["released"] == 1
    assert screen["ends"] == [{"routine": "neck"}]


def test_every_spoken_step_is_sent_on_the_bus(skill, screen):
    skill.answers.append("neck")
    skill.handle_start_exercise(MESSAGE)
    assert [step["text"] for step in screen["steps"]] == skill.said
    hold = next(step for step in screen["steps"] if step["text"] == "Hold.")
    assert hold["image"] is None and hold["wait_seconds"] == 3
    assert {step["routine"] for step in screen["steps"]} == {"neck"}


def test_breathing_shows_rest_in_and_out(skill, screen):
    skill.answers.append("stress")
    skill.handle_breathing_exercise(MESSAGE)
    shown = [os.path.basename(url) for url in screen["shown"]]
    assert shown[:3] == ["breathe_rest.svg", "breathe_in_4.svg",
                         "breathe_out_6.svg"]
    assert shown.count("breathe_in_4.svg") == 3
    assert screen["ends"] == [{"routine": "breathing.stress"}]


def test_images_can_be_switched_off(skill, screen):
    skill.settings["show_images"] = False
    skill.answers.append("wrist")
    skill.handle_start_exercise(MESSAGE)
    assert screen["shown"] == [] and screen["released"] == 0
    assert screen["steps"], "the bus messages are still sent"


def test_unknown_image_is_skipped(skill, screen):
    skill._routine_name = "test"
    skill._show_step("no_such_image.svg", "Hello.", 1)
    assert screen["shown"] == []
    assert screen["steps"][-1]["image"] is None


def test_settingsmeta_covers_the_settings():
    """Every plain setting can be changed from the control panel, and the
    form starts from the default value."""
    from skill_workwell_orchestrator.defaults import DEFAULT_SETTINGS
    with open(os.path.join(PACKAGE, "settingsmeta.json"), encoding="utf-8") as handle:
        meta = json.load(handle)
    fields = {field["name"]: field
              for section in meta["skillMetadata"]["sections"]
              for field in section["fields"] if field["type"] != "label"}
    plain = {key for key, value in DEFAULT_SETTINGS.items()
             if not isinstance(value, (list, dict))}
    assert set(fields) == plain
    for key, field in fields.items():
        default = DEFAULT_SETTINGS[key]
        if isinstance(default, bool):
            assert field["type"] == "checkbox"
            assert field["value"] == ("true" if default else "false")
        else:
            assert field["value"] == str(default)
