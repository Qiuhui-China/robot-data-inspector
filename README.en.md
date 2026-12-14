# Robot Data Inspector

[中文](README.md) · [Download ZIP](https://github.com/Qiuhui-China/robot-data-inspector/archive/refs/heads/main.zip) · [HTML source](index.html) · [Related upstream PR #129](https://github.com/D-Robotics/robot-learning-platform/pull/129)

**Four actions, four frames. Why is the second action paired with the wrong image?** A short clip and a long clip can cancel out in the total. This read-only CLI checks each episode ID against one camera’s frame counts before concatenation.

```text
Action rows                 A1 A2 | B1 B2
Expected frame origins       A  A | B  B
Concatenate 1 + 3, split 2+2 A  B | B  B
                                ^ B's first frame paired with A2
```

Re-exporting now yields two clips of two frames each, hiding the original count error. Open `index.html` locally, select **English** and try three scenarios. The page uses synthetic examples and reads no files.

## Quick start

Run from the project root with Python 3.10+. CSV mode uses only the standard library.

```bash
python3 robot_inspect.py examples/actions.csv --counts examples/aligned.csv
python3 robot_inspect.py examples/actions.csv --counts examples/mismatch.csv
```

The first manifest lists clips in reverse order. The check still passes because it matches by ID. The second command intentionally exits with code 1.

```json
{
  "ok": false,
  "action_rows": 4,
  "video_frames": 4,
  "issues": [
    {"episode_index": 0, "rows": 2, "frames": 1, "issue": "frame_count"},
    {"episode_index": 1, "rows": 2, "frames": 3, "issue": "frame_count"}
  ]
}
```

## Your own data

1. Export a UTF-8 CSV with an `episode_index` column and one row per action. Extra columns and unordered IDs are fine. For Parquet, export just the ID column first. The CLI does not read Parquet directly.
2. Work with one camera at a time. If you already have decoded frame counts, use a [manifest](examples/aligned.csv) with `episode_index,frames` and one row per episode. Count frames independently of the action table.
3. To count raw clips, install FFmpeg with `ffprobe` on PATH. Supply a flat directory of independent clips named like `episode_000000.mp4`. Choose one command below.

```bash
python3 robot_inspect.py actions.csv --counts counts.csv
python3 robot_inspect.py actions.csv --videos camera_front/
```

Use non-negative decimal integers. IDs `001` and `1` are equivalent. Video mode checks top-level MP4 files only, counting decoded frames in the first video stream with a 300-second timeout per clip. Run once per camera.

| Exit | Result | Next step |
| --- | --- | --- |
| 0 | Same episode IDs and per-episode counts | Verify timestamps and content separately |
| 1 | `frame_count`, `missing_video` or `extra_video` | Inspect the reported IDs. Missing values are `null` |
| 2 | Invalid input or probe error, including duplicates, mixed clip names, empty tables or decoding errors | Read stderr before retrying |

## FAQ

**Can I check shared shards?** Shards can span episodes. A file containing A followed by a file containing A, B, B is valid for a 2 + 2 split. Use the original metadata to recover boundaries. Never rename shards as episode clips or feed shard counts into the manifest.

**Can this establish synchronization?** Equal counts can hide shifted, repeated or swapped frames. The tool does not edit data, repair frames or measure policy performance.

## Tests and provenance

```bash
python3 -m unittest -v
```

Eight core tests and one optional integration test. With `ffmpeg` and `ffprobe` available, the latter generates two temporary MP4 files with one red frame and three blue frames, then checks that both modes produce the same report.

This independent preflight tool grew out of the [D-Robotics converter's alignment requirement](https://github.com/D-Robotics/robot-learning-platform/blob/62f628b7f9c6e3c1478b06b470be811d78c34ee6/docs/engines/lerobot-converter.md#L111-L113) and my [PR #129](https://github.com/D-Robotics/robot-learning-platform/pull/129). The 57 tests reported in that PR belong to the upstream converter. This project uses synthetic fixtures. AI tools assisted with implementation, tests and documentation.

For reports, include a minimal anonymized CSV, command, tool versions and expected output. Please leave out recordings and device identifiers.
