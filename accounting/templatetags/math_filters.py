# accounting/templatetags/math_filters.py
from django import template
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

register = template.Library()


def _indian_groups(int_str):
    """'1234567' -> '12,34,567' (lakh/crore grouping)."""
    if len(int_str) <= 3:
        return int_str
    head, tail = int_str[:-3], int_str[-3:]
    parts = []
    while len(head) > 2:
        parts.insert(0, head[-2:])
        head = head[:-2]
    if head:
        parts.insert(0, head)
    return ','.join(parts) + ',' + tail


@register.filter
def rupee(value):
    """
    Format an amount with Indian digit grouping and 2 decimals.
    Usage: {{ job.final_amount|rupee }}  ->  4,50,000.00
    (Template adds the ₹ symbol itself.)
    """
    if value in (None, ''):
        return '0.00'
    try:
        d = Decimal(str(value)).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
    except (InvalidOperation, ValueError, TypeError):
        return str(value)
    sign = '-' if d < 0 else ''
    plain = f'{abs(d):.2f}'
    int_part, dec_part = plain.split('.')
    return f'{sign}{_indian_groups(int_part)}.{dec_part}'


@register.filter
def price(value, show_decimals=False):
    """
    Display price with the rupee symbol, Indian digit grouping and
    trailing '.00' dropped when the amount is a whole number.

    Usage: {{ product.selling_price|price }}  ->  ₹1,299
           {{ product.selling_price|price:True }}  ->  ₹1,299.00
    """
    if value in (None, ''):
        return '\u20b90'
    try:
        d = Decimal(str(value)).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
    except (InvalidOperation, ValueError, TypeError):
        return f'\u20b9{value}'
    sign = '-' if d < 0 else ''
    plain = f'{abs(d):.2f}'
    int_part, dec_part = plain.split('.')
    grouped = _indian_groups(int_part)
    if dec_part == '00' and not show_decimals:
        return f'{sign}\u20b9{grouped}'
    return f'{sign}\u20b9{grouped}.{dec_part}'


@register.filter
def divide(value, arg):
    """
    Divides value by arg, returns 0 on division by zero or invalid types.
    Usage: {{ value|divide:arg }}
    """
    try:
        if not value or not arg:
            return 0
        # Convert to Decimal for precision
        v = Decimal(str(value))
        a = Decimal(str(arg))
        if a == 0:
            return 0
        return float(v / a)
    except (ZeroDivisionError, TypeError, ValueError, InvalidOperation):
        return 0


@register.filter
def multiply(value, arg):
    """
    Multiplies value by arg.
    Usage: {{ value|multiply:arg }}
    """
    try:
        if not value or not arg:
            return 0
        v = Decimal(str(value))
        a = Decimal(str(arg))
        return float(v * a)
    except (TypeError, ValueError, InvalidOperation):
        return 0


@register.filter
def subtract(value, arg):
    """
    Subtracts arg from value.
    Usage: {{ value|subtract:arg }}
    """
    try:
        if value is None or arg is None:
            return 0
        v = Decimal(str(value))
        a = Decimal(str(arg))
        return float(v - a)
    except (TypeError, ValueError, InvalidOperation):
        return 0


@register.filter
def add_filter(value, arg):
    """
    Adds arg to value.
    Usage: {{ value|add_filter:arg }}
    (Django has built-in 'add', but this is safer for Decimal)
    """
    try:
        if value is None:
            return float(arg) if arg else 0
        if arg is None:
            return float(value) if value else 0
        v = Decimal(str(value))
        a = Decimal(str(arg))
        return float(v + a)
    except (TypeError, ValueError, InvalidOperation):
        return 0


@register.filter
def abs_filter(value):
    """
    Returns absolute value.
    Usage: {{ value|abs_filter }}
    """
    try:
        if value is None:
            return 0
        return abs(float(value))
    except (TypeError, ValueError):
        return 0


@register.filter
def percentage(value, total):
    """
    Returns percentage (value/total * 100) with one decimal place.
    Usage: {{ value|percentage:total }}
    """
    try:
        if not value or not total:
            return 0
        v = Decimal(str(value))
        t = Decimal(str(total))
        if t == 0:
            return 0
        result = (v / t) * 100
        return round(float(result), 1)
    except (TypeError, ValueError, InvalidOperation):
        return 0


@register.filter
def currency(value):
    """
    Formats a number as Indian Rupees with comma separators.
    Usage: {{ value|currency }}
    """
    try:
        if value is None:
            return "₹0.00"
        # Convert to Decimal for precision
        val = Decimal(str(value))
        # Format with 2 decimal places and thousands separators
        formatted = f"{val:,.2f}"
        return f"₹{formatted}"
    except (TypeError, ValueError, InvalidOperation):
        return "₹0.00"


@register.filter
def sum_line_totals(items):
    """
    Sums the 'line_total' field from a list of objects or dicts.
    Usage: {{ items|sum_line_totals }}
    """
    if not items:
        return 0

    total = Decimal('0')
    for item in items:
        try:
            if isinstance(item, dict):
                line_total = item.get('line_total', 0)
            elif hasattr(item, 'line_total'):
                line_total = item.line_total
            elif isinstance(item, (int, float, Decimal)):
                line_total = item
            else:
                continue
            total += Decimal(str(line_total))
        except (TypeError, ValueError, InvalidOperation):
            continue

    return float(total)


