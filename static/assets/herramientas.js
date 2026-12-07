/* NutriKado: herramientas de la web (equivalencias y calorías). Sin cookies ni datos guardados. */
(function () {
  const fmt = (n, d = 0) => Number(n).toLocaleString("es-ES", { maximumFractionDigits: d, minimumFractionDigits: d });
  const norm = (t) => String(t).normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().trim();
  const TIPOS = { P: "proteína", C: "hidratos", G: "grasas", PG: "proteína y grasa", PC: "proteína e hidratos", CG: "hidratos y grasa", PCG: "mixto" };
  const cocina = (g) => { const paso = g < 100 ? 5 : 10; return Math.max(paso, Math.round(g / paso) * paso); };
  const esc = (t) => String(t).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

  // ---------- Equivalencias ----------
  document.querySelectorAll('[data-tool="equivalencias"]').forEach((box) => {
    const datos = JSON.parse(box.querySelector('[data-role="datos"]').textContent);
    const porNombre = new Map(datos.map((a) => [norm(a.n), a]));
    const dl = box.querySelector("datalist");
    dl.innerHTML = datos.map((a) => `<option value="${esc(a.n)}"></option>`).join("");
    const $ = (r) => box.querySelector(`[data-role="${r}"]`);
    const buscar = (txt) => porNombre.get(norm(txt)) || datos.find((a) => norm(a.n).startsWith(norm(txt)) && norm(txt).length >= 3);
    const perfil = (a) => { const t = a.p * 4 + a.c * 4 + a.g * 9 || 1; return [a.p * 4 / t, a.c * 4 / t, a.g * 9 / t]; };
    const dist = (x, y) => { const a = perfil(x), b = perfil(y); return Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]); };
    const macros = (a, g) => `${fmt(a.p * g / 100, 1)} g proteína · ${fmt(a.c * g / 100, 1)} g hidratos · ${fmt(a.g * g / 100, 1)} g grasa`;

    function pintar() {
      const g = parseFloat(String($("gramos").value).replace(",", "."));
      const o = buscar($("origen").value);
      const d = $("destino").value.trim() ? buscar($("destino").value) : null;
      const res = $("resultado"), sug = $("sugerencias");
      if (!o || !(g > 0)) {
        res.innerHTML = `<p class="tool-hint">Elige un alimento de la lista y los gramos que tienes.</p>`;
        sug.innerHTML = "";
        return;
      }
      const kcal = o.k * g / 100;
      let html = `<p class="eq-base"><strong>${fmt(g)} g de ${esc(o.n.toLowerCase())}</strong> = ${fmt(kcal)} kcal <small>(${macros(o, g)})</small></p>`;
      if ($("destino").value.trim() && !d) html += `<p class="tool-hint">No encuentro «${esc($("destino").value)}». Elige uno de la lista.</p>`;
      if (d) {
        const gd = g * o.k / d.k;
        html += `<p class="eq-main">Para las mismas calorías: <strong>${fmt(cocina(gd))} g de ${esc(d.n.toLowerCase())}</strong></p>
                 <p class="eq-macros"><small>${macros(d, gd)}${d.t !== o.t ? ` · ojo: es de otro grupo (${TIPOS[d.t]}), así que los macros cambian bastante` : ""}</small></p>`;
      }
      res.innerHTML = html;
      const parecidos = datos.filter((a) => a !== o && a !== d && a.t === o.t).sort((x, y) => dist(o, x) - dist(o, y)).slice(0, 8);
      sug.innerHTML = parecidos.length ? `<p class="eq-sub">Otras opciones del mismo grupo (${TIPOS[o.t]}):</p><ul class="eq-list">${parecidos.map((a) => `<li><button type="button" data-n="${esc(a.n)}">${fmt(cocina(g * o.k / a.k))} g de ${esc(a.n.toLowerCase())}</button></li>`).join("")}</ul>` : "";
    }
    box.addEventListener("click", (e) => {
      const b = e.target.closest("button[data-n]");
      if (b) { $("destino").value = b.dataset.n; pintar(); }
    });
    ["gramos", "origen", "destino"].forEach((r) => $(r).addEventListener("input", pintar));
    const q = new URLSearchParams(location.search);
    if (q.get("de")) $("origen").value = q.get("de");
    if (q.get("a")) $("destino").value = q.get("a");
    if (q.get("g")) $("gramos").value = q.get("g");
    pintar();
  });

  // ---------- Calorías ----------
  document.querySelectorAll('[data-tool="calorias"]').forEach((form) => {
    const out = form.querySelector('[data-role="resultado"]');
    function calcular() {
      const f = new FormData(form);
      const sexo = f.get("sexo"), edad = +f.get("edad"), peso = +String(f.get("peso")).replace(",", "."), altura = +f.get("altura");
      const act = +f.get("actividad"), obj = f.get("objetivo");
      if (!(edad >= 18 && edad <= 90) || !(peso >= 35 && peso <= 250) || !(altura >= 130 && altura <= 220)) {
        out.innerHTML = `<p class="tool-hint">${edad && edad < 18 ? "Esta calculadora es solo para adultos. En menores, las necesidades las debe valorar un pediatra o un dietista-nutricionista." : "Revisa los datos: edad de 18 a 90 años, peso de 35 a 250 kg y altura de 130 a 220 cm."}</p>`;
        return;
      }
      const basal = 10 * peso + 6.25 * altura - 5 * edad + (sexo === "h" ? 5 : -161);
      const mant = basal * act;
      let objetivo = mant, nota = "";
      if (obj === "perder") {
        const deficit = Math.min(500, mant * 0.2);
        const suelo = Math.max(basal, sexo === "h" ? 1500 : 1200);
        objetivo = Math.max(mant - deficit, suelo);
        nota = objetivo > mant - deficit + 1
          ? "Hemos dejado el objetivo en un mínimo prudente: bajar más no compensa y cuesta mucho mantenerlo."
          : `Es un déficit de unas ${fmt(mant - objetivo)} kcal al día: suficiente para perder grasa poco a poco sin pasar hambre.`;
      } else if (obj === "ganar") {
        objetivo = mant * 1.1;
        nota = "Un superávit pequeño (alrededor de un 10 %) junto con entrenamiento de fuerza, para ganar músculo sin acumular mucha grasa.";
      }
      const prot = [peso * 1.2, peso * 1.6];
      out.innerHTML = `
        <div class="kcal-cards">
          <div><span>Metabolismo basal</span><strong>${fmt(basal)} kcal</strong></div>
          <div><span>Para mantener tu peso</span><strong>${fmt(mant)} kcal</strong></div>
          <div class="kcal-main"><span>${obj === "perder" ? "Para perder grasa" : obj === "ganar" ? "Para ganar músculo" : "Tu objetivo"}</span><strong>${fmt(Math.round(objetivo / 10) * 10)} kcal/día</strong></div>
        </div>
        ${nota ? `<p>${nota}</p>` : ""}
        <p>Proteína orientativa: entre <strong>${fmt(prot[0])} y ${fmt(prot[1])} g al día</strong> (1,2–1,6 g por kg), repartida en las comidas.</p>`;
    }
    form.addEventListener("input", calcular);
    form.addEventListener("submit", (e) => { e.preventDefault(); calcular(); });
    calcular();
  });
})();
