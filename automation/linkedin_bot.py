"""
LinkedIn Job Scraper Bot
Scrapes job listings from LinkedIn Jobs using Playwright automation.
Handles login, search, infinite scroll, and JD extraction.
"""

import time
from typing import Any
from urllib.parse import quote_plus
from loguru import logger
from bs4 import BeautifulSoup

from automation.base_bot import BaseBot
from config.settings import settings


class LinkedInBot(BaseBot):
    """
    LinkedIn Jobs scraper.
    Uses Playwright to navigate LinkedIn's job search pages.
    """

    BASE_URL = "https://www.linkedin.com"
    JOBS_URL = "https://www.linkedin.com/jobs/search/"
    LOGIN_URL = "https://www.linkedin.com/login"

    def __init__(self, headless: bool | None = None):
        super().__init__(headless=headless)
        self._logged_in = False

    # ─── Login ───────────────────────────────────────

    def linkedin_login(self) -> bool:
        """Login to LinkedIn with stored credentials."""
        email = settings.credentials.linkedin_email
        password = settings.credentials.linkedin_password

        if not email or not password:
            logger.warning("⚠️ LinkedIn credentials not set in .env")
            return False

        success = self.login(
            url=self.LOGIN_URL,
            email_selector="#username",
            password_selector="#password",
            submit_selector="button[type='submit']",
            email=email,
            password=password,
            success_indicator=".global-nav",
        )

        if success:
            self._logged_in = True
        return success

    # ─── Search ──────────────────────────────────────

    def search_jobs(
        self,
        keyword: str,
        location: str = "",
        max_pages: int = 3,
        time_filter: str = "month",
        job_type: str = "",
        experience_level: str = "",
    ) -> list[dict[str, Any]]:
        """
        Search for jobs on LinkedIn.

        Args:
            keyword: Search terms
            location: Location filter
            max_pages: Maximum pages to scrape
            time_filter: Time filter ("24h", "week", "month")
            job_type: Job type ("F"=Full-time, "P"=Part-time, "C"=Contract, "I"=Internship)
            experience_level: Level ("1"=Intern, "2"=Entry, "3"=Associate, "4"=Mid-Senior)

        Returns:
            List of job dicts
        """
        all_jobs = []

        # Build URL with filters
        params = [f"keywords={quote_plus(keyword)}"]
        if location:
            params.append(f"location={quote_plus(location)}")

        time_map = {"24h": "r86400", "week": "r604800", "month": "r2592000"}
        if time_filter in time_map:
            params.append(f"f_TPR={time_map[time_filter]}")

        if job_type:
            params.append(f"f_JT={job_type}")
        if experience_level:
            params.append(f"f_E={experience_level}")

        base_url = f"{self.JOBS_URL}?{'&'.join(params)}"

        logger.info(f"🔍 Searching LinkedIn: '{keyword}' (location={location})")

        for page_num in range(max_pages):
            start_idx = page_num * 25
            page_url = f"{base_url}&start={start_idx}" if page_num > 0 else base_url

            if not self.goto(page_url, wait_for="load"):
                break

            self.random_delay(3, 5)

            # Handle CAPTCHA / security check
            if not self.handle_captcha():
                break

            # Check for auth wall
            if "authwall" in self.get_current_url() or "login" in self.get_current_url():
                logger.warning("🔒 LinkedIn requires login for this search")
                if not self._logged_in:
                    if not self.linkedin_login():
                        break
                    # Retry search after login
                    if not self.goto(page_url, wait_for="load"):
                        break
                    self.random_delay(3, 5)

            # Scroll to load job cards
            self.scroll_down(500)
            self.random_delay(1, 2)
            self.scroll_down(500)
            self.random_delay(1, 2)

            # Extract jobs
            page_jobs = self._extract_job_cards()

            if not page_jobs:
                logger.info(f"📄 No jobs on page {page_num + 1} — stopping")
                break

            all_jobs.extend(page_jobs)
            logger.info(f"📄 Page {page_num + 1}: {len(page_jobs)} jobs (total: {len(all_jobs)})")

            # Anti-detection delay
            self.random_delay(4, 8)
            self.human_move()

        logger.info(f"✅ LinkedIn search complete: {len(all_jobs)} jobs")
        return all_jobs

    def _extract_job_cards(self) -> list[dict[str, Any]]:
        """Extract job cards from search results."""
        jobs = []
        html = self.get_page_html()
        soup = BeautifulSoup(html, "lxml")

        # LinkedIn job card selectors
        job_cards = (
            soup.select("div.job-search-card") or
            soup.select("li.jobs-search-results__list-item") or
            soup.select(".base-card--link") or
            soup.select("ul.jobs-search__results-list li")
        )

        for card in job_cards:
            try:
                # Title & URL
                title_el = card.select_one(
                    "h3.base-search-card__title, "
                    "a.base-card--link, "
                    ".job-search-card__title, "
                    "a[class*='job-card']"
                )
                link_el = card.select_one("a.base-card__full-link, a[class*='base-card--link']")

                title = title_el.get_text(strip=True) if title_el else ""
                url = ""
                if link_el:
                    url = link_el.get("href", "")
                elif title_el and title_el.get("href"):
                    url = title_el.get("href", "")

                if not title:
                    continue

                # Clean URL
                if url and "?" in url:
                    url = url.split("?")[0]

                # Company
                company_el = card.select_one(
                    "h4.base-search-card__subtitle, "
                    ".job-search-card__company-name, "
                    "a.hidden-nested-link"
                )
                company = company_el.get_text(strip=True) if company_el else "Unknown"

                # Location
                loc_el = card.select_one(
                    "span.job-search-card__location, "
                    ".base-search-card__metadata span"
                )
                location = loc_el.get_text(strip=True) if loc_el else ""

                # Posted date
                date_el = card.select_one("time, .job-search-card__listdate")
                posted = date_el.get_text(strip=True) if date_el else ""

                jobs.append({
                    "title": title,
                    "url": url,
                    "company": company,
                    "location": location,
                    "posted_date": posted,
                    "skills_found": [],
                    "salary": "Not Disclosed",
                    "source": "linkedin",
                })

            except Exception as e:
                logger.debug(f"LinkedIn card parse error: {e}")
                continue

        return jobs

    # ─── Detailed JD Extraction ──────────────────────

    def get_job_details(self, job_url: str) -> dict[str, Any]:
        """Fetch full job description from individual job page."""
        details = {
            "full_description": "",
            "all_skills": [],
            "employment_type": "",
            "seniority_level": "",
            "industry": "",
        }

        if not self.goto(job_url, wait_for="load"):
            return details

        self.random_delay(2, 4)

        # Click "Show more" to expand JD
        self.click("button[aria-label*='Show more']", timeout=3000)
        self.random_delay(1, 2)

        html = self.get_page_html()
        soup = BeautifulSoup(html, "lxml")

        # Full description
        desc_el = soup.select_one(
            ".show-more-less-html__markup, "
            ".description__text, "
            "div.jobs-description__content"
        )
        if desc_el:
            details["full_description"] = desc_el.get_text(separator="\n", strip=True)

        # Job criteria (seniority, type, etc.)
        criteria = soup.select(".description__job-criteria-item, li.jobs-unified-top-card__job-insight")
        for item in criteria:
            text = item.get_text(strip=True).lower()
            if "seniority" in text:
                details["seniority_level"] = item.get_text(strip=True)
            elif "employment" in text or "full-time" in text:
                details["employment_type"] = item.get_text(strip=True)
            elif "industry" in text or "industries" in text:
                details["industry"] = item.get_text(strip=True)

        return details

    # ─── High-Level Workflow ─────────────────────────

    def scrape(
        self,
        keyword: str,
        location: str = "",
        max_pages: int = 3,
        fetch_details: bool = False,
        max_details: int = 10,
    ) -> list[dict[str, Any]]:
        """Full scraping workflow."""
        jobs = self.search_jobs(
            keyword=keyword,
            location=location,
            max_pages=max_pages,
        )

        if fetch_details and jobs:
            logger.info(f"📋 Fetching details for top {min(max_details, len(jobs))} LinkedIn jobs...")
            for i, job in enumerate(jobs[:max_details]):
                if job.get("url"):
                    try:
                        details = self.get_job_details(job["url"])
                        job.update(details)
                        self.random_delay(3, 6)
                    except Exception as e:
                        logger.warning(f"Detail fetch failed: {e}")

        return jobs


# ─── Convenience Function ────────────────────────────

def scrape_linkedin(
    keyword: str,
    location: str = "",
    max_pages: int = 3,
    headless: bool = True,
    fetch_details: bool = False,
) -> list[dict]:
    """
    Quick-use LinkedIn scraper.

    Example:
        jobs = scrape_linkedin("AI Engineer", location="Bangalore")
    """
    with LinkedInBot(headless=headless) as bot:
        return bot.scrape(
            keyword=keyword,
            location=location,
            max_pages=max_pages,
            fetch_details=fetch_details,
        )
