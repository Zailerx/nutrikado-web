#!/usr/bin/env python3
"""Genera la web estática de NutriKado (nutrikado.com).

Uso:
  python3 build.py    -> genera public/ (lo que publica Firebase Hosting)

Contenido en contenido/<sección>/<slug>.md, con cabecera entre líneas ---.
Secciones: recetas, guias, herramientas y paginas (sobre-nosotros, etc.).
Las calorías y macros de las recetas se calculan con datos/alimentos.json
(la misma base de alimentos que usa la app). Si un ingrediente no existe en
la base, el build falla: así nunca se publica un dato inventado.
"""
import html as htmlmod
import hashlib
import json
import math
import re
import shutil
import sys
import unicodedata
from datetime import date
from pathlib import Path

import markdown
from jinja2 import Environment, FileSystemLoader, select_autoescape
from markupsafe import Markup, escape

ROOT = Path(__file__).parent
OUT = ROOT / "public"
CONFIG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
CTAS = json.loads((ROOT / "contenido" / "ctas.json").read_text(encoding="utf-8"))
ALIMENTOS = {a["id"]: a for a in json.loads((ROOT / "datos" / "alimentos.json").read_text(encoding="utf-8"))}
SITE = CONFIG["site_url"].rstrip("/")

MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
         "agosto", "septiembre", "octubre", "noviembre", "diciembre"]

SECCIONES = {
    "recetas": {"nombre": "Recetas", "path": "recetas/"},
    "guias": {"nombre": "Guías", "path": "guias/"},
    "herramientas": {"nombre": "Herramientas", "path": "herramientas/"},
}
CATEGORIAS_RECETA = ["Desayunos", "Comidas", "Cenas", "Snacks"]
TIPOS = {"P": "proteína", "C": "hidratos", "G": "grasas", "PG": "proteína y grasa",
         "PC": "proteína e hidratos", "CG": "hidratos y grasa", "PCG": "mixto"}

AVISOS = []


def aviso(msg):
    AVISOS.append(msg)


def fecha_larga(iso):
    d = date.fromisoformat(iso)
    return f"{d.day} de {MESES[d.month - 1]} de {d.year}"


def num(x, dec=0):
    """Número en formato español: 1.234 / 12,5"""
    if dec == 0:
        return f"{round(x):,}".replace(",", ".")
    return f"{x:.{dec}f}".replace(".", ",")


def parse_front_matter(text, nombre):
    m = re.match(r"^---\n(.*?)\n---\n(.*)$", text, re.S)
    if not m:
        raise ValueError(f"{nombre}: falta la cabecera --- ... ---")
    meta, body, key = {}, m.group(2), None
    for line in m.group(1).splitlines():
        if not line.strip():
            continue
        if line.lstrip().startswith("- "):
            if key is None:
                raise ValueError(f"{nombre}: lista sin clave en la cabecera")
            if not isinstance(meta.get(key), list):
                meta[key] = []
            meta[key].append(line.split("- ", 1)[1].strip())
        else:
            key, _, val = line.partition(":")
            key, val = key.strip(), val.strip()
            meta[key] = val if val else []
    return meta, body


def esc(t):
    return htmlmod.escape(str(t).strip(), quote=True)


def alimento(ident, donde):
    if ident not in ALIMENTOS:
        sugerencias = [a for a in ALIMENTOS if ident.lower()[:6] in a.lower()][:5]
        raise ValueError(f"{donde}: «{ident}» no está en datos/alimentos.json. ¿Quizá: {sugerencias}?")
    return ALIMENTOS[ident]


def gramos_equivalentes(gramos, origen, destino):
    """Gramos de 'destino' con las mismas calorías que 'gramos' de 'origen'."""
    return gramos * origen["kcal"] / destino["kcal"]


def redondeo_cocina(g):
    """Redondea a algo que se pueda pesar: 5 g por debajo de 100, 10 g por encima."""
    paso = 5 if g < 100 else 10
    return max(paso, int(round(g / paso) * paso))


