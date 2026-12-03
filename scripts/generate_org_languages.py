# ============================================================
# GITHUB LANGUAGE STATISTICS
# ============================================================
#
# DESCRIPCIÓN:
# Script encargado de recopilar y procesar las estadísticas
# de lenguajes de programación de los repositorios de GitHub.
#
# OBJETIVO:
# Generar automáticamente dos tarjetas SVG independientes
# para mostrar la distribución de lenguajes de programación:
#
# 1. PROYECTOS ACADÉMICOS
#    Repositorios de las organizaciones:
#    - 1DAM-Lucia-Cabadas
#    - 2DAM-Lucia-Cabadas
#
# 2. PROYECTOS PERSONALES
#    Repositorios propios de la cuenta personal de GitHub.
#
# CRITERIOS DE INCLUSIÓN:
# - Repositorios públicos, privados e internos accesibles.
# - Repositorios pertenecientes a los propietarios configurados.
#
# CRITERIOS DE EXCLUSIÓN:
# - Repositorios que sean forks.
# - Repositorios incluidos en EXCLUDED_REPOSITORIES.
# - Dependencias, código generado y documentación,
#   según las reglas de GitHub Linguist configuradas
#   en los archivos .gitattributes de cada repositorio.
#
# FUNCIONAMIENTO:
# - Consulta la GitHub REST API mediante autenticación.
# - Obtiene los repositorios de cada propietario.
# - Recupera los bytes correspondientes a cada lenguaje.
# - Agrupa y calcula los porcentajes de utilización.
# - Genera dos tarjetas SVG con la paleta Tokyo Night.
#
# AUTENTICACIÓN Y SEGURIDAD:
# - Utiliza Fine-grained Personal Access Tokens.
# - Los tokens se reciben mediante variables de entorno.
# - Las credenciales se almacenan en GitHub Actions Secrets.
# - No se incluyen credenciales directamente en el código.
#
# AUTOMATIZACIÓN:
# La ejecución se programa mediante GitHub Actions.
# Los resultados se actualizan automáticamente en el perfil.
#
# ARCHIVOS GENERADOS:
# - profile/top-langs-class.svg
# - profile/top-langs-personal.svg
#
# ============================================================

import json
import os
import html
import urllib.request
import urllib.error
from pathlib import Path
from collections import defaultdict


# ============================================================
# 1. CONFIGURACIÓN
# ============================================================

TOKEN_PERSONAL = os.environ.get("STATS_TOKEN_PERSONAL")
TOKEN_1DAM = os.environ.get("STATS_TOKEN_1DAM")
TOKEN_2DAM = os.environ.get("STATS_TOKEN_2DAM")

API_BASE = "https://api.github.com"
API_VERSION = "2022-11-28"

PERSONAL_OWNER = "Lucia-C-M"

ORG_1DAM = "1DAM-Lucia-Cabadas"
ORG_2DAM = "2DAM-Lucia-Cabadas"

OUTPUT_CLASS = Path("profile/top-langs-class.svg")
OUTPUT_PERSONAL = Path("profile/top-langs-personal.svg")

MAX_LANGUAGES = 10

# Repositorios completos que no deben aparecer en las estadísticas.
# Escribe el propietario y el repositorio separados por /.
#
# Ejemplo:
# EXCLUDED_REPOSITORIES = {
#     "lucia-c-m/repositorio-pruebas",
#     "2dam-lucia-cabadas/repositorio-temporal",
# }

EXCLUDED_REPOSITORIES = set()

#------------------------------
# Paleta Nord
#-------------------------------
# Colores generales de las tarjetas
BACKGROUND_COLOR = "#2E3440"
BORDER_COLOR = "#4C566A"
BAR_BACKGROUND_COLOR = "#434C5E"

TEXT_COLOR = "#ECEFF4"
SECONDARY_TEXT_COLOR = "#D8DEE9"
ACCENT_COLOR = "#88C0D0"

# Colores asociados a cada lenguaje
COLORS = {
    "Python": "#D08770",
    "JavaScript": "#EBCB8B",
    "TypeScript": "#81A1C1",
    "HTML": "#BF616A",
    "CSS": "#B48EAD",
    "Java": "#A3BE8C",
    "C": "#88C0D0",
    "C++": "#D08770",
    "C#": "#B48EAD",
    "PHP": "#81A1C1",
    "SQL": "#EBCB8B",
    "Shell": "#A3BE8C",
    "PowerShell": "#81A1C1",
    "Jupyter Notebook": "#D08770",
    "Kotlin": "#B48EAD",
    "Go": "#88C0D0",
    "Rust": "#BF616A",
}

