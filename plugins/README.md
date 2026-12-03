# Plugin architecture proposal

This directory documents a future extension system. RecallX does not execute third-party plugin code today.

## Planned manifest

```json
{
  "id": "example.markdown-metadata",
  "name": "Markdown metadata parser",
  "version": "0.1.0",
  "apiVersion": 1,
  "entryPoint": "plugin.py",
  "permissions": ["read_selected_files"],
  "fileExtensions": [".md"]
}
```

Planned extension points are content parsers, metadata extractors, search providers, and local AI adapters. Plugins must declare each capability and file type before installation.

## Required isolation before execution is enabled

- Run each plugin in a separate, resource-limited process with a versioned JSON-lines protocol.
- Pass only the selected file bytes or metadata for the current operation; deny arbitrary filesystem, network, shell, and database access by default.
- Require explicit per-plugin consent for additional permissions and provide a visible disable/uninstall control.
- Validate protocol payload sizes, timeouts, output schemas, and plugin signatures; terminate plugins that exceed limits.
- Never let plugin output bypass RecallX's untrusted-document handling or source citation requirements.

The executable host, installer, permissions UI, SDK, sample plugin, and compatibility guarantees remain future work. Contributions should first propose the protocol and threat model in an issue.
