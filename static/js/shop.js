document.addEventListener('click', function (event) {
    const button = event.target.closest('[data-qty-step]');
    if (!button) return;
    const control = button.closest('.quantity-control');
    const input = control.querySelector('input[type="number"]');
    if (!input) return;
    const step = Number(button.dataset.qtyStep || 0);
    const min = Number(input.min || 0);
    const max = Number(input.max || 99);
    input.value = Math.max(min, Math.min(max, Number(input.value || min) + step));
    input.dispatchEvent(new Event('change', { bubbles: true }));
});

function syncRepairAddress() {
    const serviceMode = document.getElementById('id_service_mode');
    const serviceAddressField = document.getElementById('id_service_address');
    if (!serviceMode || !serviceAddressField) return;
    const group = serviceAddressField.closest('.form-group');
    function sync() {
        const isHome = serviceMode.value === 'home';
        group.hidden = !isHome;
        serviceAddressField.required = isHome;
    }
    serviceMode.addEventListener('change', sync);
    sync();
}

document.addEventListener('cartUpdated', function (event) {
    const count = Number(event.detail?.count || 0);
    document.querySelectorAll('[data-cart-count]').forEach(function (element) {
        element.textContent = String(count);
    });
});

document.addEventListener('DOMContentLoaded', syncRepairAddress);
document.addEventListener('htmx:afterSwap', syncRepairAddress);
