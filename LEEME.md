# Web de NutriKado (nutrikado.com)

Web estática: portada de la app, recetas, guías, herramientas y páginas legales. Se publica sola en Firebase Hosting (proyecto `nutriapp-635d5`) con cada push a `main`.

## Carpetas

- `public/`: la web terminada. **Es lo que se publica.** No se edita a mano: la genera `build.py`.
- `contenido/recetas/`, `contenido/guias/`, `contenido/herramientas/`, `contenido/paginas/`: un `.md` por página.
- `contenido/ctas.json`: textos de las llamadas a descargar la app (`{{cta clave}}`).
- `datos/alimentos.json`: base de alimentos (la misma de la app). Se regenera con `python3 scripts/importar_alimentos.py ruta/a/food-database.js`.
- `datos/recetas-app.json`: las 109 recetas de la app (nombre, ingredientes y pasos) para usarlas de base. Sus nombres de ingrediente no siempre coinciden con los ID de `alimentos.json`: busca el ID equivalente.
- `datos/semillas.txt`: búsquedas para el autocompletado del informe diario.
- `plantillas/`: diseño (Jinja2). `home.html` es la portada de siempre, con una sección de recetas y herramientas.
- `static/`: estilos, `site.js` (botones de tienda y enlaces de influencers), `assets/portada.js` (menú de ejemplo de la portada), legales y fuentes.
- `static/assets/kado/`: la mascota (aguacate con gafas, la misma de la app). Cada pose está en `.svg` (animada) y `.webp` (fija); `medidas.json` guarda sus tamaños. En las plantillas se pone con `{{ kado("saludo", animada=true) }}`; quien tenga activado «reducir movimiento» ve la fija.
- `static/assets/platos/`: ilustraciones de platos de la app (`nombre-de-la-receta.webp`). Si el campo `app:` de una receta coincide con un archivo, la tarjeta y la receta lo usan solas; si no, sale la mascota de `imagen:`.
- `static/assets/app/`: pantallas de la app que salen en la portada.
- `.github/workflows/`: publicar en Firebase, informe de Search Console (cifrado en `datos/gsc-informe.enc`) e IndexNow.

## Generar la web

Python 3 con `markdown` y `jinja2` (`pip install markdown jinja2`).

```
python3 build.py
```

Para verla en local: `cd public && python3 -m http.server 8000` y abre http://localhost:8000.

## Cabecera de una página

```
---
titulo: Título visible (H1)
seo_titulo: Título para Google (máx. 65 caracteres, con la búsqueda principal)
descripcion: Meta description (máx. 155 caracteres)
entradilla: 2-3 frases que responden directamente a la búsqueda y anuncian lo práctico
fecha: 2026-12-07
actualizado: 2026-12-20        (opcional; si no, = fecha)
categoria: …
imagen: kado-cocina            (poses en static/assets/kado/: actividad, agua, analisis, animo, aprender, apoyo, cocina, compra, desayuno, descanso, duda, explicar, fiesta, fuera, menu, meta, plan-listo, progreso, reflexion, saciedad, saludo, snack, tiempo, triste, trofeo; los nombres antiguos -cocinando, -idea, -pizarra… siguen valiendo)
relacionadas: recetas/slug, guias/slug, herramientas/slug
fuentes:
  - Texto de la fuente | https://url-comprobada
---
```

- **Guías**: categorías `Menús` (menús semanales), `Equivalencias` (conversiones y cambios de alimentos), `Ideas` (colecciones: cenas, desayunos, táper…), `Compra`, `Hábitos` (o la que encaje).
- **Herramientas**: además `orden: 1`.

### Recetas (contenido/recetas/<slug>.md)

Además de lo anterior:

```
categoria: Desayunos | Comidas | Cenas | Snacks
raciones: 1
preparacion: 5        (minutos)
coccion: 20           (minutos)
etiquetas: alta en proteína, para táper, 25 minutos
ingredientes:
  - 70 g | ARROZ BLANCO DE CUALQUIER TIPO (PESO EN CRUDO) | arroz (en crudo)
  - 2 huevos (110 g) | HUEVO | huevos
  - al gusto | | sal, pimienta y especias
cambios:
  - PECHUGA DE POLLO = FILETES DE PECHUGA DE PAVO, TOFU, GAMBAS PELADAS
foto: pollo-curry.jpg  (opcional: foto real en static/assets/fotos/)
app: POLLO AL CURRY CON ARROZ   (opcional: nombre de la receta de la app en la que se basa)
```

