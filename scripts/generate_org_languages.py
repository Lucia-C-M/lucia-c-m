
import json
import os
import html
import urllib.request
import urllib.error
from pathlib import Path
from collections import defaultdict

# ============================================================
# ESTADÍSTICAS GLOBALES DE LENGUAJES DE GITHUB
# ============================================================
#
# Este script obtiene información sobre los lenguajes utilizados
# en los repositorios accesibles mediante la GitHub REST API.
#
# El objetivo es generar estadísticas independientes para:
#
# 1. Proyectos académicos:
#    Repositorios de las organizaciones 1DAM y 2DAM.
#
# 2. Proyectos personales:
#    Repositorios propios de la cuenta personal.
#
# CRITERIOS DE INCLUSIÓN:
# - Repositorios públicos, privados e internos accesibles.
# - Repositorios propios y de las organizaciones seleccionadas.
#
# CRITERIOS DE EXCLUSIÓN:
# - Repositorios que sean forks.
# - Dependencias, código generado y documentación,
#   según las reglas configuradas en .gitattributes.
#
# RESULTADO:
# - Dos tarjetas SVG generadas automáticamente.
# - Actualización programada mediante GitHub Actions.
#
# AUTENTICACIÓN:
# - Los tokens se almacenan en GitHub Secrets.
# - Nunca se incluyen credenciales directamente en el código.
#
# ============================================================


# ============================================================
# 1. CONFIGURACIÓN
# ============================================================

TOKEN = os.environ.get("STATS_TOKEN")

OUTPUT = Path("profile/top-langs.svg")

API_BASE = "https://api.github.com"
API_VERSION = "2022-11-28"

MAX_LANGUAGES = 10

# Paleta Tokyo Night
COLORS = {
    "Python": "#ff9e64",
    "JavaScript": "#e0af68",
    "TypeScript": "#7aa2f7",
    "HTML": "#f7768e",
    "CSS": "#bb9af7",
    "Java": "#f7768e",
    "C": "#7dcfff",
    "C++": "#e0af68",
    "C#": "#9ece6a",
    "PHP": "#bb9af7",
    "SQL": "#7dcfff",
    "Shell": "#9ece6a",
    "PowerShell": "#7aa2f7",
    "Jupyter Notebook": "#ff9e64",
    "Kotlin": "#bb9af7",
    "Go": "#7dcfff",
    "Rust": "#f7768e",
}

FALLBACK_COLORS = [
    "#7aa2f7", "#bb9af7", "#7dcfff",
    "#9ece6a", "#e0af68", "#f7768e",
]


# ============================================================
# 2. PETICIONES A LA API DE GITHUB
# ============================================================

def github_get(url):
    """Realiza una petición autenticada a la API de GitHub."""

    request = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {TOKEN}",
            "X-GitHub-Api-Version": API_VERSION,
            "User-Agent": "Organization-Languages-Stats",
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
# 3. OBTENER TODOS LOS REPOSITORIOS ACCESIBLES
# ============================================================

def get_repositories():
    repositories = []
    page = 1

    while True:
        url = (
            f"{API_BASE}/user/repos"
            f"?visibility=all"
            f"&affiliation=owner,collaborator,organization_member"
            f"&per_page=100"
            f"&page={page}"
        )

        batch = github_get(url)

        if not isinstance(batch, list):
            raise RuntimeError(
                "La respuesta de repositorios no tiene el formato esperado."
            )

        repositories.extend(batch)

        if len(batch) < 100:
            break

        page += 1

    # Evitar duplicados.
    unique_repositories = {
        repo["full_name"].lower(): repo
        for repo in repositories
    }

    # Excluir forks.
    repositories = [
        repo for repo in unique_repositories.values()
        if not repo.get("fork", False)
    ]

    return repositories


# ============================================================
# 4. SUMAR LOS BYTES DE CADA LENGUAJE
# ============================================================

        # ============================================================
        # NOTAS: EXCLUSIONES DE LINGUIST
        # ============================================================
        #
        # IMPORTANTE:
        # Las reglas de exclusión NO se aplican escribiéndolas aquí.
        # Este bloque es únicamente una guía de referencia.
        #
        # Para aplicar exclusiones a archivos o carpetas concretas,
        # hay que crear un archivo REAL llamado ".gitattributes"
        # en la raíz del repositorio correspondiente.
        #
        # EJEMPLOS DE REGLAS PARA .gitattributes:
        #
        # 1. EXCLUIR UNA CARPETA COMPLETA:
        #
        #    docs/**              linguist-documentation
        #    node_modules/**      linguist-vendored
        #    dist/**              linguist-generated
        #
        # 2. EXCLUIR ARCHIVOS POR SU EXTENSIÓN:
        #
        #    *.min.js             linguist-generated
        #    *.min.css            linguist-generated
        #    *.generated.py       linguist-generated
        #
        # 3. EXCLUIR UN ARCHIVO CONCRETO:
        #
        #    ruta/archivo.py      linguist-generated
        #
        # 4. EXCLUIR UNA CARPETA CONCRETA DE DOCUMENTACIÓN:
        #
        #    documentation/**     linguist-documentation
        #
        # TIPOS DE EXCLUSIÓN:
        #
        #    linguist-vendored       Dependencias y código de terceros.
        #    linguist-generated      Código generado o compilado.
        #    linguist-documentation  Documentación.
        #
        # A TENER EN CUENTA:
        #
        # - El archivo .gitattributes debe estar en cada repositorio
        #   donde queramos aplicar esas reglas.
        # - Hay que subirlo mediante commit y push.
        # - Las reglas pueden afectar a carpetas completas o a archivos
        #   individuales.
        # - No basta con copiar estas reglas en este archivo Python.
        #
        # EXCLUIR UN REPOSITORIO ENTERO:
        #
        # Para excluir un repositorio completo de las estadísticas,
        # es preferible añadir su nombre a una lista de exclusión
        # en la configuración de este script.
        #
        # Ejemplo orientativo:
        #
        # EXCLUDED_REPOSITORIES = {
        #     "usuario/repositorio",
        #     "organizacion/repositorio",
        # }
        #
        # ============================================================

