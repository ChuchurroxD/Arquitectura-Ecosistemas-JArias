# Arquitectura · CaféDMC

Diagramas C4 (niveles 1 y 2) del sistema de pedidos. Stack según [ADR-0001](adr/0001-stack.md).

## 1. Contexto (C4 nivel 1)

Quién usa el sistema y para qué.

```mermaid
flowchart LR
    cliente["👤 Cliente<br/>de la cafetería"]
    dev["👤 Desarrollador"]
    agente["🤖 Agente IA"]
    sistema["CaféDMC<br/>Sistema de pedidos"]

    cliente -->|"hace pedidos"| sistema
    dev -->|"desarrolla y opera"| sistema
    dev -->|"delega tareas"| agente
    agente -->|"consulta y modifica"| sistema
```

## 2. Contenedores (C4 nivel 2)

Piezas que se ejecutan y cómo se comunican. El agente IA **lee** la base vía MCP
en solo lectura, pero toda **escritura** pasa por la API, para que se apliquen la
validación de stock y el cálculo del total.

```mermaid
flowchart LR
    cliente["👤 Cliente"]
    agente["🤖 Agente IA"]

    subgraph cafedmc["CaféDMC"]
        ui["Pantalla<br/>Streamlit"]
        subgraph api["API FastAPI"]
            catalogo["Contexto<br/>Catálogo"]
            pedidos["Contexto<br/>Pedidos"]
        end
        db[("SQLite")]
    end

    mcp["Servidores MCP"]

    cliente -->|"usa"| ui
    ui -->|"HTTP/JSON"| api
    catalogo -->|"SQL"| db
    pedidos -->|"SQL"| db

    agente -->|"herramientas"| mcp
    mcp -->|"solo lectura"| db
    mcp -->|"escrituras HTTP"| api
```
