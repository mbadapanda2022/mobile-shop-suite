from django.http import Http404
from django.shortcuts import render
from .models import IcChip, IcPin
from .models import FeatureFlag

def ic_search(request):
    """IC Search - find chips by part number or marking code"""
    query = request.GET.get('q', '').strip()
    
    if not query:
        return render(request, 'tools/ic_finder/ic_search.html', {
            'chips': [],
            'query': query,
            'found': False,
        })
    
    # Search in part numbers and pin functions
    chips = IcChip.objects.filter(part_number__icontains=query)
    # Also search pin functions
    if query:
        pins = IcPin.objects.filter(function__icontains=query)
        chips = chips.union(pins)
    
    return render(request, 'tools/ic_finder/ic_search.html', {
        'chips': chips.distinct(),
        'query': query,
        'found': len(chips) > 0,
    })

def ic_pin_match(request):
    """Pin Match - match pin functions to find IC"""
    query = request.GET.get('q', '').strip()
    pins = IcPin.objects.filter(function__icontains=query)
    return render(request, 'tools/ic_finder/ic_pin_match.html', {
        'pins': pins,
        'query': query,
        'found': len(pins) > 0,
    })

def ic_pinout(request, pk):
    """IC Pinout - show the pinout diagram for a chip"""
    try:
        chip = IcChip.objects.get(pk=pk)
    except IcChip.DoesNotExist:
        raise Http404("IC not found")
    
    # Group pins by function for better display
    pin_groups = {}
    for pin in IcPin.objects.filter(chip=chip).order_by('number'):
        func = pin.function
        if func not in pin_groups:
            pin_groups[func] = []
        pin_groups[func].append(pin)
    
    return render(request, 'tools/ic_finder/ic_pinout.html', {
        'chip': chip,
        'pin_groups': pin_groups,
    })