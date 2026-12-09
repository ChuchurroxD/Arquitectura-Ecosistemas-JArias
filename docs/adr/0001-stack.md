# ADR-0001: Stack tecnológico

- Estado: Aceptada
- Fecha: 2026-12-09

## Contexto
El equipo sabe Python. Cada alumno ejecuta el sistema en su laptop, sin Docker.
Los agentes de IA deben poder leer, probar y modificar el sistema con comandos sin ambigüedad.

## Decisión
Python 3.11+, Poetry, FastAPI + Pydantic, SQLite, Streamlit, pytest y ruff.

## Consecuencias
- (+) Un solo lenguaje; `poetry install` reproduce el entorno exacto gracias a `poetry.lock`.
- (+) Pydantic y OpenAPI dan contratos explícitos que el agente lee y respeta.
- (+) SQLite es un archivo: sin servidor que instalar ni credenciales que gestionar.
- (+) pytest y ruff dan al agente una señal clara de "terminado": pruebas y estilo en verde.
- (−) SQLite admite un solo escritor a la vez: no sirve para muchos usuarios concurrentes.
- (−) Streamlit sirve para pantallas internas, no para una interfaz pública a medida.
- (−) FastAPI no trae admin ni ORM: el acceso a datos lo escribimos nosotros (SQL parametrizado).

## Alternativas consideradas
- **Django**: trae ORM y admin, pero impone mucha convención implícita ("magia")
  que el agente debe adivinar y un proyecto más grande de leer. Descartado.
- **PostgreSQL**: mejor concurrencia, pero exige instalar y operar un servidor en cada
  laptop (o Docker, excluido). Descartado por ahora.

## Revisión
Reevaluar SQLite si el sistema pasa a tener varios usuarios escribiendo a la vez
o se despliega en un servidor compartido.
