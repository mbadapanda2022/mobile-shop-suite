"""
IC Finder — public tools pane + HTMX endpoints.

The pane itself is rendered by ``tools_detail`` through the registry's
``pane_view`` (``accounting.views.ic_finder.ic_finder``) because this tool,
unlike the calculators, reads a database. The three endpoints below serve the
HTMX swaps inside the pane. Search/ranking lives in ``accounting.ic_catalog``;
this module only translates HTTP <-> catalog and supplies template context.
"""
from __future__ import annotations

from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_GET

from ..ic_catalog import identify, marking_ambiguity, match_pins, parse_constraints
from ..models import IcChip, IcPin

RESULTS_PARTIAL = 'tools/partials/ic_finder/_results.html'
PIN_RESULTS_PARTIAL = 'tools/partials/ic_finder/_pin_results.html'
PINOUT_PARTIAL = 'tools/partials/ic_finder/_pinout.html'
PANE_PARTIAL = 'tools/partials/ic-finder.html'


def _ic_context():
    """Shared context for the pane: quick picks, pin-function vocabulary and
    honest catalog size. Empty catalog is fine — the template says so."""
    return {
        'ic_popular': IcChip.objects.filter(popular=True)
                                     .order_by('part_number')[:8],
        'ic_functions': IcChip.PIN_FUNCTION_CHOICES,
        'ic_default_rows': range(3),
        'ic_chip_count': IcChip.objects.count(),
        'ic_pin_count': IcPin.objects.count(),
        'ic_query': '',
        'ic_hits': [],
        'ic_ambiguous': 0,
        'ic_matches': [],
        'ic_constraints': 0,
    }


def ic_finder(request, tool=None):
    """Registry ``pane_view`` — owns both modes of ``/tools/ic-finder/``.

    HTMX swaps want only the pane; a direct visit/refresh wants the full
    shell with this tool already open.
    """
    context = _ic_context()
    if request.headers.get('HX-Request', '').lower() == 'true':
        return render(request, PANE_PARTIAL, context)

    from .tools import SHELL_TEMPLATE, shell_context

    if tool is None:
        from ..tools_registry import get_tool

        tool = get_tool('ic-finder')
    shell = shell_context(request, tool)
    shell.update(context)
    return render(request, SHELL_TEMPLATE, shell)


@require_GET
def ic_search(request):
    """Job A: what is this chip? (part number or package marking code)."""
    query = (request.GET.get('q') or '').strip()
    hits = identify(query) if query else []
    return render(request, RESULTS_PARTIAL, {
        'ic_query': query,
        'ic_hits': hits,
        'ic_ambiguous': marking_ambiguity(query) if query else 0,
    })


@require_GET
def ic_pin_match(request):
    """Job B: which IC has these pins doing these jobs?"""
    pairs = zip(request.GET.getlist('pin'), request.GET.getlist('function'))
    constraints = parse_constraints(list(pairs))
    return render(request, PIN_RESULTS_PARTIAL, {
        'ic_matches': match_pins(constraints),
        'ic_constraints': len(constraints),
    })


@require_GET
def ic_pinout(request, pk):
    """Full pinout for one chip, optionally highlighting pins a match hit."""
    chip = get_object_or_404(
        IcChip.objects.prefetch_related('pins', 'markings'), pk=pk)
    pins = list(chip.pins.all().order_by('number'))

    matched = set()
    for raw in (request.GET.get('matched') or '').split(','):
        raw = raw.strip()
        if raw.isdigit():
            matched.add(int(raw))

    # DIP-style diagram: left column top->bottom, right column bottom->top.
    half = (len(pins) + 1) // 2
    left, right = pins[:half], list(reversed(pins[half:]))

    return render(request, PINOUT_PARTIAL, {
        'ic_chip': chip,
        'ic_pins': pins,
        'ic_left': left,
        'ic_right': right,
        'ic_matched': matched,
        'ic_copy_text': chip.pinout_text,
    })
