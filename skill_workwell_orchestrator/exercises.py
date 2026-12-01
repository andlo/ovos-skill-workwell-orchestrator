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

"""Runs guided exercises and breathing routines from step files.

The spoken text and the order of the steps live in JSON files in the locale
folder (for example ``locale/en-us/neck.exercise.json``). Durations are not
stored in those files. Each step names a timing label (``pause``, ``hold``,
``count`` or ``breath_pause``) that is resolved from the skill settings, or
gives a number of seconds directly.

Exercise file layout::

    {
      "intro":       [ {"say": "...", "wait": "pause"}, ... ],
      "first_round": [ ... ],      # optional, used for round 1 only
      "round":       [ ... ],      # optional, repeated for every round
      "outro":       [ ... ]
    }

In round texts ``{round}`` is replaced by the round number as a word and
``{rounds}`` by the total number of rounds.

A step can also name an illustration, ``"image": "neck_tilt_right.svg"``,
from the skill's ``gui/images`` folder. It is shown when the step starts and
stays until a later step names another one, so a "Hold." step keeps showing
the pose before it. The images have no text, so every language can use them.

Breathing file layout::

    {
      "intro": [ ... ],
      "inhale": 4, "exhale": 6,
      "breathe_in": "Breathe in for {count}.",
      "breathe_out": "And now breathe out for {count}.",
      "lead_in_middle": "One more time.",
      "lead_in_last": "Now the final round.",
      "outro": [ ... ],
      "image_rest": "breathe_rest.svg",   # optional illustrations: before and
      "image_in": "breathe_in_4.svg",     # between the rounds, breathing in
      "image_out": "breathe_out_6.svg"    # and breathing out
    }
"""

from .defaults import (
    BREATH_ANNOUNCE_GAP_SECONDS,
    BREATH_PHASE_GAP_SECONDS,
    BREATH_ROUND_END_SECONDS,
    TIMING_LABELS,
)
from .numbers import number_to_words


class RoutineRunner:
    def __init__(self, speak, sleep, seconds, show=None):
        """
        Args:
            speak: callable taking the text to speak.
            sleep: callable taking a number of seconds to wait.
            seconds: callable taking a settings key, returning seconds.
            show: optional callable ``show(image, text, seconds)`` called as
                each step starts, before it is spoken. ``image`` is the
                step's illustration or None; ``seconds`` is the wait after
                the text.
        """
        self._speak = speak
        self._sleep = sleep
        self._seconds = seconds
        self._show = show or (lambda image, text, seconds: None)

    def wait_seconds(self, wait):
        """Resolve a ``wait`` value (label, number or None) to seconds."""
        if wait is None:
            return 0
        if isinstance(wait, (int, float)):
            return wait
        if wait not in TIMING_LABELS:
            raise ValueError(f"unknown timing label: {wait}")
        return self._seconds(TIMING_LABELS[wait])

    def run_steps(self, steps, **values):
        for step in steps:
            text = step["say"].format(**values)
            seconds = self.wait_seconds(step.get("wait"))
            self._show(step.get("image"), text, seconds)
            self._speak(text)
            if seconds > 0:
                self._sleep(seconds)

    def run_exercise(self, script, rounds):
        total = number_to_words(rounds)
        self.run_steps(script.get("intro", []), rounds=total)
        if "round" in script:
            for number in range(1, rounds + 1):
                if number == 1 and "first_round" in script:
                    steps = script["first_round"]
                else:
                    steps = script["round"]
                self.run_steps(steps, round=number_to_words(number),
                               rounds=total)
        self.run_steps(script.get("outro", []), rounds=total)

    def run_breathing(self, script, rounds):
        self.run_steps(script.get("intro", []), rounds=number_to_words(rounds))
        for number in range(1, rounds + 1):
            lead_in = None
            if rounds > 1 and number == rounds:
                lead_in = script.get("lead_in_last")
            elif number > 1:
                lead_in = script.get("lead_in_middle")
            self._breath_round(script, lead_in)
        self.run_steps(script.get("outro", []))

    def _count(self, total):
        count_seconds = self._seconds("breath_count_seconds")
        for number in range(1, total + 1):
            self._show(None, str(number), count_seconds)
            self._speak(str(number))
            self._sleep(count_seconds)

    def _breath_round(self, script, lead_in):
        inhale = script["inhale"]
        exhale = script["exhale"]
        if lead_in:
            pause = self._seconds("breathing_pause_seconds")
            self._show(script.get("image_rest"), lead_in, pause)
            self._speak(lead_in)
            self._sleep(pause)
        text = script["breathe_in"].format(count=inhale)
        self._show(script.get("image_in"), text, BREATH_ANNOUNCE_GAP_SECONDS)
        self._speak(text)
        self._sleep(BREATH_ANNOUNCE_GAP_SECONDS)
        self._count(inhale)
        self._sleep(BREATH_PHASE_GAP_SECONDS)
        text = script["breathe_out"].format(count=exhale)
        self._show(script.get("image_out"), text, BREATH_ANNOUNCE_GAP_SECONDS)
        self._speak(text)
        self._sleep(BREATH_ANNOUNCE_GAP_SECONDS)
        self._count(exhale)
        self._sleep(BREATH_ROUND_END_SECONDS)
