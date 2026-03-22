"""
Naukri Auto-Apply Bot
Automatically applies to jobs on Naukri.com.
Handles form detection, resume upload, and application tracking.
"""

import time
from pathlib import Path
from datetime import datetime
from typing import Any
from loguru import logger

from automation.base_bot import BaseBot
from config.settings import settings


class NaukriApplyBot(BaseBot):
    """
    Automated job application on Naukri.com.

    Flow:
    1. Login to Naukri
    2. Navigate to job page
    3. Detect apply button type (quick apply / external / chatbot)
    4. Upload resume (if needed)
    5. Fill form fields
    6. Submit application
    7. Track result
    """

    LOGIN_URL = "https://login.naukri.com/nLogin/Login.php"

    # Application button selectors (Naukri changes these frequently)
    APPLY_SELECTORS = [
        "button#apply-button",
        "button.apply-button",
        "button[data-ga-track='spa-event|Job Description|Apply|']",
        ".styles_jhc__apply-button__cta__SBjPY",
        "button:has-text('Apply')",
        "a:has-text('Apply on company site')",
        "button:has-text('Apply Now')",
    ]

    # Chat/form-based apply selectors
    CHATBOT_SELECTORS = [
        ".chatbot_apply",
        "#chatbot-container",
        ".apply-dialog",
        ".styles_jhc__apply-modal__cta__",
    ]

    def __init__(self, headless: bool | None = None):
        super().__init__(headless=headless)
        self._logged_in = False
        self.apply_log: list[dict] = []

    # ─── Login ───────────────────────────────────────

    def naukri_login(self) -> bool:
        """Login to Naukri with stored credentials."""
        email = settings.credentials.naukri_email
        password = settings.credentials.naukri_password

        if not email or not password:
            logger.error("❌ Naukri credentials not set in config/.env")
            return False

        logger.info("🔐 Logging in to Naukri...")

        success = self.login(
            url=self.LOGIN_URL,
            email_selector="input[placeholder='Enter your active Email ID / Username']",
            password_selector="input[placeholder='Enter your password']",
            submit_selector="button[type='submit']",
            email=email,
            password=password,
            success_indicator=".nI-gNb-header__hamburger, .nI-gNb-header__userDrpDwn",
        )

        if success:
            self._logged_in = True
            logger.info("✅ Naukri login successful")
        return success

    # ─── Apply to Single Job ─────────────────────────

    def apply_to_job(
        self,
        job_url: str,
        resume_path: str | Path = "",
        cover_letter: str = "",
        job_title: str = "",
        company: str = "",
    ) -> dict[str, Any]:
        """
        Apply to a single job on Naukri.

        Args:
            job_url: Full URL of the job listing
            resume_path: Path to resume file (PDF/DOCX)
            cover_letter: Cover letter text (optional)
            job_title: Job title (for logging)
            company: Company name (for logging)

        Returns:
            {
                "success": bool,
                "method": str,  # quick_apply, chatbot, external
                "job_url": str,
                "error": str,
                "screenshot": str,
                "timestamp": str,
            }
        """
        result = {
            "success": False,
            "method": "unknown",
            "job_url": job_url,
            "job_title": job_title,
            "company": company,
            "error": "",
            "screenshot": "",
            "timestamp": datetime.now().isoformat(),
        }

        logger.info(f"📨 Applying to: {job_title or 'Job'} @ {company or 'Unknown'}")

        # Step 1: Navigate to job page
        if not self.goto(job_url, wait_for="load"):
            result["error"] = "Failed to load job page"
            return result

        self.random_delay(2, 4)

        # Step 2: Handle CAPTCHA
        if not self.handle_captcha():
            result["error"] = "CAPTCHA not solved"
            return result

        # Step 3: Detect apply button type
        apply_type = self._detect_apply_type()
        result["method"] = apply_type

        if apply_type == "none":
            result["error"] = "No apply button found — might be expired/already applied"
            logger.warning(f"⚠️ No apply button found on: {job_url[:60]}")
            self.screenshot("no_apply_button")
            return result

        if apply_type == "external":
            result["error"] = "External application — requires manual apply"
            result["method"] = "external"
            logger.info("🔗 External apply link detected — skipping (requires manual)")
            return result

        # Step 4: Click apply button
        logger.info(f"🔘 Apply type: {apply_type}")
        apply_clicked = False

        for selector in self.APPLY_SELECTORS:
            if self.click(selector, timeout=3000):
                apply_clicked = True
                logger.debug(f"  Clicked apply with selector: {selector}")
                break

        if not apply_clicked:
            result["error"] = "Could not click apply button"
            self.screenshot("apply_click_failed")
            return result

        self.random_delay(2, 4)

        # Step 5: Handle application flow based on type
        if apply_type == "quick_apply":
            success = self._handle_quick_apply(resume_path)
        elif apply_type == "chatbot":
            success = self._handle_chatbot_apply(resume_path, cover_letter)
        else:
            success = self._handle_form_apply(resume_path, cover_letter)

        result["success"] = success

        if success:
            logger.info(f"✅ Application submitted: {job_title} @ {company}")
            self.screenshot(f"applied_{company[:20]}")
        else:
            result["error"] = "Application submission failed"
            self.screenshot(f"failed_{company[:20]}")
            logger.warning(f"❌ Apply failed: {job_title} @ {company}")

        self.apply_log.append(result)
        return result

    # ─── Apply Type Detection ────────────────────────

    def _detect_apply_type(self) -> str:
        """Detect what type of application flow this job uses."""

        # Check for already applied
        if self.exists("text=Already Applied", timeout=2000):
            return "already_applied"

        # Check for external link
        if self.exists("a:has-text('Apply on company site')", timeout=2000):
            return "external"

        # Check for chatbot apply
        for sel in self.CHATBOT_SELECTORS:
            if self.exists(sel, timeout=1000):
                return "chatbot"

        # Check for standard apply button
        for sel in self.APPLY_SELECTORS:
            if self.exists(sel, timeout=1000):
                # Check if it says "Quick Apply" or just "Apply"
                text = self.get_text(sel).lower()
                if "quick" in text or "easy" in text:
                    return "quick_apply"
                return "standard_apply"

        return "none"

    # ─── Quick Apply ─────────────────────────────────

    def _handle_quick_apply(self, resume_path: str | Path) -> bool:
        """Handle Naukri's quick/easy apply (minimal form)."""
        logger.info("⚡ Processing quick apply...")

        # Upload resume if needed
        if resume_path and self.exists("input[type='file']", timeout=3000):
            self._upload_resume(str(resume_path))
            self.random_delay(1, 2)

        # Check for confirmation dialog
        if self.exists("text=Submit", timeout=3000):
            self.click("button:has-text('Submit')")
            self.random_delay(2, 3)
        elif self.exists("text=Apply", timeout=3000):
            self.click("button:has-text('Apply')")
            self.random_delay(2, 3)

        # Verify success
        return self._verify_application_success()

    # ─── Chatbot Apply ───────────────────────────────

    def _handle_chatbot_apply(self, resume_path: str | Path, cover_letter: str) -> bool:
        """Handle Naukri's chatbot-based application flow."""
        logger.info("🤖 Processing chatbot apply...")

        max_steps = 10
        for step in range(max_steps):
            self.random_delay(1.5, 3)

            # Check if done
            if self._verify_application_success():
                return True

            # Upload resume if prompted
            if self.exists("input[type='file']", timeout=2000):
                if resume_path:
                    self._upload_resume(str(resume_path))
                    self.random_delay(2, 3)
                continue

            # Answer common form fields
            self._fill_common_fields()

            # Click Next/Submit/Continue
            next_clicked = False
            for btn_text in ["Submit", "Next", "Continue", "Apply", "Proceed", "Done"]:
                selector = f"button:has-text('{btn_text}')"
                if self.click(selector, timeout=2000):
                    next_clicked = True
                    logger.debug(f"  Step {step + 1}: Clicked '{btn_text}'")
                    break

            if not next_clicked:
                # Try clicking any primary button
                if not self.click("button.chatbot_apply, button[class*='primary']", timeout=2000):
                    logger.debug(f"  Step {step + 1}: No button to click")
                    break

        return self._verify_application_success()

    # ─── Form Apply ──────────────────────────────────

    def _handle_form_apply(self, resume_path: str | Path, cover_letter: str) -> bool:
        """Handle standard form-based application."""
        logger.info("📋 Processing form-based apply...")

        # Upload resume
        if resume_path and self.exists("input[type='file']", timeout=3000):
            self._upload_resume(str(resume_path))
            self.random_delay(1, 2)

        # Fill common fields
        self._fill_common_fields()

        # Fill cover letter if field exists
        if cover_letter:
            cover_selectors = [
                "textarea[name*='cover']",
                "textarea[placeholder*='cover']",
                "textarea[name*='letter']",
                "textarea[placeholder*='Why']",
                "#coverLetter",
            ]
            for sel in cover_selectors:
                if self.fill(sel, cover_letter):
                    logger.debug("  Filled cover letter")
                    break

        # Submit
        self.random_delay(1, 2)
        for btn_text in ["Submit", "Apply", "Submit Application", "Send Application"]:
            if self.click(f"button:has-text('{btn_text}')", timeout=3000):
                break

        self.random_delay(3, 5)
        return self._verify_application_success()

    # ─── Form Helpers ────────────────────────────────

    def _fill_common_fields(self):
        """Auto-fill commonly requested fields on application forms."""
        from config.profile_loader import load_profile

        try:
            profile = load_profile()
        except Exception:
            return

        # Name fields
        name_selectors = [
            ("input[name*='name'], input[placeholder*='Name']", profile.name),
        ]

        # Email fields
        email_selectors = [
            ("input[name*='email'], input[type='email']", profile.email),
        ]

        # Phone fields
        phone_selectors = [
            ("input[name*='phone'], input[name*='mobile'], input[type='tel']", profile.phone),
        ]

        # Experience fields
        exp_selectors = [
            ("input[name*='experience'], input[placeholder*='experience']", "2"),
        ]

        # Current CTC / Expected CTC
        ctc_selectors = [
            ("input[name*='ctc'], input[name*='salary']", ""),
        ]

        # Notice period
        notice_selectors = [
            ("input[name*='notice']", "15"),
        ]

        all_fields = name_selectors + email_selectors + phone_selectors + exp_selectors

        for selector, value in all_fields:
            if value:
                try:
                    element = self.page.query_selector(selector)
                    if element:
                        current_value = element.get_attribute("value") or ""
                        # Only fill if empty
                        if not current_value.strip():
                            self.fill(selector, value)
                            logger.debug(f"  Auto-filled: {selector[:30]}")
                except Exception:
                    pass

        # Handle dropdowns (experience, notice period)
        self._handle_dropdowns()

    def _handle_dropdowns(self):
        """Handle common dropdown selections."""
        dropdowns = {
            "select[name*='experience']": "2",
            "select[name*='notice']": "15 Days",
            "select[name*='location']": "",
        }

        for selector, value in dropdowns.items():
            if value:
                try:
                    if self.exists(selector, timeout=1000):
                        self.page.select_option(selector, label=value)
                        logger.debug(f"  Selected dropdown: {selector[:30]}")
                except Exception:
                    pass

    def _upload_resume(self, path: str) -> bool:
        """Upload resume file."""
        try:
            file_input = self.page.query_selector("input[type='file']")
            if file_input:
                file_input.set_input_files(path)
                logger.info(f"📎 Resume uploaded: {Path(path).name}")
                return True
        except Exception as e:
            logger.warning(f"⚠️ Resume upload failed: {e}")
        return False

    def _verify_application_success(self) -> bool:
        """Check if application was submitted successfully."""
        success_indicators = [
            "text=application has been submitted",
            "text=Application Submitted",
            "text=Successfully Applied",
            "text=applied successfully",
            "text=application sent",
            "text=Thank you for applying",
            ".applied-success",
            ".apply-success",
            "text=Already Applied",
        ]

        for indicator in success_indicators:
            if self.exists(indicator, timeout=2000):
                return True

        return False

    # ─── Batch Apply ─────────────────────────────────

    def apply_batch(
        self,
        jobs: list[dict],
        resume_path: str | Path = "",
        max_applies: int = 10,
        min_match_score: float = 50.0,
        skip_external: bool = True,
    ) -> list[dict]:
        """
        Apply to multiple jobs in batch.

        Args:
            jobs: List of job dicts (must have 'url', 'title', 'company')
            resume_path: Path to resume file
            max_applies: Maximum applications in this batch
            min_match_score: Minimum match score to apply
            skip_external: Skip jobs requiring external application

        Returns:
            List of application result dicts
        """
        results = []
        applied_count = 0

        # Filter and sort jobs
        eligible_jobs = [
            j for j in jobs
            if j.get("match_score", 100) >= min_match_score
        ]
        eligible_jobs.sort(key=lambda j: j.get("match_score", 0), reverse=True)

        logger.info(
            f"📨 Starting batch apply: "
            f"{len(eligible_jobs)}/{len(jobs)} eligible "
            f"(min_score={min_match_score}%, max={max_applies})"
        )

        for i, job in enumerate(eligible_jobs):
            if applied_count >= max_applies:
                logger.info(f"🛑 Reached daily limit ({max_applies} applications)")
                break

            job_url = job.get("url", "")
            if not job_url:
                continue

            logger.info(
                f"\n[{applied_count + 1}/{max_applies}] "
                f"Applying to: {job.get('title', 'N/A')[:40]} "
                f"@ {job.get('company', 'N/A')[:20]} "
                f"(Match: {job.get('match_score', 0):.0f}%)"
            )

            result = self.apply_to_job(
                job_url=job_url,
                resume_path=resume_path,
                job_title=job.get("title", ""),
                company=job.get("company", ""),
            )

            results.append(result)

            if result["success"]:
                applied_count += 1
            elif result.get("method") == "external" and skip_external:
                logger.info("  ↪ Skipped external apply")
                continue

            # Anti-detection: variable delay between applications
            if i < len(eligible_jobs) - 1 and applied_count < max_applies:
                delay = 10 + (applied_count * 2)  # Increase delay with more applies
                self.random_delay(delay, delay + 10)
                self.human_move()

        # Summary
        successful = sum(1 for r in results if r["success"])
        failed = sum(1 for r in results if not r["success"])

        logger.info(
            f"\n{'='*50}\n"
            f"📊 BATCH APPLY COMPLETE\n"
            f"   ✅ Applied:   {successful}\n"
            f"   ❌ Failed:    {failed}\n"
            f"   ⏭️ Skipped:   {len(eligible_jobs) - len(results)}\n"
            f"{'='*50}"
        )

        return results


# ─── Convenience Function ────────────────────────────

def auto_apply_naukri(
    jobs: list[dict],
    resume_path: str = "",
    max_applies: int = 10,
    headless: bool = False,
    min_match_score: float = 50.0,
) -> list[dict]:
    """
    Quick-use auto-apply function.

    Example:
        from automation.naukri_apply import auto_apply_naukri

        results = auto_apply_naukri(
            jobs=scraped_jobs,
            resume_path="/path/to/resume.pdf",
            max_applies=5,
            headless=False,
        )
    """
    with NaukriApplyBot(headless=headless) as bot:
        if not bot.naukri_login():
            logger.error("❌ Login failed — cannot auto-apply")
            return []

        return bot.apply_batch(
            jobs=jobs,
            resume_path=resume_path,
            max_applies=max_applies,
            min_match_score=min_match_score,
        )
