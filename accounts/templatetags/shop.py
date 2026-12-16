from django import template

register = template.Library()


@register.filter
def lookup(mapping, key):
    return mapping.get(key, "") if hasattr(mapping, "get") else ""


@register.filter
def human(value):
    return str(value).replace("_", " ").title()


@register.filter
def money(value):
    from decimal import Decimal

    return f"{Decimal(value):,.2f}" if value else "0.00"


@register.filter
def timestamp(value):
    """Use the original site's compact am/pm suffix."""
    from django.utils import timezone
    from django.utils.formats import date_format

    if not value:
        return "Not recorded"
    local = timezone.localtime(value)
    return date_format(local, "M j, Y · g:i ") + local.strftime("%p").lower()
