# Manual test use case

A scripted session that exercises every command of the skill. It can be run with a microphone, or without one by sending utterances over the OVOS message bus.

## Preparation

1. Start OVOS with this skill installed (see "Running OVOS with only this skill" in the README).
2. Open the OVOS log to watch the skill start. It should report no errors or warnings about missing services.
3. Open the event log in a second terminal:

   ```
   tail -f ~/.local/share/mycroft/filesystem/skills/skill-workwell-orchestrator/workwell_events.jsonl
   ```

   Use the folder of the user that runs OVOS, or the path in the `event_log_path` setting.
4. Without a microphone, start the bus console in a third terminal and type the utterances there:

   ```
   python scripts/bus_console.py
   ```

   Spoken texts appear in the console as lines that start with `OVOS:`. Answers to questions are typed in the same way. Type the answer after the question has been spoken.

Timings below are the defaults. Settings can shorten them, for example `"hold_seconds": 1` and `"step_pause_seconds": 1`.

## Session

| Step | Say | Expect (spoken text or key words) | Event log |
|---|---|---|---|
| 1 | "hello workwell" | "Welcome to WorkWell Orchestrator." | `intent` with `name` `welcome` |
| 2 | "help" | "Here are all available commands." followed by seven lines, each starting with "Say" | `intent` `help` |
| 3 | "open menu" | "Quick menu. Say start exercise for a movement break." and further commands | `intent` `menu` |
| 4 | "wellbeing menu" | "Here is how I can help with your wellbeing." followed by three lines | `intent` `wellbeing_menu` |
| 5a | "start exercise" | "Starting exercise session. Which area would you like to work on? Say neck, back, or wrist." | `intent` `start_exercise` |
| 5b | "wrist" | "Starting wrist exercise." then the steps, ending with "Well done. You completed the wrist exercise." About 40 seconds | `exercise_started`, `exercise_completed` with `region` `wrist` |
| 6a | "breathing exercise" | "Would you like to reduce stress, or support concentration?" | `intent` `breathing_exercise` |
| 6b | "stress" | "Let's do three rounds of a prolonged-exhale breathing exercise." then counted breaths, ending with "Well done!". About 50 seconds | `breathing_started`, `breathing_completed` with `mode` `stress` |
| 7a | "start break reminders" | "How many minutes between reminders? Just say a number, or default for the recommended thirty minutes." | `intent` `start_break_reminders` |
| 7b | "one" | "Break reminders are set and I will remind you every minute. Say stop break reminders anytime to cancel them." | `break_reminders_started` with `interval_minutes` 1 |
| 7c | wait about one minute | One of the reminder texts in `break.reminder.dialog`, for example "Time for a short movement break. Stand up, stretch, and relax your shoulders." | `break_reminder_fired` |
| 8a | "start break reminders" (again) | "Break reminders are already running." No question is asked | `intent` `start_break_reminders` only |
| 8b | see "Deferral" below | | `timed_action_deferred` |
| 9 | "stop break reminders" | "Break reminders stopped." | `break_reminders_stopped` |
| 10 | "stop break reminders" (again) | "Break reminders are not currently running." | `intent` `stop_break_reminders` |
| 11 | "start break reminders", then answer "banana" | "I did not catch a number, so I did not start break reminders. Say start break reminders to try again." No reminders start | `break_reminders_not_started` with `reason` `not_a_number` |
| 12 | "tell me about the weather on mars" | After about three seconds: "I heard you, but did not understand your command. Say help to hear what I can do." | `unhandled_utterance` with `text` |
| 13 | "stop" | No reply from the skill (OVOS handles the word itself) | no new line |
| 14 | "system status" | "WorkWell is running and voice recognition is active." | `intent` `system_status` |
| 15 | "change voice" | With the Piper plugin: "Available voices are: one for ..., two for .... Which would you like?" Answer "one": "Voice changed to ..." Without Piper: "Changing the voice is only available with the Piper voice engine." | `voice_changed`, or `voice_change_unavailable` |
| 16 | "end session" | "Ending the WorkWell session. Goodbye." The bus console prints `BUS: workwell.session.end` | `intent` `end_session`, `session_ended` |

Step 12 needs an utterance that no other installed skill answers.

## Deferral (step 8b)

A break reminder that becomes due while the skill waits for an answer is deferred and tried again after `timed_action_retry_seconds` (20 seconds by default).

1. Start break reminders with an interval of one minute (steps 7a and 7b).
2. About 50 seconds later, say "start exercise" and do not answer.
3. When the minute is over while the question is still open, the event log shows `timed_action_deferred` with `reason` `question_open`.
4. Once the question has closed without an answer, the reminder is spoken about 20 seconds after the deferral, and the log shows `break_reminder_fired`.

If you answer the question and an exercise starts, the next attempt is skipped for as long as the exercise runs. The log then shows `timed_action_skipped` with `reason` `routine_active`, and the next reminder follows one interval later.

Stop the reminders afterwards (step 9).

## Result

The run passes when every step produced the expected spoken text and the event log lines, and the OVOS log shows no errors. Timings may differ by a few seconds, because speech takes time to play.
