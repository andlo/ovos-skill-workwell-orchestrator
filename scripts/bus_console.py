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

"""Send utterances to the OVOS message bus and print what OVOS speaks.

This allows the manual test use case (docs/manual-test.md) to be run
without a microphone.

Usage:
    python scripts/bus_console.py [--host 127.0.0.1] [--port 8181]

Type an utterance and press Enter. Press Ctrl-D to quit. Lines that start
with "OVOS:" are spoken texts. Lines that start with "BUS:" are messages
emitted by the skill.
"""

import argparse
import sys

from ovos_bus_client import Message, MessageBusClient


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8181)
    parser.add_argument("--lang", default="en-us")
    args = parser.parse_args()

    client = MessageBusClient(host=args.host, port=args.port)
    client.run_in_thread()
    client.connected_event.wait(timeout=10)

    def on_speak(message):
        print("OVOS:", message.data.get("utterance"), flush=True)
        # Without an audio service nothing reports the end of speech, so
        # OVOS would wait for it. Report it here, as a speaker would.
        client.emit(message.forward("recognizer_loop:audio_output_end"))

    client.on("speak", on_speak)
    client.on("workwell.session.end",
              lambda message: print("BUS: workwell.session.end"))

    try:
        for line in sys.stdin:
            text = line.strip()
            if text:
                client.emit(Message("recognizer_loop:utterance",
                                    {"utterances": [text], "lang": args.lang}))
    finally:
        client.close()


if __name__ == "__main__":
    main()
