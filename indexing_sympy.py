from elasticsearch import Elasticsearch
from elasticsearch import helpers
import hashlib
import os
import ast
import re


# ============================================================
# 工具函数：移除注释和docstring
# ============================================================
def clean_source(source):
    """
    移除：
    - 单行注释
    - 多行字符串（docstring）
    """

    # 删除多行字符串
    source = re.sub(r'"""[\s\S]*?"""', '', source)
    source = re.sub(r"'''[\s\S]*?'''", '', source)

    # 删除单行注释
    source = re.sub(r'#.*', '', source)

    return source


# ============================================================
# AST 解析
# ============================================================
class CodeParser(ast.NodeVisitor):

    def __init__(self):
        self.classes = []
        self.functions = []
        self.imports = []
        self.identifiers = []

    def visit_ClassDef(self, node):
        self.classes.append(node.name)
        self.generic_visit(node)

    def visit_FunctionDef(self, node):
        self.functions.append(node.name)
        self.generic_visit(node)

    def visit_AsyncFunctionDef(self, node):
        self.functions.append(node.name)
        self.generic_visit(node)

    def visit_Import(self, node):
        for alias in node.names:
            self.imports.append(alias.name)

    def visit_ImportFrom(self, node):
        if node.module:
            self.imports.append(node.module)

    def visit_Name(self, node):
        self.identifiers.append(node.id)

    def extract(self, source):
        try:
            tree = ast.parse(source)
            self.visit(tree)
        except Exception:
            pass


# ============================================================
# SearchEngine
# ============================================================
class SearchEngine:

    def __init__(self):
        self.index = "search_engine"
        self.es = Elasticsearch("http://localhost:9200")
        self.indices = self.es.indices

    # ------------------------------------------------------------
    # 删除索引
    # ------------------------------------------------------------
    def remove_index(self):
        if self.indices.exists(index=self.index):
            self.indices.delete(index=self.index)
            print("index removed")

    # ------------------------------------------------------------
    # 创建索引（结构优化）
    # ------------------------------------------------------------
    def create_index(self):

        if self.indices.exists(index=self.index):
            print("index already exists")
            return

        mappings = {
            "properties": {

                "filename": {"type": "keyword"},
                "filepath": {"type": "keyword"},

                # 原始代码（清洗后）
                "source": {"type": "text"},

                # 类名 双字段
                "classes": {
                    "type": "text",
                    "fields": {
                        "raw": {"type": "keyword"}
                    }
                },

                # 函数名 双字段
                "functions": {
                    "type": "text",
                    "fields": {
                        "raw": {"type": "keyword"}
                    }
                },

                "imports": {"type": "text"},
                "identifiers": {"type": "text"}
            }
        }

        self.indices.create(index=self.index, mappings=mappings)
        print("index created")

    # ------------------------------------------------------------
    # 构建索引（含 transform_data）
    # ------------------------------------------------------------
    def fill_data(self, root_path):

        actions = []

        for root, dirs, files in os.walk(root_path):
            for file in files:

                if not file.endswith(".py"):
                    continue

                fp = os.path.join(root, file)

                try:
                    with open(fp, "r", encoding="utf-8") as f:
                        raw_source = f.read()
                except:
                    continue

                # 清洗
                cleaned_source = clean_source(raw_source)

                # AST解析
                parser = CodeParser()
                parser.extract(raw_source)

                doc_id = hashlib.md5(fp.encode("utf-8")).hexdigest()

                action = {
                    "_index": self.index,
                    "_id": doc_id,
                    "_source": {
                        "filename": file,
                        "filepath": fp,
                        "source": cleaned_source,
                        "classes": parser.classes,
                        "functions": parser.functions,
                        "imports": parser.imports,
                        "identifiers": list(set(parser.identifiers))
                    }
                }

                actions.append(action)

                if len(actions) >= 500:
                    helpers.bulk(self.es, actions)
                    actions = []

        if actions:
            helpers.bulk(self.es, actions)

        print("indexing complete")

    # ============================================================
    # 两阶段 fuzzy_search（增强版）
    # ============================================================
    def fuzzy_search(self, query_parse, top_k=10):

        query_words = list(query_parse[0])

        data = []
        cmds = []
        source_hash = set()

        # ---------- 第一阶段：结构字段强匹配 ----------
        query_string = " ".join(query_words)

        query = {
            "query": {
                "multi_match": {
                    "query": query_string,
                    "fields": [
                        "classes^5",
                        "functions^5",
                        "imports^3",
                        "identifiers^2"
                    ]
                }
            }
        }

        response = self.es.search(
            index=self.index,
            body=query,
            size=top_k * 2
        )

        for hit in response["hits"]["hits"]:
            h = hashlib.md5(hit['_source']['source'].encode()).digest()
            if h not in source_hash:
                source_hash.add(h)
                data.append(hit)
                cmds.append(query_string)

        # ---------- 第二阶段：source 正则 fallback ----------
        if len(data) < top_k:

            cmd = ".*" + ".*".join(query_words) + ".*"

            query = {
                "query": {
                    "regexp": {
                        "source": {
                            "value": cmd.lower(),
                            "flags": "ALL"
                        }
                    }
                }
            }

            scan_resp = helpers.scan(self.es, query, index=self.index)

            for hit in scan_resp:
                h = hashlib.md5(hit['_source']['source'].encode()).digest()
                if h not in source_hash:
                    source_hash.add(h)
                    data.append(hit)
                    cmds.append(cmd)

                if len(data) >= top_k:
                    break

        return data[:top_k], cmds[:top_k]

    # ------------------------------------------------------------
    def search(self, query_string, top_k=10):

        query_parse = [[query_string], [0]]
        return self.fuzzy_search(query_parse, top_k)


# ============================================================
# 主程序
# ============================================================
if __name__ == "__main__":

    se = SearchEngine()

    se.remove_index()
    se.create_index()

    se.fill_data("sympy-24539")

    se.search("determinant matrix singular", top_k=5)