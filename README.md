# WorkWell Orchestration Skill

An [OpenVoiceOS](https://openvoiceos.org) (OVOS) skill for workplace wellbeing, providing voice-guided exercises, breathing routines and periodic break reminders.

The skill provides a local voice interaction layer for wellbeing activities. It brings together guided neck, back and wrist exercises, breathing exercises and configurable break reminders, with spoken texts, exercise steps and timings that can be adapted without changing the code. It also provides extension points for customising spoken messages and adding further timed actions. Developed within the [WASABI project](https://wasabiproject.eu/) (Grant Agreement no. 101092176), it is released openly so that other OVOS users and developers can reuse, adapt and extend it independently.

<p align="center">
  <img src="docs/images/wasabi-eu-funding.jpg" alt="WASABI project logo and European Union flag. This project has received funding from the European Union's Horizon Europe research and innovation programme within the framework of the Wasabi Project funded under grant agreement No. 101092176." width="600">
</p>

## Contents

- [What the skill does](#what-the-skill-does)
- [Requirements](#requirements)
- [Installation](#installation)
- [First run](#first-run)
- [Voice commands](#voice-commands)
- [Settings](#settings)
- [Changing exercise texts and timing](#changing-exercise-texts-and-timing)
- [Illustrations](#illustrations)
- [Extension points](#extension-points)
- [Testing](#testing)
- [Event log](#event-log)
- [Known limitations](#known-limitations)
- [Notice](#notice)
- [Licence](#licence)

## What the skill does

- **Guided exercises** for neck, back and wrist. The skill asks which area, then speaks each step with pauses in between.
- **Breathing exercises** in two modes: a longer exhale and equal inhale and exhale. Breaths are counted aloud.
- **Break reminders** that repeat at an interval chosen by voice.
- **Menus and help** that list the available commands.
- **Status, voice change and end of session.**
- **Timed-action coordination.** Break reminders and any additional timed action share one lock. A timed action that becomes due while a question is open, or while another timed action runs, is retried after a short delay. A timed action that becomes due during an exercise is skipped for that round.
- **A local event log** (see [Event log](#event-log)).
- **Illustrations on a screen.** On a device with a screen, each step shows a small animated drawing of the movement (see [Illustrations](#illustrations)). Without a screen the skill works as before.

Spoken texts are stored in the locale folder, and timings and other values are skill settings, so both can be changed without editing the code.

## Requirements

- OVOS with an intent pipeline that reads Padatious `.intent` files.
- Python 3.9 or newer.
- `ovos-workshop`, `ovos-bus-client` and `ovos-config` (installed with the skill).
- Any speech-to-text and text-to-speech plugin. The skill does not depend on a specific one. The `change voice` command only works with the Piper text-to-speech plugin (see [Known limitations](#known-limitations)).

The automated tests were run with Python 3.13, `ovos-workshop` 8.0.0 and `ovos-bus-client` 1.5.0.

## Installation

Clone the repository and install the skill into the Python environment that runs the OVOS skills:

```
git clone https://github.com/iBreve/ovos-skill-workwell-orchestrator
cd ovos-skill-workwell-orchestrator
pip install .
```

In a containerised OVOS setup, install the package in the image that runs the skills. The skill container has to use the same OVOS configuration and message bus as the other OVOS services.

## First run

1. Restart the OVOS skills service so that it loads the skill. The skill id is `skill-workwell-orchestrator`.
2. Say "hello workwell". The skill answers "Welcome to WorkWell Orchestrator."
3. Say "help" to hear the list of commands.

The skill settings file is `~/.config/mycroft/skills/skill-workwell-orchestrator/settings.json` for the user that runs OVOS. It is created when the skill stores settings, and it only needs to contain the values that differ from the defaults.

## Voice commands

| Command | Example phrases | What happens |
|---|---|---|
| Welcome | "hello workwell", "start workwell" | Speaks a welcome. |
| Help | "help", "what can you do" | Speaks the list of commands. |
| Menu | "open menu", "quick menu" | Speaks a short overview of common commands. |
| Wellbeing menu | "wellbeing menu", "how can you improve my wellbeing" | Speaks the wellbeing commands. |
| Start exercise | "start exercise", "movement break", "continue stretching" | Asks for neck, back or wrist, then runs the exercise. |
| Breathing exercise | "breathing exercise", "guided breathing" | Asks for stress or concentration, then runs the breathing exercise. |
| Start break reminders | "start break reminders", "remind me to take breaks" | Asks for the number of minutes between reminders. A number, or the word "default", is accepted. Other answers do not start the reminders. |
| Stop break reminders | "stop break reminders", "cancel break reminders" | Stops the reminders. |
| System status | "system status", "are you running" | Speaks a short status. |
| Change voice | "change voice", "switch voice" | Offers the voices from the `voice_options` setting and switches the Piper voice. |
| End session | "end session", "system shutdown" | Stops the timed actions, speaks a goodbye and emits the message `workwell.session.end` on the OVOS message bus. |

Some phrases in the `.intent` files are variants that speech recognition produced during development, for example a misheard first word. They can be changed or extended in `skill_workwell_orchestrator/locale/en-us/`.

A bare "stop" is handled by OVOS itself. The skill does not react to it, and it does not speak the "not understood" reply for it.

If a command matches no intent, the skill speaks a short reply that points to "help".

## Settings

All settings are optional. Values that are missing, of the wrong type or negative fall back to the default.

The settings are described in `settingsmeta.json`, so they can be changed in [ovos-control-panel](https://github.com/OpenVoiceOS/ovos-control-panel) or any other interface that reads it. The two lists, `timed_actions` and `voice_options`, are edited as JSON.

| Setting | Default | Meaning |
|---|---|---|
| `break_interval_default_minutes` | 30 | Interval used when the answer is "default". |
| `timed_action_retry_seconds` | 20 | Delay before a deferred timed action is tried again. |
| `step_pause_seconds` | 2 | Pause after a spoken exercise instruction. |
| `hold_seconds` | 3 | Pause after "Hold". |
| `count_seconds` | 3 | Pause after each count in the wrist exercise. |
| `breathing_pause_seconds` | 1 | Pause between spoken breathing instructions. |
| `breath_count_seconds` | 1 | Pause after each counted breath. |
| `list_pause_seconds` | 1 | Pause between the lines of help and the wellbeing menu. |
| `neck_rounds` | 3 | Rounds in the neck exercise. |
| `back_rounds` | 3 | Rounds in the back exercise. |
| `breathing_rounds` | 3 | Rounds in each breathing exercise. |
| `show_images` | true | Shows an illustration of each step on the OVOS GUI. The `workwell.step` bus messages are sent either way. |
| `unhandled_grace_seconds` | 3 | Wait before an utterance counts as not understood. |
| `end_session_delay_seconds` | 4 | Wait between the goodbye and the `workwell.session.end` message. |
| `voice_change_settle_seconds` | 1 | Wait between changing the voice and announcing it. |
| `event_log_enabled` | true | Writes the local event log. |
| `event_log_unrecognised_text` | true | Stores the text of commands that were not understood. |
| `event_log_path` | empty | Path of the event log. Empty means the skill data folder. |
| `reword_hook_enabled` | false | Passes proactive messages through the rewording hook. |
| `reword_hook` | empty | Function that replaces the default rewording hook. |
| `timed_actions` | empty list | Additional timed actions (see [Extension points](#extension-points)). |
| `voice_options` | two LJ Speech voices | List of `{"id": ..., "name": ...}` voices offered by "change voice". `id` is the Piper voice identifier. |

Example `settings.json`:

```json
{
  "break_interval_default_minutes": 45,
  "hold_seconds": 5,
  "neck_rounds": 2,
  "event_log_unrecognised_text": false
}
```

## Changing exercise texts and timing

The steps of each exercise are stored in files in `skill_workwell_orchestrator/locale/en-us/`:

- `neck.exercise.json`, `back.exercise.json`, `wrist.exercise.json`
- `breathing.stress.json`, `breathing.focus.json`

Each step has a `say` text and a `wait`. The `wait` is either a timing label that refers to a setting, or a number of seconds.

| Label | Setting |
|---|---|
| `pause` | `step_pause_seconds` |
| `hold` | `hold_seconds` |
| `count` | `count_seconds` |
| `breath_pause` | `breathing_pause_seconds` |

An exercise file has an `intro`, an optional `first_round`, a `round` that is repeated for each round, and an `outro`. In round texts, `{round}` is replaced by the round number as a word and `{rounds}` by the number of rounds. A new exercise region needs a step file (`<region>.exercise.json`), a vocabulary file (`exercise.<region>.voc`), the region name in `_match_exercise_region` and, if it has rounds, a `<region>_rounds` entry in `defaults.py`.

OVOS speaks queued sentences one after the other and waits a limited time for the speech to finish before it listens again. Short sentences before a question keep the question from being cut off.

## Illustrations

<p align="center">
  <img src="docs/images/illustrations.svg" alt="Line drawings of a seated figure with a round face: tilting the head, rounding the back, wrists circling, arms stretched out, and a breathing circle." width="760">
</p>

Every exercise step can show a drawing of the movement. The drawings are small animated SVG files in `skill_workwell_orchestrator/gui/images/`: white lines on a dark screen, with blue for the movement and for where the stretch is felt. They contain no text, so every language uses the same files. The figure faces the user like a mirror: when the skill says "tilt to the right", the figure tilts towards the right of the screen.

A step names its drawing with `image`. The drawing stays until a later step names another one, so a "Hold." step keeps showing the pose before it:

```json
{"say": "Round {round}. Slowly tilt your head to the right.", "wait": "pause", "image": "neck_tilt_right.svg"},
{"say": "Hold.", "wait": "hold"}
```

The breathing files name a drawing for the rest between rounds, for breathing in and for breathing out (`image_rest`, `image_in`, `image_out`). The breathing circle grows or shrinks once over the counted seconds and then stays, so it keeps pace with the counting even when speech takes a little longer.

On the OVOS GUI the drawing is shown with `show_image` and released when the routine ends. For other screens, the skill sends each step on the message bus:

| Message | Data |
|---|---|
| `workwell.step` | `routine` (`neck`, `back`, `wrist`, `breathing.stress`, `breathing.focus`), `text` (what is spoken), `image` (full path of the drawing when the step changes it, else `null`), `wait_seconds` (pause after the text) |
| `workwell.routine.end` | `routine` |

The drawings are made by `scripts/make_images.py`, so new ones get the same style. Change or add a drawing there and run `python scripts/make_images.py --preview` (it also redraws the picture above); a test checks that the files match the script. The face is the one of [Emkay](https://emkay.ai), OpenVoiceOS in a browser, which the drawings were first made for.

## Extension points

The skill provides three ways to add behaviour without changing the existing flows.

### Rewording hook

Wherever the skill speaks a proactive message (the break reminder), the text passes through `reword(kind, fact, fallback)`. The default returns `fallback` unchanged.

- `kind` is the name of the message, for example `"break_reminder"`.
- `fact` is the message text that carries the content to keep.
- `fallback` is the text spoken if nothing else is available.

To use a replacement, write a function with that signature that returns the text to speak, make it importable in the Python environment of the skill, and set:

```json
{
  "reword_hook_enabled": true,
  "reword_hook": "my_package.rewording:reword"
}
```

An empty result or an exception results in the fallback text being spoken. When the skill code is modified or extended in Python, `skill.reword_hook` can be assigned directly, or `reword` can be overridden.

### Timed actions

A timed action is a named function that runs repeatedly at an interval. Timed actions share the lock and the deferral rules of the break reminder:

- A question is open: the action is deferred and retried after `timed_action_retry_seconds`.
- Another timed action holds the lock: the action is deferred and retried after `timed_action_retry_seconds`.
- A guided routine (exercise or breathing) runs: this run is skipped, and the action runs again after its normal interval.
- Otherwise the function runs while the lock is held, so it can speak without overlapping another timed action.

No timed action is registered by default. To register one, write a function without arguments, make it importable, and list it in the settings:

```json
{
  "timed_actions": [
    {
      "name": "water_reminder",
      "callable": "my_package.reminders:remind_water",
      "interval_seconds": 2700
    }
  ]
}
```

```python
# my_package/reminders.py
def remind_water():
    ...  # speak or send a message; runs while the shared lock is held
```

Entries that cannot be used (missing function, interval of zero or less, or the reserved name `break_reminder`) are skipped and written to the OVOS log. In Python, `skill.add_timed_action(name, callback, interval_seconds)` and `skill.remove_timed_action(name)` do the same.

### Adding an intent

An intent needs a phrase file, a handler and, if it speaks, a dialog file. The following example adds a command that speaks a fixed sentence.

1. Create `skill_workwell_orchestrator/locale/en-us/water.tip.intent` with one phrase per line:

   ```
   give me a water tip
   water tip
   ```

2. Create `skill_workwell_orchestrator/locale/en-us/water.tip.dialog` with the sentence to speak:

   ```
   A glass of water is within reach.
   ```

3. Add a handler to `WorkWellOrchestratorSkill` in `skill_workwell_orchestrator/__init__.py`:

   ```python
   @intent_handler('water.tip.intent')
   def handle_water_tip(self, message):
       self._intent_handled = True      # no "not understood" reply
       self._log_event("intent", name="water_tip")
       self.speak_dialog("water.tip")
   ```

Setting `_intent_handled` tells the skill that the command was understood. A handler that asks a question uses `self._ask("dialog.name")`, which marks the question as open for the timed actions.

## Testing

### Automated tests

```
pip install ".[test]"
pytest
```

The tests use a simulated message bus (`FakeBus` from `ovos-utils`). Waits are recorded instead of slept, so the suite runs without delay. The tests cover:

- loading the skill without an external service,
- the phrases of every intent file and the match between handlers and intent files,
- the exercise and breathing flows, their default timing, and settings changing the timing,
- a second exercise request while the first is waiting for an answer,
- break reminders: start, firing, stopping, and the accepted and rejected interval answers,
- two timed actions that are due together, and deferral while a question is open or a routine is running,
- the "not understood" reply and the ignored bare "stop",
- the event log, voice change and end of session,
- the hook defaults and the hooks named in the settings.

Intent phrases are checked with `padacioso`, a pure-Python matcher that uses the Padatious phrase syntax. It matches the written phrases. It does not reproduce the fuzzy matching of Padatious.

### Manual test use case

[docs/manual-test.md](docs/manual-test.md) is a scripted session with the phrases to say, the expected spoken text and the event log lines to look for.

### Running OVOS with only this skill

A minimal setup needs the OVOS message bus, OVOS core and this skill. The steps below were run with `ovos-core` 2.1.1. They use a throwaway home folder, so an existing OVOS configuration is not touched. Stop any other OVOS installation first, because the message bus uses port 8181.

1. Install OVOS next to the skill, in the same Python environment (activate it first). The installation can change the installed version of `ovos-workshop`; the skill works with the versions that OVOS core selects.

   ```
   pip install ovos-messagebus ovos-core padacioso
   ```

2. Open three terminals. In each of them, activate the environment first and then switch to the throwaway home folder. Run this once per terminal:

   ```
   export HOME="$HOME/ovos-test-home"
   mkdir -p "$HOME/.config/mycroft"
   ```

3. Create `$HOME/.config/mycroft/mycroft.conf` with the intent pipeline:

   ```
   {
     "lang": "en-US",
     "intents": {
       "pipeline": [
         "ovos-converse-pipeline-plugin",
         "ovos-padacioso-pipeline-plugin-high",
         "ovos-padacioso-pipeline-plugin-medium",
         "ovos-padacioso-pipeline-plugin-low",
         "ovos-fallback-pipeline-plugin-low"
       ]
     }
   }
   ```

4. In the first terminal, start `ovos-messagebus`. In the second terminal, start `ovos-core` and wait for the line "Skill skill-workwell-orchestrator loaded successfully".

5. In the third terminal, go to the folder of this repository and send utterances with `scripts/bus_console.py`. It prints the texts that OVOS speaks:

   ```
   python scripts/bus_console.py
   ```

   Type an utterance, for example `hello workwell`, and press Enter. When the skill asks a question, type the answer after the question has been spoken. Press `Ctrl+D` to quit the console.

6. Stop `ovos-core` and `ovos-messagebus` with `Ctrl+C`. The folder `ovos-test-home` in your home folder holds the configuration, settings and event log of the test, and can be deleted.

For spoken input and output, also start the OVOS listener and audio services with the speech-to-text and text-to-speech plugins of your choice. The configuration of other OVOS versions can differ. See the OVOS documentation for the installed version.

## Event log

The skill writes one JSON object per line to a local file. Nothing is sent over a network.

- **Location:** `event_log_path`, or by default `workwell_events.jsonl` in the skill data folder. For the user that runs OVOS this is `~/.local/share/mycroft/filesystem/skills/skill-workwell-orchestrator/workwell_events.jsonl`.
- **Fields:** `ts` (UTC time) and `event`, plus event-specific fields.
- **Switching off:** set `event_log_enabled` to `false`.

| Event | Extra fields |
|---|---|
| `skill_started`, `skill_stopped` | |
| `intent` | `name` of the command |
| `exercise_started`, `exercise_completed` | `region` |
| `exercise_region_not_recognized` | |
| `breathing_started`, `breathing_completed` | `mode` |
| `breathing_option_not_recognized` | |
| `break_reminders_started` | `interval_minutes` |
| `break_reminders_not_started` | `reason` (`no_answer` or `not_a_number`) |
| `break_reminders_stopped` | |
| `break_reminder_fired` | |
| `timed_action_deferred` | `which`, `reason` (`question_open` or `busy`) |
| `timed_action_skipped` | `which`, `reason` (`routine_active`) |
| `unhandled_utterance` | `text` |
| `voice_changed` | `voice` |
| `voice_change_unavailable` | |
| `session_ended` | |

The text of a command that was not understood is stored in `unhandled_utterance`. Set `event_log_unrecognised_text` to `false` to store the event without the text. The text of answers to the skill's questions is not stored. The OVOS log shows the heard text of not understood commands.

## Known limitations

- Only English (`en-us`) is included. Intervals and voice choices are read as English number words or digits.
- `change voice` edits the user's OVOS configuration file and only works with the Piper text-to-speech plugin.
- A command counts as not understood when no intent handled it within `unhandled_grace_seconds`. This is based on timing.
- The skill does not interrupt a running exercise.
- Answers to questions are matched by keywords in the `.voc` files.

## Notice

The skill provides general wellbeing prompts. It is not a medical device, and it does not detect or respond to emergencies.

## Licence

Apache License, Version 2.0. See [LICENSE](LICENSE) and [NOTICE](NOTICE).

Copyright 2026 iBreve Ltd

The exercise and breathing instructions were written for this skill and are covered by the same licence.
