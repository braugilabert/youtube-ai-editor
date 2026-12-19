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
    POST_ROLL_SECONDS,
    OLLAMA_BATCH_SIZE,
    OLLAMA_CONTEXT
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

        if gap <= 0.5:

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


def run_analysis(restart=False, create_preview=True):
    print("\n==================================================\nANALISIS IA\n==================================================\n")
    chunks = read_json(CHUNKS_FILE)
    if not isinstance(chunks, list):
        raise ValueError(f"No se pudieron leer los bloques: {CHUNKS_FILE}")

    # Scores are independent of selection threshold and padding, so changing
    # either only rebuilds the final segment list.
    signature = digest({"chunks": chunks, "model": ollama_editor.OLLAMA_MODEL,
                        "url": ollama_editor.OLLAMA_URL,
                        "think": ollama_editor.OLLAMA_THINK,
                        "prompt": ollama_editor.SYSTEM_PROMPT, "context": OLLAMA_CONTEXT,
                        "batch_size": OLLAMA_BATCH_SIZE, "version": 2})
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
    with tqdm(initial=len(decisions), total=len(chunks), unit="bloque") as progress:
        while len(decisions) < len(chunks):
            batch = []
            chars = 0
            for chunk in chunks[len(decisions):len(decisions) + max(1, OLLAMA_BATCH_SIZE)]:
                size = sum(len(s['text']) for s in chunk['segments'])
                if batch and chars + size > 4000:
                    break
                batch.append(chunk)
                chars += size
            decisions.extend(ollama_editor.analyze_batch(batch))
            write_json(checkpoint_path, {"signature": signature, "decisions": decisions})
            progress.update(len(batch))

    write_json(DECISIONS_FILE, decisions)
    if not create_preview:
        print(f'[INFO] Bloques analizados por IA: {len(decisions)}')
        return decisions

    kept_segments = [{"start": max(0, result["start"] - PRE_ROLL_SECONDS),
                      "end": result["end"] + POST_ROLL_SECONDS}
                     for result in decisions if result["keep"] and result["score"] >= MIN_SCORE]
    merged_segments = merge_segments(kept_segments)
    write_json(SEGMENTS_FILE, merged_segments)
    print(f"[INFO] Segmentos seleccionados: {len(merged_segments)}")
    return merged_segments
