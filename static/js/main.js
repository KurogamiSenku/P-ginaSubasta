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

        document.querySelectorAll(".nav-dropdown").forEach(dropdown => {
            let closeTimer = null;
            dropdown.addEventListener("mouseenter", () => {
                if (closeTimer) window.clearTimeout(closeTimer);
            });
            dropdown.addEventListener("mouseleave", () => {
                closeTimer = window.setTimeout(() => {
                    if (!dropdown.matches(":hover")) closeDropdowns();
                }, 320);
            });
        });

        document.querySelectorAll(".finder-mega-flyout-brand").forEach(flyout => {
            flyout.addEventListener("mouseenter", () => flyout.classList.add("open"));
            flyout.addEventListener("mouseleave", () => flyout.classList.remove("open"));
        });

        document.querySelectorAll(".finder-category").forEach(category => {
            const showPanel = () => {
                document.querySelectorAll(".finder-category").forEach(item => item.classList.remove("active"));
                document.querySelectorAll(".finder-mega-panel").forEach(panel => panel.classList.remove("active"));
                category.classList.add("active");
                const panel = document.querySelector(
                    '[data-finder-panel-content="' + category.dataset.finderPanel + '"]'
                );
                if (panel) panel.classList.add("active");
            };
            category.addEventListener("mouseenter", showPanel);
            category.addEventListener("focus", showPanel);
            category.addEventListener("click", event => {
                if (window.innerWidth < 768) {
                    event.preventDefault();
                    showPanel();
                }
            });
        });
    });

    const headerTranslations = {
        es: {
            help: "¿Necesita ayuda?", home: "Página de inicio", finder: "Buscador de autos",
            auctions: "Subastas", how_to_buy: "Cómo comprar", sell: "Vender mi auto",
            cars: "Carros", trucks: "Tracto camiones", rvs: "Casas rodantes / RV",
            motorcycles: "Motos", boats: "Barcos",
            hero_title: "Subastas de Carros en Línea", hero_live: "Subastas en vivo",
            hero_copy: "Más de 300,000 autos reparables, destrozados y de salvamento a la venta. Más de 150 subastas semanales en vivo abiertas al público.",
            hero_how: "Cómo funciona", hero_search: "Buscador de autos de subasta",
            advanced_search: "Búsqueda avanzada",
            search_placeholder: "Buscar vehículos por marca, modelo, VIN, lote"
        },
        en: {
            help: "Need help?", home: "Home", finder: "Search vehicles",
            auctions: "Auctions", how_to_buy: "How to buy", sell: "Sell my car",
            cars: "Cars", trucks: "Trucks", rvs: "RVs",
            motorcycles: "Motorcycles", boats: "Boats",
            hero_title: "Online Car Auctions", hero_live: "Live auctions",
            hero_copy: "Explore repairable, damaged and salvage vehicles for sale, with live online auctions open to the public every week.",
            hero_how: "How it works", hero_search: "Find auction cars",
            advanced_search: "Advanced search",
            search_placeholder: "Search by make, model, VIN or lot number"
        }
    };

    function setHeaderLanguage(language) {
        const translations = headerTranslations[language] || headerTranslations.es;
        document.documentElement.lang = language;
        document.querySelectorAll("[data-i18n]").forEach(element => {
            const translated = translations[element.dataset.i18n];
            if (translated) element.textContent = translated;
        });
        const searchInput = document.getElementById("header-search-input");
        if (searchInput) searchInput.placeholder = translations.search_placeholder;
        document.querySelectorAll("[data-language-label]").forEach(label => {
            label.textContent = language === "en" ? "English" : "Español";
        });
        document.querySelectorAll("[data-language-flag]").forEach(flag => {
            flag.textContent = language === "en" ? "🇺🇸" : "🇪🇸";
        });
        localStorage.setItem("abb-language", language);
    }

    document.querySelectorAll("[data-language]").forEach(option => {
        option.addEventListener("click", () => {
            setHeaderLanguage(option.dataset.language);
            closeDropdowns();
        });
    });
    setHeaderLanguage(localStorage.getItem("abb-language") || "es");

    const countryField = document.getElementById("location-country");
    const postalField = document.getElementById("location-postal");
    const locationLabel = document.querySelector("[data-location-label]");
    const savedLocation = JSON.parse(localStorage.getItem("abb-location") || "null");
    if (savedLocation && countryField && postalField && locationLabel) {
        countryField.value = savedLocation.country;
        postalField.value = savedLocation.postal || "";
        locationLabel.textContent = savedLocation.country;
    }
    const saveLocationButton = document.querySelector("[data-location-save]");
    if (saveLocationButton && countryField && postalField && locationLabel) {
        saveLocationButton.addEventListener("click", () => {
            const location = { country: countryField.value, postal: postalField.value.trim() };
            localStorage.setItem("abb-location", JSON.stringify(location));
            locationLabel.textContent = location.country;
            closeDropdowns();
        });
    }

    const headerDrawer = document.getElementById("header-drawer");
    const drawerBackdrop = document.querySelector("[data-header-drawer-backdrop]");
    const drawerToggle = document.querySelector("[data-header-drawer]");
    const drawerClose = document.querySelector("[data-header-drawer-close]");

    function setHeaderDrawer(open) {
        if (!headerDrawer) return;
        headerDrawer.classList.toggle("open", open);
        if (drawerBackdrop) drawerBackdrop.classList.toggle("open", open);
        headerDrawer.setAttribute("aria-hidden", String(!open));
        if (drawerToggle) drawerToggle.setAttribute("aria-expanded", String(open));
        document.body.classList.toggle("drawer-open", open);
    }

    if (drawerToggle) drawerToggle.addEventListener("click", () => setHeaderDrawer(!headerDrawer.classList.contains("open")));
    if (drawerClose) drawerClose.addEventListener("click", () => setHeaderDrawer(false));
    if (drawerBackdrop) drawerBackdrop.addEventListener("click", () => setHeaderDrawer(false));

    const backToTop = document.querySelector("[data-back-to-top]");
    function updateBackToTop() {
        if (!backToTop) return;
        backToTop.classList.toggle("visible", window.scrollY > 500);
    }
    if (backToTop) {
        backToTop.addEventListener("click", () => {
            window.scrollTo({ top: 0, behavior: "smooth" });
        });
        window.addEventListener("scroll", updateBackToTop, { passive: true });
        updateBackToTop();
    }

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
