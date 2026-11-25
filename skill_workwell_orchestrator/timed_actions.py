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

"""Timed actions that share one lock and one set of deferral rules.

A timed action is a named callback that runs repeatedly at an interval, for
example the break reminder. All timed actions share a single lock, so two
actions that become due together run one after the other. When an action
becomes due, the manager applies these rules:

* A question is open (the skill waits for a spoken answer): the action is
  deferred and retried after ``retry_seconds``.
* The lock is held by another timed action: the action is deferred and
  retried after ``retry_seconds``.
* A guided routine (exercise or breathing) is running: this run is skipped
  and the action is scheduled again after its normal interval.
* Otherwise the callback runs while the lock is held.
"""

import threading


class _Action:
    def __init__(self, name, callback, interval_seconds):
        self.name = name
        self.callback = callback
        self.interval_seconds = interval_seconds
        self.timer = None


class TimedActionManager:
    def __init__(self, lock, question_open, routine_active, retry_seconds,
                 log_event, log):
        """
        Args:
            lock: the shared ``threading.Lock``.
            question_open: callable returning True while a question is open.
            routine_active: callable returning True while a routine runs.
            retry_seconds: callable returning the retry delay in seconds.
            log_event: callable ``(event, **data)`` writing to the event log.
            log: logger.
        """
        self._lock = lock
        self._question_open = question_open
        self._routine_active = routine_active
        self._retry_seconds = retry_seconds
        self._log_event = log_event
        self._log = log
        self._actions = {}
        self._mutex = threading.Lock()

    def names(self):
        """Names of the registered timed actions."""
        with self._mutex:
            return sorted(self._actions)

    def is_registered(self, name):
        with self._mutex:
            return name in self._actions

    def interval_seconds(self, name):
        with self._mutex:
            action = self._actions.get(name)
            return action.interval_seconds if action else None

    def add(self, name, callback, interval_seconds):
        """Register a timed action and start its timer.

        An existing action with the same name is replaced.
        """
        self.remove(name)
        action = _Action(name, callback, interval_seconds)
        with self._mutex:
            self._actions[name] = action
        self._schedule(action, interval_seconds)

    def remove(self, name):
        """Stop and unregister a timed action. Unknown names are ignored."""
        with self._mutex:
            action = self._actions.pop(name, None)
        if action and action.timer:
            action.timer.cancel()
            action.timer = None
        return action is not None

    def remove_all(self):
        for name in self.names():
            self.remove(name)

    def fire_now(self, name):
        """Run the rules for one action immediately (used by tests)."""
        with self._mutex:
            action = self._actions.get(name)
        if action:
            self._fire(action)

    def _schedule(self, action, delay_seconds):
        timer = threading.Timer(delay_seconds, self._fire, args=(action,))
        timer.daemon = True
        action.timer = timer
        timer.start()
        self._log.info(
            "WorkWell: next '%s' timer set for %s seconds from now",
            action.name, delay_seconds)

    def _is_current(self, action):
        with self._mutex:
            return self._actions.get(action.name) is action

    def _fire(self, action):
        if not self._is_current(action):
            return

        acquired = False
        retry_soon = False
        try:
            if self._question_open():
                self._log_event("timed_action_deferred", which=action.name,
                                reason="question_open")
                retry_soon = True
                return

            acquired = self._lock.acquire(blocking=False)
            if not acquired:
                self._log_event("timed_action_deferred", which=action.name,
                                reason="busy")
                retry_soon = True
                return

            if self._routine_active():
                self._log_event("timed_action_skipped", which=action.name,
                                reason="routine_active")
                return

            action.callback()
        except Exception:
            self._log.exception("WorkWell: timed action '%s' failed",
                                action.name)
        finally:
            if acquired:
                self._lock.release()
            if self._is_current(action):
                delay = (self._retry_seconds() if retry_soon
                         else action.interval_seconds)
                self._schedule(action, delay)
