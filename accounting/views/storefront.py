# accounting/views/storefront.py
"""
Public storefront: product catalogue for visitors.

- /products/           category-filtered grid with stock badges
- /products/<id>/      product detail + enquiry form
- HTMX partials: search box, category chips, sort, pagination, enquiry form
Enquiries become ProductEnquiry rows AND ContactMessage rows so staff see
them in Messages immediately.
"""

import logging
from decimal import Decimal

from django.core.paginator import Paginator
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import render, get_object_or_404, redirect
from django.urls import reverse

from ..models import Product, ProductCategory, ProductEnquiry, ContactMessage

logger = logging.getLogger(__name__)

PAGE_SIZE = 12
SORT_CHOICES = {
    'new': ('-created_at', 'Newest'),
    'price_asc': ('selling_price', 'Price: Low to High'),
    'price_desc': ('-selling_price', 'Price: High to Low'),
    'name': ('name', 'Name A–Z'),
}


def _product_qs(request):
    """Active, non-service products, optionally filtered/sorted by GET params."""
    qs = Product.objects.filter(is_active=True, is_service=False)
    category_id = request.GET.get('category', '')
    if category_id:
        qs = qs.filter(category_id=category_id)
    q = request.GET.get('q', '').strip()
    if q:
        qs = qs.filter(
            Q(name__icontains=q) | Q(hsn_code__icontains=q) |
            Q(category__name__icontains=q)
        )
    stock_filter = request.GET.get('stock', '')
    if stock_filter == 'in':
        qs = qs.filter(current_stock__gt=0)
    elif stock_filter == 'out':
        qs = qs.filter(current_stock__lte=0)
    order = SORT_CHOICES.get(request.GET.get('sort', 'new'), ('-created_at',))[0]
    return qs.order_by(order)


def _storefront_context(request):
    return {
        'categories': ProductCategory.objects.filter(is_deleted=False),
        'sort_choices': SORT_CHOICES,
        'active_sort': request.GET.get('sort', 'new'),
        'active_category': request.GET.get('category', ''),
        'active_stock': request.GET.get('stock', ''),
        'query': request.GET.get('q', '').strip(),
    }


def product_list(request):
    qs = _product_qs(request)
    paginator = Paginator(qs, PAGE_SIZE)
    page = paginator.get_page(request.GET.get('page'))
    context = _storefront_context(request)
    context.update({
        'page_obj': page,
        'products': page.object_list,
        'is_htmx': request.headers.get('hx-request') == 'true',
    })
    template = 'storefront/partials/_product_results.html' if context['is_htmx'] \
        else 'storefront/product_list.html'
    return render(request, template, context)


def product_detail(request, pk):
    product = get_object_or_404(
        Product.objects.select_related('category'),
        pk=pk, is_active=True, is_deleted=False,
    )
    related = (
        Product.objects.filter(
            is_active=True, is_deleted=False, is_service=False,
            category=product.category,
        ).exclude(pk=product.pk)[:6]
    ) if product.category_id else Product.objects.none()
    context = {
        'product': product,
        'related': related,
        'in_stock': product.current_stock > 0,
    }
    return render(request, 'storefront/product_detail.html', context)


def product_enquiry_form(request, pk):
    """GET: empty enquiry form (rendered inside the modal)."""
    product = get_object_or_404(Product, pk=pk, is_active=True, is_deleted=False)
    return render(request, 'storefront/partials/_enquiry_form.html',
                  {'product': product, 'errors': {}})


def product_enquiry(request, pk):
    """HTMX POST: create an enquiry for one product."""
    product = get_object_or_404(Product, pk=pk, is_active=True, is_deleted=False)
    if request.method != 'POST':
        return render(request, 'storefront/partials/_enquiry_form.html',
                      {'product': product, 'errors': {}})
    name = request.POST.get('name', '').strip()[:200]
    phone = request.POST.get('phone', '').strip()[:20]
    message = request.POST.get('message', '').strip()[:1000]
    errors = {}
    if len(name) < 2:
        errors['name'] = 'Please enter your name.'
    digits = ''.join(c for c in phone if c.isdigit())
    if len(digits) < 10:
        errors['phone'] = 'Enter a valid phone number.'
    if errors:
        return render(request, 'storefront/partials/_enquiry_form.html', {
            'product': product, 'errors': errors,
            'name': name, 'phone': phone, 'message': message,
        })
    ProductEnquiry.objects.create(
        product=product, name=name, phone=digits, message=message,
    )
    ContactMessage.objects.create(
        name=name,
        email='',
        phone=digits,
        subject=f"Product enquiry: {product.name}",
        message=(f"{name} ({digits}) asked about {product.name}."
                 + (f"\n{message}" if message else '')),
    )
    logger.info("Storefront enquiry | product=%s | phone=%s", product.pk, digits)
    return render(request, 'storefront/partials/_enquiry_success.html',
                  {'product': product, 'name': name})