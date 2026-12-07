/* NutriKado web: botones de tienda y enlaces de influencers.
 *
 * CONFIGURACIÓN (rellenar una vez):
 *  - APP_STORE_ID: el número de tu app en el App Store (App Store Connect → Información de la app → "ID de Apple").
 *  - APPLE_PROVIDER_TOKEN: el número "pt=" que da App Store Connect al crear tu primer enlace de campaña
 *    (Analytics → Adquisición → Campañas). Sin él, el enlace funciona pero Apple no cuenta la campaña.
 *  - PLAY_PACKAGE: el identificador de la app en Google Play.
 *
 * ENLACES PARA INFLUENCERS:
 *  - nutrikado.com/ana            (lo gestiona 404.html y redirige aquí con ?c=ana)
 *  - nutrikado.com/?c=ana         (equivalente)
 *  En móvil se abre la tienda directamente con la etiqueta "ana".
 */
const NK_WEB = {
  APP_STORE_ID: "6788504949",
  APPLE_PROVIDER_TOKEN: "129128602",
  PLAY_PACKAGE: "com.nutrikado.app",
  // Estadísticas anónimas (mismo proyecto de PostHog que la app). Sin cookies ni datos guardados en el móvil.
  POSTHOG_TOKEN: "phc_vyDNUpYNwqujPMi3xwiRP659Ad2HuM9QZUmRj6jSD2AR",
  POSTHOG_HOST: "https://eu.i.posthog.com",
};

