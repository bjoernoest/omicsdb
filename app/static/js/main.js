/*global $*/
$(document).ready(function () {
    'use strict';
    
    var swiper = new Swiper('.header .swiper-container', {
          spaceBetween: 30,
          effect: 'coverflow',
           autoplay: {
            delay: 4000,
            disableOnInteraction: false,
            },
            loop: true,
            loopFillGroupWithBlank: true,
          pagination: {
            el: '.swiper-pagination',
            clickable: true,
          },
          navigation: {
            nextEl: '.swiper-button-next',
            prevEl: '.swiper-button-prev',
          },
        });
    
        var swiper = new Swiper('.testimonials .swiper-container', {
          slidesPerView: 1,
          spaceBetween: 30,
          slidesPerGroup: 1,
          loop: true,
          loopFillGroupWithBlank: true,
          pagination: {
            el: '.swiper-pagination',
            clickable: true,
          },
            autoplay: {
            delay: 3000,
            disableOnInteraction: false,
            },
        });
    
});