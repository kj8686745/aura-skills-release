#!/usr/bin/env python3
"""用合成像素和独立证据文件验证门禁行为，不将这些样例称为业务浏览器验收。"""

from __future__ import annotations

import argparse
import copy
import hashlib
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageDraw


SCRIPT = Path(__file__).with_name("check-ui-design.py")
SPEC = importlib.util.spec_from_file_location("ui_design_check", SCRIPT)
CHECK = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CHECK)


def write_json(path: Path, value: dict) -> None:
    """写入测试自己的证据文件，不改业务数据或浏览器状态。"""
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def digest(path: Path) -> str:
    """对测试实际落盘字节计算哈希。"""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fixture(root: Path, scale: int = 1, zoom: float = 1) -> tuple[dict, dict, dict]:
    """建立可独立运行的合成组件，实际裁图位于非零视口原点。"""
    root.mkdir(parents=True, exist_ok=True)
    image = Image.new("RGB", (240, 120), "white")
    draw = ImageDraw.Draw(image)
    draw.text((20, 17), "Device A", fill=(30, 40, 60))
    draw.rectangle((182, 22, 204, 44), outline=(40, 120, 255), width=1)
    draw.line((185, 39, 200, 25), fill=(40, 120, 255), width=1)
    if scale != 1:
        image = image.resize((240 * scale, 120 * scale), Image.Resampling.NEAREST)
    image.save(root / "reference.png")
    image.save(root / "actual.png")
    mapping = root / "design-mapping.md"
    mapping.write_text("# Synthetic fixture mapping\nFixture-only source; not a real browser capture.\nUSER-EXCEPTION-001: approved example background exclusion.\n", encoding="utf-8")
    conditions = {"viewport": [800, 600], "deviceScaleFactor": scale, "browserZoom": zoom, "theme": "light", "fonts": ["Fixture Sans"], "scopeCss": [0, 0, 240, 120]}
    baseline = {
        "version": 1,
        "design": {"kind": "screenshot", "source": "Synthetic fixture", "revision": "fixture-1", "scope": "Synthetic component only", "frameworkMapping": mapping.name, "frameworkMappingSha256": digest(mapping)},
        "minimumScore": 96,
        "expectedStates": ["default"],
        "states": [{
            "id": "default", "reference": "reference.png", "referenceSha256": digest(root / "reference.png"), "capture": conditions,
            "expectedRegions": ["business", "title", "icon"],
            "regions": [
                {"id": "business", "role": "business", "box": [0, 0, 240 * scale, 120 * scale], "kind": "layout", "checkIds": ["panel-box"]},
                {"id": "title", "box": [20 * scale, 16 * scale, 100 * scale, 20 * scale], "kind": "text", "critical": True, "checkIds": ["title-text", "title-box"]},
                {"id": "icon", "box": [180 * scale, 20 * scale, 28 * scale, 28 * scale], "kind": "icon", "critical": True, "checkIds": ["icon-id", "icon-box"]},
            ],
            "checks": [
                {"id": "panel-box", "kind": "geometry", "selector": ".panel", "expected": [0, 0, 240, 120]},
                {"id": "title-text", "kind": "text", "selector": ".title", "expected": "Device A"},
                {"id": "title-box", "kind": "geometry", "selector": ".title", "expected": [20, 16, 100, 20]},
                {"id": "icon-id", "kind": "icon", "selector": ".icon", "expected": "business-device-icon"},
                {"id": "icon-box", "kind": "geometry", "selector": ".icon", "expected": [180, 20, 28, 28]},
            ], "masks": [],
        }],
    }
    observed_conditions = copy.deepcopy(conditions)
    observed_conditions["scopeCss"] = [100, 60, 240, 120]
    observed = {"screenshotSha256": digest(root / "actual.png"), "url": "fixture://synthetic-component", "capturedAt": "2026-11-24T00:00:00Z", "capture": observed_conditions, "entries": {
        ".panel": {"geometry": [100, 60, 240, 120]},
        ".title": {"text": "Device A", "geometry": [120, 76, 100, 20]},
        ".icon": {"icon": "business-device-icon", "geometry": [280, 80, 28, 28]},
    }}
    actual = {"version": 1, "baselineSha256": "", "states": [{"id": "default", "actual": "actual.png", "observed": "actual-observed.json", "coveredRegionIds": ["business", "title", "icon"]}]}
    save_fixture(root, baseline, actual, observed)
    return baseline, actual, observed


def save_fixture(root: Path, baseline: dict, actual: dict, observed: dict) -> None:
    """基线变动只用于明确构造测试，实际运行禁止据低分重写期望。"""
    write_json(root / "design-baseline.json", baseline)
    actual["baselineSha256"] = digest(root / "design-baseline.json")
    write_json(root / "actual-captures.json", actual)
    write_json(root / "actual-observed.json", observed)


