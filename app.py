"""UrduCode Compiler - Streamlit UI (single file).

Only the BACKEND ADAPTER section talks to your compiler files.
If your function names differ, edit the four imports/calls there. Nothing else needs touching.
"""
import html
import json

import pandas as pd
import streamlit as st

st.set_page_config(page_title="UrduCode Compiler", page_icon="🛠️", layout="wide")

# =====================================================================
# BACKEND ADAPTER  (edit names here if your modules differ)
# =====================================================================
from lexer import tokenize            # tokenize(source) -> (tokens, errors) or tokens
from parser import Parser             # Parser(tokens).parse() -> AST
from semantic import analyze          # analyze(ast)     -> (symbols, errors) / errors / symbols
from tac import generate              # generate(ast)    -> list of TAC lines

STAGES = {"lexical": "#ef4444", "syntax": "#f59e0b", "semantic": "#8b5cf6"}


def _plain(obj):
    """Turn any object into dict/list/scalar so it can be shown as a tree."""
    if isinstance(obj, dict):
        return {str(k): _plain(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_plain(v) for v in obj]
    if hasattr(obj, "__dict__") and not isinstance(obj, type):
        d = {"type": obj.__class__.__name__}
        d.update({k: _plain(v) for k, v in vars(obj).items() if not k.startswith("_")})
        return d
    return obj


def _err(e, stage):
    if isinstance(e, dict):
        return {"stage": e.get("stage", stage), "message": str(e.get("message", e)), "line": e.get("line")}
    return {"stage": stage, "message": str(getattr(e, "message", e)), "line": getattr(e, "line", None)}


def _split(res, want_errors_second=True):
    if isinstance(res, tuple) and len(res) == 2:
        return res[0], list(res[1] or [])
    return res, []


def run_pipeline(source):
    out = {"tokens": [], "errors": [], "ast": None, "symbols": {}, "tac": [], "stages": {}}

    # 1) lexical
    tokens, lex_errs = _split(tokenize(source))
    out["tokens"] = [_plain(t) for t in tokens]
    out["errors"] += [_err(e, "lexical") for e in lex_errs]
    out["stages"]["Lexer"] = "ok" if not lex_errs else "err"

    # 2) syntax. The parser receives INVALID tokens and discards their damaged
    # statements without repeating the lexer's diagnostic.
    ast, syn_errs = None, []
    try:
        ast, syn_errs = Parser(tokens).parse_recovering()
    except Exception as ex:
        ast, syn_errs = None, [{"message": str(ex), "line": getattr(ex, "line", None)}]
    out["ast"] = _plain(ast)
    out["errors"] += [_err(e, "syntax") for e in syn_errs]
    out["stages"]["Parser"] = "ok" if not syn_errs else "err"

    # 3) semantic
    sem_errs, symbols = [], {}
    if ast is not None:
        try:
            res = analyze(ast)
            if isinstance(res, tuple) and len(res) == 2:
                a, b = res
                symbols, sem_errs = (a, b) if isinstance(a, dict) else (b, a)
            elif isinstance(res, dict):
                symbols = res
            elif res:
                sem_errs = list(res)
        except Exception as ex:
            sem_errs = [{"message": str(ex), "line": getattr(ex, "line", None)}]
    out["symbols"] = _plain(symbols) if symbols else {}
    out["errors"] += [_err(e, "semantic") for e in (sem_errs or [])]
    out["stages"]["Semantic"] = "skip" if ast is None else ("err" if sem_errs else "ok")

    # 4) TAC only when there are no errors
    if not out["errors"] and ast is not None:
        try:
            out["tac"] = [str(x) for x in generate(ast)]
            out["stages"]["TAC"] = "ok"
        except Exception as ex:
            out["errors"].append({"stage": "semantic", "message": f"TAC generation failed: {ex}", "line": None})
            out["stages"]["TAC"] = "err"
    else:
        out["stages"]["TAC"] = "skip"
    return out


# =====================================================================
# SAMPLE PROGRAMS
# =====================================================================
SAMPLES = {
    "Valid - case study": """SHURU
int marks = 85;
int bonus = 5;
int total = marks + bonus * 2;
int count;
count = 0;
jabtak (count < 3) {
  agar (total >= 50 && count != 1) {
    likho("Pass");
  } warna {
    likho("Check");
  }
  count = count + 1;
}
likho(total);
KHATAM""",
    "Valid - empty program": "SHURU\nKHATAM",
    "Valid - left associativity": "SHURU\nint a = 1;\nint b = 2;\nint c = 3;\nint x;\nx = a - b - c;\nKHATAM",
    "Valid - int to float": "SHURU\nint i = 3;\nfloat f = i + 1.5;\nKHATAM",
    "Lexical - invalid char @": "SHURU\nint age = 20 @ 5;\nKHATAM",
    "Lexical - unterminated string": 'SHURU\nstring s = "Adeel;\nlikho(1);\nKHATAM',
    "Lexical - 12abc": "SHURU\nint x = 12abc;\nKHATAM",
    "Lexical - lone &": "SHURU\nbool a = sach;\nbool b = jhoot;\nagar (a & b) {\n  likho(1);\n}\nKHATAM",
    "Syntax - missing ; before next decl": "SHURU\nint age = 20\nint marks = 85;\nlikho(marks);\nKHATAM",
    "Syntax - missing ; before KHATAM": "SHURU\nlikho(10)\nKHATAM",
    "Syntax - int = age 20;": "SHURU\nint = age 20;\nlikho(1);\nKHATAM",
    "Syntax - chained comparison": "SHURU\nint a = 1;\nint b = 2;\nint c = 3;\nagar (a < b < c) {\n  likho(a);\n}\nKHATAM",
    "Syntax - missing }": "SHURU\nint x = 1;\nagar (x > 0) {\n  likho(x);\nKHATAM",
    "Syntax - stray warna": "SHURU\nwarna {\n  likho(1);\n}\nKHATAM",
    "Syntax - no KHATAM": "SHURU\nint x = 1;",
    "Semantic - undeclared": "SHURU\ny = 5;\nKHATAM",
    "Semantic - redeclared": "SHURU\nint a;\nint a;\nKHATAM",
    "Semantic - type mismatch": 'SHURU\nint age = "twenty";\nKHATAM',
    "Semantic - non-bool condition": "SHURU\nint x = 1;\nagar (x + 1) {\n  likho(x);\n}\nKHATAM",
}

# =====================================================================
# STYLE
# =====================================================================
st.markdown(
    """
<style>
.block-container {padding-top: 1.6rem; max-width: 1400px;}
.chip {display:inline-block; padding:4px 12px; border-radius:999px; font-size:0.82rem; font-weight:600; margin-right:6px;}
.chip.ok {background:rgba(34,197,94,.18); color:#22c55e; border:1px solid rgba(34,197,94,.5);}
.chip.err {background:rgba(239,68,68,.18); color:#ef4444; border:1px solid rgba(239,68,68,.5);}
.chip.skip {background:rgba(148,163,184,.15); color:#94a3b8; border:1px solid rgba(148,163,184,.4);}
.errcard {border-left:5px solid var(--c); background:rgba(148,163,184,.08); padding:10px 14px; border-radius:6px; margin-bottom:10px;}
.errcard .tag {color:var(--c); font-weight:700; font-size:.78rem; text-transform:uppercase; letter-spacing:.05em;}
.errcard .msg {font-size:1rem; margin:2px 0 6px 0;}
.errcard pre {margin:0; padding:6px 10px; background:rgba(0,0,0,.25); border-radius:4px; font-size:.85rem; overflow-x:auto;}
.title {font-size:2rem; font-weight:800; margin-bottom:0;}
.sub {color:#94a3b8; margin-top:-4px; margin-bottom:12px;}
</style>
""",
    unsafe_allow_html=True,
)

# =====================================================================
# STATE + SIDEBAR
# =====================================================================
if "src" not in st.session_state:
    st.session_state.src = SAMPLES["Valid - case study"]
if "result" not in st.session_state:
    st.session_state.result = None


def _load_sample():
    st.session_state.src = SAMPLES[st.session_state.sample_choice]
    st.session_state.result = None


with st.sidebar:
    st.header("Test programs")
    st.selectbox("Pick a sample", list(SAMPLES), key="sample_choice")
    st.button("Load sample", on_click=_load_sample, width="stretch")
    up = st.file_uploader("...or upload a source file", type=["txt", "urdu", "uc"])
    if up is not None:
        st.session_state.src = up.read().decode("utf-8", errors="replace")
    st.divider()
    auto = st.toggle("Compile automatically on change", value=False)
    st.caption("Tip: Ctrl+Enter inside the editor applies your edit.")

# =====================================================================
# MAIN
# =====================================================================
st.markdown('<p class="title">UrduCode Compiler</p>', unsafe_allow_html=True)
st.markdown('<p class="sub">Lexer → Parser (LL(1)) → Semantic analysis → Three-Address Code</p>', unsafe_allow_html=True)

source = st.text_area("Source code", key="src", height=330, label_visibility="collapsed",
                      placeholder="SHURU ... KHATAM")
lines = source.splitlines()
c1, c2, _ = st.columns([1, 1, 6])
run = c1.button("▶ Compile", type="primary", width="stretch")
if c2.button("Clear", width="stretch"):
    st.session_state.src, st.session_state.result = "", None
    st.rerun()

if run and not source.strip():
    st.warning("Enter a UrduCode program or load a sample before compiling.")
    st.stop()

if run or (auto and st.session_state.result is None and source.strip()) or (
        auto and st.session_state.get("_last") != source and source.strip()):
    try:
        st.session_state.result = run_pipeline(source)
    except Exception as ex:
        st.session_state.result = None
        st.error(f"Backend crashed: {type(ex).__name__}: {ex}")
    st.session_state["_last"] = source

res = st.session_state.result
if res is None:
    st.info("Write or load a program, then press **Compile**.")
    st.stop()

# ---- status bar
errs = res["errors"]
chips = "".join(f'<span class="chip {s}">{name}: {"✓" if s=="ok" else "✗" if s=="err" else "–"}</span>'
                for name, s in res["stages"].items())
st.markdown(chips, unsafe_allow_html=True)
if errs:
    st.error(f"Compilation failed with {len(errs)} error(s). TAC not generated.")
else:
    st.success("Compiled successfully. No errors.")

m = st.columns(6)
m[0].metric("Tokens", len(res["tokens"]))
m[1].metric("Lexical errors", sum(e["stage"] == "lexical" for e in errs))
m[2].metric("Syntax errors", sum(e["stage"] == "syntax" for e in errs))
m[3].metric("Semantic errors", sum(e["stage"] == "semantic" for e in errs))
m[4].metric("Symbols", len(res["symbols"]))
m[5].metric("TAC lines", len(res["tac"]))

tabs = st.tabs(["Errors", "Tokens", "Parse / AST", "Symbol table", "TAC"])

# ---- Errors
with tabs[0]:
    if not errs:
        st.success("No lexical, syntax or semantic errors.")
    for e in sorted(errs, key=lambda x: (x["line"] is None, x["line"] or 0)):
        color = STAGES.get(e["stage"], "#94a3b8")
        ln = e["line"]
        snippet = ""
        if isinstance(ln, int) and 1 <= ln <= len(lines):
            snippet = f"<pre>{ln:>3} | {html.escape(lines[ln-1])}</pre>"
        where = f"Line {ln}" if ln is not None else "Line ?"
        st.markdown(
            f'<div class="errcard" style="--c:{color}"><span class="tag">{e["stage"]} error · {where}</span>'
            f'<div class="msg">{html.escape(e["message"])}</div>{snippet}</div>',
            unsafe_allow_html=True,
        )

# ---- Tokens
with tabs[1]:
    if res["tokens"]:
        df = pd.DataFrame(res["tokens"])
        df.insert(0, "#", range(1, len(df) + 1))
        tcol = next((c for c in df.columns if c.lower() in ("type", "kind", "category")), None)
        if tcol:
            pick = st.multiselect("Filter by token type", sorted(df[tcol].astype(str).unique()))
            if pick:
                df = df[df[tcol].astype(str).isin(pick)]
            styled = df.style.apply(
                lambda r: ["background-color: rgba(239,68,68,.25)" if str(r[tcol]) == "INVALID" else "" for _ in r], axis=1)
            st.dataframe(styled, width="stretch", hide_index=True, height=420)
        else:
            st.dataframe(df, width="stretch", hide_index=True, height=420)
    else:
        st.info("No tokens.")


# ---- AST
def ast_to_dot(ast):
    """Render the AST as a connected, labeled tree instead of indented text."""
    nodes, edges = [], []
    next_id = 0

    def add_node(value, parent=None, edge_label=None):
        nonlocal next_id
        node_id = f"n{next_id}"
        next_id += 1

        if isinstance(value, dict):
            kind = str(value.get("type", "NODE"))
            details = [
                f"{key}: {child}" for key, child in value.items()
                if key not in {"type", "line", "statements", "condition", "then_block", "else_block", "body", "value", "left", "right", "operand"}
                and not isinstance(child, (dict, list))
            ]
            if kind in {"LITERAL", "IDENTIFIER"} and "value" in value:
                details.append(str(value["value"]))
            elif kind == "BINARY" and "operator" in value:
                details.append(str(value["operator"]))
            elif kind == "UNARY" and "operator" in value:
                details.append(str(value["operator"]))
            label = kind + ("\n" + " · ".join(details) if details else "")
        else:
            label = str(value)

        shape = "ellipse" if not nodes else "box"
        style = "filled"
        fill = "#243447" if not nodes else "#18212f"
        nodes.append(f'{node_id} [label={json.dumps(label, ensure_ascii=False)}, shape={shape}, style="{style},rounded", fillcolor="{fill}", color="#64748b", fontcolor="#f8fafc"];')
        if parent is not None:
            edge = f'{parent} -> {node_id}'
            if edge_label:
                edge += f' [label={json.dumps(edge_label)}, fontcolor="#94a3b8", color="#64748b"];'
            else:
                edge += ' [color="#64748b"];'
            edges.append(edge)

        if isinstance(value, dict):
            for key, child in value.items():
                if isinstance(child, dict):
                    add_node(child, node_id, key)
                elif isinstance(child, list):
                    child_index = 0
                    for item in child:
                        if isinstance(item, (dict, list)):
                            child_index += 1
                            label_key = f"statement {child_index}" if key == "statements" else key
                            add_node(item, node_id, label_key)
        elif isinstance(value, list):
            for item in value:
                add_node(item, node_id)
        return node_id

    add_node(ast)
    return "digraph AST {\nrankdir=TB; graph [bgcolor=\"transparent\", ordering=out, nodesep=0.28, ranksep=0.42];\nnode [fontname=\"sans-serif\", fontsize=10, margin=\"0.12,0.08\"];\nedge [fontname=\"sans-serif\", fontsize=8, arrowsize=0.65];\n" + "\n".join(nodes + edges) + "\n}"


with tabs[2]:
    if res["ast"] is None:
        st.info("No tree (parser produced nothing).")
    else:
        st.graphviz_chart(ast_to_dot(res["ast"]), width="stretch")
        with st.expander("AST data (JSON)"):
            st.json(res["ast"], expanded=False)

# ---- Symbols
with tabs[3]:
    if res["symbols"]:
        rows = []
        for name, info in res["symbols"].items():
            rows.append({"Name": name, "Type": info if not isinstance(info, dict) else info.get("type", info)})
        st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)
    else:
        st.info("Empty symbol table.")

# ---- TAC
with tabs[4]:
    if res["tac"]:
        st.code("\n".join(f"{i:>3}  {l}" for i, l in enumerate(res["tac"], 1)), language="text")
        st.download_button("Download TAC", "\n".join(res["tac"]), file_name="output.tac", mime="text/plain")
    elif errs:
        st.warning("TAC is generated only when the program has no errors.")
    else:
        st.info("No TAC (program has no executable statements).")
