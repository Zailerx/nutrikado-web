#!/usr/bin/env python3
"""Genera datos/alimentos.json a partir de food-database.js de la app.

Uso: python3 scripts/importar_alimentos.py /ruta/a/NutriApp/food-database.js
Solo hace falta volver a ejecutarlo si cambia la base de alimentos de la app.
- "id": el nombre exacto en la app (es el que se usa en las recetas).
- "nombre": cómo se muestra en la web.
- "publico": si sale en el buscador de equivalencias (fuera marcas, mezclas
  "a elegir" y alimentos cuyas calorías no cuadran con sus macros).
"""
import json, re, sys
from pathlib import Path

MARCAS = r"HACENDADO|MERCADONA|CARREFOUR|DANONE|ALPRO|KAIKU|HEURA|PULEVA|REINA\)|BURGO DE ARIAS|VENTERO|MAGNUM|KITKAT|DORITOS|NESQUIK|COLACAO|PHILADELPHIA|WASA|WEETABIX|AQUARIUS|YOPRO|BICENTURY|TOSTARRICA|HUESITO|DONUTS|ENSATUN|Ensalada California|WRAP TEXAS|Bebida láctea"
MEZCLAS = r"A ELEGIR|CANTIDAD LIBRE|PAPILLA|POTITO|^FRUTA$|DE CUALQUIER SABOR|^FRUTOS SECOS O CACAO|^PESCADO BLANCO/CALAMARES$|^LEGUMBRES EN SECO$|^LECHE \+ PROTEINA$"
NOMBRES = {
    "ARROZ BLANCO DE CUALQUIER TIPO (PESO EN CRUDO)": "Arroz blanco (en crudo)",
    "QUESO (CUALQUIER QUESO GRASO)": "Queso curado o graso",
    "QUESO LIGHT (GENÉRICO)": "Queso light",
    "PASTA (MACARRONES,ESPAGUETIS,ETC...) (PESO EN CRUDO)": "Pasta (en crudo)",
    "AGUACATE/GUACAMOLE": "Aguacate",
    "SALMÓN/SALMÓN AHUMADO": "Salmón",
    "PLATANO": "Plátano",
    "AZUCAR": "Azúcar",
    "BONIATO/BATATA": "Boniato",
    "DATILES/PASAS": "Dátiles o pasas",
    "ALBARICOQUE/DAMASCO": "Albaricoque",
    "DURAZNO": "Melocotón (durazno)",
    "QUESO RICCOTA": "Ricotta",
    "MOZZARELA EN LONCHAS": "Mozzarella en lonchas",
    "QUESO MOZARELLA": "Queso mozzarella",
    "PROTEÍNA EN POLVO": "Proteína en polvo",
    "LOMO DE CERDO (SIN GRASA)": "Lomo de cerdo (sin grasa)",
    "CERALES CRUNCHY DE AVENA (MERCADONA)": "Cereales crunchy de avena",
    "ZUMO DE GROSELLA/UVA": "Zumo de uva",
    "UVA SIN SEMILLA": "Uva sin semilla",
}

TILDES = {"iberico": "ibérico", "higado": "hígado", "maiz": "maíz", "limon": "limón", "requeson": "requesón",
          "azucar": "azúcar", "azucares": "azúcares", "proteinas": "proteínas", "proteina": "proteína",
          "rustico": "rústico", "helice": "hélice", "salmon": "salmón", "sandwich": "sándwich", "yogurt": "yogur"}

def bonito(nombre):
    if nombre in NOMBRES:
        return NOMBRES[nombre]
    t = nombre.strip().lower()
    t = re.sub(r"\(peso en crudo\)", "(en crudo)", t)
    t = t.replace("/", " o ")
    t = re.sub(r"\s+", " ", t)
    t = re.sub(r"\bde de\b", "de", t)
    for a, b in TILDES.items():
        t = re.sub(r"\b" + a + r"\b", b, t)
    return t[:1].upper() + t[1:]

def main():
    src = Path(sys.argv[1]).read_text(encoding="utf-8")
    data = json.loads(src[src.index("["):src.rindex("]") + 1])
    out = []
    for f in data:
        est = 4 * f["protein"] + 4 * f["carbs"] + 9 * f["fat"]
        cuadra = f["kcal"] > 0 and abs(est - f["kcal"]) <= max(25, 0.15 * f["kcal"])
        publico = cuadra and not re.search(MARCAS, f["name"], re.I) and not re.search(MEZCLAS, f["name"], re.I)
        out.append({"id": f["name"], "nombre": bonito(f["name"]), "kcal": f["kcal"], "p": f["protein"],
                    "c": f["carbs"], "g": f["fat"], "tipo": f["type"], "publico": publico})
    dest = Path(__file__).resolve().parent.parent / "datos" / "alimentos.json"
    dest.write_text(json.dumps(out, ensure_ascii=False, indent=0) + "\n", encoding="utf-8")
    print(f"{len(out)} alimentos ({sum(o['publico'] for o in out)} públicos) -> {dest}")

if __name__ == "__main__":
    main()