@register.filter
def total(items):
    """
    Alias for sum_line_totals - easier to remember.
    Usage: {{ items|total }}
    """
    return sum_line_totals(items)


@register.filter
def floatformat(value, arg=2):
    """
    Formats a number with specified decimal places.
    Usage: {{ value|floatformat:2 }}
    """
    try:
        if value is None:
            return "0.00"
        val = Decimal(str(value))
        places = int(arg)
        formatted = f"{val:.{places}f}"
        return formatted
    except (TypeError, ValueError, InvalidOperation):
        return "0.00"


@register.filter
def positive(value):
    """
    Returns the number if positive, else 0.
    Usage: {{ value|positive }}
    """
    try:
        if value is None:
            return 0
        val = Decimal(str(value))
        return float(val) if val > 0 else 0
    except (TypeError, ValueError, InvalidOperation):
        return 0


@register.filter
def negative(value):
    """
    Returns the number if negative, else 0.
    Usage: {{ value|negative }}
    """
    try:
        if value is None:
            return 0
        val = Decimal(str(value))
        return float(val) if val < 0 else 0
    except (TypeError, ValueError, InvalidOperation):
        return 0


@register.filter
def round_number(value, places=2):
    """
    Rounds a number to specified decimal places.
    Usage: {{ value|round_number:2 }}
    """
    try:
        if value is None:
            return 0
        val = Decimal(str(value))
        return float(round(val, int(places)))
    except (TypeError, ValueError, InvalidOperation):
        return 0
    

@register.filter
def sum_value(items, field):
    """
    Sums the specified field from a list of objects or dicts.
    Usage: {{ items|sum:'line_total' }}
    """
    if not items:
        return 0
    total = Decimal('0')
    for item in items:
        try:
            if isinstance(item, dict):
                val = item.get(field, 0)
            else:
                val = getattr(item, field, 0)
            total += Decimal(str(val))
        except (TypeError, ValueError, InvalidOperation):
            continue
    return float(total)


@register.filter
def number_to_words_inr(value):
    """Convert number to Indian Rupees in words."""
    try:
        amount = int(Decimal(str(value)))
    except (TypeError, ValueError, InvalidOperation):
        return "Zero Rupees Only"

    if amount == 0:
        return "Zero Rupees Only"

    ones = ['', 'One', 'Two', 'Three', 'Four', 'Five', 'Six', 'Seven', 'Eight', 'Nine',
            'Ten', 'Eleven', 'Twelve', 'Thirteen', 'Fourteen', 'Fifteen', 'Sixteen',
            'Seventeen', 'Eighteen', 'Nineteen']
    tens = ['', '', 'Twenty', 'Thirty', 'Forty', 'Fifty', 'Sixty', 'Seventy', 'Eighty', 'Ninety']

    def _two_digit(n):
        if n < 20:
            return ones[n]
        return tens[n // 10] + (' ' + ones[n % 10] if n % 10 else '')

    def _three_digit(n):
        if n >= 100:
            return ones[n // 100] + ' Hundred' + (' ' + _two_digit(n % 100) if n % 100 else '')
        return _two_digit(n)

    # Indian numbering: crore, lakh, thousand, hundred
    crore = amount // 10000000
    amount %= 10000000
    lakh = amount // 100000
    amount %= 100000
    thousand = amount // 1000
    amount %= 1000
    hundred = amount

    parts = []
    if crore:
        parts.append(_three_digit(crore) + ' Crore')
    if lakh:
        parts.append(_three_digit(lakh) + ' Lakh')
    if thousand:
        parts.append(_three_digit(thousand) + ' Thousand')
    if hundred:
        parts.append(_three_digit(hundred))

    return ' '.join(parts) + ' Rupees Only'


@register.filter
def product_image(value):
    """
    Resolve a product image to a URL that works on both storage backends.

    - Cloudinary (production, and local when credentials exist): return the
      stored URL, upgraded to an f_auto/q_auto delivery transform so the
      browser gets an AVIF/WebP at the right width instead of the full file.
    - Local FileSystemStorage (dev without Cloudinary): return the media URL
      when the file exists, else '' so the template shows its placeholder.

    NOTE: MEDIA_ROOT is only defined when local storage is in use, so it must
    never be touched unconditionally — that raised AttributeError in
    production and blanked every product image.
    Usage: {{ product.image|product_image }}
    """
    import os
    from django.conf import settings

    if not value or not getattr(value, 'name', ''):
        return ''

    try:
        url = value.url
    except Exception:
        url = ''

    if not url:
        return ''

    # Cloudinary URLs: insert a delivery transform right after /upload/.
    # f_auto -> best format the browser supports, q_auto -> perceptually
    # tuned quality, c_limit/w_800 -> never send more pixels than we render.
    if 'res.cloudinary.com' in url and '/upload/' in url:
        if '/upload/f_auto' not in url:
            url = url.replace(
                '/upload/',
                '/upload/f_auto,q_auto:good,c_limit,w_800/',
                1,
            )
        return url

    # Local storage: use the real media file when it exists.
    # If it does not, return '' so the template's {% if %} branch shows the
    # placeholder icon. Returning a static path here used to point at
    # static/images/products/<name>, a folder that does not exist — so every
    # missing image rendered as a broken-image icon instead of the fallback.
    media_root = getattr(settings, 'MEDIA_ROOT', None)
    if media_root:
        try:
            if os.path.exists(os.path.join(str(media_root), value.name)):
                return url
        except Exception:
            pass
        return ''

    return url

