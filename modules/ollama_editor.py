import json
import re
import requests

from config import (
    OLLAMA_MODEL,
    OLLAMA_THINK,
    OLLAMA_URL,
    OLLAMA_CONTEXT
)


SYSTEM_PROMPT = """
Eres un editor profesional de YouTube especializado
en gameplays y videos hablados.

Tu tarea consiste en determinar si el fragmento
de transcripción merece mantenerse en la edición final.

Puntúa cada bloque de 0 a 10: 0-2 prescindible, 3-4 interés bajo,
5-6 interés medio, 7-8 importante y 9-10 excepcional.
Marca keep como true si el bloque tiene algún interés narrativo, informativo
o entretenido, incluso moderado; false solo si es claramente prescindible.
El programa aplicará después su propio umbral de puntuación.
Si el hablante comenta algo que acaba de suceder, tenlo en cuenta al valorar
el bloque. No inventes detalles de lo que ocurrió fuera de la transcripción.

CRITERIOS PARA CONSERVAR:

- progreso importante
- eventos clave
- descubrimientos
- combates importantes
- explicaciones útiles
- momentos divertidos
- momentos con emoción

CRITERIOS PARA ELIMINAR:

- silencios
- tiempos muertos
- repetir información
- conversaciones rutinarias que no aportan a la historia o al entretenimiento
- caminar sin objetivo
- gestión rutinaria de inventario
- esperas innecesarias
- errores

No consideres interesante un bloque únicamente porque contiene voz o describe
acciones ordinarias. Valora si aporta algo al espectador. Si la transcripción
no permite saberlo, evita inventar sucesos o detalles visuales.

RESPONDE EXCLUSIVAMENTE JSON.

Formato obligatorio:

{
    "score": 0,
    "keep": true,
    "reason": ""
}

No escribas texto adicional.
"""


def extract_json(text):

    match = re.search(
        r"\{.*\}",
        text,
        flags=re.DOTALL
    )

    if not match:
        raise ValueError(
            "No se encontró JSON válido"
        )

    return json.loads(
        match.group()
    )


def build_prompt(chunk):

    transcript_text = "\n".join(
        segment["text"]
        for segment in chunk["segments"]
    )

    return f"""
{SYSTEM_PROMPT}

BLOQUE A ANALIZAR

Duración aproximada:
{chunk["duration"]} segundos

Contenido:

{transcript_text}

FIN DEL BLOQUE
"""


def call_ollama(prompt):

    payload = {
        "model": OLLAMA_MODEL,
        "prompt": prompt,
        "stream": False,
        "format": "json",
        "options": {"num_ctx": OLLAMA_CONTEXT if len(prompt) <= 6000 else 16384}
    }

    if OLLAMA_THINK is not None:
        payload["think"] = OLLAMA_THINK

    response = requests.post(
        OLLAMA_URL,
        json=payload,
        timeout=600
    )

    response.raise_for_status()

    return response.json()


def analyze_batch(chunks):
    """Puntúa varios bloques en una petición; comprueba que no falta ninguno."""
    if len(chunks) == 1:
        return [analyze_chunk(chunks[0])]
    entries = [{'id': i, 'texto': '\n'.join(s['text'] for s in chunk['segments'])}
               for i, chunk in enumerate(chunks)]
    prompt = (SYSTEM_PROMPT + '\nAnaliza CADA bloque por separado. '
              'Responde solo un objeto JSON con clave "resultados": una lista con '
              'un elemento por bloque, con id, score, keep y reason. '
              'Conserva todos los id sin repetir ni omitir.\nBLOQUES:\n' +
              json.dumps(entries, ensure_ascii=False))
    try:
        response = call_ollama(prompt)
        results = extract_json(response['response'])['resultados']
        if not isinstance(results, list) or len(results) != len(chunks):
            raise ValueError('Número incorrecto de resultados')
        indexed = {}
        for result in results:
            i = result['id']
            score, keep, reason = result['score'], result['keep'], result['reason']
            if (isinstance(i, bool) or not isinstance(i, int) or i not in range(len(chunks))
                    or i in indexed or isinstance(score, bool) or not isinstance(score, (int, float))
                    or not 0 <= score <= 10 or not isinstance(keep, bool) or not isinstance(reason, str)):
                raise ValueError('Resultado de lote inválido')
            indexed[i] = {'start': chunks[i]['start'], 'end': chunks[i]['end'],
                          'score': score, 'keep': keep, 'reason': reason}
        return [indexed[i] for i in range(len(chunks))]
    except (KeyError, TypeError, ValueError, json.JSONDecodeError):
        print('[AVISO] Respuesta de lote inválida; se revisará cada bloque por separado.')
        return [analyze_chunk(chunk) for chunk in chunks]
    except requests.RequestException as error:
        raise RuntimeError(f'No se pudo analizar el lote: {error}') from error


def analyze_chunk(chunk):
    """Analyze a chunk; never turn a technical failure into an edit decision."""
    try:
        response = call_ollama(build_prompt(chunk))
        parsed = extract_json(response["response"])
        score = parsed["score"]
        keep = parsed["keep"]
        reason = parsed["reason"]
        if isinstance(score, bool) or not isinstance(score, (int, float)) or not 0 <= score <= 10:
            raise ValueError("score debe ser un número entre 0 y 10")
        if not isinstance(keep, bool):
            raise ValueError("keep debe ser un booleano JSON")
        if not isinstance(reason, str):
            raise ValueError("reason debe ser texto")
        return {
            "start": chunk["start"], "end": chunk["end"],
            "score": score, "keep": keep, "reason": reason
        }
    except (requests.RequestException, KeyError, TypeError, ValueError) as error:
        raise RuntimeError(
            f"No se pudo analizar el bloque {chunk['start']}–{chunk['end']} s: {error}"
        ) from error
