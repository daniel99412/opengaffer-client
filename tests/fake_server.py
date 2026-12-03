FAKE_SERVER = """
import json
import sys

for line in sys.stdin:
    envelope = json.loads(line)
    response = {
        "protocol": 0,
        "id": "01JB7Y6Q3M8ZC4R5T9V2K1X0AG",
        "type": "response",
        "body": {
            "reply_to": envelope["id"],
            "ok": True,
            "result": {"pong": True},
        },
    }
    print(json.dumps(response), flush=True)
"""
