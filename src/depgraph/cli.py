"""Точка входа командной строки и вывод графа зависимостей."""

import sys

from depgraph.apt import AptRepository
from depgraph.config import MODE_TEST, parse_config
from depgraph.errors import DepGraphError
from depgraph.graph import build_graph
from depgraph.test_repo import load_test_repo

EXIT_OK = 0
EXIT_ERROR = 1


def print_graph(root, get_neighbors, label, max_depth):
    """Показать уровни BFS и рёбра графа в списке смежности."""
    graph, depths = build_graph(root, get_neighbors, max_depth)
    print(f"Граф зависимостей {label(root)} (глубина до {max_depth})")
    for node, neighbors in graph.items():
        name = label(node)
        if neighbors:
            targets = ", ".join(label(neighbor) for neighbor in neighbors)
        elif depths[node] == max_depth:
            targets = "(предел глубины)"
        else:
            targets = "—"
        print(f"  [{depths[node]}] {name} -> {targets}")


def apt_label(node):
    """Отобразить имя с версией или отметкой о недоступной записи."""
    name, version = node
    return f"{name} ({version or 'нет подходящей записи в индексе'})"


def run(config):
    """Открыть выбранный репозиторий и выполнить BFS."""
    if config.repo_mode == MODE_TEST:
        graph = load_test_repo(config.repo, config.package)
        print_graph(config.package, graph.__getitem__, str, config.max_depth)
        return
    repository = AptRepository(config.repo)
    root = (config.package, config.package_version)
    repository.check_root(root)
    print_graph(root, repository.neighbors, apt_label, config.max_depth)


def main(argv=None):
    """Запустить приложение и вернуть код завершения."""
    try:
        run(parse_config(argv))
    except DepGraphError as error:
        print(f"Ошибка: {error}", file=sys.stderr)
        return EXIT_ERROR
    return EXIT_OK
