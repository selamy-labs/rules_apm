"""Check that Python imports only import modules and packages (Google style 2.2)."""

import argparse
import ast
import collections.abc
import dataclasses
import importlib.machinery
import importlib.util
import pathlib
import sys
import tomllib

EXEMPT_MODULES = frozenset(
    {"__future__", "collections.abc", "typing", "typing_extensions"}
)
SKIP_DIRS = frozenset({".git", ".venv", "__pycache__"})


@dataclasses.dataclass(frozen=True)
class Violation:
    path: str
    line: int
    message: str

    def format(self) -> str:
        return f"{self.path}:{self.line}: {self.message}"


def load_external_modules(repo_root: pathlib.Path) -> frozenset[str]:
    pyproject = repo_root / "pyproject.toml"
    if not pyproject.is_file():
        return frozenset()
    data = tomllib.loads(pyproject.read_text(encoding="utf-8"))
    configured = (
        data.get("tool", {}).get("import-check", {}).get("external-modules", [])
    )
    return frozenset(configured)


def _dir_contains_module(
    directory: pathlib.Path,
    leaf: str,
    suffixes: collections.abc.Sequence[str],
) -> bool:
    if any((directory / f"{leaf}{suffix}").is_file() for suffix in suffixes):
        return True
    candidate = directory / leaf
    return candidate.is_dir() and leaf != "__pycache__" and any(candidate.rglob("*.py"))


def _binds_non_module(statement: ast.stmt, directory: pathlib.Path, name: str) -> bool:
    match statement:
        case (
            ast.FunctionDef(name=binding)
            | ast.AsyncFunctionDef(name=binding)
            | ast.ClassDef(name=binding)
        ):
            return binding == name
        case ast.ImportFrom(module=str() as source, level=1, names=aliases):
            # A symbol re-exported from a sibling module can shadow its file.
            origin = directory.joinpath(*source.split("."))
            return (
                any((alias.asname or alias.name) == name for alias in aliases)
                and origin.with_suffix(".py").is_file()
                and not (origin / "__init__.py").is_file()
            )
    return False


def _initializer_shadows_module(directory: pathlib.Path, name: str) -> bool:
    initializer = directory / "__init__.py"
    if not initializer.is_file():
        return False
    tree = ast.parse(initializer.read_bytes(), filename=str(initializer))
    return any(_binds_non_module(statement, directory, name) for statement in tree.body)


def _has_module_in_roots(
    roots: collections.abc.Iterable[pathlib.Path],
    subparts: collections.abc.Sequence[str],
    leaf: str,
    suffixes: collections.abc.Sequence[str],
) -> bool:
    locations = list(roots)
    for part in subparts:
        locations = [loc / part for loc in locations if (loc / part).is_dir()]
        if not locations:
            return False
    return any(
        _dir_contains_module(loc, leaf, suffixes)
        and not _initializer_shadows_module(loc, leaf)
        for loc in locations
    )


def _is_local_root(module: str, repo_root: pathlib.Path) -> bool:
    top = module.split(".", 1)[0]
    if top in sys.stdlib_module_names:
        return False
    return (repo_root / top).is_dir() or (repo_root / f"{top}.py").is_file()


def _is_installed_module(module: str, name: str) -> bool:
    if module == "os" and name == "path":
        return True
    parts = module.split(".")
    try:
        top_spec = importlib.util.find_spec(parts[0])
    except (ImportError, ValueError):
        return False
    if top_spec is None or not top_spec.submodule_search_locations:
        return False
    roots = [pathlib.Path(loc) for loc in top_spec.submodule_search_locations]
    return _has_module_in_roots(
        roots, parts[1:], name, importlib.machinery.all_suffixes()
    )


def _is_imported_module(
    module: str,
    name: str,
    repo_root: pathlib.Path | None,
    external_modules: collections.abc.Collection[str],
) -> bool:
    if f"{module}.{name}" in external_modules:
        return True
    if repo_root is not None and _is_local_root(module, repo_root):
        return _has_module_in_roots([repo_root], module.split("."), name, (".py",))
    return _is_installed_module(module, name)