- Cada ingrediente: `cantidad | ID EXACTO en datos/alimentos.json | texto visible (opcional)`. La cantidad debe llevar los gramos (`60 g`, `100 ml` o `2 (110 g)` con el texto `huevos`). Lo que no se pesa va como `al gusto | | texto` y no cuenta en las calorías.
- **Las calorías y macros por ración las calcula `build.py`**. Si un ID no existe, el build falla y propone parecidos. Nunca escribas calorías a mano.
- `cambios`: el ID de un ingrediente de la receta = alternativas del mismo grupo. El build calcula los gramos equivalentes.
- El cuerpo necesita los pasos como lista numerada (`1.`, `2.`…): se usan también en los datos estructurados de Google.
- Para recetas que ya existen en la app, usa su nombre, ingredientes y pasos como base (`recipe-database.js` del repo de la app) y fija cantidades razonables para una ración de adulto.

## Atajos y bloques dentro del texto

- `{{cta clave}}`: llamada a la app, en su propia línea. Claves: `general`, `recetas`, `equivalencias`, `menu`, `calorias`, `habitos`.
- `{{equiv 80 | ID ORIGEN | ID DESTINO}}`: frase con la equivalencia calculada («80 g de arroz (279 kcal) ≈ 370 g de patata»). Puede ir dentro de un párrafo.
- `{{receta slug}}`: tarjeta enlazando a una receta (en su propia línea).
- `{{app equivalencias}}`, `{{app calorias}}`, `{{app proteina}}`, `{{app crudo}}`: las herramientas interactivas (en guías, mejor enlazarlas: `/herramientas/equivalencias-alimentos/`, `/herramientas/calculadora-calorias/`, `/herramientas/calculadora-proteina/`, `/herramientas/crudo-a-cocido/`).
- `:::nota Título` … `:::`: recuadro destacado.
- `:::solucion` … `:::`: respuesta oculta tras «Ver respuesta».
- `:::preguntas` … `:::`: una por línea `Pregunta = respuesta`.
- Tablas Markdown normales (se ven con scroll en móvil).

Enlaces internos con ruta absoluta: `/recetas/slug/`, `/guias/slug/`, `/herramientas/slug/`.

## Marca y datos estructurados

- La portada lleva en `<head>` los datos de Google para la marca (`Organization`, `WebSite`, `MobileApplication`); salen de la macro `portada()` en `plantillas/_schema_comun.html`.
- `perfiles` en `config.json`: las páginas oficiales de NutriKado (tiendas y, cuando las haya, redes sociales como Instagram o TikTok). Google las usa para saber que todo es la misma marca. Al abrir una red social nueva, añádela aquí.
- El pie de todas las páginas enlaza a las dos tiendas.

## Enlaces de influencers

`nutrikado.com/ana` sirve la portada y `site.js` abre la tienda con la campaña `ana`. Solo pasa en la portada (`<body data-home>`). Las secciones (`recetas`, `guias`, `herramientas`, `sobre-nosotros`) están reservadas: no uses esos nombres para un influencer.

## Guías que se envían por mensaje (`static/guia/`)

`/guia/` (perder peso), `/guia/hambre/` y `/guia/cenas/`: las que se mandan a quien comenta en Instagram o TikTok (Manychat). No salen en el menú, ni en el mapa del sitio, ni en Google (`noindex`). Los botones de descarga van a `/?c=guia`, `/?c=guia-hambre` y `/?c=guia-cenas` para saber qué guía trae cada descarga. En una página que no sea la portada no pongas `?c=`: en el móvil abre la tienda en vez de la página.

## Publicar

Push a `main` → la Action «Publicar en Firebase» sube `public/` (necesita el secreto `FIREBASE_SERVICE_ACCOUNT`) → la Action «IndexNow» avisa a los buscadores. **No uses `publicar-web.bat` del repo de la app**: subiría la web antigua.

## Secretos de GitHub (Settings → Secrets and variables → Actions)

- `FIREBASE_SERVICE_ACCOUNT`: .json de la cuenta de servicio `github-nutrikado` (roles: Administrador de Firebase Hosting y Lector de claves de API).
- `GSC_KEY_JSON`: el mismo .json (la cuenta está añadida como usuario restringido en la propiedad nutrikado.com de Search Console, con la API de Search Console habilitada en el proyecto).
- `GSC_REPORT_PASS`: contraseña para cifrar el informe.
