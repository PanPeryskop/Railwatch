from pathlib import Path

from playwright.async_api import Page

PAGE_JS = (Path(__file__).parent / "page.js").read_text(encoding="utf-8")
MAX_ELEMENTS = 300


async def run_js(page: Page, function: str, arg=None):
    return await page.evaluate(f"(arg) => ({PAGE_JS}).{function}(arg)", arg)


async def snapshot(page: Page, max_chars: int = 10000) -> str:
    data = await run_js(page, "snapshot", MAX_ELEMENTS)
    budget = max_chars * 2 // 3
    elements = []
    for line in data["lines"]:
        if budget - len(line) < 0:
            elements.append("... (więcej elementów, przewiń stronę)")
            break
        elements.append(line)
        budget -= len(line) + 1
    elements_text = "\n".join(elements)
    text_budget = max(max_chars - len(elements_text), 1000)
    text = data["text"][:text_budget]
    return f"URL: {page.url}\nTytuł: {await page.title()}\n\nElementy:\n{elements_text}\n\nPozostały tekst:\n{text}"


async def describe(page: Page, ref: str) -> dict | None:
    return await run_js(page, "describe", ref)


async def clean_html(page: Page, ref: str | None) -> str | None:
    return await run_js(page, "cleanHtml", ref)
