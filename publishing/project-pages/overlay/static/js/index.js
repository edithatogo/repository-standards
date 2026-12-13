window.HELP_IMPROVE_VIDEOJS = false;

$(document).ready(function () {
  const options = {
    slidesToScroll: 1,
    slidesToShow: 1,
    loop: true,
    infinite: true,
    autoplay: true,
    autoplaySpeed: 5000,
  };

  // Initialize all elements with the carousel class.
  bulmaCarousel.attach('.carousel', options);
  bulmaSlider.attach();
});
