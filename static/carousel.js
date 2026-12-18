const carousel = document.querySelector("[data-carousel]");

if (carousel) {

    const slides = Array.from(
        carousel.querySelectorAll(".carousel-slide")
    );

    const dots = Array.from(
        carousel.querySelectorAll(".carousel-dot")
    );

    const prev = carousel.querySelector(".carousel-prev");
    const next = carousel.querySelector(".carousel-next");
    const toggle = carousel.querySelector(".carousel-toggle");

    const reducedMotion = window.matchMedia(
        "(prefers-reduced-motion: reduce)"
    );

    let current = 0;
    let timer = null;
    let autoplay = !reducedMotion.matches;
    let hovered = carousel.matches(":hover");
    let focused = false;


    function showSlide(index) {

        current = (index + slides.length) % slides.length;

        slides.forEach((slide, i) => {

            const active = i === current;

            slide.classList.toggle("active", active);
            slide.setAttribute("aria-hidden", String(!active));

        });

        dots.forEach((dot, i) => {

            dot.classList.toggle("active", i === current);

            if (i === current) {
                dot.setAttribute("aria-current", "true");
            } else {
                dot.removeAttribute("aria-current");
            }

        });

        schedule();

    }


    function schedule() {

        clearTimeout(timer);
        timer = null;

        if (
            autoplay &&
            !hovered &&
            !focused &&
            !document.hidden &&
            slides.length > 1
        ) {

            timer = setTimeout(() => {
                showSlide(current + 1);
            }, 5000);

        }

    }


    function updateToggle() {

        toggle.textContent = autoplay ? "❚❚" : "▶";

        toggle.setAttribute(
            "aria-label",
            autoplay
                ? "Приостановить автопрокрутку"
                : "Включить автопрокрутку"
        );

    }


    prev.addEventListener("click", () => {
        showSlide(current - 1);
    });


    next.addEventListener("click", () => {
        showSlide(current + 1);
    });


    dots.forEach((dot, index) => {

        dot.addEventListener("click", () => {
            showSlide(index);
        });

    });


    toggle.addEventListener("click", () => {

        autoplay = !autoplay;

        updateToggle();
        schedule();

    });


    carousel.addEventListener("mouseenter", () => {

        hovered = true;
        schedule();

    });


    carousel.addEventListener("mouseleave", () => {

        hovered = false;
        schedule();

    });


    carousel.addEventListener("focusin", () => {

        focused = true;
        schedule();

    });


    carousel.addEventListener("focusout", (event) => {

        focused = carousel.contains(event.relatedTarget);
        schedule();

    });


    document.addEventListener("visibilitychange", schedule);


    reducedMotion.addEventListener("change", (event) => {

        if (event.matches) {

            autoplay = false;
            updateToggle();
            schedule();

        }

    });


    carousel.classList.add("is-ready");

    updateToggle();
    showSlide(0);

}