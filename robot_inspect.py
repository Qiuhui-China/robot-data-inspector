"""Check one camera's episode-aligned videos against one row per action."""

import argparse
from collections import Counter
import csv
import json
from pathlib import Path
import re
import subprocess
import sys


def number(value):
    if not re.fullmatch(r"[0-9]+", value.strip()):
        raise ValueError("expected a non-negative integer")
    return int(value)


def read_csv(path, *, manifest=False):
    """Count action rows or parse one authoritative frame count per ID."""
    counts = Counter()
    with path.open(encoding="utf-8-sig", newline="") as file:
        rows = csv.DictReader(file, strict=True)
        fields = rows.fieldnames or []
        required = {"episode_index", "frames"} if manifest else {"episode_index"}
        if len(fields) != len(set(fields)) or not required.issubset(fields):
            raise ValueError(f"{path.name}: need unique headers including {sorted(required)}")
        for row in rows:
            where = f"{path.name}:{rows.line_num}"
            if None in row or None in row.values():
                raise ValueError(f"{where}: wrong column count")
            try:
                key = number(row["episode_index"])
                if manifest:
                    if key in counts:
                        raise ValueError(f"duplicate episode {key}")
                    counts[key] = number(row["frames"])
                else:
                    counts[key] += 1
            except ValueError as error:
                raise ValueError(f"{where}: {error}") from error
    if not counts:
        raise ValueError(f"{path.name}: no data rows")
    return counts


def probe(path):
    cmd = [
        "ffprobe", "-v", "error", "-protocol_whitelist", "file",
        "-format_whitelist", "mov", "-select_streams", "v:0", "-count_frames",
        "-show_entries", "stream=nb_read_frames", "-of", "csv=p=0",
        str(path.resolve()),
    ]
    try:
        run = subprocess.run(cmd, capture_output=True, timeout=300)
    except FileNotFoundError as error:
        raise ValueError("install ffprobe or use --counts") from error
    except subprocess.TimeoutExpired as error:
        raise ValueError(f"{path.name}: ffprobe exceeded 300 s") from error
    if run.returncode or run.stderr.strip() or not run.stdout.strip().isdigit():
        raise ValueError(f"{path.name}: ffprobe could not count video frames cleanly")
    return int(run.stdout.strip())


def read_videos(directory):
    """Only accept indexed, per-episode clips in one flat directory."""
    clips = {}
    for path in sorted(directory.iterdir()):
        if path.suffix.lower() != ".mp4":
            continue
        match = re.fullmatch(r"episode_([0-9]+)\.mp4", path.name, re.I)
        if not match or not path.is_file():
            raise ValueError(f"{path.name}: expected episode_<id>.mp4, no shared shards")
        key = number(match[1])
        if key in clips:
            raise ValueError(f"{path.name}: duplicate episode {key}")
        clips[key] = path
    if not clips:
        raise ValueError("no MP4 files at the top level")
    return {key: probe(path) for key, path in clips.items()}


def compare(actions, frames):
    issues = []
    for key in sorted(actions.keys() | frames.keys()):
        rows, count = actions.get(key), frames.get(key)
        if rows == count:
            continue
        if rows is None:
            problem = "extra_video"
        elif count is None:
            problem = "missing_video"
        else:
            problem = "frame_count"
        issues.append(dict(episode_index=key, rows=rows, frames=count, issue=problem))
    return {
        "ok": not issues,
        "action_rows": sum(actions.values()),
        "video_frames": sum(frames.values()),
        "issues": issues,
    }


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("actions", type=Path, help="CSV with an episode_index per action")
    source = cli.add_mutually_exclusive_group(required=True)
    source.add_argument("--counts", type=Path, help="CSV with episode_index,frames")
    source.add_argument("--videos", type=Path, help="one camera directory (needs ffprobe)")
    args = cli.parse_args(argv)
    try:
        rows = read_csv(args.actions)
        counts = (read_videos(args.videos) if args.videos is not None
                  else read_csv(args.counts, manifest=True))
    except (ValueError, OSError, csv.Error) as error:
        cli.error(str(error))
    report = compare(rows, counts)
    print(json.dumps(report, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
