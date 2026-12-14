"""Shared test doubles."""
import sys

from engine.ai import Usage


class FakeProvider:
    def __init__(self):
        self.calls = []

    def ask(self, system, user, images=None, on_delta=None, max_tokens=16000, advise=False):
        self.calls.append((system, user, images))
        reply = "NOTES\nGLOSSARY: WeakMap, Naver" if max_tokens == 32000 else "Saya memakai WeakMap.\n- poin"
        for word in reply.split(" "):
            on_delta and on_delta(word + " ")
        return reply, Usage(100, 10, 50, 0, 0.001)


class FakeSTT:
    def transcribe(self, audio, glossary=""):
        return f"pertanyaan {len(audio)}"

    def warm_up(self):
        pass


FAKE_CLAUDE = r'''#!{python}
import json, os, sys
open({envlog!r}, "w").write(str("ANTHROPIC_API_KEY" in os.environ))
if sys.argv[1:3] == ["auth", "status"]:
    print(json.dumps({{"loggedIn": True, "subscriptionType": "max", "authMethod": "claude.ai", "email": "me@x"}}))
    sys.exit()
json.loads(sys.stdin.readline())
for t in ("Halo ", "dunia"):
    print(json.dumps({{"type": "stream_event", "event": {{"type": "content_block_delta", "delta": {{"text": t}}}}}}))
print(json.dumps({{"type": "result", "result": "Halo dunia", "is_error": False,
                  "usage": {{"input_tokens": 5, "output_tokens": 2, "cache_read_input_tokens": 100}}}}))
'''


def fake_claude(tmp_path, record_stdin=None):
    """Writes an executable stand-in for the `claude` CLI; returns (path, envlog)."""
    fake, envlog = tmp_path / "claude", tmp_path / "env.txt"
    body = FAKE_CLAUDE.format(python=sys.executable, envlog=str(envlog))
    if record_stdin:
        body = body.replace("json.loads(sys.stdin.readline())", f"open({str(record_stdin)!r}, 'w').write(sys.stdin.readline())")
    fake.write_text(body)
    fake.chmod(0o755)
    return fake, envlog
