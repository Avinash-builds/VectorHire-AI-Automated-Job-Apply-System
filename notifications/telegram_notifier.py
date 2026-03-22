"""
Telegram Notifier — Real-time Alerts & Reports
Sends notifications for job matches, applications, errors, and daily summaries.
"""

import asyncio
from datetime import datetime
from loguru import logger


class TelegramNotifier:
    """
    Send Telegram notifications for the job automation system.

    Features:
    - New high-match job alerts
    - Application status updates
    - Daily summary reports
    - Error/warning alerts
    - Pipeline completion notifications
    """

    def __init__(self, bot_token: str = "", chat_id: str = ""):
        from config.settings import settings

        self.bot_token = bot_token or settings.telegram.bot_token
        self.chat_id = chat_id or settings.telegram.chat_id
        self._bot = None
        self.enabled = bool(self.bot_token and self.chat_id)

        if not self.enabled:
            logger.debug("📵 Telegram notifications disabled (no token/chat_id)")

    @property
    def bot(self):
        """Lazy-load the telegram bot."""
        if self._bot is None and self.enabled:
            try:
                from telegram import Bot
                self._bot = Bot(token=self.bot_token)
            except ImportError:
                logger.warning("python-telegram-bot not installed")
                self.enabled = False
            except Exception as e:
                logger.error(f"Telegram bot init failed: {e}")
                self.enabled = False
        return self._bot

    # ─── Core Send ───────────────────────────────────

    def send(self, message: str, parse_mode: str = "HTML") -> bool:
        """Send a message via Telegram."""
        if not self.enabled:
            logger.debug(f"📵 [Telegram disabled] {message[:50]}...")
            return False

        try:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                loop.run_until_complete(
                    self.bot.send_message(
                        chat_id=self.chat_id,
                        text=message,
                        parse_mode=parse_mode,
                    )
                )
            finally:
                loop.close()

            logger.debug(f"📨 Telegram sent: {message[:50]}...")
            return True

        except Exception as e:
            logger.error(f"Telegram send failed: {e}")
            return False

    # ─── Formatted Notifications ─────────────────────

    def notify_new_matches(self, jobs: list[dict], min_score: float = 80.0):
        """Alert about new high-match jobs."""
        high = [j for j in jobs if j.get("match_score", 0) >= min_score]
        if not high:
            return

        msg = f"🎯 <b>{len(high)} New High-Match Jobs!</b>\n\n"
        for i, j in enumerate(high[:5], 1):
            msg += (
                f"{i}. <b>{j.get('title', 'N/A')[:35]}</b>\n"
                f"   🏢 {j.get('company', 'N/A')}\n"
                f"   📊 Match: {j.get('match_score', 0):.0f}%\n"
                f"   🔗 <a href=\"{j.get('url', '#')}\">View Job</a>\n\n"
            )

        if len(high) > 5:
            msg += f"... and {len(high) - 5} more\n"

        self.send(msg)

    def notify_application_result(self, result: dict):
        """Alert about application result."""
        success = result.get("success", False)
        icon = "✅" if success else "❌"
        status = "Applied" if success else "Failed"

        msg = (
            f"{icon} <b>Application {status}</b>\n\n"
            f"📋 {result.get('job_title', 'N/A')[:40]}\n"
            f"🏢 {result.get('company', 'N/A')}\n"
            f"🔧 Method: {result.get('method', 'unknown')}\n"
        )

        if not success and result.get("error"):
            msg += f"⚠️ Error: {result['error'][:100]}\n"

        self.send(msg)

    def notify_apply_summary(self, stats: dict, duration: float = 0):
        """Send apply session summary."""
        msg = (
            f"📊 <b>Apply Session Complete</b>\n\n"
            f"✅ Successful: {stats.get('successful', 0)}\n"
            f"❌ Failed: {stats.get('failed', 0)}\n"
            f"🔗 External: {stats.get('external', 0)}\n"
            f"⏭️ Skipped: {stats.get('skipped', 0)}\n"
            f"⏱️ Duration: {duration:.0f}s\n"
        )
        self.send(msg)

    def notify_scrape_complete(self, stats: dict):
        """Send scraping completion report."""
        msg = (
            f"🕷️ <b>Scraping Complete</b>\n\n"
            f"📋 Total jobs: {stats.get('total_scraped', 0)}\n"
            f"✅ Saved: {stats.get('saved_to_db', 0)}\n"
            f"🔄 Duplicates: {stats.get('duplicates', 0)}\n"
            f"⏱️ Duration: {stats.get('duration', 0):.0f}s\n"
        )
        self.send(msg)

    def notify_daily_summary(self, job_stats: dict, app_stats: dict):
        """Send end-of-day summary."""
        today = datetime.now().strftime("%Y-%m-%d")
        msg = (
            f"📅 <b>Daily Summary — {today}</b>\n\n"
            f"<b>Jobs:</b>\n"
            f"  📋 Total in DB: {job_stats.get('total', 0)}\n"
            f"  🎯 Avg Match: {job_stats.get('avg_match_score', 0):.0f}%\n\n"
            f"<b>Applications:</b>\n"
            f"  📨 Today: {app_stats.get('today', 0)}\n"
            f"  📊 Total: {app_stats.get('total', 0)}\n"
        )

        by_status = app_stats.get("by_status", {})
        if by_status:
            msg += "\n<b>Status Breakdown:</b>\n"
            for status, count in by_status.items():
                msg += f"  {status}: {count}\n"

        self.send(msg)

    def notify_error(self, error: str, context: str = ""):
        """Send error alert."""
        msg = (
            f"🚨 <b>Error Alert</b>\n\n"
            f"📍 Context: {context or 'System'}\n"
            f"⚠️ Error: {error[:200]}\n"
            f"⏰ Time: {datetime.now().strftime('%H:%M:%S')}\n"
        )
        self.send(msg)

    def notify_pipeline_start(self, pipeline: str, params: dict = None):
        """Alert that a pipeline has started."""
        msg = f"🚀 <b>{pipeline} Pipeline Started</b>\n"
        if params:
            for k, v in params.items():
                msg += f"  {k}: {v}\n"
        self.send(msg)


# ─── Singleton ───────────────────────────────────────

_notifier = None


def get_notifier() -> TelegramNotifier:
    """Get singleton notifier instance."""
    global _notifier
    if _notifier is None:
        _notifier = TelegramNotifier()
    return _notifier
