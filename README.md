# GSP Exact Specification

Especificación, contratos ejecutables y fixtures canónicos de Grounded Semantic
Pipeline (GSP). Este repositorio es la autoridad semántica y contractual; las
implementaciones consumidoras no pueden reducir ni reinterpretar sus schemas.

Snapshot público: `gsp-exact-2026.04.12`.

## Navegación

| Quiero... | Punto de entrada |
| --- | --- |
| entender GSP completo | [`core/gsp/spec/README.md`](core/gsp/spec/README.md) |
| estudiar la arquitectura | [`core/gsp/spec/01-ARCHITECTURE.md`](core/gsp/spec/01-ARCHITECTURE.md) |
| revisar Semantic Compilation | [`core/gsp/spec/03-SEMANTIC-COMPILATION.md`](core/gsp/spec/03-SEMANTIC-COMPILATION.md) |
| consultar contratos narrativos | [`core/gsp/spec/04-CONTRACTS.md`](core/gsp/spec/04-CONTRACTS.md) |
| usar contratos ejecutables | [`core/gsp/schemas/`](core/gsp/schemas/) |
| reproducir fixtures | [`core/gsp/fixtures/`](core/gsp/fixtures/) |
| consultar ontología | [`core/gsp/ontology/`](core/gsp/ontology/) |
| revisar OpenAPI | [`core/gsp/openapi/`](core/gsp/openapi/) |
| verificar integridad | [`HASH_MANIFEST.csv`](HASH_MANIFEST.csv) |

## Integridad

`HASH_MANIFEST.csv` enumera los archivos canónicos y sus SHA256. Un consumidor
debe verificar el manifiesto y los archivos antes de validar o producir un
artefacto GSP. Los archivos enumerados se publican byte por byte desde el
snapshot conservado; la envoltura raíz de este repositorio no los modifica.

La implementación de portfolio vive en
[`gsp-gemma-compiler`](https://github.com/gcatalansc/gsp-gemma-compiler) y fija
esta autoridad por tag, commit, SHA256 del archivo ZIP y SHA256 del manifiesto.

## Licencias

- Documentación Markdown: CC BY 4.0.
- Schemas, OpenAPI, fixtures, ontología serializada, perfiles y scripts: MIT.
- Véase [`NOTICE.md`](NOTICE.md) para la asignación exacta.

## English Summary

This repository is the exact semantic and contractual authority for GSP. Start
with `core/gsp/spec/README.md`; executable JSON Schemas, fixtures, ontology and
OpenAPI definitions live alongside the specification. Consumers must verify the
locked hash manifest and must not publish reduced GSP contracts.
