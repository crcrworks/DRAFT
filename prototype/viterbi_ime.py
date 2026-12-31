"""Minimal zero-dependency dictionary + Viterbi prototype for DRAFT.

Demonstrates DRAFT's core design policies without needing a full Mozc build:
- Lightweight dictionary + Viterbi conversion (no LLM).
- Particle-start friendly BOS -> particle connection cost tuning.
- Kansai-ben vocabulary support.
- No one-shot learning (candidates require N commits before promotion).
- Screen-share mode (disables learning and hides learned/user entries).
- Plain-text TSV user dictionary export, list, and delete.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path
import sys
from typing import Dict, List, Optional, Tuple


DEFAULT_DICT_PATH = Path(__file__).resolve().parent.parent / "data" / "dictionary.tsv"
DEFAULT_REPRO_PATH = Path(__file__).resolve().parent.parent / "data" / "repro_cases.tsv"

INF = 10**9


@dataclass(frozen=True)
class Entry:
    reading: str
    surface: str
    pos: str
    cost: int
    source: str = "system"  # "system" | "user"


def load_dictionary(path: Path = DEFAULT_DICT_PATH) -> List[Entry]:
    entries: List[Entry] = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        reading, surface, pos, cost_str = line.split("\t")
        entries.append(Entry(reading=reading, surface=surface, pos=pos, cost=int(cost_str)))
    return entries


def connection_cost(left_pos: str, right_pos: str, particle_start_friendly: bool = True) -> int:
    """Return a tiny hand-tuned connection cost table."""
    if left_pos == "BOS" and right_pos == "particle":
        # Traditional IMEs penalize BOS -> particle heavily, causing weird kanji (e.g. は -> 葉/歯).
        return 300 if particle_start_friendly else 6000

    if left_pos == "noun" and right_pos == "particle":
        return 200
    if left_pos == "particle" and right_pos in {"noun", "verb", "adj", "adv"}:
        return 250
    if left_pos in {"kansai_adv", "kansai_adj", "kansai_verb"} and right_pos == "kansai_end":
        return 150
    if right_pos == "EOS":
        return 100
    return 1200


class UserDictionary:
    """In-memory user dictionary with TSV export, list, and delete."""

    def __init__(self) -> None:
        self._entries: Dict[Tuple[str, str], Entry] = {}

    def add(self, reading: str, surface: str, pos: str = "noun", cost: int = 2000) -> None:
        self._entries[(reading, surface)] = Entry(
            reading=reading, surface=surface, pos=pos, cost=cost, source="user"
        )

    def delete(self, reading: str, surface: str) -> bool:
        return self._entries.pop((reading, surface), None) is not None

    def list_entries(self) -> List[Entry]:
        return sorted(self._entries.values(), key=lambda e: (e.reading, e.surface))

    def export_tsv(self) -> str:
        lines = ["# reading\tsurface\tpos\tword_cost"]
        for entry in self.list_entries():
            lines.append(f"{entry.reading}\t{entry.surface}\t{entry.pos}\t{entry.cost}")
        return "\n".join(lines) + "\n"


class LearningTracker:
    """No-one-shot learning tracker.

    A (reading, surface) pair is only promoted into UserDictionary after
    it has been committed `promote_threshold` times. In screen-share mode,
    commits are ignored.
    """

    def __init__(self, user_dict: UserDictionary, promote_threshold: int = 3) -> None:
        if promote_threshold < 2:
            raise ValueError("promote_threshold must be >= 2 to prevent one-shot learning")
        self.user_dict = user_dict
        self.promote_threshold = promote_threshold
        self._counts: Dict[Tuple[str, str], int] = {}

    def record_commit(
        self, reading: str, surface: str, pos: str = "noun", *, screen_share_mode: bool = False
    ) -> bool:
        """Record a user commit. Returns True if newly promoted to user dictionary."""
        if screen_share_mode:
            return False
        key = (reading, surface)
        count = self._counts.get(key, 0) + 1
        self._counts[key] = count
        if count >= self.promote_threshold and key not in {
            (e.reading, e.surface) for e in self.user_dict.list_entries()
        }:
            self.user_dict.add(reading, surface, pos=pos, cost=2000)
            return True
        return False

    def count_of(self, reading: str, surface: str) -> int:
        return self._counts.get((reading, surface), 0)


class ViterbiConverter:
    def __init__(
        self,
        system_entries: List[Entry],
        user_dict: Optional[UserDictionary] = None,
    ) -> None:
        self.system_entries = system_entries
        self.user_dict = user_dict or UserDictionary()

    def _entries_by_reading(self, *, screen_share_mode: bool = False) -> Dict[str, List[Entry]]:
        index: Dict[str, List[Entry]] = {}
        for entry in self.system_entries:
            index.setdefault(entry.reading, []).append(entry)
        if not screen_share_mode:
            for entry in self.user_dict.list_entries():
                index.setdefault(entry.reading, []).append(entry)
        return index

    def convert(
        self,
        text: str,
        *,
        particle_start_friendly: bool = True,
        screen_share_mode: bool = False,
    ) -> str:
        if not text:
            return ""

        index = self._entries_by_reading(screen_share_mode=screen_share_mode)
        n = len(text)
        # dp[pos] = list of (total_cost, Entry, prev_pos, prev_node_idx)
        dp: List[List[Tuple[int, Entry, int, int]]] = [[] for _ in range(n + 1)]
        bos = Entry(reading="", surface="", pos="BOS", cost=0)
        dp[0].append((0, bos, -1, -1))

        for end in range(1, n + 1):
            for start in range(0, end):
                if not dp[start]:
                    continue
                sub = text[start:end]
                candidates = list(index.get(sub, []))
                if not candidates and end - start == 1:
                    # Unknown single-character fallback.
                    candidates.append(Entry(reading=sub, surface=sub, pos="unknown", cost=9000))
                for cand in candidates:
                    best_cost = INF
                    best_prev_pos = -1
                    best_prev_idx = -1
                    for idx, (prev_cost, prev_entry, _, _) in enumerate(dp[start]):
                        trans = connection_cost(
                            prev_entry.pos,
                            cand.pos,
                            particle_start_friendly=particle_start_friendly,
                        )
                        total = prev_cost + trans + cand.cost
                        if total < best_cost:
                            best_cost = total
                            best_prev_pos = start
                            best_prev_idx = idx
                    dp[end].append((best_cost, cand, best_prev_pos, best_prev_idx))

        best_total = INF
        best_idx = -1
        for idx, (cost, entry, _, _) in enumerate(dp[n]):
            total = cost + connection_cost(
                entry.pos, "EOS", particle_start_friendly=particle_start_friendly
            )
            if total < best_total:
                best_total = total
                best_idx = idx

        tokens: List[str] = []
        pos = n
        idx = best_idx
        while pos > 0 and idx >= 0:
            _, entry, prev_pos, prev_idx = dp[pos][idx]
            tokens.append(entry.surface)
            pos, idx = prev_pos, prev_idx
        tokens.reverse()
        return "".join(tokens)


def run_repro(repro_path: Path = DEFAULT_REPRO_PATH) -> int:
    converter = ViterbiConverter(load_dictionary())
    failures = 0
    total = 0
    for raw in repro_path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        name, reading, expected, flag = line.split("\t")
        total += 1
        actual = converter.convert(reading, particle_start_friendly=(flag.lower() == "true"))
        status = "OK" if actual == expected else "FAIL"
        print(f"[{status}] {name}: {reading} -> {actual} (expected: {expected})")
        if actual != expected:
            failures += 1
    print(f"\nRepro summary: {total - failures}/{total} passed")
    return 1 if failures else 0


def cmd_demo() -> int:
    user_dict = UserDictionary()
    tracker = LearningTracker(user_dict, promote_threshold=3)
    converter = ViterbiConverter(load_dictionary(), user_dict=user_dict)

    print("=== Particle-start conversion ===")
    for reading in ("はてんき", "からいく", "ほんまやねん"):
        normal = converter.convert(reading, particle_start_friendly=False)
        draft = converter.convert(reading, particle_start_friendly=True)
        print(f"  {reading}: default={normal} | DRAFT={draft}")

    print("\n=== No one-shot learning (threshold=3) ===")
    for i in range(1, 4):
        promoted = tracker.record_commit("さいこう", "再校")
        print(f"  commit #{i} さいこう->再校: promoted={promoted}")

    print(f"  normal mode : さいこう -> {converter.convert('さいこう')}")
    print(f"  screen share: さいこう -> {converter.convert('さいこう', screen_share_mode=True)}")
    return 0


def cmd_dict_export() -> int:
    user_dict = UserDictionary()
    user_dict.add("さいこう", "再校")
    user_dict.add("どらふと", "DRAFT")
    sys.stdout.write(user_dict.export_tsv())
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="DRAFT minimal Viterbi IME prototype")
    sub = parser.add_subparsers(dest="command", required=True)

    p_convert = sub.add_parser("convert", help="Convert hiragana reading to surface text")
    p_convert.add_argument("reading")
    p_convert.add_argument("--no-particle-start", action="store_true")
    p_convert.add_argument("--screen-share", action="store_true")

    sub.add_parser("demo", help="Run a short feature demo")
    sub.add_parser("repro", help="Run repro Japanese cases from data/repro_cases.tsv")
    sub.add_parser("dict-export", help="Print sample user dictionary TSV")

    args = parser.parse_args(argv)
    if args.command == "convert":
        converter = ViterbiConverter(load_dictionary())
        print(
            converter.convert(
                args.reading,
                particle_start_friendly=not args.no_particle_start,
                screen_share_mode=args.screen_share,
            )
        )
        return 0
    if args.command == "demo":
        return cmd_demo()
    if args.command == "repro":
        return run_repro()
    if args.command == "dict-export":
        return cmd_dict_export()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
