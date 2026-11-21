import re
from urllib.parse import urlparse

from playwright.async_api import Page

BLOCKED_NAME = re.compile(r"kup|zapłać|płatn|zaloguj|zarejestruj|koszyk|buy|pay|log ?in|sign ?in", re.I)
CAPTCHA_FRAMES = ("recaptcha", "hcaptcha", "challenges.cloudflare.com", "captcha")
CAPTCHA_TEXT = re.compile(r"nie jestem robotem|jesteś człowiekiem|i'm not a robot|verify you are human", re.I)


def domain_allowed(url: str, allowed_domains: list[str]) -> bool:
    host = urlparse(url).hostname or ""
    return any(host == domain or host.endswith("." + domain) for domain in allowed_domains)


def is_blocked_click(name: str) -> bool:
    return bool(BLOCKED_NAME.search(name))


async def has_captcha(page: Page) -> bool:
    for frame in page.frames[1:]:
        if "invisible" in frame.url or not any(marker in frame.url for marker in CAPTCHA_FRAMES):
            continue
        try:
            box = await (await frame.frame_element()).bounding_box()
        except Exception:
            continue
        if box and box["width"] > 100 and box["height"] > 60:
            return True
    text = await page.evaluate("document.body ? document.body.innerText.slice(0, 5000) : ''")
    return bool(CAPTCHA_TEXT.search(text))
