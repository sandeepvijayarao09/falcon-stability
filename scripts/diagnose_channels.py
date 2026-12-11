"""Which channels make held-in normalisation collapse on held-out days? (Finding 1 / the z clip.)

For each held-out day, z-score the smoothed counts with the held-in mean/SD (as FrozenHeldInNorm
does) and report, per channel, the largest |z| and the ratio of the day's mean firing rate to the
held-in mean rate (also the day-mean z). Backs the README statement about a few nearly silent M1-A
channels (Finding 1). Needs the task's data (scripts/get_data.py); writes
results/channel_blowup_<task>.json.

Usage: python scripts/diagnose_channels.py [--task m1] [--z 5]
"""
import argparse
import json
import pathlib

import numpy as np

from falcon_stability.data import group_by_day, load_split
from falcon_stability.features import smooth, zscore_stats

ROOT = pathlib.Path(__file__).resolve().parents[1]


def channel_blowup(ref_X: list[np.ndarray], day_X: list[np.ndarray], z_thresh: float = 5.0) -> dict:
    """Per-channel max |z|, day-mean z (held-in stats) and day/held-in mean-rate ratio, for channels over z_thresh."""
    mu, sd = zscore_stats(np.concatenate([smooth(X) for X in ref_X]))
    ref_rate = np.concatenate(ref_X).mean(0)
    day_rate = np.concatenate(day_X).mean(0)
    Z = np.concatenate([(smooth(X) - mu) / sd for X in day_X])
    zmax, zmean = np.max(np.abs(Z), axis=0), Z.mean(0)
    with np.errstate(divide="ignore"):
        ratio = np.where(ref_rate > 0, day_rate / np.where(ref_rate > 0, ref_rate, 1), np.inf)
    hot = np.flatnonzero(zmax > z_thresh)
    hot = hot[np.argsort(-zmax[hot])]
    return dict(max_abs_z=float(zmax.max()),
                channels=[dict(channel=int(c), max_abs_z=float(zmax[c]), mean_z=float(zmean[c]), held_in_rate=float(ref_rate[c]),
                               day_rate=float(day_rate[c]), rate_ratio=float(ratio[c])) for c in hot])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--task", default="m1")
    ap.add_argument("--z", type=float, default=5.0)
    a = ap.parse_args()
    ref = [s.X for s in load_split(a.task, "held_in_calib")]
    out = {}
    for day, files in group_by_day(load_split(a.task, "held_out_calib")).items():
        out[day] = channel_blowup(ref, [s.X for s in files], a.z)
        top = out[day]["channels"][:5]
        print(f"{a.task} {day}: max |z| {out[day]['max_abs_z']:.1f}; top channels (z, rate ratio): "
              + ", ".join(f"ch{c['channel']} ({c['max_abs_z']:.0f}, {c['rate_ratio']:.0f}x)" for c in top))
    (ROOT / "results" / f"channel_blowup_{a.task}.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
