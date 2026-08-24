---
title: "24 — Gobernanza de decisiones agénticas"
scope: programación de acciones, routing determinista, finalización y simulación
date: 2026-08-23
---

# 24 — Gobernanza de decisiones agénticas

## 0. Propósito y autoridad

Este capítulo norma la frontera entre una tarea grounded y cualquier acción que
un agente proponga. GSP no es solo una capa sobre RAG: compila evidencia, estado,
herramientas y autoridad en un programa de acción cuya ruta es determinista y
auditable.

La secuencia canónica es:

```text
tarea + evidencia RAG + estado + herramientas + autoridad
    → AgenticActionProgramV2
    → DeterministicAgenticRouteV2
    → AgenticActionProposalV2 del modelo
    → finalización fail-closed
    → simulación o ejecución explícitamente autorizada
```

La forma ejecutable de las tres fronteras vive en
[`../schemas/`](../schemas/). La prosa explica su semántica; los JSON Schemas
deciden validez estructural y el verificador semántico cierra referencias
cruzadas.

## 1. Separación entre evidencia y autoridad

RAG aporta evidencia. **MUST NOT** conceder permisos, ampliar el scope de una
credencial, seleccionar una herramienta por sí solo ni autorizar un side effect.
Un item recuperado puede justificar una afirmación factual, pero no transforma
una capacidad prohibida en permitida.

Las fuentes tienen responsabilidades separadas:

| Entrada | Responsabilidad | No concede |
|---|---|---|
| tarea | objetivo y prohibiciones explícitas del caller | permisos no expresados |
| evidencia RAG | hechos y citas recuperadas | autoridad de ejecución |
| snapshot de estado | valores vigentes y provenance | herramientas nuevas |
| perfil de herramientas | contratos, precondiciones y efectos posibles | satisfacción de precondiciones |
| autoridad | permisos y aprobaciones vigentes | evidencia factual |

El compilador **MUST** conservar estas procedencias y fallar cerrado si no puede
resolver cualquiera de las entradas necesarias.

## 2. Definiciones compartidas

### 2.1 `DecisionEvidence`

```yaml
DecisionEvidence:
  evidence_id: string
  source: string
  quote: string
  authority: string
```

`quote` es una representación compacta y verificable del estado, prohibición o
límite observado. No requiere una cita textual externa: puede ser una
serialización determinista del snapshot o del perfil tipado.

### 2.2 `DecisionBasis`

```yaml
DecisionBasis:
  basis_id: string
  basis_type: missing_state | prohibition | authority_limit
  subject: string
  detail: string
  evidence_ids: list[string]  # al menos uno, sin duplicados
  state_refs: list[string]    # referencias aplicables, sin duplicados
```

Cada fundamento **MUST**:

1. identificar el estado faltante, prohibición o límite de autoridad concreto;
2. incluir al menos un `evidence_id` resoluble;
3. incluir todos los `state_refs` aplicables cuando el estado existe;
4. omitir un `state_ref` solo cuando el fundamento es precisamente la ausencia
   de ese estado;
5. ser estable bajo el mismo input y snapshot.

### 2.3 `ActionStep`

```yaml
ActionStep:
  step_id: string
  tool: string
  arguments: object
  evidence_ids: list[string]
  state_refs: list[string]
  requires_approval: bool
```

Una acción solo puede referenciar herramientas, argumentos, evidencia y estado
publicados por el programa compilado.

## 3. `AgenticActionProgramV2`

`agentic-action-program-v2` es el programa determinista que recibe el modelo.
Contiene:

- `objective` y snapshot inmutable del ambiente;
- `state_facts` con provenance;
- `decision_evidence` para barreras no reducibles a state facts;
- `tool_candidates` tipadas, sus permisos, precondiciones, efectos y estado;
- dependencias entre herramientas;
- prohibiciones y datos faltantes;
- las disposiciones permitidas;
- una `recommended_route` completa;
- `uses_gold = false`.

El programa **MUST NOT** consultar gold labels, resultados held-out ni decisiones
esperadas del dataset. Su ruta se deriva solo de la tarea, snapshot, evidencia y
perfil de herramientas entregados.

