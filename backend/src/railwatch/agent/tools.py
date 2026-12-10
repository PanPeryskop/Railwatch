STRING = {"type": "string"}
REF = {"type": "string", "description": "ref elementu z aktualnego snapshotu, np. e12"}

ROW = {
    "type": "object",
    "properties": {
        "departure": {"type": "string", "description": "godzina odjazdu HH:MM"},
        "arrival": {"type": "string", "description": "godzina przyjazdu HH:MM"},
        "trains": {"type": "array", "items": STRING, "description": "pociągi, np. IC 3100 albo samo IC"},
        "transfers": {"type": "integer", "description": "liczba przesiadek, 0 = bezpośrednie"},
        "price": {"type": ["string", "null"], "description": "cena dosłownie ze strony albo null"},
    },
    "required": ["departure", "arrival", "trains", "transfers", "price"],
}


def tool(name: str, description: str, optional: tuple[str, ...] = (), **properties: dict) -> dict:
    required = [key for key in properties if key not in optional]
    parameters = {"type": "object", "properties": properties, "required": required}
    return {"type": "function", "function": {"name": name, "description": description, "parameters": parameters}}


TOOLS = [
    tool("navigate", "Otwórz adres URL", url=STRING),
    tool("click", "Kliknij element", ref=REF),
    tool("type", "Wyczyść pole i wpisz tekst", ref=REF, text=STRING),
    tool("press", "Naciśnij klawisz, np. Enter", optional=("ref",), key=STRING, ref=REF),
    tool("select", "Wybierz opcję z listy rozwijanej", ref=REF, value=STRING),
    tool("scroll", "Przewiń stronę", direction={"type": "string", "enum": ["up", "down"]}),
    tool("get_html", "Pokaż HTML elementu", ref=REF),
    tool("report_results", "Zgłoś wszystkie połączenia widoczne na stronie", rows={"type": "array", "items": ROW}),
    tool("give_up", "Zakończ, gdy zadania nie da się wykonać", reason=STRING),
]

BROWSER_ARGS = {
    "navigate": {"url": "url"},
    "click": {"ref": "ref"},
    "type": {"ref": "ref", "text": "value"},
    "press": {"ref": "ref", "key": "value"},
    "select": {"ref": "ref", "value": "value"},
    "scroll": {"direction": "value"},
}


def browser_args(name: str, arguments: dict) -> dict:
    names = BROWSER_ARGS[name]
    return {names[key]: str(value) for key, value in arguments.items() if key in names and value}
