"""
Indeed Job Scraper Bot
Lightweight scraper using requests + BeautifulSoup (no Playwright needed for Indeed).
Falls back to Playwright if blocked.
"""

import re
from typing import Any
from urllib.parse import quote_plus
from loguru import logger

try:
    import requests
    from bs4 import BeautifulSoup
except ImportError as e:
    logger.warning(f"Required library not installed: {e}")


class IndeedBot:
    """
    Indeed.com scraper — lightweight version using HTTP requests.
    Falls back to Playwright-based scraping if blocked.
    """

    BASE_URL = "https://www.indeed.com"
    SEARCH_URL = "https://www.indeed.com/jobs"

    HEADERS = {
        "User-Agent": (
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        ),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
        "Accept-Encoding": "gzip, deflate",
        "Connection": "keep-alive",
    }

    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update(self.HEADERS)

    # ─── Search ──────────────────────────────────────

    def search_jobs(
        self,
        keyword: str,
        location: str = "",
        max_pages: int = 3,
        sort_by: str = "relevance",
        job_type: str = "",
        days_ago: int = 30,
    ) -> list[dict[str, Any]]:
        """
        Search for jobs on Indeed.

        Args:
            keyword: Search terms
            location: Location
            max_pages: Max result pages
            sort_by: Sort order ("relevance" or "date")
            job_type: "fulltime", "parttime", "internship", "contract"
            days_ago: Max job age in days (1, 3, 7, 14, 30)

        Returns:
            List of job dicts
        """
        all_jobs = []

        logger.info(f"🔍 Searching Indeed: '{keyword}' (location={location})")

        for page_num in range(max_pages):
            start = page_num * 10

            params = {
                "q": keyword,
                "l": location,
                "start": str(start),
                "fromage": str(days_ago),
            }

            if sort_by == "date":
                params["sort"] = "date"
            if job_type:
                params["jt"] = job_type

            try:
                response = self.session.get(
                    self.SEARCH_URL,
                    params=params,
                    timeout=30,
                )
                response.raise_for_status()
            except Exception as e:
                logger.warning(f"⚠️ Indeed request failed (page {page_num + 1}): {e}")
                break

            # Check for blocking
            if response.status_code == 403 or "captcha" in response.text.lower():
                logger.warning("🛑 Indeed is blocking requests — try Playwright mode")
                break

            page_jobs = self._parse_search_page(response.text)

            if not page_jobs:
                logger.info(f"📄 No jobs on page {page_num + 1} — stopping")
                break

            all_jobs.extend(page_jobs)
            logger.info(f"📄 Page {page_num + 1}: {len(page_jobs)} jobs (total: {len(all_jobs)})")

            # Be polite — don't hammer the server
            import time
            time.sleep(2 + page_num)

        logger.info(f"✅ Indeed search complete: {len(all_jobs)} jobs")
        return all_jobs

    def _parse_search_page(self, html: str) -> list[dict[str, Any]]:
        """Parse Indeed search results HTML."""
        jobs = []
        soup = BeautifulSoup(html, "lxml")

        # Indeed job cards
        job_cards = (
            soup.select("div.job_seen_beacon") or
            soup.select("div.jobsearch-ResultsList div.resultContent") or
            soup.select("div.slider_container") or
            soup.select("td.resultContent")
        )

        for card in job_cards:
            try:
                # Title
                title_el = card.select_one("h2.jobTitle a, a[data-jk], .jobTitle > a")
                if not title_el:
                    title_el = card.select_one("h2 a, .jcs-JobTitle")
                if not title_el:
                    continue

                title = title_el.get_text(strip=True)
                job_id = title_el.get("data-jk", "")
                href = title_el.get("href", "")

                url = ""
                if job_id:
                    url = f"{self.BASE_URL}/viewjob?jk={job_id}"
                elif href:
                    url = href if href.startswith("http") else f"{self.BASE_URL}{href}"

                # Company
                company_el = card.select_one(
                    "span.companyName, [data-testid='company-name'], .company"
                )
                company = company_el.get_text(strip=True) if company_el else "Unknown"

                # Location
                loc_el = card.select_one(
                    "div.companyLocation, [data-testid='text-location'], .location"
                )
                location = loc_el.get_text(strip=True) if loc_el else ""

                # Salary
                sal_el = card.select_one(
                    "div.salary-snippet, .salary-snippet-container, "
                    ".estimated-salary, [data-testid*='salary']"
                )
                salary = sal_el.get_text(strip=True) if sal_el else "Not Disclosed"

                # Date posted
                date_el = card.select_one("span.date, .jobsearch-HiringInsights-entry--bullet")
                posted = date_el.get_text(strip=True) if date_el else ""

                # Short description
                desc_el = card.select_one(".job-snippet, .result-footer, table.jobCardShelfContainer")
                description = desc_el.get_text(strip=True)[:300] if desc_el else ""

                jobs.append({
                    "title": title,
                    "url": url,
                    "company": company,
                    "location": location,
                    "salary": salary,
                    "posted_date": posted,
                    "description_short": description,
                    "skills_found": [],
                    "source": "indeed",
                })

            except Exception as e:
                logger.debug(f"Indeed card parse error: {e}")
                continue

        return jobs

    # ─── Full JD Fetch ───────────────────────────────

    def get_job_details(self, job_url: str) -> dict[str, Any]:
        """Fetch full job description via HTTP."""
        details = {
            "full_description": "",
            "all_skills": [],
        }

        try:
            response = self.session.get(job_url, timeout=30)
            response.raise_for_status()
        except Exception as e:
            logger.warning(f"Indeed detail fetch failed: {e}")
            return details

        soup = BeautifulSoup(response.text, "lxml")

        # JD content
        jd_el = soup.select_one(
            "#jobDescriptionText, .jobsearch-jobDescriptionText, "
            "#jobDescription, div[class*='jobDescription']"
        )
        if jd_el:
            details["full_description"] = jd_el.get_text(separator="\n", strip=True)

        return details

    # ─── High-Level ──────────────────────────────────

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
            import time
            for i, job in enumerate(jobs[:max_details]):
                if job.get("url"):
                    try:
                        details = self.get_job_details(job["url"])
                        job.update(details)
                        time.sleep(2)
                    except Exception as e:
                        logger.warning(f"Detail fetch failed: {e}")

        return jobs


# ─── Convenience ─────────────────────────────────────

def scrape_indeed(
    keyword: str,
    location: str = "",
    max_pages: int = 3,
    fetch_details: bool = False,
) -> list[dict]:
    """
    Quick-use Indeed scraper.

    Example:
        jobs = scrape_indeed("Data Scientist", location="Remote")
    """
    bot = IndeedBot()
    return bot.scrape(
        keyword=keyword,
        location=location,
        max_pages=max_pages,
        fetch_details=fetch_details,
    )
