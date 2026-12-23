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

    const headerTranslations = {
        es: {
            help: "¿Necesita ayuda?", home: "Página de inicio", finder: "Buscador de autos",
            auctions: "Subastas", how_to_buy: "Cómo comprar", sell: "Vender mi auto",
            cars: "Carros", trucks: "Tracto camiones", rvs: "Casas rodantes / RV",
            motorcycles: "Motos", boats: "Barcos",
            hero_title: "Subastas de Carros en Línea", hero_live: "Ver subastas",
            hero_copy: "Explora vehículos usados, reparables y de salvamento, y haz tu oferta en línea antes del cierre de cada subasta.",
            hero_how: "Cómo funciona", hero_search: "Buscador de autos de subasta",
            advanced_search: "Búsqueda avanzada",
            search_placeholder: "Buscar vehículos por marca, modelo, VIN, lote"
        },
        en: {
            help: "Need help?", home: "Home", finder: "Search vehicles",
            auctions: "Auctions", how_to_buy: "How to buy", sell: "Sell my car",
            cars: "Cars", trucks: "Trucks", rvs: "RVs",
            motorcycles: "Motorcycles", boats: "Boats",
            hero_title: "Online Car Auctions", hero_live: "View auctions",
            hero_copy: "Explore used, repairable and salvage vehicles, and place your bid online before each auction closes.",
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

    const galleryPhoto = document.querySelector("[data-gallery-photo]");
    const lightbox = document.querySelector("[data-lightbox]");

    if (galleryPhoto && lightbox) {
        const lightboxPhoto = lightbox.querySelector("[data-lightbox-photo]");
        const stage = lightbox.querySelector("[data-lightbox-stage]");
        const thumbs = Array.from(document.querySelectorAll("[data-gallery-image]"));
        const photos = Array.from(new Set(thumbs.map(thumb => thumb.dataset.galleryImage)));
        const zoomLevels = [1, 1.75, 2.5, 4];
        let current = 0;
        let zoom = 0;

        const showPhoto = index => {
            if (photos.length < 2) return;
            current = (index + photos.length) % photos.length;
            galleryPhoto.src = photos[current];
            lightboxPhoto.src = photos[current];
            thumbs.forEach(thumb => {
                thumb.classList.toggle("active", thumb.dataset.galleryImage === photos[current]);
            });
            document.querySelectorAll("[data-gallery-position]").forEach(label => {
                label.textContent = (current + 1) + " / " + photos.length;
            });
            setZoom(0);
        };

        // El zoom agranda la imagen dentro de un contenedor con desplazamiento,
        // y conserva bajo el cursor el punto que se está mirando.
        const setZoom = (level, clientX, clientY) => {
            const before = lightboxPhoto.getBoundingClientRect();
            const area = stage.getBoundingClientRect();
            const pointX = clientX === undefined ? area.left + area.width / 2 : clientX;
            const pointY = clientY === undefined ? area.top + area.height / 2 : clientY;
            const ratioX = before.width ? (pointX - before.left) / before.width : .5;
            const ratioY = before.height ? (pointY - before.top) / before.height : .5;
            zoom = Math.max(0, Math.min(level, zoomLevels.length - 1));
            stage.classList.toggle("zoomed", zoom > 0);
            const fit = Math.min(
                stage.clientWidth / (lightboxPhoto.naturalWidth || 1),
                stage.clientHeight / (lightboxPhoto.naturalHeight || 1)
            );
            lightboxPhoto.style.width = zoom
                ? lightboxPhoto.naturalWidth * fit * zoomLevels[zoom] + "px"
                : "";
            if (zoom) {
                const after = lightboxPhoto.getBoundingClientRect();
                stage.scrollLeft += after.left + after.width * ratioX - pointX;
                stage.scrollTop += after.top + after.height * ratioY - pointY;
            }
            lightbox.querySelector('[data-lightbox-zoom="-1"]').disabled = zoom === 0;
            lightbox.querySelector('[data-lightbox-zoom="1"]').disabled = zoom === zoomLevels.length - 1;
        };

        thumbs.forEach(thumb => {
            const show = () => showPhoto(photos.indexOf(thumb.dataset.galleryImage));
            thumb.addEventListener("click", show);
            if (!lightbox.contains(thumb)) thumb.addEventListener("mouseenter", show);
        });
        document.querySelectorAll("[data-gallery-step]").forEach(button => {
            button.addEventListener("click", () => showPhoto(current + Number(button.dataset.galleryStep)));
        });
        document.querySelector("[data-lightbox-open]").addEventListener("click", () => {
            lightbox.showModal();
            document.body.classList.add("lightbox-open");
            setZoom(0);
        });
        lightbox.addEventListener("close", () => document.body.classList.remove("lightbox-open"));
        lightbox.querySelector("[data-lightbox-close]").addEventListener("click", () => lightbox.close());
        lightbox.querySelectorAll("[data-lightbox-zoom]").forEach(button => {
            button.addEventListener("click", () => setZoom(zoom + Number(button.dataset.lightboxZoom)));
        });
        lightbox.addEventListener("keydown", event => {
            if (event.key === "ArrowLeft") showPhoto(current - 1);
            if (event.key === "ArrowRight") showPhoto(current + 1);
            if (event.key === "+") setZoom(zoom + 1);
            if (event.key === "-") setZoom(zoom - 1);
        });
        stage.addEventListener("wheel", event => {
            event.preventDefault();
            setZoom(zoom + (event.deltaY < 0 ? 1 : -1), event.clientX, event.clientY);
        }, { passive: false });

        // Arrastrar mueve la foto ampliada; sin zoom, deslizar cambia de foto.
        let drag = null;
        stage.addEventListener("pointerdown", event => {
            if (event.button !== 0) return;
            drag = { x: event.clientX, y: event.clientY, left: stage.scrollLeft, top: stage.scrollTop, moved: false };
            stage.setPointerCapture(event.pointerId);
        });
        stage.addEventListener("pointermove", event => {
            if (!drag) return;
            const x = event.clientX - drag.x;
            const y = event.clientY - drag.y;
            if (Math.abs(x) + Math.abs(y) > 8) drag.moved = true;
            if (zoom) {
                stage.scrollLeft = drag.left - x;
                stage.scrollTop = drag.top - y;
            }
        });
        stage.addEventListener("pointerup", event => {
            if (!drag) return;
            const x = event.clientX - drag.x;
            if (!drag.moved) setZoom(zoom ? 0 : 2, event.clientX, event.clientY);
            else if (!zoom && Math.abs(x) > 50) showPhoto(current + (x < 0 ? 1 : -1));
            drag = null;
        });
        stage.addEventListener("pointercancel", () => { drag = null; });
    }

    // Una foto que ya no existe se reemplaza por un aviso, no por un ícono roto.
    document.querySelectorAll(".vehicle-photo, .photo-stage img, .photo-thumb img, .auction-photo img").forEach(image => {
        const markMissing = () => image.parentElement.classList.add("photo-missing");
        if (image.complete && !image.naturalWidth && image.loading !== "lazy") markMissing();
        image.addEventListener("error", markMissing);
        image.addEventListener("load", () => image.parentElement.classList.remove("photo-missing"));
    });

    // ==========================================
    // 5. ESTADO ACTIVO DE LA NAVEGACIÓN
    // ==========================================

    document.querySelectorAll(".main-navigation > a").forEach(link => {

        const currentPath = window.location.pathname;

        const linkPath = new URL(link.href, window.location.origin).pathname;

        link.classList.toggle("active", currentPath === linkPath);
    });

    // ==========================================
    // 6. CIERRE DE SUBASTAS
    // ==========================================

    document.querySelectorAll("[data-local-time]").forEach(element => {
        element.textContent = new Date(element.dateTime).toLocaleString(document.documentElement.lang, {
            dateStyle: "medium", timeStyle: "short"
        });
    });

    const countdowns = document.querySelectorAll("[data-countdown]");

    function updateCountdowns() {
        countdowns.forEach(element => {
            const seconds = Math.floor((new Date(element.dataset.countdown) - Date.now()) / 1000);
            element.classList.toggle("ending", seconds < 3600);
            if (seconds <= 0) {
                element.textContent = "Subasta cerrada";
                return;
            }
            const days = Math.floor(seconds / 86400);
            const time = [Math.floor(seconds / 3600) % 24, Math.floor(seconds / 60) % 60, seconds % 60]
                .map(value => String(value).padStart(2, "0")).join(":");
            element.textContent = "Cierra en " + (days ? days + " d " : "") + time;
        });
    }

    if (countdowns.length) {
        updateCountdowns();
        window.setInterval(updateCountdowns, 1000);
    }

})();
