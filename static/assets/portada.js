/* Portada: el menú de ejemplo. «Cambiar» enseña otro plato del mismo tipo. */
(function () {
  document.querySelectorAll(".meal").forEach((meal) => {
    const platos = JSON.parse(meal.dataset.platos);
    const img = meal.querySelector("img");
    const texto = meal.querySelector("p");
    const boton = meal.querySelector("button");
    const carpeta = img.src.replace(/[^/]+$/, "");
    const ruta = (i) => `${carpeta}${platos[i][1]}.webp`;
    const precargar = (i) => { new Image().src = ruta(i % platos.length); };
    let actual = 0;
    boton.hidden = false;
    boton.addEventListener("pointerenter", () => precargar(actual + 1), { once: true });
    boton.addEventListener("click", () => {
      actual = (actual + 1) % platos.length;
      img.src = ruta(actual);
      texto.textContent = platos[actual][0];
      precargar(actual + 1);
      img.classList.remove("cambia");
      void img.offsetWidth; // reinicia la animación
      img.classList.add("cambia");
    });
  });
  // El menú del móvil se cierra al elegir una sección de la misma página.
  document.querySelectorAll(".menu a").forEach((a) => a.addEventListener("click", () => a.closest("details").removeAttribute("open")));
})();
