"""Derive the SFX event list from a story (used when story["sfx"] == "auto")."""
import json, sys


def plan(story):
    ev = []
    shots = story.get("shots", [])
    if isinstance(story.get("sfx"), list):
        return sorted(story["sfx"], key=lambda e: e["t"])
    for i, sh in enumerate(shots):
        t0 = float(sh["t0"])
        tr = sh.get("transition_in", "cut")
        if i > 0:
            if tr in ("whip", "zoom_through"):
                ev.append({"t": t0, "name": "whoosh", "gain_db": -5})
            elif tr == "dissolve":
                ev.append({"t": t0, "name": "swish", "gain_db": -9})
            elif tr == "flash":
                ev.append({"t": t0, "name": "sparkle", "gain_db": -8})
        # fly-to camera moves (big zoom change) -> soft whoosh
        c = sh.get("camera", {})
        try:
            dz = abs(float(c["to"]["zoom"]) - float(c["from"]["zoom"]))
            if dz > 0.8 and tr not in ("whip", "zoom_through"):
                ev.append({"t": t0 + 0.05, "name": "whoosh", "gain_db": -9})
        except Exception:
            pass
        for L in sh.get("layers", []):
            t = float(L.get("t0", t0)) + float(L.get("delay", 0))
            ty = L.get("type")
            if ty == "region":
                ev.append({"t": t, "name": "pop", "gain_db": -6})
                if (L.get("fill") or {}).get("flag"):
                    ev.append({"t": t + 0.15, "name": "swish", "gain_db": -14})
            elif ty == "label":
                if L.get("style") == "type":
                    n = len(str(L.get("text", "")))
                    for k in range(0, n, 2):
                        ev.append({"t": t + k * 0.04, "name": "tick", "gain_db": -16})
                else:
                    ev.append({"t": t, "name": "pop", "gain_db": -8})
            elif ty == "counter":
                dur = float(L.get("dur", 0.65))
                n = int(dur / 0.05)
                for k in range(n):
                    ev.append({"t": t + k * 0.05, "name": "tick", "gain_db": -17})
                ev.append({"t": t, "name": "pop", "gain_db": -7})
            elif ty == "people":
                ev.append({"t": t, "name": "pop", "gain_db": -9})
            elif ty == "pin":
                ev.append({"t": t, "name": "warn" if L.get("kind") in ("prohibit", "danger") else "pop", "gain_db": -8})
            elif ty in ("flag", "sticker", "bubble", "timecard"):
                ev.append({"t": t, "name": "pop", "gain_db": -8})
            elif ty == "stamp":
                ev.append({"t": t + 0.1, "name": "thud", "gain_db": -3})
            elif ty == "radar":
                ev.append({"t": t, "name": "ping", "gain_db": -10})
            elif ty in ("burst",):
                ev.append({"t": t, "name": "sparkle", "gain_db": -8})
            elif ty == "line":
                st = L.get("style", "solid")
                if st == "laser":
                    ev.append({"t": t, "name": "sparkle", "gain_db": -9})
                else:
                    ev.append({"t": t, "name": "swish", "gain_db": -10})
                if L.get("end_x"):
                    ev.append({"t": t + float(L.get("draw", 0.8)), "name": "thud", "gain_db": -3})
            elif ty == "measure":
                ev.append({"t": t, "name": "swish", "gain_db": -10})
            elif ty == "arrow":
                ev.append({"t": t, "name": "swish", "gain_db": -12})
            elif ty == "clouds":
                ev.append({"t": t, "name": "swish", "gain_db": -14})
            elif ty == "rank":
                ev.append({"t": t, "name": "whoosh", "gain_db": -8})
    ev.sort(key=lambda e: e["t"])
    # thin out events closer than 40 ms with the same name
    out, last = [], {}
    for e in ev:
        if e["t"] - last.get(e["name"], -9) < 0.04:
            continue
        last[e["name"]] = e["t"]
        out.append(e)
    return out


if __name__ == "__main__":
    s = json.load(open(sys.argv[1]))
    print(json.dumps(plan(s), indent=1))
