"""Проверка графа и ошибок через точку входа командной строки."""

import contextlib
import io
import pathlib
import tempfile
import unittest

from depgraph.cli import EXIT_ERROR, EXIT_OK, main

DATA = pathlib.Path(__file__).parent / "data"
INDEX_URL = (DATA / "Packages").as_uri()
GRAPH_PATH = str(DATA / "graph.json")


def run_main(argv):
    """Запустить main и вернуть (код, stdout, stderr)."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()


def remote_args(package, version, url=INDEX_URL):
    """Собрать аргументы для запроса к учебному индексу."""
    return ["-p", package, "-r", url, "-V", version]


def graph_args(package, depth, path=GRAPH_PATH):
    """Собрать аргументы для тестового графа."""
    return ["-m", "test", "-p", package, "-r", path, "-d", str(depth)]


class CliTest(unittest.TestCase):
    """Проверка прямых и обратных зависимостей через main."""

    def test_default_depth(self):
        """Глубина по умолчанию показывает только прямые рёбра."""
        code, out, err = run_main(remote_args("bash", "5.1-6ubuntu1"))
        self.assertEqual((code, err), (EXIT_OK, ""))
        self.assertIn("глубина до 1", out)
        self.assertIn("[0] bash (5.1-6ubuntu1) -> libc6", out)
        self.assertIn("[1] libc6", out)
        self.assertNotIn("[2]", out)

    def test_package_without_dependencies(self):
        """Для пакета без зависимостей выводится одна вершина."""
        code, out, _ = run_main(remote_args("demo-lib", "1.0-1"))
        self.assertEqual(code, EXIT_OK)
        self.assertEqual(out.splitlines()[1:], ["  [0] demo-lib (1.0-1) -> —"])
        self.assertNotIn("max-depth", out)

    def test_unknown_version_is_error(self):
        """При неизвестной версии выводятся доступные версии."""
        code, out, err = run_main(remote_args("bash", "9.9"))
        self.assertEqual((code, out), (EXIT_ERROR, ""))
        self.assertIn("доступные версии", err)

    def test_invalid_parameter_is_error(self):
        """Ошибка параметра обрабатывается так же, как на этапе 1."""
        code, _, err = run_main(["-p", "bash"])
        self.assertEqual(code, EXIT_ERROR)
        self.assertTrue(err.startswith("Ошибка:"))

    def test_graph_uses_breadth_first_order_and_stops_at_limit(self):
        """Общая зависимость D появляется один раз на уровне 2."""
        code, out, err = run_main(graph_args("A", 2))
        self.assertEqual((code, err), (EXIT_OK, ""))
        self.assertEqual(out.splitlines()[1:], [
            "  [0] A -> B, C",
            "  [1] B -> D",
            "  [1] C -> D",
            "  [2] D -> (предел глубины)",
        ])

    def test_cycle_and_leaf(self):
        """Обратное ребро видно, повторного обхода A нет."""
        code, out, err = run_main(graph_args("A", 9))
        self.assertEqual((code, err), (EXIT_OK, ""))
        self.assertIn("[2] D -> A, E", out)
        self.assertIn("[3] E -> —", out)
        self.assertEqual(out.count("] A ->"), 1)

    def test_missing_graph_root(self):
        """Отсутствующая стартовая вершина вызывает ошибку."""
        code, _, err = run_main(graph_args("Z", 1))
        self.assertEqual(code, EXIT_ERROR)
        self.assertIn("не найдена", err)

    def test_invalid_graph(self):
        """Файл с неизвестной зависимостью отклоняется."""
        with tempfile.TemporaryDirectory() as folder:
            path = pathlib.Path(folder, "bad.json")
            path.write_text('{"A": ["B"]}', encoding="utf-8")
            code, _, err = run_main(graph_args("A", 1, str(path)))
        self.assertEqual(code, EXIT_ERROR)
        self.assertIn("зависимость 'B'", err)

    def test_remote_graph_resolves_versions_and_alternatives(self):
        """BFS использует версии из индекса, включая условия Debian."""
        index = (
            "Package: start\nVersion: 1\n"
            "Depends: leaf (<< 2) | absent, bridge\n\n"
            "Package: leaf\nVersion: 2\n\n"
            "Package: leaf\nVersion: 1.2\n\n"
            "Package: leaf\nVersion: 1.10\n\n"
            "Package: bridge\nVersion: 1\n"
            "Depends: start (= 1), leaf (>= 2)\n"
        )
        with tempfile.TemporaryDirectory() as folder:
            path = pathlib.Path(folder, "Packages")
            path.write_text(index, encoding="utf-8")
            args = remote_args("start", "1", path.as_uri())
            code, out, err = run_main(args + ["-d", "2"])
        self.assertEqual((code, err), (EXIT_OK, ""))
        self.assertIn("leaf (1.10), absent (нет подходящей записи", out)
        self.assertIn("[1] bridge (1) -> start (1), leaf (2)", out)
        self.assertIn("[2] leaf (2)", out)


    def test_reverse_depth(self):
        """По обратным рёбрам сначала находятся B и C, затем A."""
        for limit, expected in (
            (1, ["  [1] B", "  [1] C"]),
            (2, ["  [1] B", "  [1] C", "  [2] A"]),
        ):
            with self.subTest(limit=limit):
                code, out, err = run_main(
                    graph_args("D", limit) + ["--reverse"]
                )
                self.assertEqual((code, err), (EXIT_OK, ""))
                self.assertEqual(out.splitlines()[1:], expected)

    def test_reverse_cycle_and_isolated_root(self):
        """Цикл не дублирует пакеты, для изолированного пакета ответ пуст."""
        code, out, err = run_main(graph_args("A", 9) + ["--reverse"])
        self.assertEqual((code, err), (EXIT_OK, ""))
        self.assertEqual(
            out.splitlines()[1:], ["  [1] D", "  [2] B", "  [2] C"]
        )

        code, out, err = run_main(graph_args("F", 9) + ["--reverse"])
        self.assertEqual((code, err), (EXIT_OK, ""))
        self.assertEqual(out, "Обратные зависимости F (глубина до 9): нет\n")

    def test_reverse_apt_uses_resolved_versions(self):
        """Обратные зависимости относятся к версии из прямого графа."""
        code, out, err = run_main(
            remote_args("bash", "5.1-6ubuntu1.1") + ["--reverse"]
        )
        self.assertEqual((code, err), (EXIT_OK, ""))
        self.assertEqual(
            out.splitlines()[1:], ["  [1] bash-completion (1:2.11-5ubuntu1)"]
        )

        code, out, err = run_main(
            remote_args("bash", "5.1-6ubuntu1") + ["--reverse"]
        )
        self.assertEqual((code, err), (EXIT_OK, ""))
        self.assertTrue(out.endswith(": нет\n"))


if __name__ == "__main__":
    unittest.main()
