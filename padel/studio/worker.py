"""ينشغل داخل بيئة الاستوديو: ياخذ شغلة وحدة من الدخل، ويطبع نسبة الإنجاز."""

import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path[0] = str(HERE)
say_to, sys.stdout = os.fdopen(os.dup(1), "w"), sys.stderr      # المكتبات تطبع كلام، والمخرج عندنا للنسبة فقط
os.dup2(2, 1)


def tick(p: float) -> None:
    print(round(p, 4), file=say_to, flush=True)


def get(j: dict) -> None:
    from huggingface_hub import hf_hub_download

    import face
    import hear
    import speak

    todo = [("voice", *x) for x in speak.GET] + [("ear", *x) for x in hear.GET] + [("face", *x) for x in face.GET]
    for i, (d, repo, version, name) in enumerate(todo):
        hf_hub_download(repo, name, revision=version, local_dir=Path(j["home"]) / d)
        tick((i + 1) / len(todo))


def say(j: dict) -> None:
    import numpy as np

    from speak import Voice

    v = Voice(Path(j["home"]) / "voice", Path(j["home"]) / "ear", Path(j["file"]), j["voice"], os.cpu_count() or 4)
    for i, x in enumerate(v.say(j["texts"], tick)):
        np.save(f"{j['out']}/{i:03d}.npy", x)
    print("miss", v.miss)


def learn(j: dict) -> None:
    import numpy as np

    from speak import learn as codes

    np.savez(j["out"], **codes(Path(j["home"]) / "voice", np.load(j["x"]), j["text"]))
    tick(1.0)


def face(j: dict) -> None:
    import numpy as np

    from face import Face

    f = Face(Path(j["home"]) / "face", os.cpu_count() or 4)
    M = f.move(np.load(f"{j['out']}/x.npy"))
    tick(0.05)
    f.film(M, np.array(j["quiet"]), np.array(j["press"]), j["upto"], Path(j["out"]), lambda p: tick(0.05 + 0.95 * p))


if __name__ == "__main__":
    j = json.load(sys.stdin)
    {"get": get, "say": say, "learn": learn, "face": face}[j["do"]](j)