# ---------------------------------------------------------------------------
# Bloques y atajos dentro del Markdown
#
#   :::nota [título]       recuadro destacado (contiene Markdown)
#   :::solucion            «Ver respuesta» desplegable (contiene Markdown)
#   :::preguntas           una por línea «Pregunta = respuesta»: el lector piensa y abre la respuesta
#   :::                    cierra el bloque
#
#   {{cta clave}}                         llamada a la app (claves en contenido/ctas.json)
#   {{equiv 80 | ID ORIGEN | ID DESTINO}} frase con la equivalencia calculada
#   {{app equivalencias}} / {{app calorias}}  herramienta interactiva
#   {{receta slug}}                        tarjeta enlazando a una receta
# ---------------------------------------------------------------------------
CONTAINERS = {"nota", "solucion"}
LEAVES = {"preguntas"}


def render_leaf(kind, arg, lines):
    lines = [l.strip() for l in lines if l.strip()]
    if kind == "preguntas":
        qs = [tuple(x.strip() for x in l.rsplit("=", 1)) for l in lines if "=" in l]
        items = "".join(f'<li class="qa"><p class="qa-q">{esc(q)}</p>'
                        f'<details class="qa-sol"><summary>Ver respuesta</summary><p>{esc(a)}</p></details></li>'
                        for q, a in qs)
        return f'<ol class="qa-list">{items}</ol>'
    return ""


def preprocess_blocks(text, nombre):
    out, stack, leaf, store = [], [], None, {}
    for line in text.split("\n"):
        s = line.strip()
        m = re.match(r"^:::\s*([a-z]+)?\s*(.*)$", s) if s.startswith(":::") else None
        if leaf is not None:
            if m and not m.group(1):
                key = f"IX{len(store)}"
                store[key] = render_leaf(*leaf)
                out += ["", "{{" + key + "}}", ""]
                leaf = None
            else:
                leaf[2].append(line)
            continue
        if m and m.group(1) in LEAVES:
            leaf = (m.group(1), m.group(2).strip(), [])
            continue
        if m and m.group(1) in CONTAINERS:
            stack.append(m.group(1))
            key = f"IX{len(store)}"
            if m.group(1) == "nota":
                titulo = esc(m.group(2)) if m.group(2).strip() else ""
                store[key] = '<aside class="nota">' + (f'<p class="nota-t">{titulo}</p>' if titulo else "")
            else:
                store[key] = '<details class="sol"><summary>Ver respuesta</summary><div class="sol-body">'
            out += ["", "{{" + key + "}}", ""]
            continue
        if m and not m.group(1) and stack:
            kind = stack.pop()
            key = f"IX{len(store)}"
            store[key] = "</aside>" if kind == "nota" else "</div></details>"
            out += ["", "{{" + key + "}}", ""]
            continue
        if m and m.group(1):
            raise ValueError(f"{nombre}: bloque desconocido «:::{m.group(1)}»")
        out.append(line)
    if stack or leaf:
        raise ValueError(f"{nombre}: bloque ::: sin cerrar")
    return "\n".join(out), store


def restore_blocks(html, store):
    for key, value in store.items():
        html = html.replace("<p>{{" + key + "}}</p>", value)
    return html


def render_md(body, nombre):
    md = markdown.Markdown(extensions=["extra", "sane_lists", "toc"],
                           extension_configs={"toc": {"permalink": False}})
    body_md, blocks = preprocess_blocks(body, nombre)
    html = restore_blocks(md.convert(body_md), blocks)
    if "{{IX" in html:
        raise ValueError(f"{nombre}: un bloque ::: no se ha podido colocar (deja líneas en blanco alrededor)")
    return html


