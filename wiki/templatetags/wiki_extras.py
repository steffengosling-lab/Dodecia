import re

from django import template
from django.utils.html import escape, format_html
from django.utils.safestring import mark_safe

register = template.Library()
LINK = re.compile(r"\[\[([a-z0-9-]+)\]\]")


@register.simple_tag
def wiki_body(text, links):
    """Render section text. `[[slug]]` becomes a link only when the reader has
    discovered that entry. Otherwise it renders as a redaction bar, never the name."""
    safe = escape(text)

    def replace(match):
        slug = match.group(1)
        title = links.get(slug)
        if title:
            return format_html('<a href="/wiki/{}/">{}</a>', slug, title)
        return '<span class="redacted" title="Not yet discovered">unknown</span>'

    html = LINK.sub(replace, safe)
    paragraphs = "".join(f"<p>{p.strip()}</p>" for p in re.split(r"\n\s*\n", html) if p.strip())
    return mark_safe(paragraphs)
