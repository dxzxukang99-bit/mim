"""Exercise the research stack with synthetic panel data and interview text."""

import argparse
import os
from importlib.metadata import version
from pathlib import Path
import sys
import warnings

import matplotlib

matplotlib.use("Agg")

from matplotlib import image, pyplot as plt
import networkx as nx
import numpy as np
import pandas as pd
import pymupdf
from docx import Document
from linearmodels.panel import PanelOLS
from openpyxl import load_workbook
from pptx import Presentation
from pptx.util import Inches
from scipy import stats
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
import statsmodels.formula.api as smf

from research_tools import (
    CODE_FIELDS, ROOT, UNIT_FIELDS, candidate_codes, configure_chinese_plots,
    document_units, read_rows, write_rows,
)


TITLE = "管理学研究环境验证"
PLOT_TITLE = "组织绩效回归系数"
INTERVIEW = "团队每周复盘，遇到交付延误时会调整排班。"
PDF_TEXT = "供应链中断后，企业建立了跨部门协同机制。"


def verify_documents(output):
    pdf_file = output / "合成文献.pdf"
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        page.insert_text((72, 72), PDF_TEXT, fontsize=14, fontname="china-s")
        pdf.save(pdf_file)

    interview_file = output / "合成访谈.docx"
    interview = Document()
    interview.add_paragraph(INTERVIEW)
    interview.add_table(rows=1, cols=1).cell(0, 0).text = "项目组保留跨部门协作记录。"
    interview.save(interview_file)

    units_file = output / "文本摘录.csv"
    write_rows(units_file, UNIT_FIELDS, (
        unit for path in (pdf_file, interview_file) for unit in document_units(path)
    ))
    units = list(read_rows(units_file))
    assert [(unit["unit_type"], unit["unit"]) for unit in units] == [
        ("page", "1"), ("paragraph", "1"), ("table_1_row", "1"),
    ]
    assert units[0]["text"].replace(" ", "") == PDF_TEXT
    assert units[1]["text"] == INTERVIEW

    codebook_file = output / "示例编码表.csv"
    write_rows(codebook_file, ("code", "keyword"), (
        {"code": "组织学习", "keyword": "复盘"},
        {"code": "组织学习", "keyword": "排班"},
        {"code": "部门协作", "keyword": "跨部门"},
    ))
    candidates_file = output / "待复核编码.csv"
    write_rows(candidates_file, CODE_FIELDS, candidate_codes(units, read_rows(codebook_file)))
    candidates = pd.read_csv(candidates_file, encoding="utf-8-sig")
    assert candidates["code"].tolist() == ["部门协作", "组织学习", "部门协作"]
    assert candidates.loc[1, "hits"] == "复盘 | 排班"

    vectorizer = TfidfVectorizer(analyzer="char", ngram_range=(2, 3))
    vectors = vectorizer.fit_transform([unit["text"] for unit in units])
    similarities = cosine_similarity(vectors)
    np.testing.assert_allclose(np.diag(similarities), 1.0)
    assert similarities[0, 2] > similarities[0, 1]

    graph = nx.Graph()
    graph.add_edges_from((Path(row.source).name, row.code) for row in candidates.itertuples())
    assert nx.shortest_path_length(graph, "合成文献.pdf", "组织学习") == 3
    return candidates


def verify_models():
    rng = np.random.default_rng(42)
    panel = pd.MultiIndex.from_product([range(48), range(6)], names=["firm", "period"])
    data = pd.DataFrame(index=panel)
    data["training"] = rng.normal(size=len(panel))
    data["competition"] = rng.normal(size=len(panel))
    errors = rng.normal(scale=0.3, size=len(panel))
    data["performance"] = (
        1.4 * data["training"] - 0.65 * data["competition"]
        + rng.normal(scale=0.5, size=48)[panel.codes[0]]
        + rng.normal(scale=0.2, size=6)[panel.codes[1]] + errors
    )
    t_stat = stats.ttest_1samp(data["performance"], popmean=0).statistic
    assert np.isfinite(t_stat)

    ols = smf.ols("performance ~ training + competition", data=data).fit(cov_type="HC3")
    fixed = PanelOLS.from_formula(
        "performance ~ 1 + training + competition + EntityEffects + TimeEffects", data=data,
    ).fit(cov_type="clustered", cluster_entity=True)

    terms = {"training": "员工培训", "competition": "竞争强度"}
    results = []
    for model, name in ((ols, "合并回归"), (fixed, "双向固定效应")):
        interval = model.conf_int()
        for variable, label in terms.items():
            lower, upper = interval.loc[variable]
            results.append((name, label, model.params[variable], lower, upper))
    np.testing.assert_allclose(ols.params[list(terms)], [1.4, -0.65], atol=0.2)
    np.testing.assert_allclose(fixed.params[list(terms)], [1.4, -0.65], atol=0.12)
    return pd.DataFrame(results, columns=["模型", "变量", "系数", "置信下限", "置信上限"])