# Colores alternativos para lenguajes no incluidos arriba
FALLBACK_COLORS = [
    "#88C0D0",
    "#81A1C1",
    "#A3BE8C",
    "#B48EAD",
    "#D08770",
    "#EBCB8B",
    "#BF616A",
]



# ============================================================
# 2. PETICIONES A LA API DE GITHUB
# ============================================================

def github_get(url, token):
    """Realiza una petición autenticada a la API de GitHub."""

    if not token:
        raise RuntimeError("Falta un token de GitHub.")

    request = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {token}",
            "X-GitHub-Api-Version": API_VERSION,
            "User-Agent": "GitHub-Language-Stats",
        },
    )

    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.loads(response.read().decode("utf-8"))

    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")
        raise RuntimeError(
            f"GitHub API devolvió HTTP {error.code}: {detail}"
        ) from error

    except urllib.error.URLError as error:
        raise RuntimeError(
            f"Error de conexión con GitHub: {error.reason}"
        ) from error


# ============================================================
# 3. OBTENER REPOSITORIOS
# ============================================================

def get_personal_repositories():
    """Obtiene los repositorios propios de la cuenta personal."""

    repositories = []
    page = 1

    while True:
        url = (
            f"{API_BASE}/user/repos"
            f"?visibility=all"
            f"&affiliation=owner"
            f"&per_page=100"
            f"&page={page}"
        )

        batch = github_get(url, TOKEN_PERSONAL)

        if not isinstance(batch, list):
            raise RuntimeError(
                "Respuesta inesperada al consultar repositorios personales."
            )

        repositories.extend(batch)

        if len(batch) < 100:
            break

        page += 1

    # Comprobar que son repositorios de la cuenta personal.
    repositories = [
        repo for repo in repositories
        if repo.get("owner", {}).get("login", "").lower()
        == PERSONAL_OWNER.lower()
    ]

    return filter_repositories(repositories)


def get_organization_repositories(org, token):
    """Obtiene todos los repositorios accesibles de una organización."""

    repositories = []
    page = 1

    while True:
        url = (
            f"{API_BASE}/orgs/{org}/repos"
            f"?type=all"
            f"&per_page=100"
            f"&page={page}"
        )

        batch = github_get(url, token)

        if not isinstance(batch, list):
            raise RuntimeError(
                f"Respuesta inesperada al consultar {org}."
            )

        repositories.extend(batch)

        if len(batch) < 100:
            break

        page += 1

    return filter_repositories(repositories)


def filter_repositories(repositories):
    """Elimina duplicados, forks y repositorios excluidos."""

    unique_repositories = {
        repo["full_name"].lower(): repo
        for repo in repositories
    }

    return [
        repo
        for repo in unique_repositories.values()
        if not repo.get("fork", False)
        and repo["full_name"].lower() not in {
            name.lower() for name in EXCLUDED_REPOSITORIES
        }
    ]


# ============================================================
# 4. EXCLUSIONES DE LINGUIST
# ============================================================
#
# Esta sección es una guía. Las reglas reales se configuran
# en un archivo llamado .gitattributes en cada repositorio.
#
# EJEMPLOS DE REGLAS PARA .gitattributes:
#
# 1. EXCLUIR CARPETAS COMPLETAS:
#
#    docs/**              linguist-documentation
#    node_modules/**      linguist-vendored
#    dist/**              linguist-generated
#
# 2. EXCLUIR ARCHIVOS POR EXTENSIÓN:
#
#    *.min.js             linguist-generated
#    *.min.css            linguist-generated
#    *.generated.py       linguist-generated
#
# 3. EXCLUIR UN ARCHIVO CONCRETO:
#
#    ruta/archivo.py      linguist-generated
#
# 4. EXCLUIR UNA CARPETA DE DOCUMENTACIÓN:
#
#    documentation/**     linguist-documentation
#
# TIPOS DE EXCLUSIÓN:
#
#    linguist-vendored       Dependencias y código de terceros.
#    linguist-generated      Código generado o compilado.
#    linguist-documentation  Documentación.
#
# IMPORTANTE:
# - El archivo .gitattributes debe estar en cada repositorio
#   donde queramos aplicar las reglas.
# - Hay que subirlo mediante commit y push.
# - Las reglas pueden afectar a carpetas completas o archivos.
# - No basta con escribirlas en este script.
#
# EXCLUIR UN REPOSITORIO ENTERO:
#
# Utilizar EXCLUDED_REPOSITORIES en la configuración inicial.
# Añadir el nombre completo: propietario/repositorio.
#
# ============================================================


