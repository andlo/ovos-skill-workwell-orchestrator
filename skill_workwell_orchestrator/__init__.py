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

"""WorkWell orchestration skill for OpenVoiceOS (OVOS).

Coordinates voice-driven wellbeing flows: guided exercises, breathing
exercises and break reminders. See the README for the voice commands, the
settings and the extension points.
"""

import os
import threading
import time

from ovos_bus_client.message import Message
from ovos_config.config import update_mycroft_config
from ovos_utils import classproperty
from ovos_utils.process_utils import RuntimeRequirements
from ovos_workshop.decorators import intent_handler
from ovos_workshop.skills import OVOSSkill

from .defaults import DEFAULT_SETTINGS, MAX_INTERVAL_MINUTES
from .event_log import EventLog
from .exercises import RoutineRunner
from .hooks import default_reword, load_callable
from .numbers import number_to_words, words_to_number
from .timed_actions import TimedActionManager

BREAK_REMINDER = "break_reminder"
IMAGE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                         "gui", "images")
_FALSE_WORDS = ("false", "0", "no", "off", "")


class WorkWellOrchestratorSkill(OVOSSkill):

    @classproperty
    def runtime_requirements(self):
        # The skill works fully offline: OVOS must not wait for a network or
        # internet connection before loading it.
        return RuntimeRequirements(
            internet_before_load=False,
            network_before_load=False,
            requires_internet=False,
            requires_network=False,
            no_internet_fallback=True,
            no_network_fallback=True,
        )

    def initialize(self):
        self.log.info("WorkWell Orchestrator Skill initialized")
        self._intent_handled = False
        self._in_get_response = False
        self._question_open = False
        self._routine_active = False
        self._exercise_flow_active = False
        self._routine_name = None
        self._image_shown = False
        self._timed_action_lock = threading.Lock()

        # Rewording hook: replace this attribute, name a function in the
        # setting `reword_hook`, or override `reword`.
        self.reword_hook = default_reword
        self._loaded_hooks = {}

        self._events = EventLog(
            enabled=lambda: self._flag("event_log_enabled"),
            path=self._event_log_path,
            log=self.log,
        )
        self._timed_actions = TimedActionManager(
            lock=self._timed_action_lock,
            question_open=lambda: self._question_open,
            routine_active=lambda: self._routine_active,
            retry_seconds=lambda: self._number_setting(
                "timed_action_retry_seconds"),
            log_event=self._log_event,
            log=self.log,
        )
        self._runner = RoutineRunner(
            speak=lambda text: self.speak(text),
            sleep=lambda seconds: self._sleep(seconds),
            seconds=self._number_setting,
            show=self._show_step,
        )

        self._register_configured_timed_actions()

        self.add_event("recognizer_loop:utterance",
                       self.handle_unhandled_utterance)
        self._log_event("skill_started")

    # ------------------------------------------------------------------
    # Settings and helpers
    # ------------------------------------------------------------------

    def _setting(self, key):
        return self.settings.get(key, DEFAULT_SETTINGS[key])

    def _number_setting(self, key):
        """Seconds or similar: a number of zero or more, else the default."""
        default = DEFAULT_SETTINGS[key]
        try:
            value = float(self._setting(key))
        except (TypeError, ValueError):
            return default
        if value != value or value < 0:
            return default
        return value

    def _int_setting(self, key, minimum=1):
        default = DEFAULT_SETTINGS[key]
        try:
            value = int(self._setting(key))
        except (TypeError, ValueError):
            return default
        return value if value >= minimum else default

    def _flag(self, key):
        value = self._setting(key)
        if isinstance(value, str):
            return value.strip().lower() not in _FALSE_WORDS
        return bool(value)

    def _voice_options(self):
        value = self._setting("voice_options")
        options = []
        if isinstance(value, list):
            for item in value:
                if (isinstance(item, dict) and item.get("id")
                        and item.get("name")):
                    options.append({"id": str(item["id"]),
                                    "name": str(item["name"])})
        return options

    def _sleep(self, seconds):
        time.sleep(seconds)

    def _event_log_path(self):
        path = self._setting("event_log_path")
        if path:
            return os.path.expanduser(str(path))
        return os.path.join(self.file_system.path, "workwell_events.jsonl")

    def _log_event(self, event, **data):
        """Append one event to the local event log. Never raises."""
        self._events.write(event, **data)

    def _ask(self, dialog, data=None):
        """Speak a dialog and wait for the spoken answer."""
        self._in_get_response = True
        self._question_open = True
        try:
            return self.get_response(dialog, data)
        finally:
            self._question_open = False
            self._in_get_response = False
            self._intent_handled = True

    def _speak_list(self, name):
        """Speak the lines of a list file one after the other."""
        lines = self.resources.load_list_file(name) or []
        pause = self._number_setting("list_pause_seconds")
        for index, line in enumerate(lines):
            if index and pause > 0:
                self._sleep(pause)
            self.speak(line)

    def _every_n_minutes_phrase(self, minutes):
        """Return 'every minute' or 'every N minutes' for spoken text."""
        if minutes == 1:
            return "every minute"
        return f"every {minutes} minutes"

    # ------------------------------------------------------------------
    # Illustrations
    # ------------------------------------------------------------------

    def _image_path(self, image):
        """Full path of an illustration in gui/images, or None."""
        if not image:
            return None
        path = os.path.join(IMAGE_DIR, os.path.basename(str(image)))
        if not os.path.isfile(path):
            self.log.warning("WorkWell: no illustration named %s", image)
            return None
        return path

    def _show_step(self, image, text, seconds):
        """Tell screens that a step starts.

        Every step is sent on the bus as `workwell.step`, so any screen
        (the OVOS GUI, a dashboard, a phone) can follow along. `image` is
        only set when the step changes the illustration; otherwise the
        last one stays. With the setting `show_images` on, the image is
        also shown on the OVOS GUI.
        """
        path = self._image_path(image)
        self.bus.emit(Message("workwell.step", {
            "routine": self._routine_name,
            "text": text,
            "image": path,
            "wait_seconds": seconds,
        }))
        if path and self._flag("show_images"):
            try:
                self.gui.show_image("file://" + path,
                                    fill="PreserveAspectFit",
                                    background_color="#000000",
                                    override_idle=True)
                self._image_shown = True
            except Exception:
                self.log.exception("WorkWell: could not show %s", path)

    def _start_routine(self, name):
        self._routine_name = name
        self._routine_active = True

    def _end_routine(self):
        """Release the screen and tell listeners the routine is over."""
        self._routine_active = False
        self.bus.emit(Message("workwell.routine.end",
                              {"routine": self._routine_name}))
        self._routine_name = None
        if self._image_shown:
            self._image_shown = False
            try:
                self.gui.release()
            except Exception:
                self.log.exception("WorkWell: could not release the GUI")

    # ------------------------------------------------------------------
    # Extension points
    # ------------------------------------------------------------------

    def _load_hook(self, spec):
        """Import a function named in the settings. None if it fails."""
        if spec not in self._loaded_hooks:
            try:
                self._loaded_hooks[spec] = load_callable(spec)
            except Exception:
                self.log.exception("WorkWell: could not load '%s'", spec)
                self._loaded_hooks[spec] = None
        return self._loaded_hooks[spec]

    def reword(self, kind, fact, fallback):
        """Return the text to speak for a proactive message.

        Calls the rewording hook when the setting `reword_hook_enabled` is
        on: `self.reword_hook` if it was replaced, else the function named
        in the setting `reword_hook`. Any problem results in `fallback`.
        """
        if not self._flag("reword_hook_enabled"):
            return fallback
        hook = self.reword_hook
        spec = self._setting("reword_hook")
        if hook is default_reword and spec:
            hook = self._load_hook(str(spec)) or default_reword
        try:
            text = hook(kind, fact, fallback)
        except Exception:
            self.log.exception("WorkWell: reword hook failed")
            return fallback
        if isinstance(text, str) and text.strip():
            return text
        return fallback

    def add_timed_action(self, name, callback, interval_seconds):
        """Register a timed action that follows the shared lock rules."""
        self._timed_actions.add(name, callback, interval_seconds)

    def remove_timed_action(self, name):
        """Stop and unregister a timed action."""
        return self._timed_actions.remove(name)

    def _register_configured_timed_actions(self):
        """Register the timed actions named in the setting `timed_actions`.

        Each entry is `{"name": ..., "callable": "package.module:function",
        "interval_seconds": ...}`. Entries that cannot be used are skipped.
        """
        entries = self._setting("timed_actions")
        if not isinstance(entries, list):
            return
        for entry in entries:
            try:
                name = str(entry["name"])
                interval = float(entry["interval_seconds"])
                if not name or interval <= 0 or name == BREAK_REMINDER:
                    raise ValueError("invalid name or interval")
                callback = load_callable(entry["callable"])
            except Exception:
                self.log.exception(
                    "WorkWell: skipped timed action entry %r", entry)
                continue
            self.add_timed_action(name, callback, interval)

    # ------------------------------------------------------------------
    # Welcome, help and menus
    # ------------------------------------------------------------------

    @intent_handler('welcome.intent')
    def handle_welcome(self, message):
        self._intent_handled = True
        self._log_event("intent", name="welcome")
        self.speak_dialog("welcome")

    @intent_handler('help.intent')
    def handle_help(self, message):
        self._intent_handled = True
        self._log_event("intent", name="help")
        self._speak_list("help")

    @intent_handler('menu.intent')
    def handle_menu(self, message):
        self._intent_handled = True
        self._log_event("intent", name="menu")
        self.speak_dialog("menu")

    @intent_handler('wellbeing.menu.intent')
    def handle_wellbeing_menu(self, message):
        self._intent_handled = True
        self._log_event("intent", name="wellbeing_menu")
        self._speak_list("wellbeing.menu")

    @intent_handler('system.status.intent')
    def handle_system_status(self, message):
        self._intent_handled = True
        self._log_event("intent", name="system_status")
        self.speak_dialog("system.status")

    # ------------------------------------------------------------------
    # End session
    # ------------------------------------------------------------------

    @intent_handler('end.session.intent')
    def handle_end_session(self, message):
        """Stop the timed actions and announce the end of the session.

        The skill emits the bus message `workwell.session.end`. What
        happens next is up to whatever listens for it.
        """
        self._intent_handled = True
        self._log_event("intent", name="end_session")
        self._timed_actions.remove_all()
        self.speak_dialog("end.session")
        delay = self._number_setting("end_session_delay_seconds")
        if delay > 0:
            self._sleep(delay)
        self.bus.emit(Message("workwell.session.end"))
        self._log_event("session_ended")

    # ------------------------------------------------------------------
    # Voice
    # ------------------------------------------------------------------

    @intent_handler('voice.select.intent')
    def handle_voice_select(self, message):
        self._intent_handled = True
        self._log_event("intent", name="voice_select")

        tts_config = self.config_core.get("tts") or {}
        module = str(tts_config.get("module") or "")
        if "piper" not in module.lower():
            self._log_event("voice_change_unavailable")
            self.speak_dialog("voice.unsupported")
            return

        voices = self._voice_options()
        if not voices:
            self.speak_dialog("voice.none")
            return

        options = ", ".join(
            f"{number_to_words(index)} for {voice['name']}"
            for index, voice in enumerate(voices, start=1)
        )
        response = self._ask("voice.options", {"options": options})

        choice = words_to_number(response) if response else None
        if choice and 1 <= choice <= len(voices):
            voice = voices[choice - 1]
            update_mycroft_config(
                {"tts": {module: {"voice": voice["id"]}}})
            self._sleep(self._number_setting("voice_change_settle_seconds"))
            self.speak_dialog("voice.select", {"voice_name": voice["name"]})
            self._log_event("voice_changed", voice=voice["name"])
        else:
            self.speak_dialog("voice.unknown",
                              {"last": number_to_words(len(voices))})

    # ------------------------------------------------------------------
    # Guided exercises
    # ------------------------------------------------------------------

    @intent_handler('start.exercise.intent')
    def handle_start_exercise(self, message):
        self._intent_handled = True
        self._log_event("intent", name="start_exercise")

        if self._exercise_flow_active:
            self.speak_dialog("start.exercise.waiting")
            return

        self._exercise_flow_active = True
        try:
            response = self._ask("start.exercise")
            region = self._match_exercise_region(response)

            if region is None:
                self.speak_dialog("start.exercise.unknown")
                self._log_event("exercise_region_not_recognized")
                return

            script = self.resources.load_json_file(f"{region}.exercise")
            if not script:
                self.log.error("WorkWell: no step file for %s", region)
                return

            rounds = (self._int_setting(f"{region}_rounds")
                      if f"{region}_rounds" in DEFAULT_SETTINGS else 1)
            self._start_routine(region)
            try:
                self._log_event("exercise_started", region=region)
                self._runner.run_exercise(script, rounds)
                self._log_event("exercise_completed", region=region)
            finally:
                self._end_routine()
        finally:
            self._exercise_flow_active = False

    def _match_exercise_region(self, response):
        """Return 'neck', 'back', 'wrist', or None."""
        if not response:
            return None
        for region in ("neck", "back", "wrist"):
            if self.voc_match(response, f"exercise.{region}"):
                return region
        return None

    # ------------------------------------------------------------------
    # Breathing exercise
    # ------------------------------------------------------------------

    @intent_handler('breathing.exercise.intent')
    def handle_breathing_exercise(self, message):
        self._intent_handled = True
        self._log_event("intent", name="breathing_exercise")

        response = self._ask("breathing.question")
        mode = None
        if response:
            if self.voc_match(response, "breathing.stress"):
                mode = "stress"
            elif self.voc_match(response, "breathing.focus"):
                mode = "focus"

        if mode is None:
            self.speak_dialog("breathing.unknown")
            self._log_event("breathing_option_not_recognized")
            return

        script = self.resources.load_json_file(f"breathing.{mode}")
        if not script:
            self.log.error("WorkWell: no step file for breathing %s", mode)
            return

        self._start_routine(f"breathing.{mode}")
        try:
            self._log_event("breathing_started", mode=mode)
            self._runner.run_breathing(
                script, self._int_setting("breathing_rounds"))
            self._log_event("breathing_completed", mode=mode)
        finally:
            self._end_routine()

    # ------------------------------------------------------------------
    # Break reminders
    # ------------------------------------------------------------------

    @intent_handler('movement.break.start.intent')
    def handle_start_break_reminders(self, message):
        self._intent_handled = True
        self._log_event("intent", name="start_break_reminders")

        if self._timed_actions.is_registered(BREAK_REMINDER):
            self.speak_dialog("break.already")
            return

        default_minutes = self._int_setting("break_interval_default_minutes")
        response = self._ask(
            "break.interval.question",
            {"default": number_to_words(default_minutes)})

        interval_minutes = self._parse_interval(response, default_minutes)
        if interval_minutes is None:
            self.speak_dialog("break.interval.invalid")
            self._log_event(
                "break_reminders_not_started",
                reason="no_answer" if not response else "not_a_number")
            return

        self._timed_actions.add(
            BREAK_REMINDER, self._speak_break_reminder,
            interval_minutes * 60)
        self.speak_dialog(
            "break.started",
            {"every": self._every_n_minutes_phrase(interval_minutes)})
        self._log_event("break_reminders_started",
                        interval_minutes=interval_minutes)

    @intent_handler('movement.break.stop.intent')
    def handle_stop_break_reminders(self, message):
        self._intent_handled = True
        self._log_event("intent", name="stop_break_reminders")

        if not self._timed_actions.remove(BREAK_REMINDER):
            self.speak_dialog("break.not.running")
            return

        self.speak_dialog("break.stopped")
        self._log_event("break_reminders_stopped")

    def _speak_break_reminder(self):
        self._log_event("break_reminder_fired")
        fallback = self.resources.render_dialog("break.reminder")
        self.speak(self.reword(BREAK_REMINDER, fallback, fallback))

    def _parse_interval(self, response, default):
        """Minutes from a spoken answer, or None if it is not usable.

        Accepts a number ("20", "twenty") or the word "default". Anything
        else, an answer of zero, or more than a day is rejected.
        """
        if not response:
            return None
        text = response.strip().lower()
        if "default" in text:
            return default
        number = words_to_number(text)
        if number and 0 < number <= MAX_INTERVAL_MINUTES:
            return int(number)
        return None

    # ------------------------------------------------------------------
    # Commands that are not understood
    # ------------------------------------------------------------------

    def handle_unhandled_utterance(self, message):
        self._sleep(self._number_setting("unhandled_grace_seconds"))
        if self._intent_handled:
            self._intent_handled = False
            return
        if self._in_get_response:
            # A question is still open. `_ask` clears the flag when it ends.
            return
        utterances = message.data.get("utterances", [])
        utterance = utterances[0] if utterances else ""
        if utterance.strip().lower() == "stop":
            return
        self.log.info("WorkWell: unhandled utterance: %s", utterance)
        if self._flag("event_log_unrecognised_text"):
            self._log_event("unhandled_utterance", text=utterance)
        else:
            self._log_event("unhandled_utterance")
        self.speak_dialog("fallback.unknown")

    def shutdown(self):
        # A skill that never received a message bus was not initialized.
        if getattr(self, "_timed_actions", None) is not None:
            self._timed_actions.remove_all()
            self._log_event("skill_stopped")
        super().shutdown()


def create_skill(**kwargs):
    return WorkWellOrchestratorSkill(**kwargs)
