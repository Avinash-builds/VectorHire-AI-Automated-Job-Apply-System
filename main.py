"""
AI Job Automation System — Main Entry Point
Quick launch script to verify everything works.
"""

import sys
from pathlib import Path

# Ensure project root is in path
sys.path.insert(0, str(Path(__file__).parent))

from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich import box

console = Console()


def show_banner():
    """Display startup banner."""
    banner = """
╔══════════════════════════════════════════════════════════╗
║       🤖 AI JOB AUTOMATION SYSTEM v1.0                  ║
║                                                          ║
║   ⭐ ATS Resume Builder                                 ║
║   ⭐ Semantic Job Matching                               ║
║   ⭐ Auto Apply Bot                                      ║
║   ⭐ Job Tracking Dashboard                              ║
║                                                          ║
╚══════════════════════════════════════════════════════════╝
    """
    console.print(banner, style="bold cyan")


def check_system():
    """Run system health checks."""
    checks = []

    # Check 1: Config loads
    try:
        from config.settings import settings
        checks.append(("Config (settings.py)", "✅ Loaded", settings.db.url))
    except Exception as e:
        checks.append(("Config (settings.py)", "❌ Failed", str(e)))

    # Check 2: .env loads
    try:
        from config.settings import settings
        has_env = Path(settings.project_root / "config" / ".env").exists()
        checks.append(("Environment (.env)", "✅ Found" if has_env else "⚠️ Not found", ""))
    except Exception as e:
        checks.append(("Environment (.env)", "❌ Failed", str(e)))

    # Check 3: Database
    try:
        from database.connection import init_db
        init_db()
        checks.append(("Database", "✅ Initialized", "SQLite"))
    except Exception as e:
        checks.append(("Database", "❌ Failed", str(e)))

    # Check 4: User profile
    try:
        from config.profile_loader import load_profile
        profile = load_profile()
        validation = profile.validate()
        status = "✅ Valid" if validation["valid"] else "⚠️ Needs update"
        checks.append(("User Profile", status, f"Skills: {profile.skill_count}"))
    except Exception as e:
        checks.append(("User Profile", "❌ Failed", str(e)))

    # Check 5: Core libraries
    libs = {
        "FastAPI": "fastapi",
        "Streamlit": "streamlit",
        "SQLAlchemy": "sqlalchemy",
        "Sentence Transformers": "sentence_transformers",
        "Playwright": "playwright",
        "Loguru": "loguru",
        "Rich": "rich",
    }
    for name, module in libs.items():
        try:
            __import__(module)
            checks.append((f"Library: {name}", "✅ Installed", ""))
        except ImportError:
            checks.append((f"Library: {name}", "❌ Not installed", f"pip install {module}"))

    # Check 6: Directories
    from config.settings import settings
    dirs = {
        "Data": settings.data_dir,
        "Output": settings.output_dir,
        "Resumes": settings.resumes_dir,
        "Logs": settings.logs_dir,
    }
    for name, dir_path in dirs.items():
        exists = dir_path.exists()
        checks.append((f"Directory: {name}", "✅ Exists" if exists else "❌ Missing", str(dir_path)))

    # Display results
    table = Table(
        title="🔍 System Health Check",
        box=box.ROUNDED,
        show_lines=True,
    )
    table.add_column("Component", style="cyan", width=30)
    table.add_column("Status", width=20)
    table.add_column("Details", style="dim", width=40)

    for component, status, detail in checks:
        style = "green" if "✅" in status else ("yellow" if "⚠️" in status else "red")
        table.add_row(component, f"[{style}]{status}[/{style}]", str(detail)[:40])

    console.print(table)

    # Summary
    passed = sum(1 for _, s, _ in checks if "✅" in s)
    total = len(checks)
    console.print(
        Panel(
            f"[bold]Result: {passed}/{total} checks passed[/bold]\n\n"
            f"Next step: Run [cyan]pytest tests/test_phase0.py -v[/cyan] to validate Phase 0+1",
            title="📊 Summary",
            border_style="green" if passed == total else "yellow",
        )
    )


if __name__ == "__main__":
    show_banner()
    check_system()