def figma_fixture(root: Path, baseline: dict, actual: dict, observed: dict) -> None:
    """构造独立的合成Figma原始/解析证据，验证其与浏览器观察分离。"""
    (root / "figma-raw.txt").write_text("Synthetic Figma raw node response; test only.", encoding="utf-8")
    styles = {"font-family": "Fixture Sans", "font-size": "16px", "font-weight": "500", "line-height": "24px", "letter-spacing": "normal", "color": "rgb(30, 40, 60)"}
    context = {"source": {"fileKey": "fixture-file", "nodeId": "1:1", "revision": "fixture-1"}, "rawEvidence": "figma-raw.txt", "rawSha256": digest(root / "figma-raw.txt"), "states": {"default": {"nodeId": "1:1", "variant": "State=Default", "variableMode": "Light", "nodes": {
        "panel": {"geometry": [0, 0, 240, 120], "styles": {"border-radius": "10px"}},
        "title": {"geometry": [20, 16, 100, 20], "styles": styles, "text": "Device A", "fontFamilies": ["Fixture Sans"]},
        "icon": {"geometry": [180, 20, 28, 28], "styles": {"width": "28px"}, "icon": "business-device-icon"},
    }}}}
    write_json(root / "figma-context.json", context)
    baseline["design"].update({"kind": "figma", "fileKey": "fixture-file", "nodeId": "1:1", "contextEvidence": "figma-context.json", "contextSha256": digest(root / "figma-context.json")})
    state = baseline["states"][0]
    state["figma"] = {"nodeId": "1:1", "variant": "State=Default", "variableMode": "Light"}
    for check in state["checks"]:
        check["sourceNodeId"] = check["selector"][1:]
    for node, values in (("panel", {"border-radius": "10px"}), ("title", styles), ("icon", {"width": "28px"})):
        observed["entries"][f".{node}"]["styles"] = values.copy()
        for prop, value in values.items():
            identity = f"{node}-{prop}"
            state["checks"].append({"id": identity, "kind": "style", "selector": f".{node}", "sourceNodeId": node, "property": prop, "expected": value})
            state["regions"][[item["id"] for item in state["regions"]].index("business" if node == "panel" else node)]["checkIds"].append(identity)
    observed["entries"][".title"]["renderedFonts"] = ["Fixture Sans"]
    state["checks"].append({"id": "title-font", "kind": "font", "selector": ".title", "sourceNodeId": "title", "expected": ["Fixture Sans"]})
    state["regions"][1]["checkIds"].append("title-font")
    save_fixture(root, baseline, actual, observed)


