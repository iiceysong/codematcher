import json

# 直接引用 reranking
import reranking
import parsing
from indexing_sympy import SearchEngine
import util
import os
import fnmatch

from llm_localize import analyze_file

def find_files_in_repo(repo_root, filename_pattern):
    """在仓库目录下查找匹配的文件名或 glob 模式，返回匹配的绝对路径列表。"""
    matches = []
    for root, dirs, files in os.walk(repo_root):
        for f in files:
            # 直接文件名匹配或使用 fnmatch 支持的 glob 模式
            if f == filename_pattern or fnmatch.fnmatch(f, filename_pattern) or fnmatch.fnmatch(os.path.join(root, f), filename_pattern):
                matches.append(os.path.join(root, f))
    return matches

def read_real_file(path, encoding='utf-8'):
    """读取并返回指定文件的文本内容（出错时抛出异常）。"""
    with open(path, 'r', encoding=encoding, errors='replace') as fh:
        return fh.read()

def find_and_read_in_sympy(filename_pattern, repo_dir='sympy-24539'):
    """在默认的 `sympy-23824` 仓库中查找匹配文件并返回字典 {path: content}。

    参数:
      - filename_pattern: 文件名或 glob 模式，例如 'matrices.py' 或 'physics/*.py'
      - repo_dir: 仓库根目录，相对当前工作目录或绝对路径

    返回:
      - dict: {matched_path: file_content}
    """
    repo_root = repo_dir
    if not os.path.isabs(repo_root):
        # 将相对路径解析为工作区相对路径
        repo_root = os.path.join(os.getcwd(), repo_root)

    results = {}
    matches = find_files_in_repo(repo_root, filename_pattern)
    for p in matches:
        try:
            results[p] = read_real_file(p)
        except Exception as e:
            results[p] = f"<ERROR: {e}>"
    return results

se = SearchEngine()
jdk = util.load_pkl('data/jdk_vocab.pkl')
# ============================================================
# 核心定位流程
# ============================================================
def run_localization(issue_text, symbols,rerank_results):

    # -----------------------------
    # Step 1: 调用 CodeMatcher rerank
    # -----------------------------
    print("[INFO] Running reranking...")

    print(f"[INFO] Top files from rerank: {len(rerank_results)}")
    results = []
    for file in rerank_results:
        # 获取 rerank 结果中的文件名
        filename = file["filename"]
        print(f"[INFO] Processing file: {filename}")
        
        print(f"[INFO] Searching and reading real file: {filename}")
        
        # 1. 从本地目录 sympy-23824 中查找并读取真实内容
        # find_and_read_in_sympy 返回的是 {path: content} 字典
        real_files_dict = find_and_read_in_sympy(filename, repo_dir='sympy-24539')
        
        if not real_files_dict:
            print(f"[WARNING] Could not find file {filename} in local repo. Skipping.")
            continue
            
        # 2. 遍历匹配到的文件进行分析 (通常 filename 匹配只会有一个结果)
        for full_path, real_source in real_files_dict.items():
            if "<ERROR:" in real_source:
                print(f"[ERROR] Failed to read {full_path}: {real_source}")
                continue

            print(f"[INFO] Analyzing real file: {full_path}")
            
            # 3. 调用 analyze_file，此时传入的是真实的 real_source
            res = analyze_file(issue_text, filename, real_source)
            
            # 如果需要记录真实路径，可以加进结果里
            if isinstance(res, dict):
                res["absolute_path"] = full_path
                
            results.append(res)

    return results

# ============================================================
# 主函数
# ============================================================
if __name__ == "__main__":

    # issue
    issue_text = r"""
`PolyElement.as_expr()` not accepting symbols
The method `PolyElement.as_expr()`

https://github.com/sympy/sympy/blob/193e3825645d93c73e31cdceb6d742cc6919624d/sympy/polys/rings.py#L618-L624

is supposed to let you set the symbols you want to use, but, as it stands, either you pass the wrong number of symbols, and get an error message, or you pass the right number of symbols, and it ignores them, using `self.ring.symbols` instead:

```python
>>> from sympy import ring, ZZ, symbols
>>> R, x, y, z = ring("x,y,z", ZZ)
>>> f = 3*x**2*y - x*y*z + 7*z**3 + 1
>>> U, V, W = symbols("u,v,w")
>>> f.as_expr(U, V, W)
3*x**2*y - x*y*z + 7*z**3 + 1

    """

    # symbol 抽取结果
    symbols = [
       "PolyElement","as_expr","ring","symbols","ZZ"
    ]

    # CodeMatcher query_parse
    query =  "PolyElement as_expr ring symbols ZZ"


    # data = CodeMatcher index 数据
    query_parse = parsing.parse(query)

    data, cmds = se.fuzzy_search(query_parse, top_k=10)
    rerank_results = reranking.reranking(query_parse, data, cmds, jdk)

    results = run_localization(
        issue_text,
        symbols,rerank_results
    )

    print("\n===== Localization Results =====")

    for r in results:
        print(json.dumps(r, indent=2))