def render_shortcodes(html, env, page, nombre, by_path):
    def cta(m):
        key = m.group(1)
        if key not in CTAS:
            raise ValueError(f"{nombre}: {{{{cta {key}}}}} no existe en contenido/ctas.json")
        return env.get_template("_cta.html").render(cta=CTAS[key], inline=True)

    def equiv(m):
        partes = [p.strip() for p in m.group(1).split("|")]
        if len(partes) != 3:
            raise ValueError(f"{nombre}: usa {{{{equiv 80 | ID ORIGEN | ID DESTINO}}}}")
        g = float(partes[0].replace(",", "."))
        a, b = alimento(partes[1], nombre), alimento(partes[2], nombre)
        gb = redondeo_cocina(gramos_equivalentes(g, a, b))
        return (f'<span class="equiv"><strong>{num(g)} g de {a["nombre"].lower()}</strong> '
                f'({num(g * a["kcal"] / 100)} kcal) ≈ <strong>{num(gb)} g de {b["nombre"].lower()}</strong></span>')

    def app(m):
        nombre_app = m.group(1)
        if nombre_app not in APPS:
            raise ValueError(f"{nombre}: {{{{app {nombre_app}}}}} no existe")
        page["usa_app"] = True
        return env.get_template(f"_app_{nombre_app}.html").render(
            alimentos=alimentos_publicos(), datos=json.dumps(APPS[nombre_app](), ensure_ascii=False, separators=(",", ":")))

    def receta(m):
        r = by_path.get("recetas/" + m.group(1) + "/")
        if not r:
            raise ValueError(f"{nombre}: {{{{receta {m.group(1)}}}}}: esa receta no existe")
        return env.get_template("_tarjeta.html").render(item=r)

    html = re.sub(r"<p>\{\{cta ([a-z0-9-]+)\}\}</p>", cta, html)
    html = re.sub(r"<p>\{\{app ([a-z0-9-]+)\}\}</p>", app, html)
    html = re.sub(r"<p>\{\{receta ([a-z0-9-]+)\}\}</p>", receta, html)
    html = re.sub(r"\{\{equiv ([^}]+)\}\}", equiv, html)
    html = html.replace("<table>", '<div class="table-wrap"><table>').replace("</table>", "</table></div>")
    if "{{" in html:
        raise ValueError(f"{nombre}: queda un {{{{…}}}} sin sustituir: {html[html.index('{{'):][:60]}")
    return html


def _seleccion(ids):
    return [{"n": ALIMENTOS[i]["nombre"], "k": ALIMENTOS[i]["kcal"], "p": ALIMENTOS[i]["p"]} for i in ids]


# Herramientas interactivas: nombre -> datos que necesita (se incrustan en la página)
APPS = {
    "equivalencias": lambda: None,
    "calorias": lambda: None,
    "proteina": lambda: _seleccion([
        "PECHUGA DE POLLO", "MERLUZA", "ATÚN CLARO AL NATURAL (escurrido)", "HUEVO", "TOFU",
        "LENTEJAS (PESO EN CRUDO)", "GARBANZOS EN CONSERVA", "QUESO FRESCO BATIDO", "YOGUR GRIEGO LIGERO"]),
    # Factor crudo -> cocido (Universidad Complutense: cocido a crudo ×0,5 pasta, ×0,4 arroz y legumbres)
    "crudo": lambda: [dict(x, f=f) for x, f in zip(_seleccion([
        "ARROZ BLANCO DE CUALQUIER TIPO (PESO EN CRUDO)", "ARROZ INTEGRAL (PESO EN CRUDO)",
        "PASTA (MACARRONES,ESPAGUETIS,ETC...) (PESO EN CRUDO)", "PASTA INTEGRAL (PESO EN CRUDO)",
        "LENTEJAS (PESO EN CRUDO)", "GARBANZOS (PESO EN CRUDO)", "ALUBIA BLANCA (PESO EN CRUDO)"]),
        [2.5, 2.5, 2, 2, 2.5, 2.5, 2.5])],
}

_PUBLICOS = None


def alimentos_publicos():
    global _PUBLICOS
    if _PUBLICOS is None:
        lista = [{"n": a["nombre"], "k": a["kcal"], "p": a["p"], "c": a["c"], "g": a["g"], "t": a["tipo"]}
                 for a in ALIMENTOS.values() if a["publico"]]
        lista.sort(key=lambda a: quitar_tildes(a["n"]).lower())
        _PUBLICOS = json.dumps(lista, ensure_ascii=False, separators=(",", ":"))
    return _PUBLICOS


def quitar_tildes(t):
    return "".join(c for c in unicodedata.normalize("NFD", t) if unicodedata.category(c) != "Mn")


