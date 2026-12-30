"""Audit elapsed-time benchmark logs. No single diagnostic run can certify a release."""
import argparse
import json
import math
from pathlib import Path
from statistics import mean
from route_clock import CameraTrack

DEADLINE = 1000 / 120


def percentile(values, p):
    return sorted(values)[math.ceil(p * len(values)) - 1]


def summarize(frames):
    times = [f["frame"] for f in frames]
    replies = [e for f in frames for e in f.get("traffic_steps", ()) if "completed" in e]
    missed = [t > DEADLINE for t in times]
    longest = streak = 0
    for late in missed:
        streak = streak + 1 if late else 0
        longest = max(streak, longest)
    result = dict(frames=len(times), fps=1000 / mean(times), median=percentile(times, .5),
                  p99=percentile(times, .99), worst=max(times), missed=sum(missed), streak=longest,
                  max_debt=max(f["clock"]["debt_ticks"] for f in frames),
                  min_cars=min(f["cars"] for f in frames), max_cars=max(f["cars"] for f in frames),
                  min_peds=min(f["peds"] for f in frames), max_peds=max(f["peds"] for f in frames),
                  distance=sum(math.dist(a["xy"], b["xy"]) for a, b in zip(frames, frames[1:])),
                  batches=len(replies))
    if replies:
        ages = [e["age_ms"] for e in replies if "age_ms" in e]
        result.update(slowest_ms=mean(max(w["elapsed_ms"] for w in e["workers"]) for e in replies),
                      advanced_ms=mean(e["advanced_ms"] for e in replies),
                      age_p99=percentile(ages, .99) if ages else None,
                      dropped_ms=sum(e.get("dropped_ms", 0) for f in frames for e in f.get("traffic_steps", ())))
    return result


def check_replay(raw, reference):
    track = CameraTrack(reference)
    deviations = []
    for frame in raw:
        if "seg" not in frame:
            continue
        if "stream_focus" not in frame or len(frame.get("camera", [])) != 10:
            raise ValueError("camera path inactive")
        expected = track.at(frame["seg"], frame["clock"]["ticks"])
        actual = frame["camera"] + frame["stream_focus"]
        deviations.append(max(abs(a-b) for a,b in zip(actual, expected)))
    return dict(compared=len(deviations), max_component_error=max(deviations))


def audit(log):
    if not log.get("realtime"):
        raise ValueError("fixed-step history cannot enter the real-time scoreboard")
    rows = {}
    flags = []
    raw = sorted(log["samples"] + log["transitions"], key=lambda f: f["frame_id"])
    if [f["frame_id"] for f in raw] != list(range(len(raw))):
        flags.append("missing or duplicate frames")
    if log["errors"]:
        flags.append("game guard errors")
    if any(f.get("main_actor_passes") != 1 for f in raw):
        flags.append("main actor pass missing, duplicated or unrecorded")
    if log["shots"] or not log["lean"] or log["trace_workers"] or "skyline_trace" in log:
        flags.append("instrumented capture")
    if "skyline_trace" in log:
        if log["skyline_trace"]["preload"]:
            flags.append("skyline arrays preloaded")
        if any("skyline_view" not in f for f in log["samples"]):
            flags.append("missing main-view skyline submission")
        if any(f.get("skyline_view", {}).get("missing") for f in log["samples"]):
            flags.append("selected skyline sites with unverified owner")
    replay = None
    if log.get("camera_track"):
        flags.append("camera replay over live simulation")
        path = Path(log["camera_track"])
        if not path.is_absolute():
            path = Path(__file__).resolve().parents[1] / path
        if path.is_file():
            replay = check_replay(raw, json.loads(path.read_bytes()))
            if replay["max_component_error"] > .0005:
                flags.append("camera deviation above float tolerance")
        else:
            flags.append("camera reference unavailable")
    if log["hidden"] or not all(f["focused"] for f in raw):
        flags.append("window hidden or unfocused")
    if log["muted"]:
        flags.append("audio disabled")
    population = log.get("warm_population")
    if not population:
        flags.append("warm-up population unrecorded")
    elif population[0] < .8 * population[1] or population[2] < .7 * population[3]:
        flags.append("population below warm-up threshold")
    if any(len(f.get("camera", ())) != 10 or not all(map(math.isfinite, f["camera"])) for f in log["samples"]):
        flags.append("camera samples missing")
    if any(f.get("density") != raw[-1].get("density") for f in raw):
        flags.append("density changed")
    if (log["refresh_hz"] or 0) < 120:
        flags.append("display below 120 Hz")
    if log["rt_size"] != [1920, 1080] or log["win_size"] != [1920, 1080]:
        flags.append("resolution mismatch")
    if any("clock" not in f for f in raw):
        raise ValueError("missing simulation samples")
    clock = raw[-1]["clock"]
    if abs(clock["lag_ms"]) > clock["elapsed_s"]:
        flags.append("end clock error above 0.1%")
    if any(f["clock"]["debt_ticks"] for f in raw):
        flags.append("simulation debt")
    if any(abs(f["clock"]["sim_s"] - f["clock"]["ticks"]/60) > 1e-5 for f in raw):
        flags.append("actual game time diverges from tick count")
    if log["trace_workers"]:
        events = [e for f in raw for e in f.get("traffic_steps", ())]
        if len(events) != clock["ticks"]:
            flags.append("worker and simulation tick counts differ")
        ids = [e["completed"] for e in events if "completed" in e]
        if not ids or any(y != x + 1 for x, y in zip(ids, ids[1:])) or any(e.get("unavailable") for e in events):
            flags.append("worker discontinuity")
        if sum(e.get("dropped_ms", 0) for e in events) > .001:
            flags.append("traffic time discarded")
    for route in range(7):
        group = [f for f in log["samples"] if f.get("seg") == route]
        if not group:
            flags.append(f"R{route+1} absent")
            continue
        if route == 0:
            speed = sum(f["kmh"] * f["frame"] for f in group) / sum(f["frame"] for f in group)
            if speed < 80 or min(f["kmh"] for f in group) < 45:
                flags.append("boulevard drive too slow")
            if min(f.get("drive", {}).get("health", 100) for f in group) < 100:
                flags.append("vehicle damage during boulevard drive")
        if route == 5 and not all(f.get("inside") for f in group):
            flags.append("GTC indoor state absent")
        if route == 6 and group[-1].get("flight_m", 0) < 1855:
            flags.append("incomplete westbound flight")
        if route == 3:
            start = next(f for f in raw if f.get("seg") == route)
            if math.dist(start["xy"], (2071.7, 1049.1)) > 5:
                flags.append("wrong Star Aerodrom location")
        rows[f"R{route+1}"] = summarize(group)
    return dict(tag=log["tag"], flags=flags, end_clock=clock, routes=rows, replay=replay,
                transition_frames=len(log["transitions"]), all_frames=len(raw),
                misses_including_transitions=sum(f["frame"] > DEADLINE for f in raw))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path)
    args = parser.parse_args()
    print(json.dumps(audit(json.loads(args.log.read_bytes())), indent=2))
