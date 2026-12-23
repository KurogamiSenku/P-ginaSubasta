(function () {
    "use strict";

    // ==========================================
    // 1. NAVEGACIÓN PRINCIPAL
    // ==========================================

    const navigation = document.getElementById("main-navigation");
    const dropdownToggles = document.querySelectorAll(".nav-dropdown-toggle");

    function closeDropdowns(except = null) {
        document.querySelectorAll(".nav-dropdown").forEach(dropdown => {

            if (dropdown === except) return;

            dropdown.classList.remove("open");

            const toggle = dropdown.querySelector(".nav-dropdown-toggle");

            if (toggle) {
                toggle.setAttribute("aria-expanded", "false");
            }
        });
    }

    dropdownToggles.forEach(toggle => {

        toggle.addEventListener("click", function (event) {
            event.preventDefault();
            event.stopPropagation();

            const dropdown = toggle.closest(".nav-dropdown");

            if (!dropdown) return;

            const wasOpen = dropdown.classList.contains("open");

            closeDropdowns();

            dropdown.classList.toggle("open", !wasOpen);

            toggle.setAttribute(
                "aria-expanded",
                String(!wasOpen)
            );
        });
    });

    // Cerrar menús al hacer clic fuera
    document.addEventListener("click", function (event) {

        if (!event.target.closest(".nav-dropdown")) {
            closeDropdowns();
        }
    });

    // Cerrar menús con Escape
    document.addEventListener("keydown", function (event) {

        if (event.key === "Escape") {
            closeDropdowns();
        }
    });

    // ==========================================
    // 2. NAVEGACIÓN RESPONSIVE
    // ==========================================

    if (navigation) {

        navigation.addEventListener("click", function (event) {

            const link = event.target.closest("a");

            if (!link) return;

            if (window.innerWidth < 992 && window.jQuery) {

                window.jQuery(navigation).collapse("hide");

                closeDropdowns();
            }
        });
    }

    // ==========================================
    // 3. MOSTRAR Y OCULTAR CONTRASEÑAS
    // ==========================================

    document.querySelectorAll("[data-password-toggle]").forEach(toggle => {

        const inputId = toggle.getAttribute("aria-controls");
        const input = document.getElementById(inputId);
        const icon = toggle.querySelector(".glyphicon");

        if (!input || !icon) return;

        toggle.hidden = false;

        toggle.addEventListener("click", function () {

            const showPassword = input.type === "password";

            input.type = showPassword ? "text" : "password";

            toggle.setAttribute(
                "aria-label",
                showPassword ? "Ocultar contraseña" : "Mostrar contraseña"
            );

            toggle.setAttribute("aria-pressed", String(showPassword));

            icon.classList.toggle("glyphicon-eye-open", !showPassword);
            icon.classList.toggle("glyphicon-eye-close", showPassword);
        });
    });

    // ==========================================
    // 4. GALERÍA DE VEHÍCULOS
    // ==========================================

    document.querySelectorAll("[data-gallery-image]").forEach(thumb => {

        thumb.addEventListener("click", function () {

            const photo = document.querySelector(".auction-photo img");

            if (!photo) return;

            const imageUrl = thumb.getAttribute("data-gallery-image");

            if (!imageUrl) return;

            photo.src = imageUrl;
        });

        // Galerías dentro de las tarjetas de próximas subastas
        document.querySelectorAll("[data-auction-gallery-image]").forEach(thumb => {
            thumb.addEventListener("click", function (event) {
                event.preventDefault();
                event.stopPropagation();

                const card = thumb.closest(".auction-card");
                const photo = card ? card.querySelector("[data-auction-main-photo], .auction-vehicle-photo") : null;
                const imageUrl = thumb.getAttribute("data-auction-gallery-image");

                if (!photo || !imageUrl) return;

                photo.hidden = false;
                photo.src = imageUrl;
                card.querySelectorAll(".auction-card-thumb").forEach(button => {
                    button.classList.toggle("active", button === thumb);
                });
            });
        });
    });

    // ==========================================
    // 5. ESTADO ACTIVO DE LA NAVEGACIÓN
    // ==========================================

    document.querySelectorAll(".main-navigation > a").forEach(link => {

        const currentPath = window.location.pathname;

        const linkPath = new URL(link.href, window.location.origin).pathname;

        link.classList.toggle("active", currentPath === linkPath);
    });

})();