# ---------------------------------------------------------------------------
# Recetas
# ---------------------------------------------------------------------------
def parse_ingrediente(linea, nombre):
    """«60 g | PAN INTEGRAL»  ·  «1 huevo (55 g) | HUEVO»  ·  «al gusto | | tomate y rúcula»
    Un tercer campo opcional cambia el texto que se muestra."""
    partes = [p.strip() for p in linea.split("|")]
    while len(partes) < 3:
        partes.append("")
    cantidad, ident, texto = partes[:3]
    m = re.search(r"\((\d+(?:[.,]\d+)?)\s*(?:g|ml)\)", cantidad) or re.fullmatch(r"(\d+(?:[.,]\d+)?)\s*(?:g|ml)", cantidad)
    gramos = float(m.group(1).replace(",", ".")) if m else None
    if ident:
        a = alimento(ident, nombre)
        if gramos is None:
            raise ValueError(f"{nombre}: el ingrediente «{linea}» necesita los gramos, p. ej. «1 huevo (55 g)»")
        return {"cantidad": cantidad, "texto": texto or a["nombre"].lower(), "gramos": gramos, "a": a}
    if gramos is not None:
        raise ValueError(f"{nombre}: «{linea}» tiene gramos pero no alimento de la base: o lo añades, o pon «al gusto»")
    return {"cantidad": cantidad, "texto": texto, "gramos": None, "a": None}


def calcular_receta(meta, nombre):
    raciones = int(meta.get("raciones", "1"))
    ingredientes = [parse_ingrediente(l, nombre) for l in meta.get("ingredientes", [])]
    if not ingredientes:
        raise ValueError(f"{nombre}: la receta no tiene ingredientes")
    tot = {"kcal": 0, "p": 0, "c": 0, "g": 0}
    for i in ingredientes:
        if i["a"]:
            f = i["gramos"] / 100
            for k in tot:
                tot[k] += i["a"][k] * f
            i["kcal"] = i["a"]["kcal"] * f
    por = {k: v / raciones for k, v in tot.items()}
    cambios = []
    for linea in meta.get("cambios", []):
        orig, _, dests = linea.partition("=")
        orig = orig.strip()
        ing = next((i for i in ingredientes if i["a"] and i["a"]["id"] == orig), None)
        if not ing:
            raise ValueError(f"{nombre}: en «cambios», «{orig}» no es un ingrediente de la receta")
        opciones = []
        for d in [x.strip() for x in dests.split(",") if x.strip()]:
            b = alimento(d, nombre)
            opciones.append({"nombre": b["nombre"].lower(), "gramos": redondeo_cocina(gramos_equivalentes(ing["gramos"], ing["a"], b))})
        cambios.append({"de": ing["texto"], "gramos": ing["gramos"], "opciones": opciones})
    return {"raciones": raciones, "ingredientes": ingredientes, "total": tot, "racion": por, "cambios": cambios}


def iso_dur(minutos):
    return f"PT{int(minutos)}M"


