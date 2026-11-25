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

"""Local event log: one JSON object per line, written to a local file."""

import json
import os
from datetime import datetime, timezone


class EventLog:
    """Append-only JSON lines log.

    ``enabled`` and ``path`` are callables so that changes to the skill
    settings apply without a restart. Writing never raises.
    """

    def __init__(self, enabled, path, log):
        self._enabled = enabled
        self._path = path
        self._log = log

    def write(self, event, **data):
        if not self._enabled():
            return
        payload = {
            "ts": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
            "event": event,
        }
        payload.update(data)
        try:
            path = self._path()
            folder = os.path.dirname(path)
            if folder:
                os.makedirs(folder, exist_ok=True)
            with open(path, "a", encoding="utf-8") as log_file:
                log_file.write(json.dumps(payload) + "\n")
        except (OSError, TypeError, ValueError):
            self._log.warning("WorkWell: could not write the event log")
