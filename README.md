# rules_apm

Bazel rules for [Microsoft APM](https://github.com/microsoft/apm), the Agent Package Manager.

The goal: an agent plugin (skills, hooks, rules, MCP configuration) described by an `apm.yml` becomes an ordinary, hermetic Bazel build output that other targets can depend on, for example a container image layer that installs the plugin into an agent harness.

**Status: empty. Design first.** See the first issue for the design brief and the test plan. Nothing here is usable yet.

## Direction

1. A first version that is deliberately simple and works: a pinned APM binary fetched by checksum, and one rule that packs a plugin folder into a file target.
2. Then the version worth keeping: a bzlmod module, a proper toolchain for each platform, lockfile-respecting builds with no network at build time, tests, examples and documentation.

## License

Apache 2.0. See `LICENSE`.
