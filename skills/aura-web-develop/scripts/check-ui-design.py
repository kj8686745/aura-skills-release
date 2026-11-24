#!/usr/bin/env python3
"""按预声明状态、区域和 DOM 观察证据核对 UI 设计；不采集浏览器、不自动安装依赖。"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

try:
    from PIL import Image, ImageChops, ImageDraw, ImageFilter
except ImportError:
    print("缺少 Pillow；请使用已有图像运行环境。未安装依赖，未计算分数。", file=sys.stderr)
    raise SystemExit(2)


ALGORITHM = "ui-visual-agreement-v1"  # 同一轮验收固定算法，不通过调参抬高分数。
COLOR_TOLERANCE = 8  # RGB 任一通道差值大于 8 的像素计为不一致。
EDGE_THRESHOLD = 24  # 灰度 FIND_EDGES 大于 24 视为边缘。
EDGE_DISTANCE = 1  # 边缘匹配最多允许 1 个图像像素的栅格差异，不移动原图。
FIGMA_TEXT_PROPERTIES = {"font-family", "font-size", "font-weight", "line-height", "letter-spacing", "color"}
CAPTURE_KEYS = {"viewport", "deviceScaleFactor", "browserZoom", "theme", "fonts", "scopeCss"}


class EvidenceError(ValueError):
    """输入或证据不完整，不得返回视觉达标。"""


def require(condition: bool, message: str) -> None:
    """校验必要前提，失败时保留明确缺证原因。"""
    if not condition:
        raise EvidenceError(message)


def load_json(path: Path) -> dict[str, Any]:
    """读取本地 JSON 对象，拒绝非有限数字及伪装为有效结果的空对象。"""
    def invalid_constant(value: str) -> None:
        raise EvidenceError(f"JSON 包含非有限数字：{value}")

    require(path.is_file(), f"文件不存在：{path}")
    value = json.loads(path.read_text(encoding="utf-8-sig"), parse_constant=invalid_constant)
    require(isinstance(value, dict), f"JSON 顶层必须为对象：{path}")
    return value


def text(value: Any, name: str) -> str:
    """要求可追溯的非空标识或来源，不接受布尔已核对代替证据。"""
    require(isinstance(value, str) and bool(value.strip()), f"{name} 必须为非空字符串")
    return value


def sha256(path: Path) -> str:
    """计算本地证据字节哈希，不仅冻结可被替换内容的路径。"""
    require(path.is_file(), f"证据文件不存在：{path}")
    return hashlib.sha256(path.read_bytes()).hexdigest()


def number(value: Any, name: str) -> float:
    """校验有限数值，避免 Python 将布尔值当成数字。"""
    require(type(value) in (int, float) and math.isfinite(value), f"{name} 必须为有限数字")
    return float(value)


def object_list(value: Any, name: str) -> list[dict[str, Any]]:
    """限定清单为对象数组，格式错误统一归为缺证而不是未捕获异常。"""
    require(isinstance(value, list) and bool(value) and all(isinstance(item, dict) for item in value), f"{name}需要非空对象数组")
    return value


def names(value: Any, name: str) -> list[str]:
    """要求预声明ID完整、非空且不重复。"""
    require(isinstance(value, list) and bool(value) and all(isinstance(item, str) and bool(item) for item in value), f"{name}需要非空ID数组")
    require(len(set(value)) == len(value), f"{name}不能包含重复ID")
    return value


def box(value: Any, size: tuple[int, int], name: str) -> tuple[int, int, int, int]:
    """把图像像素的 x/y/width/height 转为合法矩形，不自动裁剪越界范围。"""
    require(isinstance(value, list) and len(value) == 4, f"{name} 必须为 [x,y,width,height]")
    require(all(type(item) is int for item in value), f"{name} 必须使用整数图像像素")
    x, y, width, height = value
    require(width > 0 and height > 0 and x >= 0 and y >= 0, f"{name} 不能为空或负数")
    require(x + width <= size[0] and y + height <= size[1], f"{name} 越出截图边界")
    return x, y, x + width, y + height


def count(mask: Any) -> int:
    """统计二值遮罩中的有效像素。"""
    return mask.histogram()[255]


def opaque_image(path: Path, background: Any = None) -> Any:
    """读取原像素；透明图只按预声明同一背景合成，不缩放、旋转或平移。"""
    require(path.is_file(), f"截图不存在：{path}")
    with Image.open(path) as source:
        require(source.width * source.height <= 50_000_000, "单张截图超过 5000 万像素，请声明组件范围后重新采集")
        rgba = source.convert("RGBA")
        if rgba.getchannel("A").getextrema() != (255, 255):
            require(isinstance(background, list) and len(background) == 3 and all(type(v) is int and 0 <= v <= 255 for v in background), f"透明截图缺少预声明RGB背景：{path}")
            rgba = Image.alpha_composite(Image.new("RGBA", rgba.size, tuple(background) + (255,)), rgba)
        return rgba.convert("RGB")


def capture(value: Any, name: str) -> dict[str, Any]:
    """检查截图采集条件，缺少视口、缩放或字体条件时不比较。"""
    require(isinstance(value, dict) and CAPTURE_KEYS <= value.keys(), f"{name} 缺少采集条件")
    viewport = value["viewport"]
    require(isinstance(viewport, list) and len(viewport) == 2 and all(type(v) is int and v > 0 for v in viewport), f"{name}.viewport 无效")
    require(number(value["deviceScaleFactor"], name) > 0 and number(value["browserZoom"], name) > 0, f"{name} 缩放必须大于零")
    text(value["theme"], f"{name}.theme")
    require(isinstance(value["fonts"], list) and bool(value["fonts"]), f"{name}.fonts 不能为空")
    for font in value["fonts"]:
        text(font, f"{name}.fonts")
    scope = value["scopeCss"]
    require(isinstance(scope, list) and len(scope) == 4, f"{name}.scopeCss需要viewport CSS像素[x,y,width,height]")
    x, y, width, height = [number(item, f"{name}.scopeCss") for item in scope]
    require(x >= 0 and y >= 0 and width > 0 and height > 0 and x + width <= viewport[0] and y + height <= viewport[1], f"{name}.scopeCss不在采集视口内")
    return {key: value[key] for key in CAPTURE_KEYS}


def image_scale(size: tuple[int, int], settings: dict[str, Any]) -> tuple[float, float]:
    """以真实裁图CSS范围和像素尺寸推导映射；DPR与zoom只作条件，不重复相乘。"""
    width, height = settings["scopeCss"][2:]
    sx, sy = size[0] / width, size[1] / height
    require(abs(size[0] - width * sy) <= 1 and abs(size[1] - height * sx) <= 1, "截图和CSS范围非等比例，仅允许1图像像素取整差")
    return sx, sy


def edges(image: Any, valid: Any) -> Any:
    """提取可比区域边缘；剔除滤镜外边框和遮罩邻域，避免它们抬高边缘分数。"""
    result = image.convert("L").filter(ImageFilter.FIND_EDGES).point(lambda p: 255 if p > EDGE_THRESHOLD else 0)
    safe = valid.filter(ImageFilter.MinFilter(3))
    draw = ImageDraw.Draw(safe)
    draw.rectangle((0, 0, image.width - 1, image.height - 1), outline=0, width=1)
    return ImageChops.multiply(result, safe)


def region_score(reference: Any, actual: Any, valid: Any) -> dict[str, float | int]:
    """重算颜色一致率和边缘 F1；区域分数取二者较小值，不按大背景加权平均。"""
    compared = count(valid)
    require(compared > 0, "区域被全部排除，不能计算分数")
    channels = ImageChops.difference(reference, actual).split()
    maximum = ImageChops.lighter(ImageChops.lighter(channels[0], channels[1]), channels[2])
    changed = maximum.point(lambda p: 255 if p > COLOR_TOLERANCE else 0)
    changed_count = count(ImageChops.multiply(changed, valid))
    pixel = 1 - changed_count / compared
    expected_edges = edges(reference, valid)
    actual_edges = edges(actual, valid)
    expected_count, actual_count = count(expected_edges), count(actual_edges)
    if expected_count == actual_count == 0:
        edge = 1.0
    elif not expected_count or not actual_count:
        edge = 0.0
    else:
        dilation = EDGE_DISTANCE * 2 + 1
        recall = count(ImageChops.multiply(expected_edges, actual_edges.filter(ImageFilter.MaxFilter(dilation)))) / expected_count
        precision = count(ImageChops.multiply(actual_edges, expected_edges.filter(ImageFilter.MaxFilter(dilation)))) / actual_count
        edge = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    # 细线改色可能不改变灰度边缘形状；另在边缘邻域计算颜色一致率，避免被大块留白稀释。
    detail_mask = ImageChops.multiply(ImageChops.lighter(expected_edges, actual_edges).filter(ImageFilter.MaxFilter(3)), valid)
    detail_count = count(detail_mask)
    detail_color = 1 - count(ImageChops.multiply(changed, detail_mask)) / detail_count if detail_count else pixel
    return {"comparedPixels": compared, "changedPixels": changed_count, "referenceEdgePixels": expected_count, "actualEdgePixels": actual_count, "pixelAgreement": pixel * 100, "edgeF1": edge * 100, "detailColorAgreement": detail_color * 100, "visualAgreement": min(pixel, edge, detail_color) * 100}


def observed_checks(state: dict[str, Any], observed: dict[str, Any], figma: bool) -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]]]:
    """用采集的文本、图标身份、几何及计算样式逐项核验，不接收手填通过布尔值。"""
    checks = state.get("checks")
    entries = observed.get("entries")
    require(isinstance(checks, list) and bool(checks), "每个状态需要关键项检查")
    require(isinstance(entries, dict), "观察证据缺少 entries 对象")
    results: list[dict[str, Any]] = []
    by_id: dict[str, dict[str, Any]] = {}
    for check in checks:
        require(isinstance(check, dict), "检查项必须为对象")
        identity = text(check.get("id"), "check.id")
        require(identity not in by_id, f"重复检查项：{identity}")
        selector = text(check.get("selector"), f"{identity}.selector")
        kind = check.get("kind")
        require(kind in ("text", "icon", "style", "geometry", "font"), f"不支持的检查类型：{identity}")
        require(selector in entries and isinstance(entries[selector], dict), f"缺少实际节点观察：{selector}")
        entry = entries[selector]
        expected = check.get("expected")
        if kind in ("text", "icon"):
            text(expected, f"{identity}.expected")
            require(isinstance(entry.get(kind), str), f"缺少 {selector} 的 {kind} 观察")
            actual = entry[kind]
            passed = actual == expected
        elif kind == "font":
            require(isinstance(expected, list) and bool(expected) and all(isinstance(item, str) and item for item in expected), f"{identity} 需要实际渲染字体族列表")
            actual = entry.get("renderedFonts")
            require(isinstance(actual, list) and bool(actual) and all(isinstance(item, str) and item for item in actual), f"缺少 {selector} 的实际渲染字体证据；computedFontFamily和fonts.ready不能替代")
            passed = set(actual) == set(expected)
        elif kind == "geometry":
            require(isinstance(expected, list) and len(expected) == 4, f"{identity} 几何期望必须为CSS像素[x,y,width,height]")
            actual = entry.get("geometry")
            require(isinstance(actual, list) and len(actual) == 4, f"缺少 {selector} 几何观察")
            origin = observed["capture"]["scopeCss"][:2]
            actual = [number(actual[0], identity) - origin[0], number(actual[1], identity) - origin[1], number(actual[2], identity), number(actual[3], identity)]
            tolerance = number(check.get("tolerance", 0.5), f"{identity}.tolerance")
            require(0 <= tolerance <= 0.5, "几何容差不能超过0.5 CSS像素")
            passed = all(abs(number(a, identity) - number(b, identity)) <= tolerance for a, b in zip(actual, expected))
        else:
            prop = text(check.get("property"), f"{identity}.property")
            require(isinstance(expected, str) and bool(expected), f"{identity} 样式期望必须为计算值字符串")
            require(isinstance(entry.get("styles"), dict) and prop in entry["styles"], f"缺少 {selector} 样式：{prop}")
            actual = entry["styles"][prop]
            require(isinstance(actual, str), f"{identity} 样式实际值必须为字符串")
            passed = actual == expected
        result = {"id": identity, "kind": kind, "selector": selector, "expected": expected, "actual": actual, "passed": passed}
        results.append(result)
        by_id[identity] = check
    if figma:
        require(any(item["kind"] == "style" for item in checks), "Figma模式缺少真实样式契约")
    return results, by_id


def validate_figma_state(state: dict[str, Any], context: dict[str, Any]) -> None:
    """核对独立设计源的逐态实例及全部已提取样式，不让实现值反填期望。"""
    declared = state.get("figma")
    source = context.get("states", {}).get(state["id"])
    require(isinstance(declared, dict) and isinstance(source, dict), f"{state['id']} 缺少Figma状态实例来源")
    for key in ("nodeId", "variant", "variableMode"):
        require(text(declared.get(key), f"figma.{key}") == text(source.get(key), f"context.{key}"), f"{state['id']} Figma节点/变体/变量模式不一致")
    nodes = source.get("nodes")
    require(isinstance(nodes, dict) and bool(nodes), "Figma上下文没有可核对的实际节点")
    checks = state.get("checks", [])
    for node_id, node in nodes.items():
        require(isinstance(node, dict) and isinstance(node.get("styles"), dict) and bool(node["styles"]), f"Figma节点{node_id}缺少已解析样式")
        require(isinstance(node.get("geometry"), list) and len(node["geometry"]) == 4, f"Figma节点{node_id}缺少目标视口解析几何")
        candidates = [item for item in checks if item.get("sourceNodeId") == node_id]
        require(any(item.get("kind") == "geometry" and item.get("expected") == node["geometry"] for item in candidates), f"Figma节点{node_id}缺少独立几何期望")
        for prop, value in node["styles"].items():
            require(any(item.get("kind") == "style" and item.get("property") == prop and item.get("expected") == value for item in candidates), f"Figma节点{node_id}样式{prop}未完整纳入契约或期望不同")
    for check in checks:
        node_id = check.get("sourceNodeId")
        require(node_id in nodes, f"Figma检查{check.get('id')}未关联独立设计节点")
        node = nodes[node_id]
        kind = check.get("kind")
        if kind == "style":
            require(check.get("property") in node["styles"] and check.get("expected") == node["styles"][check["property"]], f"Figma检查{check.get('id')}样式期望不来自设计源")
        elif kind == "geometry":
            require(check.get("expected") == node["geometry"], f"Figma检查{check.get('id')}几何期望不来自设计源")
        elif kind == "font":
            require(isinstance(node.get("fontFamilies"), list) and bool(node["fontFamilies"]) and check.get("expected") == node["fontFamilies"], f"Figma检查{check.get('id')}字体期望不来自设计源")
        elif kind in ("text", "icon"):
            require(check.get("expected") == node.get(kind), f"Figma检查{check.get('id')}身份期望不来自设计源")


def compare_state(state: dict[str, Any], actual_state: dict[str, Any], base: Path, actual_base: Path, out: Path, figma: bool, minimum: float, protected: set[Path]) -> dict[str, Any]:
    """对一个声明状态输出原像素差异、叠图、区域分数和关键项结果。"""
    identity = text(state.get("id"), "state.id")
    require(bool(re.fullmatch(r"[a-z0-9][a-z0-9_-]*", identity)), "状态ID仅支持小写英文、数字、下划线和连字符")
    paths = {"reference": (base / text(state.get("reference"), f"{identity}.reference")).resolve()}
    paths.update({key: (actual_base / text(actual_state.get(key), f"{identity}.{key}")).resolve() for key in ("actual", "observed")})
    require(len(set(paths.values())) == 3, "参考图、实际图及观察文件必须为独立文件")
    reference_sha = sha256(paths["reference"])
    require(state.get("referenceSha256") == reference_sha, f"{identity} 参考图字节与冻结基线不一致")
    reference, actual = opaque_image(paths["reference"], state.get("background")), opaque_image(paths["actual"], state.get("background"))
    require(reference.size == actual.size, f"{identity} 截图尺寸不同，禁止自动缩放或对齐")
    expected_capture = capture(state.get("capture"), f"{identity}.capture")
    observed = load_json(paths["observed"])
    actual_capture = capture(observed.get("capture"), f"{identity}.observed.capture")
    require(all(actual_capture[key] == expected_capture[key] for key in CAPTURE_KEYS - {"scopeCss"}), f"{identity} 视口/DPR/缩放/主题/字体不一致")
    require(all(abs(a - b) <= 0.5 for a, b in zip(actual_capture["scopeCss"][2:], expected_capture["scopeCss"][2:])), f"{identity} 业务截图CSS尺寸不一致")
    sx, sy = image_scale(reference.size, expected_capture)
    image_scale(actual.size, actual_capture)
    actual_sha = sha256(paths["actual"])
    require(observed.get("screenshotSha256") == actual_sha, f"{identity} 观察证据未绑定当前实际截图SHA256")
    text(observed.get("url"), f"{identity}.observed.url")
    text(observed.get("capturedAt"), f"{identity}.observed.capturedAt")
    checks, check_ids = observed_checks(state, observed, figma)
    regions = object_list(state.get("regions"), f"{identity}.regions")
    expected_regions = names(state.get("expectedRegions"), f"{identity}.expectedRegions")
    require({item.get("id") for item in regions} == set(expected_regions) and len(regions) == len(expected_regions), f"{identity} 实际区域与预声明区域不一致")
    observed_regions = actual_state.get("coveredRegionIds")
    require(isinstance(observed_regions, list) and set(observed_regions) == set(expected_regions) and len(observed_regions) == len(expected_regions), f"{identity} 实际证据缺少预声明区域")
    valid = Image.new("L", reference.size, 255)
    masks = state.get("masks", [])
    require(isinstance(masks, list), "masks必须为数组")
    mask_boxes = []
    for item in masks:
        require(isinstance(item, dict), "mask必须为对象")
        text(item.get("reason"), "mask.reason")
        text(item.get("acceptedReference"), "mask.acceptedReference")
        rectangle = box(item.get("box"), reference.size, "mask.box")
        mask_boxes.append(rectangle)
        ImageDraw.Draw(valid).rectangle((rectangle[0], rectangle[1], rectangle[2] - 1, rectangle[3] - 1), fill=0)
    require(count(valid) > 0, f"{identity} 截图不能全部排除")
    coverage = Image.new("L", reference.size, 0)
    details = []
    critical_count = 0
    business_count = 0
    for region in regions:
        region_id = text(region.get("id"), "region.id")
        rectangle = box(region.get("box"), reference.size, region_id)
        ImageDraw.Draw(coverage).rectangle((rectangle[0], rectangle[1], rectangle[2] - 1, rectangle[3] - 1), fill=255)
        kind = region.get("kind", "layout")
        require(kind in ("layout", "text", "icon"), f"{region_id} kind无效")
        critical = region.get("critical", False)
        require(type(critical) is bool, f"{region_id}.critical必须为布尔值")
        links = region.get("checkIds", [])
        require(isinstance(links, list) and all(key in check_ids for key in links), f"{region_id} 引用了缺失检查项")
        if critical:
            critical_count += 1
            require(kind in ("text", "icon"), "关键区域必须标识文本或图标，不以整卡代替关键部件")
            identities = [check_ids[key] for key in links if check_ids[key]["kind"] == kind]
            require(bool(identities), f"{region_id} 缺少对应文本/图标身份检查")
            selector = identities[0]["selector"]
            anchors = [check_ids[key] for key in links if check_ids[key]["kind"] == "geometry" and check_ids[key]["selector"] == selector]
            require(bool(anchors), f"{region_id} 缺少同一关键部件的几何锚点检查")
            # 关键 ROI 必须紧贴其独立设计锚点，不能把文字或图标身份绑定到另一块白板。
            x, y, width, height = anchors[0]["expected"]
            expected_box = (x * sx, y * sy, (x + width) * sx, (y + height) * sy)
            require(all(abs(a - b) <= 2 for a, b in zip(rectangle, expected_box)), f"{region_id} ROI与设计部件锚点不对应（允许最多2图像像素边缘余量）")
            require(count(valid.crop(rectangle)) == (rectangle[2] - rectangle[0]) * (rectangle[3] - rectangle[1]), f"{region_id} 关键区域不能遮罩")
            if figma and kind == "text":
                styles = {check_ids[key].get("property") for key in links if check_ids[key]["kind"] == "style" and check_ids[key]["selector"] == selector}
                require(FIGMA_TEXT_PROPERTIES <= styles, f"{region_id} 缺少Figma字体/字号/字重/行高/颜色契约")
                require(any(check_ids[key]["kind"] == "font" and check_ids[key]["selector"] == selector for key in links), f"{region_id} 缺少Figma实际渲染字体检查")
        if region.get("role") == "business":
            business_count += 1
            require(rectangle == (0, 0, *reference.size), "完整业务区域必须覆盖整张预声明业务截图")
            require(any(check_ids[key]["kind"] == "geometry" for key in links), "完整业务区域需要几何锚点检查")
        result = region_score(reference.crop(rectangle), actual.crop(rectangle), valid.crop(rectangle))
        if critical:
            require(result["referenceEdgePixels"] > 0, f"{region_id} 关键区域为空白，不能代替真实部件")
        details.append({"id": region_id, "critical": critical, **result, "passed": result["visualAgreement"] >= minimum})
    require(critical_count > 0, f"{identity} 至少声明一个真实文本/图标关键区域")
    require(business_count == 1, f"{identity} 必须包含唯一完整业务区域，不能只比较局部白板")
    require(count(ImageChops.multiply(coverage, valid)) == count(valid), f"{identity} 区域未覆盖全部非排除比较范围")
    diff_path, overlay_path = out / f"{identity}-diff.png", out / f"{identity}-overlay.png"
    require(diff_path.resolve() not in protected and overlay_path.resolve() not in protected, "输出不能覆盖输入证据")
    diff = ImageChops.difference(reference, actual)
    diff.paste((0, 0, 0), mask=ImageChops.invert(valid))
    diff.save(diff_path)
    Image.blend(reference, actual, 0.5).save(overlay_path)
    score = min(item["visualAgreement"] for item in details)
    return {"id": identity, "reference": str(paths["reference"]), "referenceSha256": reference_sha, "actual": str(paths["actual"]), "actualSha256": actual_sha, "cssToImageScale": [sx, sy], "referenceScopeCss": expected_capture["scopeCss"], "actualScopeCss": actual_capture["scopeCss"], "visualAgreement": score, "excludedPixelFraction": 1 - count(valid) / (reference.width * reference.height), "masks": masks, "regions": details, "checks": checks, "diff": str(diff_path), "overlay": str(overlay_path), "passed": all(item["passed"] for item in details) and all(item["passed"] for item in checks)}


def run(contract_path: Path, actual_path: Path, out: Path) -> tuple[dict[str, Any], int]:
    """执行整批门禁；所有状态取最差分，缺证返回2、有效不达标返回1。"""
    contract = load_json(contract_path)
    require(actual_path.resolve() != contract_path.resolve(), "设计基线和实际证据必须分开采集与保存")
    actual_manifest = load_json(actual_path)
    require(contract.get("version") == 1, "不支持的契约版本")
    require(actual_manifest.get("version") == 1, "不支持的实际证据版本")
    baseline_sha = sha256(contract_path)
    require(actual_manifest.get("baselineSha256") == baseline_sha, "实际证据未绑定冻结的独立设计基线SHA256")
    reference = contract.get("design")
    require(isinstance(reference, dict), "缺少design来源")
    kind = reference.get("kind")
    require(kind in ("screenshot", "html", "figma"), "design.kind无效")
    for key in ("source", "revision", "scope", "frameworkMapping"):
        text(reference.get(key), f"design.{key}")
    mapping_path = (contract_path.parent / reference["frameworkMapping"].split("#", 1)[0]).resolve()
    require(mapping_path.is_file(), "缺少框架token/组件映射及批准差异记录")
    mapping_text = mapping_path.read_text(encoding="utf-8-sig")
    require(bool(mapping_text.strip()) and reference.get("frameworkMappingSha256") == sha256(mapping_path), "框架映射/差异记录为空或字节与冻结基线不一致")
    if kind == "figma":
        for key in ("fileKey", "nodeId", "contextEvidence"):
            text(reference.get(key), f"design.{key}")
        require((contract_path.parent / reference["contextEvidence"]).is_file(), "缺少Figma节点上下文证据文件")
        context_path = (contract_path.parent / reference["contextEvidence"]).resolve()
        require(reference.get("contextSha256") == hashlib.sha256(context_path.read_bytes()).hexdigest(), "Figma上下文证据与冻结基线不一致")
        require(context_path != actual_path.resolve(), "Figma期望源不能使用实际观察证据")
        context = load_json(context_path)
        require(isinstance(context.get("source"), dict), "Figma上下文缺少真实来源标识")
        for key in ("fileKey", "nodeId", "revision"):
            require(context["source"].get(key) == reference[key], f"Figma上下文来源{key}不匹配")
        raw_path = (context_path.parent / text(context.get("rawEvidence"), "context.rawEvidence")).resolve()
        require(raw_path.is_file() and bool(raw_path.read_bytes().strip()) and context.get("rawSha256") == sha256(raw_path), "Figma原始节点响应为空或未冻结")
    minimum = number(contract.get("minimumScore", 96), "minimumScore")
    require(96 <= minimum <= 100, "minimumScore只能在96至100之间，不得下调门槛")
    expected_states = names(contract.get("expectedStates"), "expectedStates")
    states = object_list(contract.get("states"), "states")
    require({item.get("id") for item in states} == set(expected_states) and len(states) == len(expected_states), "实际状态与预声明状态不一致")
    if kind == "figma":
        require(isinstance(context.get("states"), dict) and set(context["states"]) == set(expected_states), "Figma独立源与必要状态矩阵不一致")
        for state in states:
            validate_figma_state(state, context)
    actual_states = object_list(actual_manifest.get("states"), "actual.states")
    require({item.get("id") for item in actual_states} == set(expected_states) and len(actual_states) == len(expected_states), "实际证据缺少预声明状态")
    actual_by_id = {item["id"]: item for item in actual_states}
    out.mkdir(parents=True, exist_ok=True)
    report_path = out / "ui-design-report.json"
    protected = {contract_path.resolve(), actual_path.resolve(), mapping_path}
    design_inputs = {contract_path.resolve(), mapping_path}
    actual_inputs = {actual_path.resolve()}
    if kind == "figma":
        protected.update((context_path, raw_path))
        design_inputs.update((context_path, raw_path))
    for state in states:
        for mask in state.get("masks", []):
            require(isinstance(mask, dict) and isinstance(mask.get("acceptedReference"), str) and mask["acceptedReference"] in mapping_text, "遮罩接受依据未出现在冻结映射/差异记录中")
        reference_path = (contract_path.parent / text(state.get("reference"), "reference")).resolve()
        protected.add(reference_path)
        design_inputs.add(reference_path)
        for key in ("actual", "observed"):
            input_path = (actual_path.parent / text(actual_by_id[state["id"]].get(key), key)).resolve()
            protected.add(input_path)
            actual_inputs.add(input_path)
    require(not design_inputs.intersection(actual_inputs), "设计基线/参考/映射/上下文与实际清单/图像/观察证据必须独立")
    if kind == "figma":
        require(context_path not in actual_inputs and raw_path not in actual_inputs and context_path != raw_path, "Figma原始/解析期望源不得复用实际清单、截图或观察文件")
    require(report_path.resolve() not in protected, "报告不能覆盖任何输入证据")
    results, incomplete = [], []
    for state in states:
        try:
            results.append(compare_state(state, actual_by_id[state["id"]], contract_path.parent, actual_path.parent, out, kind == "figma", minimum, protected))
        except (EvidenceError, OSError, ValueError, TypeError, KeyError) as error:
            incomplete.append({"id": state.get("id"), "reason": str(error)})
    score = min((item["visualAgreement"] for item in results), default=None) if not incomplete else None
    passed = not incomplete and all(item["passed"] for item in results)
    report = {"algorithm": ALGORITHM, "metricMeaning": "限定范围视觉一致分数，不是客观完美还原百分比；关键语义与Figma样式门禁独立执行", "baselineSha256": baseline_sha, "actualManifestSha256": hashlib.sha256(actual_path.read_bytes()).hexdigest(), "frameworkMappingSha256": hashlib.sha256(mapping_path.read_bytes()).hexdigest(), "design": reference, "minimumScore": minimum, "parameters": {"colorTolerance": COLOR_TOLERANCE, "edgeThreshold": EDGE_THRESHOLD, "edgeDistance": EDGE_DISTANCE}, "status": "incomplete" if incomplete else "passed" if passed else "failed", "visualAgreement": score, "states": results, "incomplete": incomplete}
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return report, 2 if incomplete else 0 if passed else 1


def main() -> int:
    """解析显式输入范围，输出机器报告；不把依赖或证据错误伪装成通过。"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", required=True, type=Path, help="实施前冻结的独立设计基线JSON")
    parser.add_argument("--actual", required=True, type=Path, help="实际页面状态及截图/观察文件清单JSON")
    parser.add_argument("--out", required=True, type=Path, help="差异图、叠图及JSON报告目录")
    args = parser.parse_args()
    try:
        report, code = run(args.baseline.resolve(), args.actual.resolve(), args.out.resolve())
    except (EvidenceError, OSError, ValueError, TypeError, KeyError) as error:
        print(f"缺证或输入无效：{error}。未给出达标结论。", file=sys.stderr)
        return 2
    print(json.dumps({"status": report["status"], "visualAgreement": report["visualAgreement"], "minimumScore": report["minimumScore"], "report": str(args.out.resolve() / "ui-design-report.json")}, ensure_ascii=False))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
