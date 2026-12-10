from railwatch.agent.dates import date_visible, describe_date
from railwatch.agent.models import AgentSession, Step

SYSTEM = """Sterujesz przeglądarką i szukasz połączeń kolejowych. W każdej odpowiedzi wywołaj dokładnie jedno narzędzie.

Przebieg:
1. Jeśli widać baner cookies, odrzuć zgody albo wybierz tylko niezbędne.
2. Wpisz stację odjazdu i od razu ją zatwierdź: kliknij pasującą podpowiedź. Potem tak samo stację przyjazdu.
3. Ustaw datę podróży: wpisz dzień, miesiąc i rok albo wybierz dzień w kalendarzu. Pola daty mogą się pojawić dopiero po kliknięciu kalendarza, samo kliknięcie nie zmienia daty. Jeśli jest pole godziny, ustaw 00:00.
4. Kliknij wyszukiwanie dopiero, gdy stacje i data są poprawne.
5. Gdy widać listę połączeń, kliknij przycisk późniejszych połączeń. Zrób to najwyżej 3 razy.
6. Wywołaj report_results ze wszystkimi połączeniami z dnia podróży.

Zasady:
- Używaj tylko refów z aktualnego snapshotu. Po każdej akcji refy się zmieniają.
- Nie powtarzaj kroków, które już się udały. Sprawdzaj wartości pól w snapshocie.
- Godziny, pociągi i ceny przepisuj dokładnie ze strony. Niczego nie zgaduj. Gdy połączenie nie ma ceny, podaj null.
- Nigdy nie loguj się, nie kupuj i nie płać. Nie klikaj w wiersze połączeń, tylko je odczytaj.
- Gdy strona pokazuje CAPTCHA, wywołaj give_up."""


def describe_step(step: Step) -> str:
    values = [str(value) for key, value in step.args.items() if key not in ("ref", "rows")]
    action = " ".join(filter(None, [step.tool, step.element, *values]))
    if not step.ok:
        return f"{step.n}. {action} -> błąd: {step.error}"
    return f"{step.n}. {action} -> {'ok' if step.changed else 'ok, ale strona się nie zmieniła'}"


def build_messages(session: AgentSession, snapshot: str, hint: str) -> list[dict]:
    day = session.travel_date
    steps = "\n".join(describe_step(step) for step in session.steps)
    parts = [
        f"Zadanie: znajdź połączenia {session.origin} -> {session.destination} "
        f"na dzień {describe_date(day)} i zgłoś je wszystkie razem z cenami.",
        f"Dotychczasowe kroki:\n{steps}",
        f"Aktualna strona:\n{snapshot}",
    ]
    if not date_visible(day, snapshot):
        parts.append(f"Na stronie nie ma daty {describe_date(day)}. Ustaw ją przed wyszukaniem.")
    if hint:
        parts.append(hint)
    return [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": "\n\n".join(parts)},
    ]