def calculate_languages(repositories):
    totals = defaultdict(int)

    for repository in repositories:
        owner = repository["owner"]["login"]
        name = repository["name"]

        url = (
            f"{API_BASE}/repos/{owner}/{name}/languages"
        )

        languages = github_get(url)

        for language, byte_count in languages.items():
            totals[language] += byte_count

    return dict(totals)


# ============================================================
# 5. GENERAR LA TARJETA SVG
# ============================================================

def generate_svg(languages, repository_count):

    total_bytes = sum(languages.values())

    if total_bytes <= 0:
        raise RuntimeError(
            "No se han encontrado datos de lenguajes. "
            "No se modificará la tarjeta existente."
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

    elements.append("""
      <title id="title">Lenguajes de programación de 2DAM-Lucía-Cabadas</title>
      <desc id="desc">Distribución de lenguajes en los repositorios privados de la organización.</desc>
      <rect width="100%" height="100%" rx="14"
            fill="#1a1b26" stroke="#414868"/>
    """)

    elements.append("""
      <text x="28" y="39" fill="#c0caf5"
            font-size="21" font-weight="bold"
            font-family="Segoe UI, Arial, sans-serif">
        Top Languages
      </text>
      <text x="28" y="62" fill="#a9b1d6"
            font-size="12"
            font-family="Segoe UI, Arial, sans-serif">
        2DAM-Lucia-Cabadas · All accessible repositories
      </text>
    """)

    elements.append(
        f'<text x="{width - 28}" y="39" text-anchor="end" '
        f'fill="#7aa2f7" font-size="12" '
        f'font-family="Segoe UI, Arial, sans-serif">'
        f'{repository_count} repositories'
        f'</text>'
    )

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

        elements.append(
            f'<circle cx="35" cy="{y - 5}" r="5" fill="{color}"/>'
        )

        elements.append(
            f'<text x="49" y="{y}" fill="#c0caf5" '
            f'font-size="13" '
            f'font-family="Segoe UI, Arial, sans-serif">'
            f'{safe_language}</text>'
        )

        elements.append(
            f'<rect x="{bar_x}" y="{y - 11}" '
            f'width="{bar_width}" height="{bar_height}" '
            f'rx="4" fill="#292e42"/>'
        )

        elements.append(
            f'<rect x="{bar_x}" y="{y - 11}" '
            f'width="{bar_width * byte_count / max_bytes:.2f}" '
            f'height="{bar_height}" rx="4" fill="{color}"/>'
        )

        elements.append(
            f'<text x="{width - 28}" y="{y}" '
            f'text-anchor="end" fill="#a9b1d6" '
            f'font-size="12" '
            f'font-family="Segoe UI, Arial, sans-serif">'
            f'{percentage:.1f}%</text>'
        )

    elements.append("</svg>")

    return "\n".join(elements)


# ============================================================
# 6. EJECUCIÓN PRINCIPAL
# ============================================================

def main():

    if not TOKEN:
        raise RuntimeError(
            "No se ha encontrado el secreto STATS_TOKEN."
        )

    print("Consultando repositorios accesibles de GitHub...")

    repositories = get_repositories()
    
    print(
        f"Repositorios accesibles encontrados: "
        f"{len(repositories)}"
    )

    if not repositories:
        raise RuntimeError(
            "No se han encontrado repositorios accesibles. "
            "Se conserva la tarjeta anterior."
        )

    languages = calculate_languages(repositories)

    print("Lenguajes encontrados:")

    for language, byte_count in sorted(
        languages.items(),
        key=lambda item: item[1],
        reverse=True,
    ):
        print(f"  {language}: {byte_count:,} bytes")

    svg = generate_svg(
        languages,
        len(repositories)
    )

    OUTPUT.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    temporary_output = OUTPUT.with_suffix(".svg.tmp")

    temporary_output.write_text(
        svg,
        encoding="utf-8"
    )

    temporary_output.replace(OUTPUT)

    print(f"Tarjeta generada correctamente: {OUTPUT}")


if __name__ == "__main__":
    main()
