import json
from urllib.parse import urlparse, parse_qs
from workers import Response, WorkerEntrypoint
from submodule import translator

HELP_TEXT = """Ukrajinska Transliterator API
==============================

Available Endpoints:
  /to-latin    - Convert Cyrillic Ukrainian text to Latin (Latynka)
  /to-cyrillic - Convert Latin Ukrainian text back to Cyrillic

Usage Examples:

1. GET Request (Cyrillic to Latin)
   curl -X GET "https://ukrajinska.koval.workers.dev/to-latin?text=Привіт"

2. POST Request (Cyrillic to Latin)
   curl -X POST https://ukrajinska.koval.workers.dev/to-latin \\
     -H "Content-Type: application/json" \\
     -d '{"text": "Привіт, як справи? Обняв!"}'

3. GET Request (Latin to Cyrillic)
   curl -X GET "https://ukrajinska.koval.workers.dev/to-cyrillic?text=Pryvit"

4. POST Request (Latin to Cyrillic)
   curl -X POST https://ukrajinska.koval.workers.dev/to-cyrillic \\
     -H "Content-Type: application/json" \\
     -d '{"text": "Pryvit, jak spravy?"}'

Note: For POST requests, the body must be a valid JSON with a "text" key.
"""

UKR_CYRILLIC_ALPHABET = set(
    "абвгґдеєжзиіїйклмнопрстуфхцчшщьюя"
    "АБВГҐДЕЄЖЗИІЇЙКЛМНОПРСТУФХЦЧШЩЬЮЯ"
)

LATYNKA_ALPHABET = set(
    "abcdefgijklmnoprstuvxyz"
    "ABCDEFGIJKLMNOPRSTUVXYZ"
    "ğïčšŝžȷĞÏČŠŜŽ"
)


def get_invalid_cyrillic_chars(text: str) -> list:
    """Возвращает список букв, которые не относятся к украинской кириллице."""
    return sorted(list(set(c for c in text if c.isalpha() and c not in UKR_CYRILLIC_ALPHABET)))


def get_invalid_latynka_chars(text: str) -> list:
    """Возвращает список букв, которые не относятся к латинице ДСТУ 9112:2021 (Система А)."""
    return sorted(list(set(c for c in text if c.isalpha() and c not in LATYNKA_ALPHABET)))


class Default(WorkerEntrypoint):
    async def fetch(self, request):
        cors_headers = {
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
            "Access-Control-Allow-Headers": "Content-Type"
        }

        if request.method == "OPTIONS":
            return Response("", status=204, headers=cors_headers)

        url = urlparse(request.url)
        path = url.path.rstrip('/')

        if path not in ["/to-latin", "/to-cyrillic"]:
            headers_404 = {
                "Content-Type": "text/plain; charset=utf-8",
                **cors_headers
            }
            return Response(HELP_TEXT, status=404, headers=headers_404)

        json_headers = {
            "Content-Type": "application/json; charset=utf-8",
            **cors_headers
        }

        text = ""

        if request.method == "POST":
            try:
                body = await request.json()
                text = body.get("text", "")
            except Exception:
                return Response(
                    json.dumps({"error": "Invalid JSON body"},
                               ensure_ascii=False),
                    status=400,
                    headers=json_headers
                )
        elif request.method == "GET":
            query_params = parse_qs(url.query)
            text = query_params.get("text", [""])[0]

        if not text:
            return Response(
                json.dumps({"error": "Missing 'text' parameter"},
                           ensure_ascii=False),
                status=400,
                headers=json_headers
            )

        if path == "/to-latin":
            invalid_chars = get_invalid_cyrillic_chars(text)
            if invalid_chars:
                return Response(
                    json.dumps({
                        "error": "Input rejected. Only Ukrainian Cyrillic letters are allowed.",
                        "invalid_characters": invalid_chars
                    }, ensure_ascii=False),
                    status=400,
                    headers=json_headers
                )
            translated = translator.to_latin(text)

        else:  # path == "/to-cyrillic"
            invalid_chars = get_invalid_latynka_chars(text)
            if invalid_chars:
                return Response(
                    json.dumps({
                        "error": "Input rejected. Only DSTU 9112:2021 (System A) Latin letters are allowed.",
                        "invalid_characters": invalid_chars
                    }, ensure_ascii=False),
                    status=400,
                    headers=json_headers
                )
            translated = translator.to_cyrillic(text)

        response_data = {
            "source": text,
            "result": translated
        }

        return Response(json.dumps(response_data, ensure_ascii=False), status=200, headers=json_headers)