# ============================================================
# 5. CALCULAR LOS LENGUAJES
# ============================================================

def calculate_languages(repositories, token):
    """Suma los bytes de cada lenguaje en los repositorios."""

    totals = defaultdict(int)

    for repository in repositories:
        owner = repository["owner"]["login"]
        name = repository["name"]

        url = f"{API_BASE}/repos/{owner}/{name}/languages"

        languages = github_get(url, token)

        if not isinstance(languages, dict):
            raise RuntimeError(
                f"Respuesta inesperada de lenguajes: {owner}/{name}"
            )

        for language, byte_count in languages.items():
            totals[language] += byte_count

    return dict(totals)


def merge_languages(*language_groups):
    """Combina los resultados de varios grupos de lenguajes."""

    totals = defaultdict(int)

    for group in language_groups:
        for language, byte_count in group.items():
            totals[language] += byte_count

    return dict(totals)


# ============================================================
# 6. GENERAR TARJETAS SVG
# ============================================================


def generate_svg(languages, repository_count, title, subtitle):
    """Genera una tarjeta SVG con la paleta Nord."""

    total_bytes = sum(languages.values())

    if total_bytes <= 0:
        raise RuntimeError(
            f"No hay datos de lenguajes para generar: {title}"
        )

    ordered = sorted(
        languages.items(),
        key=lambda item: item[1],
        reverse=True,
    )[:MAX_LANGUAGES]

    max_bytes = max(value for _, value in ordered)

    width = 680
    row_height = 42
    height = 155 + len(ordered) * row_height

    elements = []

    elements.append(
        f'<svg xmlns="http://www.w3.org/2000/svg" '
        f'width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" '
        f'role="img" aria-labelledby="title desc">'
    )

    # Fondo y borde
    elements.append(
        f'<title id="title">{html.escape(title)}</title>'
        f'<desc id="desc">'
        f'Distribución de lenguajes en {repository_count} repositorios.'
        f'</desc>'
        f'<rect width="100%" height="100%" rx="14" '
        f'fill="{BACKGROUND_COLOR}" '
        f'stroke="{BORDER_COLOR}" stroke-width="1.5"/>'
    )

    # Título
    elements.append(
        '<text x="28" y="39" '
        f'fill="{TEXT_COLOR}" '
        'font-size="21" font-weight="bold" '
        'font-family="Segoe UI, Arial, sans-serif">'
        f'{html.escape(title)}'
        '</text>'
    )

    # Subtítulo
    elements.append(
        '<text x="28" y="62" '
        f'fill="{SECONDARY_TEXT_COLOR}" '
        'font-size="12" '
        'font-family="Segoe UI, Arial, sans-serif">'
        f'{html.escape(subtitle)}'
        '</text>'
    )

    # Número de repositorios
    elements.append(
        f'<text x="{width - 28}" y="39" '
        'text-anchor="end" '
        f'fill="{ACCENT_COLOR}" '
        'font-size="12" '
        'font-family="Segoe UI, Arial, sans-serif">'
        f'{repository_count} repositorios'
        '</text>'
    )

    # Configuración de las barras
    bar_x = 175
    bar_width = 330
    bar_height = 9

    for index, (language, byte_count) in enumerate(ordered):

        y = 105 + index * row_height
        percentage = byte_count / total_bytes * 100

        color = COLORS.get(
            language,
            FALLBACK_COLORS[index % len(FALLBACK_COLORS)]
        )

        safe_language = html.escape(language)

        # Indicador de color
        elements.append(
            f'<circle cx="35" cy="{y - 5}" '
            f'r="5" fill="{color}"/>'
        )

        # Nombre del lenguaje
        elements.append(
            f'<text x="49" y="{y}" '
            f'fill="{TEXT_COLOR}" '
            'font-size="13" '
            'font-family="Segoe UI, Arial, sans-serif">'
            f'{safe_language}</text>'
        )

        # Fondo de la barra
        elements.append(
            f'<rect x="{bar_x}" y="{y - 11}" '
            f'width="{bar_width}" height="{bar_height}" '
            f'rx="4.5" fill="{BAR_BACKGROUND_COLOR}"/>'
        )

        # Barra proporcional
        elements.append(
            f'<rect x="{bar_x}" y="{y - 11}" '
            f'width="{bar_width * byte_count / max_bytes:.2f}" '
            f'height="{bar_height}" '
            f'rx="4.5" fill="{color}"/>'
        )

        # Porcentaje
        elements.append(
            f'<text x="{width - 28}" y="{y}" '
            'text-anchor="end" '
            f'fill="{SECONDARY_TEXT_COLOR}" '
            'font-size="12" '
            'font-family="Segoe UI, Arial, sans-serif">'
            f'{percentage:.1f}%</text>'
        )

    elements.append("</svg>")

    return "\n".join(elements)