# ---------------------------------------------------------------------------
def load_section(env, folder):
    items = []
    carpeta = ROOT / "contenido" / folder
    if not carpeta.exists():
        return items
    for f in sorted(carpeta.glob("*.md")):
        nombre = f"contenido/{folder}/{f.name}"
        meta, body = parse_front_matter(f.read_text(encoding="utf-8"), nombre)
        if meta.get("borrador") == "si":
            continue
        for req in ("titulo", "descripcion", "fecha"):
            if req not in meta:
                raise ValueError(f"{nombre}: falta «{req}» en la cabecera")
        slug = meta.get("slug") or f.stem
        path = f"{folder}/{slug}/" if folder != "paginas" else f"{slug}/"
        seo = meta.get("seo_titulo", meta["titulo"])
        if len(seo) > 65:
            aviso(f"{nombre}: seo_titulo tiene {len(seo)} caracteres (máx. 65)")
        if len(meta["descripcion"]) > 155:
            aviso(f"{nombre}: descripcion tiene {len(meta['descripcion'])} caracteres (máx. 155)")
        fuentes = []
        for item in meta.get("fuentes", []):
            txt, _, url = item.partition("|")
            fuentes.append({"texto": txt.strip(), "url": url.strip()})
        it = {
            "slug": slug, "path": path, "seccion": folder, "archivo": nombre,
            "titulo": meta["titulo"], "seo_titulo": seo, "descripcion": meta["descripcion"],
            "entradilla": meta.get("entradilla", meta["descripcion"]),
            "fecha": meta["fecha"], "actualizado": meta.get("actualizado", meta["fecha"]),
            "revisado": meta.get("revisado") or None,
            "categoria": meta.get("categoria", SECCIONES.get(folder, {}).get("nombre", "")),
            "imagen": meta.get("imagen", "kado-idea"),
            "foto": meta.get("foto") or None,
            "plato": plato_de(meta.get("app")),
            "relacionadas": [s.strip() for s in (meta.get("relacionadas") or "").split(",") if s.strip()],
            "fuentes": fuentes,
            "orden": meta.get("orden", "9"),
            "body_md": body,
        }
        for k in ("fecha", "actualizado") + (("revisado",) if it["revisado"] else ()):
            date.fromisoformat(it[k])
        if folder == "recetas":
            if it["categoria"] not in CATEGORIAS_RECETA:
                raise ValueError(f"{nombre}: categoria debe ser una de {CATEGORIAS_RECETA}")
            it["receta"] = calcular_receta(meta, nombre)
            it["preparacion"] = int(meta.get("preparacion", "0"))
            it["coccion"] = int(meta.get("coccion", "0"))
            it["tiempo"] = it["preparacion"] + it["coccion"]
            it["etiquetas"] = [e.strip() for e in (meta.get("etiquetas") or "").split(",") if e.strip()]
            pasos = re.findall(r"^\d+\.\s+(.+)$", body, re.M)
            if not pasos:
                raise ValueError(f"{nombre}: la receta necesita los pasos como lista numerada (1. 2. 3.)")
            it["pasos"] = [re.sub(r"[*_`\[\]]", "", re.sub(r"\]\([^)]*\)", "]", p)) for p in pasos]
        words = len(re.findall(r"\w+", body))
        it["lectura"] = max(1, math.ceil(words / 220))
        items.append(it)
    items.sort(key=lambda g: (g["fecha"], g["slug"]), reverse=True)
    return items


# Mascota: cada pose existe en static/assets/kado/ como .svg (animada) y .webp (fija).
MEDIDAS_KADO = json.loads((ROOT / "static/assets/kado/medidas.json").read_text(encoding="utf-8"))
# Nombres antiguos (kado-…) que siguen usándose en la cabecera «imagen» de los .md
POSES = {"celebrando": "fiesta", "cocinando": "cocina", "corazon": "apoyo", "idea": "reflexion",
         "pizarra": "explicar", "saludando": "saludo", "ups": "triste", "zapatillas": "actividad"}


def kado(nombre, animada=False, alt="", clase="", carga="lazy"):
    """<img> (o <picture> si es animada) de la mascota. Con «reducir movimiento» se ve la versión fija."""
    pose = nombre.removeprefix("kado-")
    pose = POSES.get(pose, pose)
    if pose not in MEDIDAS_KADO:
        raise ValueError(f"imagen «{nombre}» no existe. Poses: {', '.join(sorted(MEDIDAS_KADO))}")
    w, h, fw, fh = MEDIDAS_KADO[pose]
    base = f"/assets/kado/{pose}"
    extra = (f' class="{clase}"' if clase else "") + (' loading="lazy"' if carga == "lazy" else ' fetchpriority="high"')
    if not animada:
        return Markup(f'<img src="{base}.webp" width="{fw}" height="{fh}" alt="{escape(alt)}"{extra}>')
    return Markup(f'<picture><source media="(prefers-reduced-motion: reduce)" srcset="{base}.webp">'
                  f'<img src="{base}.svg" width="{w}" height="{h}" alt="{escape(alt)}"{extra}></picture>')


def plato_de(nombre_app):
    """Ilustración del plato en static/assets/platos/ a partir del nombre de la receta en la app."""
    if not nombre_app:
        return None
    plano = unicodedata.normalize("NFKD", nombre_app).encode("ascii", "ignore").decode().lower()
    slug = re.sub(r"[^a-z0-9]+", "-", plano).strip("-")
    return f"{slug}.webp" if (ROOT / "static/assets/platos" / f"{slug}.webp").exists() else None


