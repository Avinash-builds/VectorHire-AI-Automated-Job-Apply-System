"""
Naukri.com Job Scraper Bot
Scrapes job listings from Naukri.com using Playwright automation.
Extracts job title, company, location, skills, salary, JD, and URL.
"""

import re
import time
from typing import Any
from urllib.parse import quote_plus
from loguru import logger
from bs4 import BeautifulSoup

from automation.base_bot import BaseBot
from config.settings import settings


class NaukriBot(BaseBot):
    """
    Naukri.com scraper — India's #1 job portal.
    Supports search, pagination, and detailed JD extraction.
    """

    BASE_URL = "https://www.naukri.com"
    SEARCH_URL = "https://www.naukri.com/{keyword}-jobs"
    LOGIN_URL = "https://login.naukri.com/nLogin/Login.php"

    def __init__(self, headless: bool | None = None):
        super().__init__(headless=headless)
        self._logged_in = False

    # ─── Login ───────────────────────────────────────

    def naukri_login(self) -> bool:
        """Login to Naukri with stored credentials."""
        email = settings.credentials.naukri_email
        password = settings.credentials.naukri_password

        if not email or not password:
            logger.warning("⚠️ Naukri credentials not set in .env")
            return False

        success = self.login(
            url=self.LOGIN_URL,
            email_selector="input[placeholder='Enter your active Email ID / Username']",
            password_selector="input[placeholder='Enter your password']",
            submit_selector="button[type='submit']",
            email=email,
            password=password,
            success_indicator=".nI-gNb-header__hamburger",
        )

        if success:
            self._logged_in = True
            logger.info("✅ Naukri login successful")

        return success

    # ─── Search ──────────────────────────────────────

    def search_jobs(
        self,
        keyword: str,
        location: str = "",
        experience: str = "",
        max_pages: int = 3,
        sort_by: str = "relevance",
    ) -> list[dict[str, Any]]:
        """
        Search for jobs on Naukri.com.

        Args:
            keyword: Search keyword (e.g., "Machine Learning Engineer")
            location: Location filter (e.g., "Bangalore")
            experience: Experience range (e.g., "0-2")
            max_pages: Maximum pages to scrape
            sort_by: Sort order ("relevance" or "date")

        Returns:
            List of job dicts with title, company, url, etc.
        """
        all_jobs = []

        # Build search URL
        search_keyword = keyword.lower().replace(" ", "-")
        url = self.SEARCH_URL.format(keyword=search_keyword)

        # Add filters
        params = []
        if location:
            params.append(f"l={quote_plus(location)}")
        if experience:
            params.append(f"experience={experience}")
        if sort_by == "date":
            params.append("sortBy=date")

        if params:
            url += "?" + "&".join(params)

        logger.info(f"🔍 Searching Naukri: '{keyword}' (location={location}, pages={max_pages})")

        for page_num in range(1, max_pages + 1):
            page_url = url if page_num == 1 else f"{url}&p={page_num}" if "?" in url else f"{url}?p={page_num}"

            if not self.goto(page_url, wait_for="load"):
                logger.warning(f"⚠️ Failed to load page {page_num}")
                break

            # Wait for job cards to load
            self.random_delay(2, 4)

            # Handle CAPTCHA
            if not self.handle_captcha():
                break

            # Scroll to load lazy content
            self.scroll_down(1000)
            self.random_delay(1, 2)
            self.scroll_down(1000)
            self.random_delay(0.5, 1)

            # Extract jobs from this page
            page_jobs = self._extract_job_cards()

            if not page_jobs:
                logger.info(f"📄 No jobs found on page {page_num} — stopping")
                break

            all_jobs.extend(page_jobs)
            logger.info(f"📄 Page {page_num}: {len(page_jobs)} jobs found (total: {len(all_jobs)})")

            # Anti-detection: longer delay between pages
            if page_num < max_pages:
                self.random_delay(3, 6)
                self.human_move()

        logger.info(f"✅ Naukri search complete: {len(all_jobs)} jobs scraped")
        return all_jobs

    def _extract_job_cards(self) -> list[dict[str, Any]]:
        """Extract job information from search results page."""
        jobs = []
        html = self.get_page_html()
        soup = BeautifulSoup(html, "lxml")

        # Naukri job card selectors
        # These may change — they're wrapped in article tags or div.srp-jobtuple-wrapper
        job_cards = soup.select("article.jobTuple") or soup.select("div.srp-jobtuple-wrapper")

        if not job_cards:
            # Try alternate class names (Naukri updates frequently)
            job_cards = soup.select(".cust-job-tuple") or soup.select("[data-job-id]")

        if not job_cards:
            # Final fallback: parse from structured selectors
            return self._extract_job_cards_fallback()

        for card in job_cards:
            try:
                job = self._parse_card(card)
                if job and job.get("title") and job.get("url"):
                    job["source"] = "naukri"
                    jobs.append(job)
            except Exception as e:
                logger.debug(f"Card parsing error: {e}")
                continue

        return jobs

    def _parse_card(self, card) -> dict[str, Any]:
        """Parse a single job card element."""
        job = {}

        # Title & URL
        title_el = card.select_one("a.title, .jobTitle a, a.job-title, .row1 a")
        if title_el:
            job["title"] = title_el.get_text(strip=True)
            href = title_el.get("href", "")
            job["url"] = href if href.startswith("http") else f"{self.BASE_URL}{href}"
        else:
            return {}

        # Company
        company_el = card.select_one(".comp-name, .subTitle, .companyInfo a, .row2 a")
        job["company"] = company_el.get_text(strip=True) if company_el else "Unknown"

        # Location
        loc_el = card.select_one(".loc, .locWdth, .location, .row5 span, li.fleft.location")
        job["location"] = loc_el.get_text(strip=True) if loc_el else ""

        # Experience
        exp_el = card.select_one(".exp, .experience, .expwdth, li.fleft.exp")
        job["experience"] = exp_el.get_text(strip=True) if exp_el else ""

        # Salary
        sal_el = card.select_one(".sal, .salary, .ni-salary, li.fleft.sal")
        job["salary"] = sal_el.get_text(strip=True) if sal_el else "Not Disclosed"

        # Skills/Tags
        tag_elements = card.select(".tag, .tags .tag-li, .skills .chip, ul.tags li")
        job["skills_found"] = [t.get_text(strip=True) for t in tag_elements] if tag_elements else []

        # Short description
        desc_el = card.select_one(".job-desc, .job-description, .row3")
        job["description_short"] = desc_el.get_text(strip=True)[:300] if desc_el else ""

        # Posted date
        date_el = card.select_one(".date, .freshness, .type br + span")
        job["posted_date"] = date_el.get_text(strip=True) if date_el else ""

        return job

    def _extract_job_cards_fallback(self) -> list[dict[str, Any]]:
        """Fallback extraction using Playwright selectors directly."""
        jobs = []

        try:
            # Try Playwright selectors
            cards = self.page.query_selector_all("article, .jobTuple, [data-job-id]")

            for card in cards:
                try:
                    title_el = card.query_selector("a.title, a[class*='title'], a[class*='Title']")
                    if not title_el:
                        continue

                    title = title_el.text_content().strip() if title_el.text_content() else ""
                    href = title_el.get_attribute("href") or ""

                    if not title:
                        continue

                    company_el = card.query_selector("a.subTitle, [class*='comp'], [class*='company']")
                    company = company_el.text_content().strip() if company_el and company_el.text_content() else "Unknown"

                    jobs.append({
                        "title": title,
                        "url": href if href.startswith("http") else f"{self.BASE_URL}{href}",
                        "company": company,
                        "location": "",
                        "experience": "",
                        "salary": "Not Disclosed",
                        "skills_found": [],
                        "description_short": "",
                        "source": "naukri",
                    })
                except Exception:
                    continue

        except Exception as e:
            logger.warning(f"Fallback extraction failed: {e}")

        return jobs

    # ─── Detailed JD Extraction ──────────────────────

    def get_job_details(self, job_url: str) -> dict[str, Any]:
        """
        Visit a job page and extract full details.

        Args:
            job_url: Full URL to the job listing

        Returns:
            Extended job dict with full JD, requirements, etc.
        """
        details = {
            "full_description": "",
            "requirements": [],
            "about_company": "",
            "role_category": "",
            "industry": "",
            "employment_type": "",
            "all_skills": [],
        }

        if not self.goto(job_url, wait_for="load"):
            return details

        self.random_delay(2, 3)
        html = self.get_page_html()
        soup = BeautifulSoup(html, "lxml")

        # Full JD text
        jd_sections = soup.select(
            ".job-desc, .jd-container, .about-company, "
            "#job_desc, .styles_JDC__dang-inner-html__h0K4t, "
            "section.styles_job-desc-container__txMJp"
        )
        jd_texts = [sec.get_text(separator="\n", strip=True) for sec in jd_sections]
        details["full_description"] = "\n\n".join(jd_texts)

        # Key skills
        skill_elements = soup.select(
            ".key-skill, .chip, .tag-li, a.chip, "
            "a[class*='Chip'], .styles_key-skill__GIPn'"
        )
        details["all_skills"] = list(set(
            s.get_text(strip=True) for s in skill_elements if s.get_text(strip=True)
        ))

        # Company info
        about = soup.select_one(".about-company, .styles_about-company__FVxXn")
        if about:
            details["about_company"] = about.get_text(strip=True)[:500]

        # Role details
        role_details = soup.select("div.other-details, div.styles_details__Y424n, .highlight")
        for detail in role_details:
            text = detail.get_text(strip=True).lower()
            if "role" in text or "category" in text:
                details["role_category"] = detail.get_text(strip=True)
            if "industry" in text:
                details["industry"] = detail.get_text(strip=True)
            if "employment" in text or "full time" in text:
                details["employment_type"] = detail.get_text(strip=True)

        # Requirements (bullet points)
        for section in jd_sections:
            items = section.select("li, p")
            for item in items:
                text = item.get_text(strip=True)
                if len(text) > 15 and any(
                    kw in text.lower()
                    for kw in ["experience", "knowledge", "proficient", "strong", "ability"]
                ):
                    details["requirements"].append(text)

        logger.debug(
            f"📄 JD extracted: {len(details['full_description'])} chars, "
            f"{len(details['all_skills'])} skills"
        )

        return details

    # ─── High-Level Workflow ─────────────────────────

    def scrape(
        self,
        keyword: str,
        location: str = "",
        experience: str = "",
        max_pages: int = 3,
        fetch_details: bool = False,
        max_details: int = 10,
    ) -> list[dict[str, Any]]:
        """
        Full scraping workflow: search → extract → (optionally) get details.

        Args:
            keyword: Search keyword
            location: Location filter
            experience: Experience filter
            max_pages: Max search result pages
            fetch_details: Whether to visit each job for full JD
            max_details: Max jobs to get full details for

        Returns:
            Complete list of job dicts
        """
        # First, search and get cards
        jobs = self.search_jobs(
            keyword=keyword,
            location=location,
            experience=experience,
            max_pages=max_pages,
        )

        # Optionally get detailed JD for top results
        if fetch_details and jobs:
            logger.info(f"📋 Fetching detailed JD for top {min(max_details, len(jobs))} jobs...")

            for i, job in enumerate(jobs[:max_details]):
                if job.get("url"):
                    try:
                        details = self.get_job_details(job["url"])
                        job.update(details)
                        logger.debug(f"  [{i+1}/{min(max_details, len(jobs))}] {job['title'][:50]}")
                        self.random_delay(2, 5)
                    except Exception as e:
                        logger.warning(f"  ⚠️ Detail fetch failed for {job['title'][:30]}: {e}")

        return jobs


# ─── Convenience Function ────────────────────────────

def scrape_naukri(
    keyword: str,
    location: str = "",
    experience: str = "",
    max_pages: int = 3,
    headless: bool = True,
    fetch_details: bool = False,
) -> list[dict]:
    """
    Quick-use function to scrape Naukri.

    Example:
        jobs = scrape_naukri("Machine Learning Engineer", location="Bangalore")
    """
    with NaukriBot(headless=headless) as bot:
        return bot.scrape(
            keyword=keyword,
            location=location,
            experience=experience,
            max_pages=max_pages,
            fetch_details=fetch_details,
        )
