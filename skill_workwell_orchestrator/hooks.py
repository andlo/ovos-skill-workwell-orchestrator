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

"""Extension hooks.

Rewording hook
--------------
Wherever the skill speaks a proactive message (the break reminder), the text
passes through ``reword(kind, fact, fallback)``. The default implementation
returns ``fallback`` unchanged. A replacement receives:

* ``kind``: name of the message, for example ``"break_reminder"``
* ``fact``: the message text that carries the content to keep
* ``fallback``: the text to speak if no alternative is available

and returns the text to speak. The hook is only called when the setting
``reword_hook_enabled`` is true. An empty result or an exception results in
the fallback text being spoken.

A replacement can be named in the setting ``reword_hook`` as
``"package.module:function"``. The function is imported when it is first
needed.

Timed actions
-------------
Additional timed actions can be named in the setting ``timed_actions``. See
``timed_actions.py`` for the rules they follow.
"""

import importlib


def default_reword(kind, fact, fallback):
    """Default rewording hook: returns the fallback text unchanged."""
    return fallback


def load_callable(spec):
    """Import ``"package.module:function"`` and return the function.

    Raises ``ValueError``, ``ImportError`` or ``AttributeError`` if the
    specification cannot be resolved to a callable.
    """
    module_name, separator, attribute = str(spec).partition(":")
    if not separator or not module_name or not attribute:
        raise ValueError(
            f"expected 'package.module:function', got {spec!r}")
    target = importlib.import_module(module_name)
    for part in attribute.split("."):
        target = getattr(target, part)
    if not callable(target):
        raise ValueError(f"{spec!r} is not callable")
    return target
