#!/usr/bin/env python3
"""Analyze imitation capture session output."""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path


def load_jsonl(path: Path):
    if not path.exists():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Summarize an imitation capture session"
    )
    parser.add_argument("session_dir", type=Path, help="Path to session directory")
    parser.add_argument(
        "--min-confidence",
        type=float,
        default=None,
        help="Filter events below confidence",
    )
    args = parser.parse_args()

    session_dir = args.session_dir
    frames = load_jsonl(session_dir / "frames.jsonl")
    inputs = load_jsonl(session_dir / "inputs.jsonl")
    events = load_jsonl(session_dir / "events.jsonl")
    if args.min_confidence is not None:
        events = [
            event
            for event in events
            if float(event.get("confidence", 1.0) or 0.0) >= args.min_confidence
        ]

    frame_count = len(frames)
    input_count = len(inputs)
    event_count = len(events)

    duration_ms = 0
    if frames:
        duration_ms = max(duration_ms, frames[-1].get("t_ms", 0))
    if inputs:
        duration_ms = max(duration_ms, inputs[-1].get("t_ms", 0))
    if events:
        duration_ms = max(duration_ms, events[-1].get("t_ms", 0))

    duration_sec = duration_ms / 1000.0 if duration_ms else 0.0
    fps = frame_count / duration_sec if duration_sec else 0.0
    aps = input_count / duration_sec if duration_sec else 0.0
    eps = event_count / duration_sec if duration_sec else 0.0

    key_counts = Counter()
    type_counts = Counter()
    for item in inputs:
        type_counts[item.get("type", "unknown")] += 1
        key = item.get("key")
        if key:
            key_counts[key] += 1

    print(f"Session: {session_dir}")
    print(f"Frames: {frame_count}")
    print(f"Inputs: {input_count}")
    print(f"Events: {event_count}")
    print(f"Duration: {duration_sec:.2f}s")
    print(f"FPS: {fps:.2f}")
    print(f"Actions/sec: {aps:.2f}")
    if event_count:
        print(f"Events/sec: {eps:.2f}")

    if type_counts:
        print("Input types:")
        for key, count in type_counts.most_common():
            print(f"  {key}: {count}")

    if key_counts:
        print("Top keys:")
        for key, count in key_counts.most_common(10):
            print(f"  {key}: {count}")

    if events:
        type_counts = Counter(event.get("type", "unknown") for event in events)
        print("Event types:")
        for key, count in type_counts.most_common(10):
            print(f"  {key}: {count}")

        start_types = {"round_start", "start", "round_begin"}
        end_types = {"round_end", "finish", "round_finish"}
        rounds = []
        current_start = None
        for idx, event in enumerate(events):
            event_type = str(event.get("type", "")).lower()
            if event_type in start_types:
                if current_start is not None:
                    rounds.append((current_start, idx))
                current_start = idx
            elif event_type in end_types and current_start is not None:
                rounds.append((current_start, idx + 1))
                current_start = None

        if current_start is not None:
            rounds.append((current_start, len(events)))

        if rounds:
            print(f"Rounds detected: {len(rounds)}")
            for i, (start_idx, end_idx) in enumerate(rounds, start=1):
                segment = events[start_idx:end_idx]
                seg_types = Counter(item.get("type", "unknown") for item in segment)
                start_ms = segment[0].get("t_ms", 0)
                end_ms = segment[-1].get("t_ms", start_ms)
                duration = (end_ms - start_ms) / 1000.0
                print(f"  Round {i}: {len(segment)} events, {duration:.2f}s")
                for key, count in seg_types.most_common(5):
                    print(f"    {key}: {count}")


if __name__ == "__main__":
    main()
