/* static/js/landing-public.js — public portal behaviors */
(function () {
    "use strict";

    // Sticky navbar shadow after scroll
    var navbar = document.querySelector(".public-navbar");
    if (navbar) {
        var onScroll = function () {
            navbar.classList.toggle("is-scrolled", window.scrollY > 10);
        };
        window.addEventListener("scroll", onScroll, { passive: true });
        onScroll();
    }

    // Scroll-reveal sections (progressive enhancement)
    var revealEls = document.querySelectorAll(".reveal");
    if (!revealEls.length) return;

    if (!("IntersectionObserver" in window)) return;
    var prefersReduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (prefersReduced) return;
    document.documentElement.classList.add("reveal-ready");
    var io = new IntersectionObserver(
        function (entries) {
            entries.forEach(function (entry) {
                if (entry.isIntersecting) {
                    entry.target.classList.add("revealed");
                    io.unobserve(entry.target);
                }
            });
        },
        // Reveal a bit BEFORE the element reaches the viewport (30% of the
        // viewport height below the fold) and at the first visible pixel.
        // The old 12%-visible threshold kept large sections fully transparent
        // until the user had scrolled well into them, so the page looked
        // blank/white while scrolling.
        { threshold: 0, rootMargin: "0px 0px 30% 0px" }
    );
    revealEls.forEach(function (el) { io.observe(el); });

    // Safety net: never leave content invisible. Any block the observer has
    // not reached within 4s (very fast scrolling, unusual zoom levels) is
    // revealed immediately.
    window.setTimeout(function () {
        document.querySelectorAll(".reveal:not(.revealed)").forEach(function (el) {
            el.classList.add("revealed");
        });
    }, 4000);
})();

/* ---- Services slider: auto-slide, pause on hover, manual controls ---- */
(function () {
    function init() {
        var slider = document.querySelector("[data-service-slider]");
        if (!slider) return;
        var track = slider.querySelector(".service-slider-track");
        var slides = slider.querySelectorAll(".service-slider-slide");
        if (!track || slides.length === 0) return;

        var dots = slider.querySelectorAll("[data-slider-dot]");
        var prevBtn = slider.querySelector("[data-slider-prev]");
        var nextBtn = slider.querySelector("[data-slider-next]");
        if (!dots.length) return;

        var AUTO_MS = 3500;
        var index = 0;
        var timer = null;
        var paused = false;

        function perView() {
            var w = window.innerWidth;
            if (w >= 1200) return 3;
            if (w >= 768) return 2;
            return 1;
        }
        function maxIndex() {
            return Math.max(0, slides.length - perView());
        }
        function render() {
            var pv = perView();
            var step = 100 / pv;
            track.style.transform = "translateX(" + (-index * step) + "%)";
            for (var i = 0; i < dots.length; i++) {
                dots[i].classList.toggle("is-active", i === index);
            }
        }
        function clamp() {
            if (index > maxIndex()) index = maxIndex();
            if (index < 0) index = 0;
        }
        function go(n) {
            index = n;
            clamp();
            render();
        }
        function next() {
            go(index >= maxIndex() ? 0 : index + 1);
        }
        function prev() {
            go(index <= 0 ? maxIndex() : index - 1);
        }

        function startAuto() {
            stopAuto();
            if (slides.length <= perView()) return;
            timer = window.setInterval(function () {
                if (!paused) next();
            }, AUTO_MS);
        }
        function stopAuto() {
            if (timer) { window.clearInterval(timer); timer = null; }
        }

        // Pause while hovering (mouse or touch hold), resume on leave
        slider.addEventListener("mouseenter", function () { paused = true; });
        slider.addEventListener("mouseleave", function () { paused = false; });
        slider.addEventListener("touchstart", function () { paused = true; }, { passive: true });
        slider.addEventListener("touchend", function () { paused = false; }, { passive: true });

        // Manual controls
        if (prevBtn) prevBtn.addEventListener("click", function () { prev(); startAuto(); });
        if (nextBtn) nextBtn.addEventListener("click", function () { next(); startAuto(); });
        for (var d = 0; d < dots.length; d++) {
            (function (i) {
                dots[i].addEventListener("click", function () { go(i); startAuto(); });
            })(d);
        }

        // Keyboard: left/right arrows when the slider area has focus
        slider.setAttribute("tabindex", "-1");
        slider.addEventListener("keydown", function (e) {
            if (e.key === "ArrowLeft") { prev(); startAuto(); }
            if (e.key === "ArrowRight") { next(); startAuto(); }
        });

        // Basic swipe support on touch devices
        var touchX = null;
        slider.addEventListener("touchstart", function (e) {
            touchX = e.touches[0].clientX;
        }, { passive: true });
        slider.addEventListener("touchend", function (e) {
            if (touchX === null) return;
            var dx = e.changedTouches[0].clientX - touchX;
            if (Math.abs(dx) > 45) { dx < 0 ? next() : prev(); startAuto(); }
            touchX = null;
        }, { passive: true });

        var resizeRaf = null;
        window.addEventListener("resize", function () {
            if (resizeRaf) window.cancelAnimationFrame(resizeRaf);
            resizeRaf = window.requestAnimationFrame(function () { clamp(); render(); });
        });

        render();
        startAuto();
    }
    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", init);
    } else {
        init();
    }
})();

/* ---- Track Repair widget: digit-only mobile + double-submit guard ---- */
(function () {
    function init() {
        var form = document.getElementById("repairTrackForm");
        if (!form) return;
        var phone = document.getElementById("trackPhone");
        if (phone) {
            phone.addEventListener("input", function () {
                this.value = this.value.replace(/\D/g, "").slice(0, 10);
            });
        }
        form.addEventListener("submit", function () {
            var btn = document.getElementById("trackSubmitBtn");
            if (btn) setTimeout(function () { btn.disabled = true; }, 0);
        });
    }
    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", init);
    } else {
        init();
    }
})();