def main():
    env = Environment(loader=FileSystemLoader(ROOT / "plantillas"), autoescape=select_autoescape(["html"]))

    def short_hash(rel):
        return hashlib.md5((ROOT / "static" / rel).read_bytes()).hexdigest()[:10]
    env.globals.update(v_css=short_hash("styles.css"), v_ccss=short_hash("assets/contenido.css"),
                       v_js=short_hash("site.js"), v_pjs=short_hash("assets/portada.js"), kado=kado, v_hjs=short_hash("assets/herramientas.js"))
    env.globals.update(c=CONFIG, ctas=CTAS, site=SITE, fecha_larga=fecha_larga, num=num, tipos=TIPOS,
                       secciones=SECCIONES, hoy=date.today().isoformat())

    if OUT.exists():
        shutil.rmtree(OUT)
    shutil.copytree(ROOT / "static", OUT)

    recetas = load_section(env, "recetas")
    guias = load_section(env, "guias")
    tools = sorted(load_section(env, "herramientas"), key=lambda t: (t["orden"], t["titulo"]))
    paginas = load_section(env, "paginas")
    todos = recetas + guias + tools
    by_path = {x["path"]: x for x in todos + paginas}
    by_slug = {}
    for x in todos:
        by_slug.setdefault(x["slug"], x)

    def write(path, html):
        target = OUT / path / "index.html" if path else OUT / "index.html"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(html, encoding="utf-8")

    def ctx(path):
        return {"canonical": f"{SITE}/{path}", "path": path}

    for it in todos + paginas:
        it["usa_app"] = False
        it["body"] = render_shortcodes(render_md(it["body_md"], it["archivo"]), env, it, it["archivo"], by_path)
        rel = []
        for s in it["relacionadas"]:
            r = by_path.get(s if s.endswith("/") else s + "/") or by_slug.get(s)
            if not r:
                raise ValueError(f"{it['archivo']}: relacionada «{s}» no existe")
            rel.append(r)
        mismos = [x for x in todos if x is not it and x not in rel and x["seccion"] == it["seccion"]]
        otros = [x for x in todos if x is not it and x not in rel and x not in mismos]
        it["rel"] = (rel + mismos + otros)[:3]

    for it in todos:
        tpl = "receta.html" if it["seccion"] == "recetas" else "articulo.html"
        write(it["path"], env.get_template(tpl).render(g=it, seccion=SECCIONES[it["seccion"]], **ctx(it["path"])))
    for it in paginas:
        write(it["path"], env.get_template("pagina.html").render(g=it, **ctx(it["path"])))

    # Índices
    write("recetas/", env.get_template("indice_recetas.html").render(
        items=recetas, categorias=CATEGORIAS_RECETA, **ctx("recetas/")))
    write("guias/", env.get_template("indice.html").render(
        items=guias, seccion=SECCIONES["guias"], **ctx("guias/")))
    write("herramientas/", env.get_template("indice.html").render(
        items=tools, seccion=SECCIONES["herramientas"], **ctx("herramientas/")))

    # Portada
    write("", env.get_template("home.html").render(recetas=recetas, guias=guias, tools=tools, **ctx("")))
    (OUT / "404.html").write_text(env.get_template("404.html").render(**ctx("")), encoding="utf-8")

    # sitemap y robots
    hoy = date.today().isoformat()
    def ultima(xs):
        return max((x["actualizado"] for x in xs), default=hoy)
    urls = [("", ultima(todos)), ("recetas/", ultima(recetas)), ("guias/", ultima(guias)),
            ("herramientas/", ultima(tools))]
    urls += [(x["path"], max(x["actualizado"], x["revisado"] or "")) for x in todos + paginas]
    sm = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for p, lm in urls:
        sm.append(f"  <url><loc>{SITE}/{p}</loc><lastmod>{lm}</lastmod></url>")
    sm.append("</urlset>")
    (OUT / "sitemap.xml").write_text("\n".join(sm) + "\n", encoding="utf-8")
    (OUT / "robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {SITE}/sitemap.xml\n", encoding="utf-8")

    for a in AVISOS:
        print("AVISO:", a)
    print(f"OK: {len(recetas)} recetas, {len(guias)} guías, {len(tools)} herramientas, {len(paginas)} páginas -> {OUT}")


if __name__ == "__main__":
    try:
        main()
    except ValueError as e:
        sys.exit(f"ERROR: {e}")