# ============================================================
# 7. GUARDAR LOS ARCHIVOS SVG
# ============================================================

def save_svg(output, content):
    """Guarda el SVG mediante un archivo temporal."""

    output.parent.mkdir(parents=True, exist_ok=True)

    temporary_output = output.with_suffix(".svg.tmp")

    temporary_output.write_text(
        content,
        encoding="utf-8"
    )

    temporary_output.replace(output)


# ============================================================
# 8. EJECUCIÓN PRINCIPAL
# ============================================================

def main():

    required_tokens = {
        "STATS_TOKEN_PERSONAL": TOKEN_PERSONAL,
        "STATS_TOKEN_1DAM": TOKEN_1DAM,
        "STATS_TOKEN_2DAM": TOKEN_2DAM,
    }

    for name, value in required_tokens.items():
        if not value:
            raise RuntimeError(
                f"No se ha encontrado el secreto {name}."
            )

    print("Consultando repositorios personales...")

    personal_repositories = get_personal_repositories()

    print(
        f"Repositorios personales: {len(personal_repositories)}"
    )

    print(f"Consultando organización {ORG_1DAM}...")

    repositories_1dam = get_organization_repositories(
        ORG_1DAM,
        TOKEN_1DAM
    )

    print(
        f"Repositorios 1DAM: {len(repositories_1dam)}"
    )

    print(f"Consultando organización {ORG_2DAM}...")

    repositories_2dam = get_organization_repositories(
        ORG_2DAM,
        TOKEN_2DAM
    )

    print(
        f"Repositorios 2DAM: {len(repositories_2dam)}"
    )

    class_repositories = {
        repo["full_name"].lower(): repo
        for repo in repositories_1dam + repositories_2dam
    }

    class_repositories = list(class_repositories.values())

    if not personal_repositories:
        raise RuntimeError(
            "No se han encontrado repositorios personales."
        )

    if not class_repositories:
        raise RuntimeError(
            "No se han encontrado repositorios académicos."
        )

    print("Calculando lenguajes personales...")

    personal_languages = calculate_languages(
        personal_repositories,
        TOKEN_PERSONAL
    )

    print("Calculando lenguajes académicos de 1DAM...")

    languages_1dam = calculate_languages(
        repositories_1dam,
        TOKEN_1DAM
    )

    print("Calculando lenguajes académicos de 2DAM...")

    languages_2dam = calculate_languages(
        repositories_2dam,
        TOKEN_2DAM
    )

    class_languages = merge_languages(
        languages_1dam,
        languages_2dam
    )

    print("Preparando las dos tarjetas...")

    class_svg = generate_svg(
        class_languages,
        len(class_repositories),
        "Lenguajes de proyectos académicos",
        "1DAM + 2DAM · Repositorios de clase"
    )

    personal_svg = generate_svg(
        personal_languages,
        len(personal_repositories),
        "Lenguajes de proyectos personales",
        "Lucia-C-M · Repositorios propios"
    )

    # Primero se generan ambas tarjetas.
    # Solo se guardan cuando las dos se han generado correctamente.

    save_svg(OUTPUT_CLASS, class_svg)
    save_svg(OUTPUT_PERSONAL, personal_svg)

    print("Tarjetas generadas correctamente:")
    print(f"  - {OUTPUT_CLASS}")
    print(f"  - {OUTPUT_PERSONAL}")


if __name__ == "__main__":
    main()
