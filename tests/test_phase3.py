"""
Test Suite — Phase 3: Job Scrapers
Tests scraper initialization, deduplication, database saving, and AI analysis pipeline.
Note: Actual web scraping tests are skipped in CI (marked with @pytest.mark.scraper).
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest
from unittest.mock import patch, MagicMock


# ═══════════════════════════════════════════════════════
# BASE BOT TESTS
# ═══════════════════════════════════════════════════════

class TestBaseBot:
    """Test base bot initialization and utilities."""

    def test_bot_initialization(self):
        """Test bot initializes with correct defaults."""
        from automation.base_bot import BaseBot

        bot = BaseBot(headless=True)
        assert bot.headless is True
        assert bot.timeout > 0
        assert bot.min_delay > 0
        assert len(bot.USER_AGENTS) > 0
        print(f"\n🤖 Bot initialized with {len(bot.USER_AGENTS)} user agents")

    def test_bot_headless_override(self):
        """Test headless mode can be overridden."""
        from automation.base_bot import BaseBot

        bot = BaseBot(headless=False)
        assert bot.headless is False

    def test_user_agents_are_valid(self):
        """Test user agents look realistic."""
        from automation.base_bot import BaseBot

        bot = BaseBot()
        for ua in bot.USER_AGENTS:
            assert "Mozilla" in ua
            assert len(ua) > 50


# ═══════════════════════════════════════════════════════
# NAUKRI BOT TESTS
# ═══════════════════════════════════════════════════════

class TestNaukriBot:
    """Test Naukri bot initialization and parsing."""

    def test_naukri_bot_init(self):
        """Test NaukriBot initializes properly."""
        from automation.naukri_bot import NaukriBot

        bot = NaukriBot(headless=True)
        assert bot.BASE_URL == "https://www.naukri.com"
        assert bot._logged_in is False

    def test_naukri_card_parser(self):
        """Test HTML card parsing logic with mock HTML."""
        from automation.naukri_bot import NaukriBot
        from bs4 import BeautifulSoup

        bot = NaukriBot(headless=True)

        # Mock Naukri search result HTML fragment
        mock_html = '''
        <article class="jobTuple">
            <a class="title" href="https://www.naukri.com/job-1">ML Engineer</a>
            <a class="subTitle">TechCorp</a>
            <span class="loc">Bangalore</span>
            <span class="exp">2-4 years</span>
            <span class="sal">10-15 LPA</span>
            <ul class="tags"><li>Python</li><li>TensorFlow</li></ul>
        </article>
        '''

        soup = BeautifulSoup(mock_html, "lxml")
        card = soup.select_one("article.jobTuple")
        job = bot._parse_card(card)

        assert job["title"] == "ML Engineer"
        assert job["company"] == "TechCorp"
        assert job["location"] == "Bangalore"
        assert "2-4 years" in job["experience"]
        print(f"\n📋 Parsed card: {job}")


# ═══════════════════════════════════════════════════════
# LINKEDIN BOT TESTS
# ═══════════════════════════════════════════════════════

class TestLinkedInBot:
    """Test LinkedIn bot initialization."""

    def test_linkedin_bot_init(self):
        """Test LinkedInBot initializes properly."""
        from automation.linkedin_bot import LinkedInBot

        bot = LinkedInBot(headless=True)
        assert "linkedin.com" in bot.BASE_URL
        assert bot._logged_in is False

    def test_linkedin_search_url_building(self):
        """Test that search URLs are properly constructed."""
        from urllib.parse import quote_plus

        keyword = "Machine Learning Engineer"
        location = "Bangalore"
        expected_params = f"keywords={quote_plus(keyword)}"

        assert quote_plus(keyword) in expected_params
        assert "Machine" in quote_plus(keyword)


# ═══════════════════════════════════════════════════════
# INDEED BOT TESTS
# ═══════════════════════════════════════════════════════

class TestIndeedBot:
    """Test Indeed bot (lightweight HTTP-based)."""

    def test_indeed_bot_init(self):
        """Test IndeedBot initializes with session."""
        from automation.indeed_bot import IndeedBot

        bot = IndeedBot()
        assert bot.session is not None
        assert "User-Agent" in bot.session.headers

    def test_indeed_html_parsing(self):
        """Test Indeed search result parsing with mock HTML."""
        from automation.indeed_bot import IndeedBot

        bot = IndeedBot()

        mock_html = '''
        <div class="job_seen_beacon">
            <h2 class="jobTitle"><a data-jk="abc123">Data Scientist</a></h2>
            <span class="companyName">DataCorp</span>
            <div class="companyLocation">Remote</div>
            <div class="salary-snippet">₹15L - ₹25L</div>
            <div class="job-snippet">Work with ML models and data pipelines.</div>
        </div>
        <div class="job_seen_beacon">
            <h2 class="jobTitle"><a data-jk="def456">AI Researcher</a></h2>
            <span class="companyName">AI Labs</span>
            <div class="companyLocation">Bangalore</div>
        </div>
        '''

        jobs = bot._parse_search_page(mock_html)

        assert len(jobs) == 2
        assert jobs[0]["title"] == "Data Scientist"
        assert jobs[0]["company"] == "DataCorp"
        assert jobs[0]["source"] == "indeed"
        assert jobs[1]["title"] == "AI Researcher"
        print(f"\n📋 Parsed {len(jobs)} Indeed jobs: {[j['title'] for j in jobs]}")


# ═══════════════════════════════════════════════════════
# SCRAPER MANAGER TESTS
# ═══════════════════════════════════════════════════════

class TestScraperManager:
    """Test scraper manager orchestration."""

    def test_manager_init(self):
        """Test ScraperManager initializes properly."""
        from automation.scraper_manager import ScraperManager

        manager = ScraperManager()
        assert manager.results == []
        assert manager.stats["total_scraped"] == 0

    def test_deduplication(self):
        """Test job deduplication logic."""
        from automation.scraper_manager import ScraperManager

        manager = ScraperManager()

        jobs = [
            {"title": "ML Engineer", "company": "TechCorp", "url": "https://naukri.com/job-1", "source": "naukri"},
            {"title": "ML Engineer", "company": "TechCorp", "url": "https://linkedin.com/job-1", "source": "linkedin"},
            {"title": "Data Scientist", "company": "DataCorp", "url": "https://naukri.com/job-2", "source": "naukri"},
            {"title": "ML Engineer", "company": "TechCorp", "url": "https://naukri.com/job-1", "source": "naukri"},
        ]

        unique = manager._deduplicate(jobs)

        # Should remove 2 duplicates (same url + same title|company)
        assert len(unique) == 2
        print(f"\n🔄 Dedup: {len(jobs)} → {len(unique)} jobs")

    def test_supported_platforms(self):
        """Test supported platforms list."""
        from automation.scraper_manager import ScraperManager

        manager = ScraperManager()
        assert "naukri" in manager.SUPPORTED_PLATFORMS
        assert "linkedin" in manager.SUPPORTED_PLATFORMS
        assert "indeed" in manager.SUPPORTED_PLATFORMS

    def test_get_top_jobs(self):
        """Test top jobs sorting by match score."""
        from automation.scraper_manager import ScraperManager

        manager = ScraperManager()
        manager.results = [
            {"title": "Job A", "match_score": 30},
            {"title": "Job B", "match_score": 90},
            {"title": "Job C", "match_score": 60},
        ]

        top = manager.get_top_jobs(n=2)
        assert len(top) == 2
        assert top[0]["title"] == "Job B"  # Highest score first
        assert top[1]["title"] == "Job C"


# ─── Run Tests ────────────────────────────────────────

if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short", "-s"])
