"""Audit R7 main-view submissions at 10 metre checkpoints. Does not certify final pixels."""
import argparse
import json
from pathlib import Path
from statistics import median, mean

from route_report import percentile


def checkpoints(log):
    frames = [f for f in log["samples"] if f["seg"] == 6]
    if log["errors"] or not frames or frames[-1]["flight_m"] < 1850:
        raise ValueError("incomplete or failed westbound flight")
    stations = []
    for m in range(10,1851,10):
        frame = min(frames, key=lambda f: abs(f["flight_m"]-m))
        if abs(frame["flight_m"]-m) > 5:
            raise ValueError(f"no frame within 5 metres of {m}")
        view = frame["skyline_view"]
        if set(view["fine"]).intersection(view["near"]):
            raise ValueError("conflicting fine and near owners")
        stations.append(frame)
    return stations


def summary(log):
    trace = log["skyline_trace"]
    jobs = [j for j in trace["jobs"] if j["tick"] is not None]
    frames = checkpoints(log)
    unused = [j for j in jobs if "evict" in j and "first_submit" not in j]
    all_frames = sorted(log["samples"] + log["transitions"], key=lambda f:f["present_s"])
    covered = []
    for j in unused:
        views = [f["skyline_view"] for f in all_frames if j["publish"] <= f["present_s"] < j["evict"]
                 and j["id"] in f["skyline_view"]["selected"]]
        if views and all(j["id"] in v["near"] for v in views):
            covered.append(j)
    times = {}
    for start,end in (("request","start"),("start","prepared"),("prepared","publish"),
                      ("publish","first_submit"),("request","first_submit")):
        values = [1000*(j[end]-j[start]) for j in jobs if end in j]
        if values:
            if min(values)<0:
                raise ValueError("non-monotonic request")
            times[start+"_"+end+"_ms"] = [round(median(values),2),round(percentile(values,.99),2)]
    views = [f["skyline_view"] for f in frames]
    return dict(tag=log["tag"], requests=len(jobs), sources=len({j["id"] for j in jobs}),
                cached=sum(j["cached"] for j in jobs), preload_bytes=trace["preload_bytes"],
                prepared_bytes=sum(j.get("bytes",0) for j in jobs),
                published_bytes=sum(j["bytes"] for j in jobs if "publish" in j),
                unused_evictions=len(unused), covered_by_near=len(covered),
                near_duplicate_bytes=sum(j["bytes"] for j in covered),
                events={k:sum(k in j for j in jobs) for k in ("prepared","publish","first_submit","cancel","evict")},
                median_p99=times, mean_owners={k:round(mean(len(v[k]) for v in views),2)
                                             for k in ("selected","fine","near","missing")},
                mean_work={k:round(mean(f[k] for f in frames),2) for k in ("skyline_faces","drawn_chunks","cars","peds")})


def compare(ref, other):
    a,b = (x["skyline_trace"]["sources"] for x in (ref,other))
    different = [i for i in a.keys() & b.keys() if a[i] != b[i]]
    pairs = list(zip(checkpoints(ref),checkpoints(other)))
    return dict(changed_sources=sorted(different),
                max_station_gap_m=max(abs(x["flight_m"]-y["flight_m"]) for x,y in pairs),
                mismatched_stations={k:sum(set(x["skyline_view"][k])!=set(y["skyline_view"][k]) for x,y in pairs)
                                     for k in ("selected","fine","near","missing")})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("logs",nargs="+",type=Path)
    runs = [json.loads(p.read_bytes()) for p in parser.parse_args().logs]
    for run in runs:
        print(json.dumps(summary(run),indent=2))
        if run is not runs[0]:
            print(json.dumps(compare(runs[0],run), indent=2))
