import operator
import re


# ============================================================
# 名称匹配（类名+函数名）
# ============================================================
def matcher_name(words, classes, functions):

    text = " ".join(classes + functions).lower()

    count = 0
    for w in words:
        if w.lower() in text:
            count += 1

    if len(words) == 0:
        return 0

    return count / len(words)


# ============================================================
# API匹配（imports + identifiers）
# ============================================================
def matcher_api(words, imports, identifiers):

    text = " ".join(imports + identifiers).lower()

    freq = 0
    for w in words:
        freq += text.count(w.lower())

    if len(text) == 0:
        return 0

    return freq / len(text)


# ============================================================
# 新 reranking
# ============================================================
def reranking(query_parse, data, cmds, jdk=None):

    query = query_parse[0]
    scores = []

    for j in range(len(data)):
        res = data[j]['_source']

        classes = res.get("classes", [])
        functions = res.get("functions", [])
        imports = res.get("imports", [])
        identifiers = res.get("identifiers", [])

        s_name = matcher_name(query, classes, functions)
        s_api = matcher_api(query, imports, identifiers)

        scores.append([j, s_name, s_api])

    # 先按 name，再按 api 排序
    scores.sort(key=operator.itemgetter(1, 2), reverse=True)

    count = min(10, len(scores))
    lines = []

    for i in range(count):
        idx = scores[i][0]
        source_code = data[idx]['_source']['source']
        filename = data[idx]['_source']['filename']  # 获取已建立索引的文件名
        
        # 将结果以字典形式保存
        lines.append({
            "filename": filename,
            "source": source_code
        })

    return lines