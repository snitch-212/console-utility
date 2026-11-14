"""Чтение тестового графа из файла JSON."""

import json
from pathlib import Path

from depgraph.config import TEST_PACKAGE_RE
from depgraph.errors import PackageNotFoundError, RepositoryError


def is_package(name):
    """Проверить, что имя состоит из заглавных латинских букв."""
    return isinstance(name, str) and TEST_PACKAGE_RE.fullmatch(name)


def load_test_repo(path, root):
    """Проверить имена, списки рёбер и наличие корневой вершины."""
    try:
        graph = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as error:
        raise RepositoryError(f"не удалось прочитать граф: {error}") from error

    if not isinstance(graph, dict):
        raise RepositoryError("граф должен быть объектом JSON")
    for name, dependencies in graph.items():
        if not is_package(name):
            raise RepositoryError(f"недопустимое имя вершины {name!r}")
        if not isinstance(dependencies, list):
            raise RepositoryError(f"у {name} должен быть список зависимостей")
        for dependency in dependencies:
            if not is_package(dependency) or dependency not in graph:
                raise RepositoryError(
                    f"у {name} некорректная или неизвестная "
                    f"зависимость {dependency!r}"
                )
    if root not in graph:
        raise PackageNotFoundError(f"вершина {root!r} не найдена в графе")
    return graph
