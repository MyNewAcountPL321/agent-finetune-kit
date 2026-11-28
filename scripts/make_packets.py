#!/usr/bin/env python3
"""Tnie sklonowane repozytoria na "paczki" dla nauczyciela.

Uzycie:
  python make_packets.py --raw ~/ai/raw --out /opt/agent-finetune/packets --max-chars 36000

Zasady: pliki z jednego katalogu (modulu) trafiaja razem; testy obok kodu;
pomijamy binaria, node_modules, vendor, lockfile, duze pliki.
"""

import argparse
import os
import subprocess
from pathlib import Path

CODE_EXT = {
    ".py",
    ".js",
    ".ts",
    ".tsx",
    ".mjs",
    ".cjs",
    ".sol",
    ".vy",
    ".rs",
    ".go",
    ".c",
    ".h",
    ".cpp",
    ".hpp",
    ".cu",
    ".cuh",
    ".md",
    ".rst",
    ".txt",
    ".json",
    ".toml",
    ".yaml",
    ".yml",
}
SKIP_DIRS = {
    ".git",
    "node_modules",
    "vendor",
    "target",
    "dist",
    "build",
    "out",
    ".github",
    "__pycache__",
    "third_party",
    "thirdparty",
    "deps",
    "lib/openzeppelin",
    "fixtures",
    "testdata",
    "test-data",
    "docs/_build",
    ".venv",
    "venv",
}
SKIP_FILES = {
    "package-lock.json",
    "yarn.lock",
    "pnpm-lock.yaml",
    "Cargo.lock",
    "go.sum",
}
SKIP_SUFFIXES = (".min.js", ".map", ".lock", ".pb.go", ".generated.ts")


def is_text_ok(path: Path, max_bytes: int) -> bool:
    if path.name in SKIP_FILES or path.name.endswith(SKIP_SUFFIXES):
        return False
    if path.suffix.lower() not in CODE_EXT:
        return False
    try:
        size = path.stat().st_size
    except OSError:
        return False
    if size == 0 or size > max_bytes:
        return False
    # .json tylko male (konfiguracje), duze to dane
    if path.suffix.lower() == ".json" and size > 20_000:
        return False
    return True


def read_text(path: Path) -> str | None:
    try:
        data = path.read_bytes()
    except OSError:
        return None
    if b"\x00" in data[:4096]:
        return None
    return data.decode("utf-8", errors="replace")


def repo_commit(repo_dir: Path) -> str:
    try:
        return subprocess.check_output(
            ["git", "-C", str(repo_dir), "rev-parse", "HEAD"],
            stderr=subprocess.DEVNULL,
            text=True,
        ).strip()
    except Exception:
        return "unknown"


def collect_modules(repo_dir: Path, max_bytes: int):
    """Zwraca dict: katalog-modul -> lista (sciezka_wzgledna, tresc)."""
    modules: dict[str, list[tuple[str, str]]] = {}
    for root, dirs, files in os.walk(repo_dir):
        rel_root = Path(root).relative_to(repo_dir)
        dirs[:] = [
            d for d in dirs if d not in SKIP_DIRS and str(rel_root / d) not in SKIP_DIRS
        ]
        for name in sorted(files):
            p = Path(root) / name
            if not is_text_ok(p, max_bytes):
                continue
            text = read_text(p)
            if not text or not text.strip():
                continue
            rel = str(p.relative_to(repo_dir))
            key = str(rel_root)
            modules.setdefault(key, []).append((rel, text))
    return modules


def sort_key(item):
    rel, _ = item
    low = rel.lower()
    is_test = ("test" in low) or ("spec" in low)
    is_doc = low.endswith((".md", ".rst", ".txt"))
    # dokumentacja, potem kod, potem testy
    return (2 if is_test else (0 if is_doc else 1), rel)


def make_packets_for_repo(repo_dir, group, name, out_root, max_chars, max_bytes):
    commit = repo_commit(repo_dir)
    repo_id = name.replace("__", "/")
    modules = collect_modules(repo_dir, max_bytes)
    out_dir = out_root / group / name
    out_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    idx = 0
    buf: list[str] = []
    size = 0
    files_in: list[str] = []

    def flush():
        nonlocal idx, buf, size, files_in
        if not buf:
            return
        idx += 1
        fname = out_dir / f"packet_{idx:04d}.txt"
        header = f"### PACZKA: {repo_id} @ {commit}\n" f"### PLIKI: {len(files_in)}\n\n"
        fname.write_text(header + "".join(buf), encoding="utf-8")
        rows.append((group, repo_id, commit, str(fname), len(files_in), size))
        buf, size, files_in = [], 0, []

    for mod in sorted(modules):
        items = sorted(modules[mod], key=sort_key)
        for rel, text in items:
            chunk = f"\n===== PLIK: {rel} =====\n{text}\n"
            if len(chunk) > max_chars:
                # bardzo duzy plik: tnij po liniach na kawalki
                lines = text.splitlines(keepends=True)
                part, acc, n = [], 0, 1
                for ln in lines:
                    if acc + len(ln) > max_chars - 200 and part:
                        flush()
                        buf.append(
                            f"\n===== PLIK: {rel} (czesc {n}) =====\n"
                            + "".join(part)
                            + "\n"
                        )
                        files_in.append(f"{rel}#{n}")
                        size += acc
                        flush()
                        part, acc, n = [], 0, n + 1
                    part.append(ln)
                    acc += len(ln)
                if part:
                    flush()
                    buf.append(
                        f"\n===== PLIK: {rel} (czesc {n}) =====\n"
                        + "".join(part)
                        + "\n"
                    )
                    files_in.append(f"{rel}#{n}")
                    size += acc
                    flush()
                continue
            if size + len(chunk) > max_chars:
                flush()
            buf.append(chunk)
            files_in.append(rel)
            size += len(chunk)
        # koniec modulu - zamknij paczke, zeby moduly sie nie mieszaly
        # (tylko gdy paczka jest juz dosc duza)
        if size > max_chars * 0.5:
            flush()
    flush()
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", required=True, help="katalog z grupami repozytoriow")
    ap.add_argument("--out", required=True, help="katalog wyjsciowy paczek")
    ap.add_argument("--max-chars", type=int, default=36000)
    ap.add_argument("--max-file-bytes", type=int, default=200_000)
    args = ap.parse_args()

    raw = Path(args.raw).expanduser()
    out_root = Path(args.out)
    out_root.mkdir(parents=True, exist_ok=True)
    all_rows = []
    for group_dir in sorted(p for p in raw.iterdir() if p.is_dir()):
        for repo_dir in sorted(p for p in group_dir.iterdir() if (p / ".git").exists()):
            rows = make_packets_for_repo(
                repo_dir,
                group_dir.name,
                repo_dir.name,
                out_root,
                args.max_chars,
                args.max_file_bytes,
            )
            print(f"{group_dir.name}/{repo_dir.name}: {len(rows)} paczek")
            all_rows.extend(rows)

    with open(out_root / "index.tsv", "w", encoding="utf-8") as f:
        f.write("group\trepo\tcommit\tpath\tfiles\tchars\n")
        for r in all_rows:
            f.write("\t".join(map(str, r)) + "\n")
    print(f"Razem: {len(all_rows)} paczek. Indeks: {out_root / 'index.tsv'}")


if __name__ == "__main__":
    main()
