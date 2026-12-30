# Hello

`apm_pack` takes the project manifest (`apm.yml`), its lockfile
(`apm.lock.yaml`), the local skills under `skills/`, and the
already deployed `.agents/skills/rock-labels/SKILL.md` recorded in the lockfile.

From this directory, build the archive and request the directory and inventory.

```sh
bazel build //:plugin --output_groups=+directory,+packed_primitives
```

```text
bazel-bin/
├── plugin.tar.gz
├── plugin.primitives.json
└── plugin.plugin/
    ├── apm.lock.yaml
    ├── mcp.json
    ├── plugin.json
    └── skills/
        ├── Zebra/
        │   └── SKILL.md
        ├── rock-labels/
        │   └── SKILL.md
        └── sort-samples/
            └── SKILL.md
```

The archive contains the same files as `plugin.plugin/`, under a
`sample-sorting-0.1.0/` directory. The inventory records `schema_version: 1`
and lists each packed primitive by kind and path. The APM CLI generates `mcp.json` with an empty server map because this
project declares no MCP servers.