(function () {
  const params = new URLSearchParams(location.search);
  // El creador viene en la dirección (nutrikado.com/healthy) o, en enlaces antiguos, en ?c=healthy.
  // Solo en la portada (nutrikado.com/ana sirve la portada): en recetas, guías, etc. la dirección no es un creador.
  const isHome = document.body.hasAttribute("data-home");
  const pathMatch = isHome ? location.pathname.match(/^\/([A-Za-z0-9_-]{2,40})\/?$/) : null;
  // Nombres de secciones de la web: nunca son un creador.
  const RESERVED = ["recetas", "guias", "herramientas", "sobre-nosotros", "assets"];
  const fromPath = pathMatch && !RESERVED.includes(pathMatch[1].toLowerCase()) ? pathMatch[1] : "";
  const campaign = cleanCampaign(params.get("c") || params.get("ref") || fromPath);
  const ua = navigator.userAgent || "";
  const isIOS = /iPhone|iPad|iPod/i.test(ua) || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
  const isAndroid = /Android/i.test(ua);
  const device = isIOS ? "ios" : isAndroid ? "android" : "desktop";
  const inApp = /musical_ly|TikTok|BytedanceWebview|trill/i.test(ua) ? "tiktok"
    : /Instagram/i.test(ua) ? "instagram"
    : /FBAN|FBAV|FB_IAB/i.test(ua) ? "facebook"
    : "none";
  // Un identificador nuevo en cada visita: no se guarda nada en el dispositivo.
  const visitId = (window.crypto && crypto.randomUUID) ? crypto.randomUUID() : `v-${Date.now()}-${Math.random().toString(36).slice(2)}`;

  function track(event, properties = {}) {
    if (!NK_WEB.POSTHOG_TOKEN) return Promise.resolve();
    let referrer = "";
    try { referrer = document.referrer ? new URL(document.referrer).hostname : ""; } catch (_) {}
    const payload = {
      api_key: NK_WEB.POSTHOG_TOKEN,
      event,
      distinct_id: visitId,
      properties: {
        $process_person_profile: false,
        source: "web",
        creator: campaign || "none",
        device,
        in_app_browser: inApp,
        page: location.pathname,
        referrer_domain: referrer,
        ...properties,
      },
      timestamp: new Date().toISOString(),
    };
    try {
      return fetch(`${NK_WEB.POSTHOG_HOST}/capture/`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
        keepalive: true,
      }).catch(() => {});
    } catch (_) {
      return Promise.resolve();
    }
  }

  function cleanCampaign(value) {
    return String(value).toLowerCase().replace(/[^a-z0-9_-]/g, "").slice(0, 40);
  }

  function appStoreUrl() {
    if (!NK_WEB.APP_STORE_ID) return "";
    const url = new URL(`https://apps.apple.com/app/apple-store/id${NK_WEB.APP_STORE_ID}`);
    if (NK_WEB.APPLE_PROVIDER_TOKEN) url.searchParams.set("pt", NK_WEB.APPLE_PROVIDER_TOKEN);
    url.searchParams.set("ct", campaign || "web");
    url.searchParams.set("mt", "8");
    return url.toString();
  }

  function playStoreUrl() {
    const url = new URL("https://play.google.com/store/apps/details");
    url.searchParams.set("id", NK_WEB.PLAY_PACKAGE);
    const source = campaign || "web";
    url.searchParams.set("referrer", `utm_source=${source}&utm_medium=${campaign ? "influencer" : "web"}&utm_campaign=${source}`);
    return url.toString();
  }

  const links = { ios: appStoreUrl(), android: playStoreUrl() };
  links.desktop = "";

  // TikTok bloquea que su navegador abra la tienda: allí enseñamos cómo salir a Safari o Chrome.
  const blockedInApp = inApp === "tiktok" && device !== "desktop";


  const helper = document.querySelector("[data-inapp]");
  function showInAppHelp(reason) {
    if (!helper || !helper.hidden) return;
    helper.hidden = false;
    document.documentElement.style.overflow = "hidden";
    track("web_inapp_help_shown", { reason });
  }

  // "auto": en móvil va directo a su tienda; en ordenador baja a los botones.
  document.querySelectorAll('[data-store="auto"]').forEach((link) => {
    if (links[device]) link.href = links[device];
  });

  document.querySelectorAll('[data-store]:not([data-store="auto"])').forEach((link) => {
    const url = links[link.dataset.store];
    if (url) {
      link.href = url;
    } else {
      link.href = "#descargar";
      link.addEventListener("click", (event) => {
        event.preventDefault();
        alert("NutriKado llegará muy pronto a esta tienda.");
      });
    }
  });

  document.querySelectorAll("[data-store]").forEach((link) => {
    link.addEventListener("click", (event) => {
      if (blockedInApp) {
        event.preventDefault();
        showInAppHelp("button");
        return;
      }
      const store = link.dataset.store === "auto" ? device : link.dataset.store;
      const place = link.dataset.cta || (link.closest(".top") ? "header" : link.closest(".final") ? "final" : link.closest("[data-redirect]") ? "banner" : "hero");
      track("web_download_click", { store, button: place });
    });
  });

  document.querySelectorAll(".stores").forEach((group) => { group.dataset.device = device; });
  document.querySelectorAll("[data-store-note]").forEach((note) => {
    note.hidden = device === "desktop";
  });

  // Enlace de influencer en el móvil: ir a la tienda directamente.
  const target = links[device];
  const autoRedirect = Boolean(campaign && target) && !blockedInApp;
  const visitSent = track("web_visit", { auto_redirect: autoRedirect });
  if (blockedInApp && campaign) showInAppHelp("creator_link");
  if (autoRedirect) {
    const banner = document.querySelector("[data-redirect]");
    if (banner) {
      banner.querySelector("a").href = target;
      banner.hidden = false;
    }
    const minWait = new Promise((resolve) => setTimeout(resolve, 350));
    const maxWait = new Promise((resolve) => setTimeout(resolve, 1200));
    Promise.race([Promise.all([visitSent, minWait]), maxWait]).then(() => { location.href = target; });
  }

  // Cabecera con borde al hacer scroll.
  const top = document.querySelector(".top");
  const onScroll = () => top && top.classList.toggle("is-scrolled", window.scrollY > 8);
  window.addEventListener("scroll", onScroll, { passive: true });
  onScroll();

  const year = document.querySelector("[data-year]");
  if (year) year.textContent = new Date().getFullYear();
})();