def _check_import_from(
    node: ast.ImportFrom,
    filename: str,
    repo_root: pathlib.Path | None,
    external_modules: collections.abc.Collection[str],
) -> list[Violation]:
    if node.level > 0:
        return [
            Violation(
                filename,
                node.lineno,
                "relative imports are disallowed; use full package paths",
            )
        ]
    module = node.module or ""
    violations: list[Violation] = []
    for alias in node.names:
        if alias.name == "*":
            violations.append(
                Violation(
                    filename,
                    node.lineno,
                    f"wildcard import from '{module}' is disallowed",
                )
            )
            continue
        if module in EXEMPT_MODULES:
            continue
        if not _is_imported_module(module, alias.name, repo_root, external_modules):
            violations.append(
                Violation(
                    filename,
                    node.lineno,
                    f"import module '{module}' instead of '{alias.name}' from '{module}'",
                )
            )
    return violations


def _is_main_guard(test: ast.expr) -> bool:
    match test:
        case ast.Compare(
            left=ast.Name(id="__name__"),
            ops=[ast.Eq()],
            comparators=[ast.Constant(value="__main__")],
        ) | ast.Compare(
            left=ast.Constant(value="__main__"),
            ops=[ast.Eq()],
            comparators=[ast.Name(id="__name__")],
        ):
            return True
        case _:
            return False


def _check_main_guard(node: ast.If, filename: str) -> Violation | None:
    if not _is_main_guard(node.test):
        return None
    match node.body:
        case [ast.Expr(value=ast.Call())] if not node.orelse:
            return None
    return Violation(filename, node.lineno, "the __main__ guard must contain one call")


def check_source(
    source: str,
    *,
    filename: str = "<string>",
    repo_root: pathlib.Path | None = None,
    external_modules: collections.abc.Collection[str] = (),
) -> list[Violation]:
    try:
        tree = ast.parse(source, filename=filename)
    except SyntaxError as exc:
        return [Violation(filename, exc.lineno or 1, f"syntax error: {exc.msg}")]

    violations: list[Violation] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            violations.extend(
                _check_import_from(node, filename, repo_root, external_modules)
            )
        elif isinstance(node, ast.If):
            violation = _check_main_guard(node, filename)
            if violation is not None:
                violations.append(violation)
    violations.sort(key=lambda violation: (violation.line, violation.message))
    return violations


def check_file(
    path: pathlib.Path,
    *,
    repo_root: pathlib.Path | None = None,
    external_modules: collections.abc.Collection[str] = (),
) -> list[Violation]:
    return check_source(
        path.read_text(encoding="utf-8"),
        filename=str(path),
        repo_root=repo_root,
        external_modules=external_modules,
    )


def _should_skip(path: pathlib.Path) -> bool:
    return any(part in SKIP_DIRS or part.startswith("bazel-") for part in path.parts)


def _iter_python_files(
    targets: collections.abc.Sequence[pathlib.Path],
) -> collections.abc.Iterator[pathlib.Path]:
    for target in targets:
        if target.is_file():
            yield target
            continue
        for candidate in sorted(target.rglob("*.py")):
            if not _should_skip(candidate.relative_to(target)):
                yield candidate


def _parse_args(argv: collections.abc.Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Check Python imports and __main__ guards."
    )
    parser.add_argument(
        "--repo-root",
        type=pathlib.Path,
        default=pathlib.Path.cwd(),
        help="Repository root used to resolve local modules and pyproject.toml.",
    )
    parser.add_argument(
        "--external-module",
        action="append",
        default=[],
        help="Dotted module path known to be an external module.",
    )
    parser.add_argument(
        "paths",
        nargs="*",
        type=pathlib.Path,
        help="Python files or directories to check (defaults to --repo-root).",
    )
    return parser.parse_args(argv)


def main(argv: collections.abc.Sequence[str] | None = None) -> int:
    args = _parse_args(argv)
    repo_root = args.repo_root.resolve()
    external_modules = load_external_modules(repo_root) | frozenset(
        args.external_module
    )
    targets = args.paths or [repo_root]
    violations: list[Violation] = []
    for path in _iter_python_files(targets):
        violations.extend(
            check_file(path, repo_root=repo_root, external_modules=external_modules)
        )
    for violation in violations:
        print(violation.format(), file=sys.stderr)
    return 1 if violations else 0


if __name__ == "__main__":
    sys.exit(main())
