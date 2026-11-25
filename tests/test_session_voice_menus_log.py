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
import os

import pytest
from ovos_bus_client.message import Message

import skill_workwell_orchestrator as package
from conftest import event_names, read_events, utterance_message

MESSAGE = Message("test")


# --- menus -------------------------------------------------------------------

def test_welcome(skill):
    skill.handle_welcome(MESSAGE)
    assert skill.said == ["Welcome to WorkWell Orchestrator."]


def test_system_status(skill):
    skill.handle_system_status(MESSAGE)
    assert skill.said == ["WorkWell is running and voice recognition is active."]


def test_help_speaks_the_list_with_pauses(skill):
    skill.handle_help(MESSAGE)
    assert skill.said[0] == "Here are all available commands."
    assert len(skill.said) == 8
    assert skill.sleeps == [1] * 7
    assert any("end the session" in line for line in skill.said)


def test_wellbeing_menu_speaks_the_list(skill):
    skill.handle_wellbeing_menu(MESSAGE)
    assert skill.said[0] == "Here is how I can help with your wellbeing."
    assert len(skill.said) == 4
    assert "can help to reduce the negative effects of sitting" in skill.said[-1]


def test_menu(skill):
    skill.handle_menu(MESSAGE)
    assert skill.said[0].startswith("Quick menu.")


# --- end session -------------------------------------------------------------

def test_end_session_stops_timers_and_emits_a_message(skill):
    received = []
    skill.bus.on("workwell.session.end", received.append)
    skill.add_timed_action("custom", lambda: None, 600)
    skill.answers.append("20")
    skill.handle_start_break_reminders(MESSAGE)
    skill.said.clear()

    skill.handle_end_session(MESSAGE)

    assert skill.said == ["Ending the WorkWell session. Goodbye."]
    assert skill._timed_actions.names() == []
    assert len(received) == 1
    assert skill.sleeps == [4]
    assert "session_ended" in event_names(skill)


# --- voice -------------------------------------------------------------------

@pytest.fixture
def piper(skill, monkeypatch):
    skill.config_core = {"tts": {"module": "ovos-tts-plugin-piper"}}
    saved = []
    monkeypatch.setattr(package, "update_mycroft_config", saved.append)
    skill.saved_config = saved
    return skill


def test_voice_change_asks_with_the_configured_voices(piper):
    piper.answers.append("two")
    piper.handle_voice_select(MESSAGE)
    dialog, data = piper.asked[0]
    assert dialog == "voice.options"
    assert data == {"options": "one for LJ Speech medium, two for LJ Speech high"}
    assert piper.saved_config == [
        {"tts": {"ovos-tts-plugin-piper": {"voice": "en_US-ljspeech-high"}}}]
    assert piper.said == ["Voice changed to LJ Speech high."]
    assert "voice_changed" in event_names(piper)


def test_voice_change_accepts_digits(piper):
    piper.answers.append("1")
    piper.handle_voice_select(MESSAGE)
    assert piper.saved_config[0]["tts"]["ovos-tts-plugin-piper"]["voice"] == \
        "en_US-ljspeech-medium"


@pytest.mark.parametrize("answer", ["banana", "three", "0", None])
def test_voice_change_rejects_other_answers(piper, answer):
    piper.answers.append(answer)
    piper.handle_voice_select(MESSAGE)
    assert piper.saved_config == []
    assert piper.said == [
        "I did not understand your choice. Please say a number from one to two."]


def test_voice_list_comes_from_the_settings(piper):
    piper.settings["voice_options"] = [
        {"id": "voice-a", "name": "Alpha"},
        {"id": "voice-b", "name": "Beta"},
        {"id": "voice-c", "name": "Gamma"},
    ]
    piper.answers.append("three")
    piper.handle_voice_select(MESSAGE)
    assert piper.asked[0][1]["options"] == \
        "one for Alpha, two for Beta, three for Gamma"
    assert piper.saved_config[0]["tts"]["ovos-tts-plugin-piper"]["voice"] == "voice-c"


