"""
Base Bot — Playwright Browser Automation Foundation
Provides common browser operations, anti-detection, retry logic,
and error handling for all scraper and apply bots.
"""

import random
import time
from pathlib import Path
from datetime import datetime
from typing import Any
from loguru import logger

from config.settings import settings
from utils.helpers import retry_with_backoff


class BaseBot:
    """
    Base class for all Playwright automation bots.
    Provides browser management, anti-detection, and error handling.
    """

    # Realistic user agents to rotate through
    USER_AGENTS = [
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.2 Safari/605.1.15",
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0",
    ]

    def __init__(self, headless: bool | None = None):
        """
        Initialize bot with configuration.

        Args:
            headless: Override headless setting (None = use config)
        """
        self.headless = headless if headless is not None else settings.scraper.headless
        self.timeout = settings.scraper.timeout
        self.min_delay = settings.scraper.min_delay
        self.max_delay = settings.scraper.max_delay
        self.max_retries = settings.scraper.max_retries

        # Playwright objects (initialized on start)
        self._playwright = None
        self._browser = None
        self._context = None
        self._page = None

    # ─── Browser Lifecycle ────────────────────────────

    def start(self) -> "BaseBot":
        """Launch browser with anti-detection settings."""
        from playwright.sync_api import sync_playwright

        self._playwright = sync_playwright().start()

        # Launch with anti-detection args
        self._browser = self._playwright.chromium.launch(
            headless=self.headless,
            args=[
                "--disable-blink-features=AutomationControlled",
                "--disable-dev-shm-usage",
                "--no-sandbox",
                "--disable-setuid-sandbox",
                "--disable-infobars",
                "--window-size=1366,768",
            ],
        )

        # Create context with realistic fingerprint
        user_agent = random.choice(self.USER_AGENTS)
        self._context = self._browser.new_context(
            user_agent=user_agent,
            viewport={"width": 1366, "height": 768},
            locale="en-US",
            timezone_id="Asia/Kolkata",
            permissions=["geolocation"],
            geolocation={"latitude": 12.9716, "longitude": 77.5946},  # Bangalore
        )

        # Anti-detection: remove webdriver flag
        self._context.add_init_script("""
            Object.defineProperty(navigator, 'webdriver', {
                get: () => undefined
            });
            Object.defineProperty(navigator, 'plugins', {
                get: () => [1, 2, 3, 4, 5]
            });
            window.chrome = { runtime: {} };
        """)

        self._page = self._context.new_page()
        self._page.set_default_timeout(self.timeout)

        logger.info(
            f"🌐 Browser started (headless={self.headless}, "
            f"UA={user_agent[:50]}...)"
        )
        return self

    def stop(self):
        """Close browser and cleanup."""
        try:
            if self._page:
                self._page.close()
            if self._context:
                self._context.close()
            if self._browser:
                self._browser.close()
            if self._playwright:
                self._playwright.stop()
            logger.info("🔒 Browser closed")
        except Exception as e:
            logger.warning(f"Browser cleanup error: {e}")

    @property
    def page(self):
        """Get current page (ensure browser is started)."""
        if self._page is None:
            raise RuntimeError("Browser not started. Call .start() first.")
        return self._page

    # ─── Context Manager ─────────────────────────────

    def __enter__(self):
        return self.start()

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.stop()
        return False

    # ─── Navigation ──────────────────────────────────

    def goto(self, url: str, wait_for: str = "domcontentloaded") -> bool:
        """
        Navigate to URL with retry logic.

        Args:
            url: Target URL
            wait_for: Wait condition ('domcontentloaded', 'load', 'networkidle')

        Returns:
            True if navigation successful
        """
        for attempt in range(1, self.max_retries + 1):
            try:
                self.page.goto(url, wait_until=wait_for, timeout=self.timeout)
                self.random_delay(0.5, 1.5)
                logger.debug(f"📄 Navigated to: {url[:80]}...")
                return True
            except Exception as e:
                if attempt == self.max_retries:
                    logger.error(f"❌ Navigation failed after {self.max_retries} attempts: {url}")
                    self.screenshot(f"nav_error_{attempt}")
                    return False
                logger.warning(f"⚠️ Navigation attempt {attempt} failed: {e}")
                time.sleep(2 * attempt)
        return False

    # ─── Element Interactions ─────────────────────────

    def click(self, selector: str, timeout: int | None = None) -> bool:
        """Click element with error handling."""
        try:
            self.page.click(selector, timeout=timeout or 5000)
            self.random_delay(0.3, 0.8)
            return True
        except Exception as e:
            logger.debug(f"Click failed on '{selector}': {e}")
            return False

    def fill(self, selector: str, text: str, clear: bool = True) -> bool:
        """Fill input field with human-like typing."""
        try:
            if clear:
                self.page.fill(selector, "")
            # Type with random delays between keystrokes
            self.page.type(selector, text, delay=random.randint(30, 100))
            return True
        except Exception as e:
            logger.debug(f"Fill failed on '{selector}': {e}")
            return False

    def get_text(self, selector: str, default: str = "") -> str:
        """Get text content of element."""
        try:
            element = self.page.query_selector(selector)
            if element:
                return element.text_content().strip()
            return default
        except Exception:
            return default

    def get_texts(self, selector: str) -> list[str]:
        """Get text content of all matching elements."""
        try:
            elements = self.page.query_selector_all(selector)
            return [el.text_content().strip() for el in elements if el.text_content()]
        except Exception:
            return []

    def get_attribute(self, selector: str, attr: str, default: str = "") -> str:
        """Get attribute value of element."""
        try:
            element = self.page.query_selector(selector)
            if element:
                return element.get_attribute(attr) or default
            return default
        except Exception:
            return default

    def exists(self, selector: str, timeout: int = 2000) -> bool:
        """Check if element exists on page."""
        try:
            self.page.wait_for_selector(selector, timeout=timeout)
            return True
        except Exception:
            return False

    def wait_for(self, selector: str, timeout: int | None = None) -> bool:
        """Wait for element to appear."""
        try:
            self.page.wait_for_selector(selector, timeout=timeout or self.timeout)
            return True
        except Exception:
            return False

    # ─── Scrolling ───────────────────────────────────

    def scroll_down(self, pixels: int = 500):
        """Scroll page down by specified pixels."""
        self.page.evaluate(f"window.scrollBy(0, {pixels})")
        self.random_delay(0.5, 1.0)

    def scroll_to_bottom(self, max_scrolls: int = 10, wait_sec: float = 1.5):
        """
        Scroll to bottom of page (for infinite scroll pages).
        Returns number of scrolls performed.
        """
        last_height = self.page.evaluate("document.body.scrollHeight")

        for scroll_num in range(max_scrolls):
            self.page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            time.sleep(wait_sec)

            new_height = self.page.evaluate("document.body.scrollHeight")
            if new_height == last_height:
                logger.debug(f"📜 Scroll complete after {scroll_num + 1} scrolls")
                return scroll_num + 1
            last_height = new_height

        logger.debug(f"📜 Max scrolls ({max_scrolls}) reached")
        return max_scrolls

    # ─── Anti-Detection ──────────────────────────────

    def random_delay(self, min_sec: float | None = None, max_sec: float | None = None):
        """Sleep for random duration (human-like behavior)."""
        min_s = min_sec if min_sec is not None else self.min_delay
        max_s = max_sec if max_sec is not None else self.max_delay
        delay = random.uniform(min_s, max_s)
        time.sleep(delay)

    def human_move(self):
        """Simulate random mouse movement."""
        try:
            x = random.randint(100, 1200)
            y = random.randint(100, 600)
            self.page.mouse.move(x, y)
        except Exception:
            pass

    # ─── Error Handling ──────────────────────────────

    def screenshot(self, name: str = "error") -> Path | None:
        """Take screenshot for debugging."""
        try:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            screenshot_path = settings.screenshots_dir / f"{name}_{timestamp}.png"
            self.page.screenshot(path=str(screenshot_path), full_page=True)
            logger.info(f"📸 Screenshot saved: {screenshot_path.name}")
            return screenshot_path
        except Exception as e:
            logger.warning(f"Screenshot failed: {e}")
            return None

    def is_captcha_present(self) -> bool:
        """Check if CAPTCHA is present on page."""
        captcha_indicators = [
            "iframe[src*='captcha']",
            "iframe[src*='recaptcha']",
            "#captcha",
            ".g-recaptcha",
            "[data-sitekey]",
            "text=I'm not a robot",
        ]
        for indicator in captcha_indicators:
            if self.exists(indicator, timeout=1000):
                logger.warning("🤖 CAPTCHA detected!")
                return True
        return False

    def handle_captcha(self) -> bool:
        """
        Handle CAPTCHA if detected.
        Returns True if resolved, False if manual intervention needed.
        """
        if not self.is_captcha_present():
            return True

        logger.warning(
            "🛑 CAPTCHA detected — Manual intervention required!\n"
            "   Please solve the CAPTCHA in the browser window.\n"
            "   Waiting up to 120 seconds..."
        )

        # Wait for user to solve CAPTCHA (up to 120 seconds)
        for _ in range(24):
            time.sleep(5)
            if not self.is_captcha_present():
                logger.info("✅ CAPTCHA solved!")
                return True

        logger.error("❌ CAPTCHA not solved within timeout")
        self.screenshot("captcha_timeout")
        return False

    # ─── Login Helper ────────────────────────────────

    def login(
        self,
        url: str,
        email_selector: str,
        password_selector: str,
        submit_selector: str,
        email: str,
        password: str,
        success_indicator: str = "",
    ) -> bool:
        """
        Generic login flow.

        Args:
            url: Login page URL
            email_selector: CSS selector for email field
            password_selector: CSS selector for password field
            submit_selector: CSS selector for submit button
            email: Login email
            password: Login password
            success_indicator: CSS selector to verify successful login

        Returns:
            True if login successful
        """
        logger.info(f"🔐 Logging in to: {url[:50]}...")

        if not self.goto(url):
            return False

        self.random_delay(1, 2)

        # Check for CAPTCHA
        if not self.handle_captcha():
            return False

        # Fill credentials
        if not self.fill(email_selector, email):
            logger.error("❌ Could not fill email field")
            return False

        self.random_delay(0.5, 1.0)

        if not self.fill(password_selector, password):
            logger.error("❌ Could not fill password field")
            return False

        self.random_delay(0.5, 1.0)

        # Submit
        if not self.click(submit_selector):
            logger.error("❌ Could not click submit button")
            return False

        self.random_delay(2, 4)

        # Handle post-login CAPTCHA
        if not self.handle_captcha():
            return False

        # Verify login success
        if success_indicator:
            if self.exists(success_indicator, timeout=10000):
                logger.info("✅ Login successful!")
                return True
            else:
                logger.warning("⚠️ Login may have failed — success indicator not found")
                self.screenshot("login_check")
                return True  # Proceed anyway, might still be logged in

        logger.info("✅ Login flow completed")
        return True

    # ─── Utilities ───────────────────────────────────

    def get_page_html(self) -> str:
        """Get current page HTML content."""
        return self.page.content()

    def get_current_url(self) -> str:
        """Get current page URL."""
        return self.page.url

    def wait_for_navigation(self, timeout: int | None = None):
        """Wait for page navigation to complete."""
        try:
            self.page.wait_for_load_state(
                "domcontentloaded", timeout=timeout or self.timeout
            )
        except Exception:
            pass
