import json
import os

from tqdm import tqdm

from modules.checkpoint import digest, read_json, write_json
from modules import ollama_editor

from config import (
    CHUNKS_FILE,
    DECISIONS_FILE,
    SEGMENTS_FILE,
    MIN_SCORE,
    PRE_ROLL_SECONDS,
    POST_ROLL_SECONDS
)

from modules.ollama_editor import (
    analyze_chunk
)


def merge_segments(segments):

    if not segments:
        return []

    merged = [
        segments[0]
    ]

    for current in segments[1:]:

        previous = merged[-1]

        gap = (
            current["start"]
            - previous["end"]
        )

        if gap <= 5:

            previous["end"] = max(
                previous["end"],
                current["end"]
            )

        else:

            merged.append(
                current
            )

    return merged


def save_json(path, data):

    os.makedirs(
        os.path.dirname(path),
        exist_ok=True
    )

    with open(
        path,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            data,
            file,
            ensure_ascii=False,
            indent=2
        )


def run_analysis(restart=False):
    print("\n==================================================\nANALISIS IA\n==================================================\n")
    chunks = read_json(CHUNKS_FILE)
    if not isinstance(chunks, list):
        raise ValueError(f"No se pudieron leer los bloques: {CHUNKS_FILE}")

    # Scores are independent of selection threshold and padding, so changing
    # either only rebuilds the final segment list.
    signature = digest({"chunks": chunks, "model": ollama_editor.OLLAMA_MODEL,
                        "url": ollama_editor.OLLAMA_URL,
                        "think": ollama_editor.OLLAMA_THINK,
                        "prompt": ollama_editor.SYSTEM_PROMPT, "version": 1})
    checkpoint_path = DECISIONS_FILE + ".progress.json"
    if restart and os.path.exists(checkpoint_path):
        os.unlink(checkpoint_path)
    checkpoint = None if restart else read_json(checkpoint_path)
    decisions = []
    if isinstance(checkpoint, dict) and checkpoint.get("signature") == signature:
        saved = checkpoint.get("decisions")
        if isinstance(saved, list) and len(saved) <= len(chunks) and all(
            isinstance(result, dict) and result.get("start") == chunk["start"]
            and result.get("end") == chunk["end"]
            and isinstance(result.get("keep"), bool)
            and isinstance(result.get("score"), (int, float))
            and not isinstance(result.get("score"), bool)
            and 0 <= result["score"] <= 10
            and isinstance(result.get("reason"), str)
            for result, chunk in zip(saved, chunks)
        ):
            decisions = saved
    print(f"[INFO] Bloques: {len(chunks)}; recuperados: {len(decisions)}")
    for chunk in tqdm(chunks[len(decisions):], initial=len(decisions), total=len(chunks), unit="bloque"):
        decisions.append(analyze_chunk(chunk))
        write_json(checkpoint_path, {"signature": signature, "decisions": decisions})

    kept_segments = [{"start": max(0, result["start"] - PRE_ROLL_SECONDS),
                      "end": result["end"] + POST_ROLL_SECONDS}
                     for result in decisions if result["keep"] and result["score"] >= MIN_SCORE]
    merged_segments = merge_segments(kept_segments)
    write_json(DECISIONS_FILE, decisions)
    write_json(SEGMENTS_FILE, merged_segments)
    print(f"[INFO] Segmentos seleccionados: {len(merged_segments)}")
    return merged_segments