def write_reports(output, results, candidates):
    plot_rows = results[results["模型"] == "双向固定效应"]
    plot_labels = plot_rows["变量"].tolist()
    axis_label = "估计系数（95% 置信区间）"
    font, path = configure_chinese_plots(PLOT_TITLE + axis_label + "".join(plot_labels) + "−0123456789.")
    print(f"CJK font: {font} ({path})")

    png_file, pdf_file = output / "回归系数.png", output / "回归系数.pdf"
    figure, ax = plt.subplots(figsize=(6.5, 2.7), layout="constrained")
    coefficients = plot_rows["系数"].to_numpy()
    bounds = [coefficients - plot_rows["置信下限"], plot_rows["置信上限"] - coefficients]
    ax.errorbar(coefficients, plot_labels, xerr=bounds, fmt="o", capsize=4, color="#173e5b")
    ax.axvline(0, color="#717d85", linewidth=1, linestyle="--")
    ax.set(title=PLOT_TITLE, xlabel=axis_label, xlim=(-1.1, 1.8))
    ax.margins(y=0.4)
    ax.spines[["top", "right"]].set_visible(False)
    with warnings.catch_warnings():
        warnings.filterwarnings("error", message="Glyph .* missing from font.*")
        figure.savefig(png_file, dpi=300)
        figure.savefig(pdf_file)
    plt.close(figure)
    assert image.imread(png_file).shape[:2] == (810, 1950)
    with pymupdf.open(pdf_file) as pdf:
        assert PLOT_TITLE in "".join(pdf[0].get_text().split())

    excel_file = output / "分析表.xlsx"
    with pd.ExcelWriter(excel_file, engine="openpyxl") as writer:
        results.to_excel(writer, sheet_name="回归结果", index=False)
        candidates[["source", "unit_type", "unit", "code", "hits"]].to_excel(
            writer, sheet_name="待复核编码", index=False,
        )
    workbook = load_workbook(excel_file, read_only=True)
    try:
        assert workbook.sheetnames == ["回归结果", "待复核编码"]
        assert workbook["回归结果"]["A2"].value == "合并回归"
        assert workbook["待复核编码"]["D3"].value == "组织学习"
    finally:
        workbook.close()

    report_file = output / "研究报告.docx"
    report = Document()
    report.add_heading(TITLE, 0)
    report.add_paragraph("示例使用合成企业面板数据。系数与置信区间用于检查计算和导出流程。")
    report.add_picture(str(png_file), width=Inches(5.5))
    report.save(report_file)
    assert Document(report_file).paragraphs[0].text == TITLE

    presentation_file = output / "研究简报.pptx"
    presentation = Presentation()
    slide = presentation.slides.add_slide(presentation.slide_layouts[5])
    slide.shapes.title.text = TITLE
    slide.shapes.add_picture(str(png_file), Inches(1), Inches(1.65), width=Inches(8))
    presentation.save(presentation_file)
    assert Presentation(presentation_file).slides[0].shapes.title.text == TITLE


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "outputs" / "verification")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    print(f"Python {sys.version.split()[0]} on {sys.platform}")
    for line in (ROOT / "requirements.in").read_text(encoding="utf-8").splitlines():
        package = line.split("<", maxsplit=1)[0]
        print(f"{package}=={version(package)}")
    candidates = verify_documents(args.output)
    results = verify_models()
    write_reports(args.output, results, candidates)
    print(f"All checks passed. Artifacts: {os.path.relpath(args.output)}")


if __name__ == "__main__":
    main()
