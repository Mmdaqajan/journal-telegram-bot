import asyncio
from collections import defaultdict
from io import BytesIO
from jinja2 import Environment, FileSystemLoader, select_autoescape
from weasyprint import HTML
from app.config import TEMPLATES_DIR
from app.db.models import JournalEntry
from app.time_utils import (
    format_jalali_full,
    format_time_hm,
    now_tehran_naive,
    to_persian_digits,
)

_jinja_env = Environment(
    loader=FileSystemLoader(str(TEMPLATES_DIR)),
    autoescape=select_autoescape(["html"]),
)


def _render_pdf_sync(title: str, author_name: str, entries: list[JournalEntry]) -> BytesIO:
    grouped: dict = defaultdict(list)
    for entry in entries:
        grouped[entry.journal_date].append(entry)

    days_context = []
    for g_date in sorted(grouped.keys()):
        day_entries = []
        for e in grouped[g_date]:
            day_entries.append(
                {
                    "time_str": format_time_hm(e.created_at),
                    "content": e.content,
                }
            )
        days_context.append(
            {
                "jalali_date": format_jalali_full(g_date),
                "entries": day_entries,
            }
        )

    now = now_tehran_naive()
    template = _jinja_env.get_template("journal.html")
    html_str = template.render(
        title=title,
        author_name=author_name or "کاربر ژورنال",
        total_days=to_persian_digits(len(days_context)),
        total_entries=to_persian_digits(len(entries)),
        generated_at=f"{format_jalali_full(now.date())} - {format_time_hm(now)}",
        days=days_context,
    )

    pdf_bytes = HTML(string=html_str, base_url=str(TEMPLATES_DIR)).write_pdf()
    buffer = BytesIO(pdf_bytes)
    buffer.seek(0)
    return buffer


async def generate_journal_pdf(
    title: str, author_name: str, entries: list[JournalEntry]
) -> BytesIO:
    return await asyncio.to_thread(_render_pdf_sync, title, author_name, entries)