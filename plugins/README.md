# RecallX declarative local-search plugins

RecallX accepts JSON manifests containing read-only local search actions. It does not execute third-party code. Install a trusted `.json` manifest from **Privacy Center → Local search plugins**. The [example manifest](examples/research.json) can be used as a starter.

## Manifest schema

```json
{
  "schema_version": 1,
  "id": "org.example.research",
  "name": "Research shortcuts",
  "version": "1.0.0",
  "description": "Shortcuts for common research searches.",
  "permissions": ["search:read"],
  "actions": [{ "id": "papers", "label": "Research papers", "query": "research literature findings", "filters": { "category": "Document" } }]
}
```

The only supported permission is `search:read`. Actions run against RecallX's local keyword index and may filter by category or file extension. Manifests are limited to 64 KB and strictly validated. Arbitrary code, extra fields, URLs, unknown permissions, and unsupported filters are rejected. Users confirm installation and can remove plugins in Privacy Center.

## Future extension points

Parser or model adapters require a cross-platform OS sandbox before they can run safely. Any later plugin system must deny unrestricted filesystem, shell, database, and network access, and must validate message sizes, timeouts, output schemas, and plugin signatures.
