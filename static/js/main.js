(function () {
  var navigation = document.getElementById("main-navigation");
  if (!navigation) return;

  navigation.addEventListener("click", function (event) {
    if (event.target.closest("a") && window.innerWidth < 768 && window.jQuery) {
      window.jQuery(navigation).collapse("hide");
    }
  });
}());
