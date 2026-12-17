"""Static Python dependency analysis; never imports or executes project code."""
import ast
from collections import deque
from pathlib import PurePosixPath


def analyze(sources):
    modules, packages = {}, set()
    for path, source in sorted(sources.items()):
        p = PurePosixPath(path)
        if p.is_absolute() or '..' in p.parts or '\\' in path or p.suffix != '.py':
            raise ValueError(f'invalid Python path: {path}')
        parts = list(p.with_suffix('').parts)
        package = parts[-1] == '__init__'
        if package:
            parts.pop()
        if not parts or not all(x.isidentifier() for x in parts):
            raise ValueError(f'invalid module path: {path}')
        name = '.'.join(parts)
        if name in modules:
            raise ValueError(f'duplicate module: {name}')
        modules[name] = (path, source)
        if package:
            packages.add(name)
    graph = {name: set() for name in modules}
    external = {name: set() for name in modules}
    errors = {}
    for name, (path, source) in modules.items():
        def add(target):
            if target in modules:
                graph[name].add(target)
            elif target:
                external[name].add(target)
        try:
            tree = ast.parse(source, filename=path)
        except SyntaxError as exc:
            errors[name] = f'line {exc.lineno}: {exc.msg}'
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    add(alias.name)
            elif isinstance(node, ast.ImportFrom):
                base = node.module or ''
                if node.level:
                    package = name if name in packages else name.rpartition('.')[0]
                    parts = package.split('.') if package else []
                    if node.level > len(parts):
                        errors[name] = 'relative import beyond root package'
                        continue
                    prefix = parts[:len(parts) - node.level + 1]
                    base = '.'.join(prefix + ([base] if base else []))
                # A from-import of the current package is not itself a cycle.
                if base != name:
                    add(base)
                for alias in node.names:
                    target = f'{base}.{alias.name}' if base else alias.name
                    if target in modules:
                        add(target)
    return {'dependencies': {k: sorted(v) for k, v in graph.items()},
            'unresolved_or_external': {k: sorted(v) for k, v in external.items()},
            'errors': errors}


def impact(graph, changed):
    """All affected local modules, including the changed modules themselves."""
    reverse = {k: set() for k in graph}
    for source, targets in graph.items():
        for target in targets:
            if target not in reverse:
                raise ValueError(f'unknown graph target: {target}')
            reverse[target].add(source)
    seen = set(changed)
    if not seen <= reverse.keys():
        raise ValueError('unknown changed module')
    queue = deque(sorted(seen))
    while queue:
        for caller in sorted(reverse[queue.popleft()] - seen):
            seen.add(caller)
            queue.append(caller)
    return sorted(seen)


def cycles(graph):
    """Strongly connected components with cycles, including self-imports."""
    visited, order = set(), []
    reverse = {k: set() for k in graph}
    for source, targets in graph.items():
        for target in targets:
            if target not in reverse:
                raise ValueError(f'unknown graph target: {target}')
            reverse[target].add(source)
    for root in sorted(graph):
        if root in visited:
            continue
        visited.add(root)
        stack = [(root, iter(sorted(graph[root])))]
        while stack:
            node, edges = stack[-1]
            target = next(edges, None)
            if target is None:
                order.append(node)
                stack.pop()
            elif target not in visited:
                visited.add(target)
                stack.append((target, iter(sorted(graph[target]))))
    visited.clear()
    result = []
    for root in reversed(order):
        if root in visited:
            continue
        stack, component = [root], []
        visited.add(root)
        while stack:
            node = stack.pop()
            component.append(node)
            for target in reverse[node] - visited:
                visited.add(target)
                stack.append(target)
        if len(component) > 1 or root in graph[root]:
            result.append(sorted(component))
    return sorted(result)