class UiDesignCheckTests(unittest.TestCase):
    """检查实际检测行为和失败模式，不靠匹配文档句子代替验证。"""

    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(prefix="aura-ui-design-")
        self.root = Path(self.temp.name).resolve()
        self.assertEqual(self.root.parent, Path(tempfile.gettempdir()).resolve())
        self.addCleanup(self.temp.cleanup)
        self.baseline, self.actual, self.observed = fixture(self.root)

    def check(self) -> tuple[dict, int]:
        try:
            return CHECK.run(self.root / "design-baseline.json", self.root / "actual-captures.json", self.root / "report")
        except CHECK.EvidenceError as error:
            return {"status": "incomplete", "reason": str(error)}, 2

    def save(self) -> None:
        save_fixture(self.root, self.baseline, self.actual, self.observed)

    def test_identical_images_and_evidence_pass_with_artifacts(self) -> None:
        report, code = self.check()
        self.assertEqual(code, 0)
        self.assertEqual(report["visualAgreement"], 100)
        self.assertTrue((self.root / "report/default-diff.png").is_file())
        self.assertTrue((self.root / "report/default-overlay.png").is_file())

    def test_small_missing_icon_is_not_hidden_by_white_background(self) -> None:
        image = Image.open(self.root / "actual.png").convert("RGB")
        ImageDraw.Draw(image).rectangle((180, 20, 207, 47), fill="white")
        image.save(self.root / "actual.png")
        self.observed["screenshotSha256"] = digest(self.root / "actual.png")
        self.save()
        report, code = self.check()
        self.assertEqual(code, 1)
        self.assertGreater(report["states"][0]["regions"][0]["pixelAgreement"], 96)
        self.assertEqual(report["states"][0]["regions"][2]["edgeF1"], 0)

    def test_same_pixels_wrong_text_identity_fails(self) -> None:
        self.observed["entries"][".title"]["text"] = "Wrong device"
        self.save()
        report, code = self.check()
        self.assertEqual(code, 1)
        self.assertEqual(report["visualAgreement"], 100)

    def test_reference_replacement_after_freeze_is_incomplete(self) -> None:
        Image.new("RGB", (240, 120), "black").save(self.root / "reference.png")
        self.assertEqual(self.check()[1], 2)

    def test_mapping_replacement_after_freeze_is_incomplete(self) -> None:
        (self.root / "design-mapping.md").write_text("changed mapping", encoding="utf-8")
        self.assertEqual(self.check()[1], 2)

    def test_missing_actual_state_is_incomplete(self) -> None:
        self.baseline["expectedStates"].append("processed")
        extra = copy.deepcopy(self.baseline["states"][0])
        extra["id"] = "processed"
        self.baseline["states"].append(extra)
        self.save()
        self.assertEqual(self.check()[1], 2)

    def test_missing_actual_region_is_incomplete(self) -> None:
        self.actual["states"][0]["coveredRegionIds"].remove("icon")
        self.save()
        self.assertEqual(self.check()[1], 2)

    def test_dimension_mismatch_is_not_resized(self) -> None:
        Image.new("RGB", (241, 120), "white").save(self.root / "actual.png")
        self.observed["screenshotSha256"] = digest(self.root / "actual.png")
        self.save()
        self.assertEqual(self.check()[1], 2)

    def test_all_masked_and_critical_masked_are_incomplete(self) -> None:
        for rectangle in ([0, 0, 240, 120], [20, 16, 100, 20]):
            self.baseline["states"][0]["masks"] = [{"box": rectangle, "reason": "test", "acceptedReference": "USER-EXCEPTION-001"}]
            self.save()
            self.assertEqual(self.check()[1], 2)

    def test_accepted_noncritical_exclusion_is_reported(self) -> None:
        self.baseline["states"][0]["masks"] = [{"box": [220, 100, 10, 10], "reason": "fixture background", "acceptedReference": "USER-EXCEPTION-001"}]
        self.save()
        report, code = self.check()
        self.assertEqual(code, 0)
        self.assertGreater(report["states"][0]["excludedPixelFraction"], 0)

    def test_crop_origin_and_dpr_two_at_ninety_percent_zoom(self) -> None:
        self.baseline, self.actual, self.observed = fixture(self.root, scale=2, zoom=0.9)
        report, code = self.check()
        self.assertEqual(code, 0)
        self.assertEqual(report["states"][0]["cssToImageScale"], [2, 2])

    def test_figma_same_images_wrong_computed_style_fails(self) -> None:
        figma_fixture(self.root, self.baseline, self.actual, self.observed)
        self.observed["entries"][".title"]["styles"]["font-size"] = "17px"
        self.save()
        report, code = self.check()
        self.assertEqual(code, 1)
        self.assertEqual(report["visualAgreement"], 100)

    def test_figma_missing_actual_rendered_font_is_incomplete(self) -> None:
        figma_fixture(self.root, self.baseline, self.actual, self.observed)
        del self.observed["entries"][".title"]["renderedFonts"]
        self.save()
        self.assertEqual(self.check()[1], 2)

    def test_figma_independent_context_passes(self) -> None:
        figma_fixture(self.root, self.baseline, self.actual, self.observed)
        self.assertEqual(self.check()[1], 0)

    def test_empty_figma_context_is_incomplete(self) -> None:
        figma_fixture(self.root, self.baseline, self.actual, self.observed)
        write_json(self.root / "figma-context.json", {})
        self.baseline["design"]["contextSha256"] = digest(self.root / "figma-context.json")
        self.save()
        self.assertEqual(self.check()[1], 2)

    def test_thin_icon_color_change_is_not_only_grayscale_edges(self) -> None:
        reference = Image.new("RGB", (28, 28), "white")
        actual = reference.copy()
        ImageDraw.Draw(reference).line((10, 14, 18, 14), fill=(40, 120, 255), width=1)
        ImageDraw.Draw(actual).line((10, 14, 18, 14), fill=(239, 68, 68), width=1)
        result = CHECK.region_score(reference, actual, Image.new("L", reference.size, 255))
        self.assertGreaterEqual(result["pixelAgreement"], 96)
        self.assertGreaterEqual(result["edgeF1"], 96)
        self.assertLess(result["detailColorAgreement"], 96)

    def test_raw_fraction_below_threshold_is_not_rounded_to_pass(self) -> None:
        reference = Image.new("RGB", (100, 100), (200, 200, 200))
        actual = reference.copy()
        draw = ImageDraw.Draw(actual)
        draw.rectangle((10, 10, 29, 29), fill=(209, 200, 200))
        draw.point((30, 10), fill=(209, 200, 200))
        result = CHECK.region_score(reference, actual, Image.new("L", reference.size, 255))
        self.assertAlmostEqual(result["visualAgreement"], 95.99)
        self.assertLess(result["visualAgreement"], 96)

    def test_cli_outputs_nonzero_for_missing_evidence(self) -> None:
        (self.root / "actual.png").unlink()
        result = subprocess.run([sys.executable, str(SCRIPT), "--baseline", str(self.root / "design-baseline.json"), "--actual", str(self.root / "actual-captures.json"), "--out", str(self.root / "cli-report")], capture_output=True, text=True)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(json.loads(result.stdout)["status"], "incomplete")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write-example", type=Path, help="生成独立可运行的合成输入包；目标目录必须为空")
    args, remaining = parser.parse_known_args()
    if args.write_example:
        destination = args.write_example.resolve()
        if destination.exists() and any(destination.iterdir()):
            parser.error("示例目标目录必须为空，不覆盖已有文件")
        fixture(destination)
        print(destination)
    else:
        unittest.main(argv=[sys.argv[0], *remaining])
