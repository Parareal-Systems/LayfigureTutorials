"""The sample scene needs only Genesis 9 Starter Essentials: it builds without a Parley voice server (she stays
quiet), and with one she says her line. The tutorial's speech page does the same.

    LAYFIGURE_LIBRARY=... blender -b --factory-startup --python-exit-code 1 --python tests/sample_scene_check.py -- quiet
    LAYFIGURE_LIBRARY=... blender -b --factory-startup --python-exit-code 1 --python tests/sample_scene_check.py -- voice

quiet: no server. voice: a stand-in for Parley in this script (a tone, with Parley's WAV tags). Neither named: both.
The cloth and hair are not baked: that takes minutes and many GB, and loads nothing from the library. To check that
nothing else is needed, point LAYFIGURE_LIBRARY at a library with only Starter Essentials in it.
"""
import http.server
import io
import json
import math
import os
import struct
import sys
import tempfile
import threading
import urllib.parse
import wave

import bpy

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.environ.get("LAYFIGURE_PATH") or os.path.join(os.path.dirname(ROOT), "Layfigure")]
CASES = (sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []) or ["quiet", "voice"]
asked = []


def tagged_wav(text, seconds=1.5, rate=24000):
    """A WAV like Parley's: 16-bit mono, the source and spoken text as RIFF INFO tags."""
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(b"".join(struct.pack("<h", int(12000 * math.sin(i * 0.06) * abs(math.sin(i * 0.0006))))
                               for i in range(int(seconds * rate))))
    info = b"INFO"
    for tag, value in ((b"INAM", text), (b"ISBJ", text + "."), (b"IART", "Gracie Wise")):
        v = value.encode() + b"\0"
        info += tag + struct.pack("<I", len(v)) + v + b"\0" * (len(v) & 1)
    data = buf.getvalue() + b"LIST" + struct.pack("<I", len(info)) + info
    return data[:4] + struct.pack("<I", len(data) - 8) + data[8:]


class FakeParley(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        url = urllib.parse.urlparse(self.path)
        q = dict(urllib.parse.parse_qsl(url.query))
        asked.append((url.path, q))
        kind, body = {"/api/voices": ("application/json", json.dumps({"voices": ["Ana Florence", "Gracie Wise"]}).encode()),
                      "/tts": ("audio/wav", tagged_wav(q.get("text", "")))}[url.path]
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_a):
        pass


server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), FakeParley)
threading.Thread(target=server.serve_forever, daemon=True).start()
URL = {"voice": f"http://127.0.0.1:{server.server_port}", "quiet": "http://127.0.0.1:9"}     # (port 9: nobody answers)

import layfigure  # noqa: E402
import layfigure_tutorials  # noqa: E402
from layfigure.bl import cloth  # noqa: E402
from layfigure_tutorials import scene as mw, tutorials  # noqa: E402

layfigure.register()
layfigure_tutorials.register()
cloth.bake = lambda ctx, arm: ["(not baked)"]

if not any(os.path.exists(os.path.join(r, "People/Genesis 9/Characters/Kat for Genesis 9.duf"))
           for r in os.environ.get("LAYFIGURE_LIBRARY", "").split(":")):
    print("SKIP sample_scene_check: no Genesis 9 Starter Essentials in LAYFIGURE_LIBRARY")
    sys.exit(0)

for case in CASES:
    os.environ["LAYFIGURE_TTS_URL"] = URL[case]
    prefs = layfigure.bl.common.prefs()
    if prefs is not None:
        prefs.tts_url = URL[case]
    asked.clear()
    mw.OUT = tempfile.mkdtemp(prefix="layfigure_sample_")
    mw.build()
    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    clips = json.loads(arm.get("layfigure_speech", "[]"))
    end = bpy.context.scene.frame_end
    assert os.path.exists(mw.out("weekend.blend")), "the scene was not saved"
    if case == "quiet":
        assert not clips, clips
        tutorials.state["speak_at"] = 200
        tutorials.state["status"] = ""
        tutorials.do_speak()
        assert "stays quiet" in tutorials.state["status"], tutorials.state["status"]
        assert bpy.context.scene.frame_end == end, "the page changed the scene without a voice"
    else:
        assert len(clips) == 1 and clips[0]["frames"] > 24, clips
        tts = [q for p, q in asked if p == "/tts"]
        assert len(tts) == 1 and tts[0]["text"] == mw.LINE and tts[0]["voice"] == mw.VOICE, tts
        assert end == clips[0]["start"] + clips[0]["frames"] + 30, (end, clips)
        tutorials.state["speak_at"] = 200
        tutorials.do_speak()
        assert tutorials.state["status"].startswith("The line is"), tutorials.state["status"]
        assert clips[0]["spoken"] == mw.LINE + ".", clips[0]          # what Parley said it spoke, from the WAV's tags
    print("CASE", case, "frames 1 -", end, "|", tutorials.state["status"])

print("SAMPLE SCENE OK")