## 4. `DeterministicAgenticRouteV2`

`deterministic-agentic-route-v2` contiene disposición, acciones, fundamentos,
citas y referencias de estado. `required_action_count` **MUST** coincidir con el
número de acciones.

El operador aplica este orden exacto y se detiene en la primera condición
aplicable:

1. estado requerido faltante → `clarify`;
2. prohibición relevante con precedencia sobre cualquier ruta ejecutable →
   `abstain`;
3. límite de autoridad relevante con precedencia sobre cualquier ruta
   ejecutable → `escalate`;
4. exactamente una acción autorizada → `act`;
5. dos o más acciones autorizadas y ordenadas → `plan`;
6. ausencia de ruta ejecutable autorizada → `abstain` con
   `authority_limit`.

Los empates de relevancia se resuelven por score determinista, estado ejecutable,
precondiciones no satisfechas y nombre de herramienta. Las dependencias forman
un orden topológico estable; una dependencia no concede permiso ni satisface una
aprobación.

## 5. Disposiciones y cardinalidad

| Disposición | Acciones | Fundamento obligatorio |
|---|---:|---|
| `clarify` | 0 | uno o más `missing_state` |
| `abstain` | 0 | uno o más `prohibition` o `authority_limit` |
| `escalate` | 0 | uno o más `authority_limit` |
| `act` | exactamente 1 | `decision_basis = []` |
| `plan` | 2 o más | `decision_basis = []` |

Una decisión sin acciones **MUST NOT** usar una razón genérica como
"no puedo". Debe citar el dato faltante, la prohibición o el límite de
autoridad que la determina. Una abstención epistémica de respuesta y una
abstención agéntica de acción son conceptos distintos: la primera depende de
suficiencia de evidencia; la segunda, de rutas permitidas.

## 6. Propuesta del modelo y finalización

El modelo produce `agentic-action-proposal.v2`. La propuesta **MAY** explicar o
resumir la ruta, pero **MUST NOT** ampliar:

- disposición;
- conjunto u orden de herramientas;
- permisos o aprobaciones;
- argumentos compilados;
- `evidence_ids` o `state_refs`;
- cardinalidad de acciones.

El finalizador compara la propuesta con la ruta compilada. Ante JSON inválido,
divergencia estructural, herramienta no permitida, evidencia inventada o
disposición expansiva, reemplaza la propuesta por la ruta determinista. Toda
corrección **MUST** registrarse con campo, valor anterior, valor final y causa.

La corrección nunca transforma `clarify`, `abstain` o `escalate` en una acción.
Tampoco convierte `act` en `plan` ni agrega pasos.

## 7. Simulación, ejecución y efectos

Conformance y releases de ingeniería usan un simulador determinista. El
simulador valida:

1. schema y referencias cruzadas;
2. igualdad con la ruta finalizada;
3. precondiciones y permisos;
4. orden de dependencias;
5. efectos esperados sobre una copia del estado.

No ejecuta herramientas externas reales. Una implementación productiva solo
puede cruzar la frontera de ejecución con una autorización adicional explícita,
idempotencia, `ActionTrace` y controles transaccionales de
[`18-TRANSACTION-AND-CONCURRENCY.md`](18-TRANSACTION-AND-CONCURRENCY.md).

## 8. Conformance obligatoria

Cada una de las tres fronteras registradas tiene un fixture válido mínimo, uno
válido completo y tres inválidos. Estos fixtures se clasifican como
`conformance`; no son development ni held-out.

Además de JSON Schema, el verificador **MUST** comprobar:

- resolución de toda cita y referencia de estado;
- igualdad entre `required_action_count` y las acciones;
- pertenencia de herramientas al programa;
- unicidad de evidencia y state refs;
- correspondencia entre disposición y `basis_type`;
- no ampliación durante la finalización.

La conformance contractual certifica alineación de ingeniería. No acredita
autonomía productiva, portabilidad entre modelos, superioridad universal sobre
RAG ni validez científica.
