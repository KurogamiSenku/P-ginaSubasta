(function () {
  var navigation = document.getElementById("main-navigation");

  if (navigation) {
    navigation.addEventListener("click", function (event) {
      if (event.target.closest("a") && window.innerWidth < 768 && window.jQuery) {
        window.jQuery(navigation).collapse("hide");
      }
    });
  }

  Array.prototype.forEach.call(
    document.querySelectorAll("[data-password-toggle]"),
    function (toggle) {
      var input = document.getElementById(toggle.getAttribute("aria-controls"));
      var icon = toggle.querySelector(".glyphicon");
      if (!input || !icon) return;

      toggle.hidden = false;
      toggle.addEventListener("click", function () {
        var showPassword = input.type === "password";
        input.type = showPassword ? "text" : "password";
        toggle.setAttribute(
          "aria-label",
          showPassword ? "Ocultar contraseña" : "Mostrar contraseña"
        );
        toggle.setAttribute("aria-pressed", String(showPassword));
        icon.classList.toggle("glyphicon-eye-open", !showPassword);
        icon.classList.toggle("glyphicon-eye-close", showPassword);
      });
    }
  );

  Array.prototype.forEach.call(
    document.querySelectorAll("[data-gallery-image]"),
    function (thumb) {
      thumb.addEventListener("click", function () {
        var photo = document.querySelector(".auction-photo img");
        if (photo) photo.src = thumb.getAttribute("data-gallery-image");
      });
    }
  );
}());
