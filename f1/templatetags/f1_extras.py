from django import template

register = template.Library()


@register.filter
def ordinal(value):
    try:
        number = int(value)
    except (TypeError, ValueError):
        return value
    if 10 <= number % 100 <= 20:
        suffix = "th"
    else:
        suffix = {1: "st", 2: "nd", 3: "rd"}.get(number % 10, "th")
    return f"{number}{suffix}"


@register.filter
def initials(name):
    parts = str(name).split()
    if not parts:
        return ""
    if len(parts) == 1:
        return parts[0][:2].upper()
    return (parts[0][0] + parts[-1][0]).upper()


@register.filter
def get_item(mapping, key):
    if hasattr(mapping, "get"):
        return mapping.get(key)
    return None


@register.filter
def percent_of(value, maximum):
    try:
        value = float(value)
        maximum = float(maximum)
    except (TypeError, ValueError):
        return 0
    if maximum <= 0:
        return 0
    return round(min(100, (value / maximum) * 100), 1)


@register.filter
def thousands(value):
    try:
        return f"{int(float(value)):,}"
    except (TypeError, ValueError):
        return value
