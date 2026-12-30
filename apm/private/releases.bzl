"""Published archives for the pinned upstream CLI."""

visibility(["//", "//apm/toolchains"])

APM_VERSION = "1.0.2"

# https://github.com/microsoft/apm/releases/tag/v1.0.2
APM_RELEASES = {
    "darwin-arm64": "862a2cdf778ce1846fc519b96c0384c800e6bbb838a597e6a5d5f631ace512ef",
    "darwin-x86_64": "67923a37c26f779da1dc4c963bef6edd0910aaf4071fea424c271f75c44fe519",
    "linux-arm64": "136629b3522e26adf1f8d90432cd81ca0c7943d319bc675483320c9f8efb1888",
    "linux-x86_64": "1c751e66d5062734eae7b2587e108963dcfe69de12f11a03d3cf2f70c2db562c",
    "windows-x86_64": "0b89906c7bb1ad1c7585436e2f6401677f1341b368da90a9ddf8baa8743fa71c",
}
