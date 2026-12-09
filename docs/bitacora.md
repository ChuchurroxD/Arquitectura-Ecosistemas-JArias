# Bitácora de evidencias · Jorge Arias Tandaypan

## Sesión 1 · 2026-12-09
- Captura: `poetry run python --version` y `poetry env info --path` → Python 3.12.16 y entorno en `.venv` dentro del repo.

  ![Python y ruta del entorno](img/s1-01-poetry-env.png)

- Captura: el agente responde el comando de pruebas → Claude Code (sesión nueva, con CLAUDE.md → @AGENTS.md) respondió `poetry run pytest -q` y citó las reglas de AGENTS.md. Señaló que AGENTS.md no dice dónde van las reglas de negocio.

  ![Agente responde el comando de pruebas](img/s1-02-agente-pruebas.png)

- Captura: diagrama de contenedores renderizado → `docs/arquitectura.md` en la vista previa de VS Code (extensión Markdown Preview Mermaid Support): C4 nivel 1 (contexto) y nivel 2 (contenedores).

  ![Diagramas C4 renderizados](img/s1-03-diagrama-c4.png)

- Error que tuve y cómo lo resolví: Python del sistema era 3.9.6. El Python 3.12 de Homebrew falló al instalar Poetry (`Symbol not found: _XML_SetAllocTrackerActivationThreshold` en pyexpat, incompatible con el libexpat de macOS 26.2). Lo resolví instalando Python 3.12 autocontenido con `uv python install 3.12` y usando ese Python para el instalador de Poetry y para crear `.venv`.
- Qué corregí de lo que propuso el agente:
