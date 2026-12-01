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

"""Default values for the skill settings.

Every key can be overridden in the skill's ``settings.json``. Values that are
missing, of the wrong type or negative fall back to the default listed here.
"""

DEFAULT_SETTINGS = {
    # Break reminders
    "break_interval_default_minutes": 30,
    "timed_action_retry_seconds": 20,

    # Exercise timing (seconds)
    "step_pause_seconds": 2,        # pause after a spoken instruction
    "hold_seconds": 3,              # pause after the word "Hold"
    "count_seconds": 3,             # pause after each spoken count (wrist)
    "breathing_pause_seconds": 1,   # pause between breathing instructions
    "breath_count_seconds": 1,      # pause after each spoken breath count
    "list_pause_seconds": 1,        # pause between lines of help and menus

    # Number of rounds
    "neck_rounds": 3,
    "back_rounds": 3,
    "breathing_rounds": 3,

    # Screen: show an illustration of each step on the OVOS GUI
    "show_images": True,

    # Conversation handling
    "unhandled_grace_seconds": 3,
    "end_session_delay_seconds": 4,
    "voice_change_settle_seconds": 1,

    # Event log
    "event_log_enabled": True,
    "event_log_unrecognised_text": True,
    "event_log_path": "",           # empty: file in the skill data folder

    # Hooks
    "reword_hook_enabled": False,
    "reword_hook": "",              # "package.module:function"
    "timed_actions": [],            # [{"name", "callable", "interval_seconds"}]

    # Voices offered by "change voice" (Piper voice identifiers)
    "voice_options": [
        {"id": "en_US-ljspeech-medium", "name": "LJ Speech medium"},
        {"id": "en_US-ljspeech-high", "name": "LJ Speech high"},
    ],
}

# Upper limit for a break reminder interval entered by voice.
MAX_INTERVAL_MINUTES = 1440

# Names of the timing labels used in the exercise step files, mapped to the
# setting that holds their duration in seconds.
TIMING_LABELS = {
    "pause": "step_pause_seconds",
    "hold": "hold_seconds",
    "count": "count_seconds",
    "breath_pause": "breathing_pause_seconds",
}

# Fixed gaps inside one breathing round (seconds).
BREATH_ANNOUNCE_GAP_SECONDS = 0.5
BREATH_PHASE_GAP_SECONDS = 1
BREATH_ROUND_END_SECONDS = 2
