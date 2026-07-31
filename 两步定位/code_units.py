import ast
import re


def extract_code_units(source_code, filename, chunk_size=40):
    """
    提取代码单元:
    - Function
    - Class
    - Module chunk
    """

    lines = source_code.splitlines()

    try:
        tree = ast.parse(source_code)
    except:
        return []

    units = []
    covered = set()

    # ---------- Function / Class ----------
    for node in ast.walk(tree):

        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):

            start = node.lineno
            end = node.end_lineno

            code = "\n".join(lines[start-1:end])

            units.append({
                "filename": filename,
                "type": type(node).__name__,
                "name": getattr(node, "name", "unknown"),
                "start_line": start,
                "end_line": end,
                "code": code
            })

            for i in range(start, end+1):
                covered.add(i)

    # ---------- Module-level code ----------
    module_lines = []

    for i, line in enumerate(lines, start=1):

        if i not in covered:
            module_lines.append((i, line))

    # chunk module code
    for i in range(0, len(module_lines), chunk_size):

        chunk = module_lines[i:i+chunk_size]

        if not chunk:
            continue

        start = chunk[0][0]
        end = chunk[-1][0]

        code = "\n".join([l for _, l in chunk])

        units.append({
            "filename": filename,
            "type": "module_chunk",
            "name": f"module_chunk_{start}_{end}",
            "start_line": start,
            "end_line": end,
            "code": code
        })

    return units


def filter_units_by_symbols(units, symbols):
    """
    使用 symbol 过滤候选 code units
    """

    if not symbols:
        return units

    filtered = []

    for unit in units:

        text = (unit["name"] + "\n" + unit["code"]).lower()

        for s in symbols:

            pattern = r"\b" + re.escape(s.lower()) + r"\b"

            if re.search(pattern, text):
                filtered.append(unit)
                break

    return filtered