def test_voice_change_without_piper(skill, monkeypatch):
    skill.config_core = {"tts": {"module": "some-other-engine"}}
    saved = []
    monkeypatch.setattr(package, "update_mycroft_config", saved.append)
    skill.handle_voice_select(MESSAGE)
    assert saved == []
    assert skill.asked == []
    assert skill.said == [
        "Changing the voice is only available with the Piper voice engine."]


def test_voice_change_without_configured_voices(piper):
    piper.settings["voice_options"] = []
    piper.handle_voice_select(MESSAGE)
    assert piper.said == ["No voices are set up for this command."]


# --- commands that are not understood ------------------------------------

def test_bare_stop_is_ignored_silently(skill):
    skill.handle_unhandled_utterance(utterance_message("stop"))
    skill.handle_unhandled_utterance(utterance_message("  Stop "))
    assert skill.said == []
    assert "unhandled_utterance" not in event_names(skill)


def test_unknown_command_gets_the_fallback_and_is_logged(skill):
    skill.handle_unhandled_utterance(utterance_message("open the pod bay doors"))
    assert skill.said == [
        "I heard you, but did not understand your command. "
        "Say help to hear what I can do."
    ]
    entry = [e for e in read_events(skill)
             if e["event"] == "unhandled_utterance"][0]
    assert entry["text"] == "open the pod bay doors"


def test_unknown_command_text_can_be_switched_off(skill):
    skill.settings["event_log_unrecognised_text"] = False
    skill.handle_unhandled_utterance(utterance_message("open the pod bay doors"))
    entry = [e for e in read_events(skill)
             if e["event"] == "unhandled_utterance"][0]
    assert "text" not in entry
    assert "pod bay" not in open(skill.log_path, encoding="utf-8").read()


def test_handled_utterance_gets_no_fallback(skill):
    skill._intent_handled = True
    skill.handle_unhandled_utterance(utterance_message("hello workwell"))
    assert skill.said == []
    assert skill._intent_handled is False


def test_answer_to_a_question_gets_no_fallback(skill):
    skill._in_get_response = True
    skill.handle_unhandled_utterance(utterance_message("neck"))
    assert skill.said == []
    # The flag belongs to the open question and stays set until it ends.
    assert skill._in_get_response is True


def test_handler_waits_for_the_grace_period(skill):
    skill.settings["unhandled_grace_seconds"] = 3
    skill.handle_unhandled_utterance(utterance_message("hello"))
    assert skill.sleeps == [3]


# --- event log ---------------------------------------------------------------

def test_log_lines_are_json_with_time_and_event(skill):
    skill.handle_welcome(MESSAGE)
    entries = read_events(skill)
    assert entries[-1]["event"] == "intent" and entries[-1]["name"] == "welcome"
    assert entries[-1]["ts"].endswith("+00:00")


def test_log_can_be_switched_off(skill):
    before = read_events(skill)
    skill.settings["event_log_enabled"] = False
    skill.handle_welcome(MESSAGE)
    skill.handle_unhandled_utterance(utterance_message("anything"))
    assert read_events(skill) == before


@pytest.mark.parametrize("value", ["false", "off", "0", False])
def test_log_switch_accepts_text_values(skill, value):
    before = read_events(skill)
    skill.settings["event_log_enabled"] = value
    skill.handle_welcome(MESSAGE)
    assert read_events(skill) == before


def test_unwritable_log_never_raises(skill, tmp_path):
    skill.settings["event_log_path"] = str(tmp_path)  # a folder, not a file
    skill.handle_welcome(MESSAGE)
    assert skill.said == ["Welcome to WorkWell Orchestrator."]


def test_default_log_location_is_the_skill_data_folder(skill):
    skill.settings["event_log_path"] = ""
    path = skill._event_log_path()
    assert path.endswith("workwell_events.jsonl")
    assert skill.skill_id in path


def test_open_question_survives_an_earlier_utterance_handler(skill):
    """The handler of the utterance that opened a question must not close
    the question for the handler of the answer."""
    skill._in_get_response = True
    skill.handle_unhandled_utterance(utterance_message("start break reminders"))
    skill.handle_unhandled_utterance(utterance_message("fifteen"))
    assert skill.said == []
