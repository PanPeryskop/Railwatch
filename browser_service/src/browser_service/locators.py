from playwright.async_api import Locator, Page


def to_locator(page: Page, target: dict) -> Locator:
    if "role" in target:
        return page.get_by_role(target["role"], name=target["name"], exact=True)
    if "label" in target:
        return page.get_by_label(target["label"], exact=True)
    if "test_id" in target:
        return page.get_by_test_id(target["test_id"])
    if "text" in target:
        return page.get_by_text(target["text"], exact=True)
    return page.locator(target["css"])


def options(info: dict) -> list[dict]:
    result = []
    if info["role"] and info["name"]:
        result.append({"role": info["role"], "name": info["name"]})
    if info["label"]:
        result.append({"label": info["label"]})
    test = info["test"]
    if test and test["attr"] == "data-testid":
        result.append({"test_id": test["value"]})
    elif test:
        result.append({"css": f'[{test["attr"]}="{test["value"]}"]'})
    if info["text"]:
        result.append({"text": info["text"]})
    if info["css"]:
        result.append({"css": info["css"]})
    return result


async def candidates(page: Page, ref: str, info: dict) -> list[dict]:
    found = []
    for target in options(info):
        try:
            locator = to_locator(page, target)
            if await locator.count() == 1 and await locator.get_attribute("data-rw-ref", timeout=1000) == ref:
                found.append(target)
        except Exception:
            continue
    return found
