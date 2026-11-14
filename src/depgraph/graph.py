"""Итеративный обход графа зависимостей в ширину."""

from collections import deque


def build_graph(root, get_neighbors, max_depth):
    """Вернуть вершины и рёбра в пределах заданной глубины."""
    queue = deque([(root, 0)])
    depth_by_node = {root: 0}
    graph = {}
    while queue:
        node, depth = queue.popleft()
        neighbors = ()
        if depth < max_depth:
            neighbors = tuple(dict.fromkeys(get_neighbors(node)))
        graph[node] = neighbors
        for neighbor in neighbors:
            if neighbor not in depth_by_node:
                depth_by_node[neighbor] = depth + 1
                queue.append((neighbor, depth + 1))
    return graph, depth_by_node
