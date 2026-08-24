# Fixtures

Todos los fixtures usan envelope:

```yaml
meta:
  fixture_id: string
  category: contract | conformance | golden | metamorphic | memory | runtime | safety | chaos | performance
  task_type: string
  source_docs: list[string]
  expected_behavior: string
  expected_contracts: list[string]
  severity_if_fail: p0 | p1 | p2 | p3
payload: object         # solo en fixtures contractuales
invalid_reason: string  # solo en fixtures inválidos
```

Los fixtures goldens fijan `seed`, snapshots iniciales, schemas activos, profiles y expected outputs.

`conformance/` contiene casos contractuales adicionales de gobernanza agéntica.
Son sintéticos, nuevos y públicos; no son development ni held-out. Cada frontera
incluye un caso mínimo, uno completo y tres inválidos, incluido un rechazo
semántico por referencias cruzadas.
