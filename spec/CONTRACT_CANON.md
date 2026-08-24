# CONTRACT_CANON

## Regla dura

- Este archivo es el índice narrativo del canon contractual GSP 0.3.0.
- `core/gsp/schemas/schema-registry.json` es el registry ejecutable canónico.
- Cada `path` del registry se resuelve contra su `resolution_base: core/gsp`.
- `core/gsp/openapi/gsp-control-plane.openapi.yaml` publica las fronteras HTTP
  del control plane y referencia los mismos schemas core aplicables.
- Ninguna implementación consumidora puede reducir, renombrar o duplicar estas
  definiciones como autoridad pública rival.
- RAG aporta evidencia; no concede permisos, selecciona herramientas ni autoriza
  acciones.

## Contratos core canónicos

| Contrato | Path |
|---|---|
| `RetrievalRequest` | `core/gsp/schemas/retrieval.request.schema.json` |
| `EvidenceBundle` | `core/gsp/schemas/evidence.bundle.schema.json` |
| `SemanticCompilationRequest` | `core/gsp/schemas/semantic-compilation.request.schema.json` |
| `OntologySnapshot` | `core/gsp/schemas/ontology.snapshot.schema.json` |
| `CandidateBundle` | `core/gsp/schemas/candidate.bundle.schema.json` |
| `CompilationBundle` | `core/gsp/schemas/compilation.bundle.schema.json` |
| `ValidationReport` | `core/gsp/schemas/validation.report.schema.json` |
| `UncertaintyMap` | `core/gsp/schemas/uncertainty.map.schema.json` |
| `CompilationFeedback` | `core/gsp/schemas/compilation.feedback.schema.json` |
| `MemoryNote` | `core/gsp/schemas/memory.note.schema.json` |
| `MemoryWriteProposal` | `core/gsp/schemas/memory.write.proposal.schema.json` |
| `MemoryCommit` | `core/gsp/schemas/memory.commit.schema.json` |
| `SessionState` | `core/gsp/schemas/session.state.schema.json` |
| `ContextPlan` | `core/gsp/schemas/context.plan.schema.json` |
| `TaskProjectionRequest` | `core/gsp/schemas/task.projection.request.schema.json` |
| `TaskProjectionBundle` | `core/gsp/schemas/task.projection.bundle.schema.json` |
| `EpisodicEvent` | `core/gsp/schemas/episodic.event.schema.json` |
| `Checkpoint` | `core/gsp/schemas/checkpoint.schema.json` |
| `ToolExecution` | `core/gsp/schemas/tool.execution.schema.json` |
| `ActionTrace` | `core/gsp/schemas/action.trace.schema.json` |
| `AgenticActionProgramV2` | `core/gsp/schemas/agentic.action.program.schema.json` |
| `DeterministicAgenticRouteV2` | `core/gsp/schemas/deterministic.agentic.route.schema.json` |
| `AgenticActionProposalV2` | `core/gsp/schemas/agentic.action.proposal.schema.json` |

## Contratos auxiliares registrados

| Contrato | Path |
|---|---|
| `SupersessionRule` | `core/gsp/schemas/supersession.rule.schema.json` |
| `ForgettingPolicy` | `core/gsp/schemas/forgetting.policy.schema.json` |
| `AuthoritativeState` | `core/gsp/schemas/authoritative.state.schema.json` |
| `OpenLoop` | `core/gsp/schemas/open.loop.schema.json` |
| `ContextPlanRequest` | `core/gsp/schemas/context.plan.request.schema.json` |
| `CheckpointCreateRequest` | `core/gsp/schemas/checkpoint.create.request.schema.json` |
| `RestoreRequest` | `core/gsp/schemas/restore.request.schema.json` |
| `ToolSpec` | `core/gsp/schemas/tool.spec.schema.json` |
| `AgenticDecisionCommon` | `core/gsp/schemas/agentic.decision.common.schema.json` |

`common.schema.json` y `schema-registry.schema.json` son infraestructura
compartida de validación y resolución.

## Frontera agéntica

```text
TaskProjectionBundle
  → AgenticActionProgramV2
  → DeterministicAgenticRouteV2
  → AgenticActionProposalV2
  → finalización fail-closed
  → simulación o ejecución explícitamente autorizada
```

`clarify`, `abstain` y `escalate` contienen `actions=[]` y fundamentos
trazables. `act` contiene exactamente una acción; `plan`, dos o más. La
semántica completa vive en
[`../core/gsp/spec/24-AGENTIC-DECISION-GOVERNANCE.md`](../core/gsp/spec/24-AGENTIC-DECISION-GOVERNANCE.md).
