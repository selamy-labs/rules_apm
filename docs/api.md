<!-- Generated with Stardoc: http://skydoc.bazel.build -->

Build portable Agent Plugin bundles using Microsoft APM.

<a id="apm_pack"></a>

## apm_pack

<pre>
load("@rules_apm//apm:defs.bzl", "apm_pack")

apm_pack(<a href="#apm_pack-name">name</a>, <a href="#apm_pack-srcs">srcs</a>, <a href="#apm_pack-lockfile">lockfile</a>, <a href="#apm_pack-manifest">manifest</a>)
</pre>

Packs a locked APM project in Agent Plugins v1 format.

The default output is `<name>.tar.gz`. The `directory` and `packed_primitives`
output groups expose `<name>.plugin/` and `<name>.primitives.json`.

The manifest must declare a `dependencies` mapping, which may be empty. Declare
all local plugin files and any deployed files referenced by the lockfile in
`srcs`. APM pack uses those files directly with marketplace output disabled.

**ATTRIBUTES**


| Name  | Description | Type | Mandatory | Default |
| :------------- | :------------- | :------------- | :------------- | :------------- |
| <a id="apm_pack-name"></a>name |  A unique name for this target.   | <a href="https://bazel.build/concepts/labels#target-names">Name</a> | required |  |
| <a id="apm_pack-srcs"></a>srcs |  Plugin sources and deployed dependency files, relative to the manifest directory.   | <a href="https://bazel.build/concepts/labels">List of labels</a> | optional |  `[]`  |
| <a id="apm_pack-lockfile"></a>lockfile |  Project lockfile from APM, staged as `apm.lock.yaml`.   | <a href="https://bazel.build/concepts/labels">Label</a> | required |  |
| <a id="apm_pack-manifest"></a>manifest |  APM project manifest, staged as `apm.yml`. Its directory defines the project root.   | <a href="https://bazel.build/concepts/labels">Label</a> | required |  |


<a id="ApmPackInfo"></a>

## ApmPackInfo

<pre>
load("@rules_apm//apm:defs.bzl", "ApmPackInfo")

ApmPackInfo(<a href="#ApmPackInfo-archive">archive</a>, <a href="#ApmPackInfo-directory">directory</a>, <a href="#ApmPackInfo-manifest_path">manifest_path</a>, <a href="#ApmPackInfo-packed_primitives">packed_primitives</a>)
</pre>

The Agent Plugin bundle produced by `apm_pack`.

**FIELDS**

| Name  | Description |
| :------------- | :------------- |
| <a id="ApmPackInfo-archive"></a>archive |  The Agent Plugin `.tar.gz` File, also available via DefaultInfo.    |
| <a id="ApmPackInfo-directory"></a>directory |  The unpacked plugin as a Bazel directory File.    |
| <a id="ApmPackInfo-manifest_path"></a>manifest_path |  The plugin manifest path relative to the directory root.    |
| <a id="ApmPackInfo-packed_primitives"></a>packed_primitives |  A JSON File with a sorted list of directory-relative primitive file paths.    |
