#!/usr/bin/env python3
"""Figma delivery: a real local builder plugin, a verifier plugin and the library model.

Generated outputs (all deterministic, LF only):

  figma/library.json               the model: 32 component sets, one per icon object,
                                   variant property Style with values Line and Fill
  figma/plugin/manifest.json       local Figma Desktop plugin manifest (builder)
  figma/plugin/code.js             builder plugin: creates page 「图标组件」, imports the
                                   64 SVGs as vectors, builds 32 component sets via
                                   figma.combineAsVariants, each with Style=Line/Fill
  figma/verify/manifest.json       local Figma Desktop plugin manifest (verifier)
  figma/verify/code.js             verifier: reads the real document and emits a JSON report
  figma/verify/ui.html             verifier UI: shows the report with a copy button
  figma/README.md                  runbook for the Figma Desktop run and evidence handoff

The generated plugin code is later executed unmodified against an in-memory Figma API mock
(tools/figma_mock.mjs) and, in the real delivery, inside Figma Desktop (see figma/README.md).
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
TEMPLATES = os.path.join(HERE, "figma_templates")

import iconlib  # noqa: E402
import svgio    # noqa: E402

STYLES = ("line", "fill")
PAGE_NAME = "图标组件"
VARIANT_PROPERTY = "Style"
VARIANT_VALUES = {"line": "Line", "fill": "Fill"}

BUILDER_MANIFEST = {
    "name": "clawhunt-2734-icon-builder",
    "id": "2734000000000000001",
    "api": "1.0.0",
    "main": "code.js",
    "editorType": ["figma"],
    "documentAccess": "dynamic-page",
    "networkAccess": {"allowedDomains": ["none"]},
}

VERIFY_MANIFEST = {
    "name": "clawhunt-2734-icon-verifier",
    "id": "2734000000000000002",
    "api": "1.0.0",
    "main": "code.js",
    "ui": "ui.html",
    "editorType": ["figma"],
    "documentAccess": "dynamic-page",
    "networkAccess": {"allowedDomains": ["none"]},
}


def _read_template(name):
    with open(os.path.join(TEMPLATES, name), encoding="utf-8", newline="") as fh:
        return fh.read().replace("\r\n", "\n")


def _write(path, text):
    full = os.path.join(ROOT, path.replace("/", os.sep))
    d = os.path.dirname(full)
    if d:
        os.makedirs(d, exist_ok=True)
    with open(full, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)


def build(manifest=None):
    """Generate the Figma model, both local plugins and the runbook."""
    sets = []
    payload = []
    expected = {}
    for obj in iconlib.ICONS:
        name = obj["name"]
        set_name = "ic-" + name
        variants = []
        svg_art = {}
        for style in STYLES:
            svg_name = "ic-%s-%s" % (name, style)
            art = svgio.build_svg(style, obj[style]).rstrip("\n")
            svg_art[style] = art
            variants.append({
                "name": style,
                "figma_name": "%s=%s" % (VARIANT_PROPERTY, VARIANT_VALUES[style]),
                "property_value": VARIANT_VALUES[style],
                "file": "icons/%s.svg" % svg_name,
                "width": 24,
                "height": 24,
                "paint": "currentColor",
            })
        sets.append({
            "component_set": set_name,
            "object": name,
            "usage": obj["usage"],
            "variants": variants,
        })
        payload.append({"object": name, "usage": obj["usage"], "svg": svg_art})
        expected[set_name] = {"object": name, "usage": obj["usage"]}

    lib = {
        "schema": "clawhunt-figma-library/2",
        "note": ("Editable component model for Figma Desktop. Page 「图标组件」 holds 32 component "
                 "sets named ic-<object>; each set has one variant property Style with values "
                 "Line and Fill. Actual creation is done by figma/plugin/code.js inside Figma; "
                 "this file is the model the plugins and checks are derived from."),
        "grid": {"canvas": 24, "viewBox": "0 0 24 24"},
        "page": {"name": PAGE_NAME},
        "naming": {
            "component_set": "ic-{object}",
            "variant_property": VARIANT_PROPERTY,
            "variant_values": [VARIANT_VALUES["line"], VARIANT_VALUES["fill"]],
            "variant_node_name": "{variant_property}={property_value}",
        },
        "layout": {"columns": 8, "rows": 4, "margin_x": 64, "margin_y": 72,
                   "cell_w": 176, "cell_h": 136, "variant_dx": 48},
        "component_sets": sets,
        "counts": {"pages": 1, "objects": len(sets), "component_sets": len(sets),
                   "variants_per_set": 2, "components": len(sets) * 2},
    }
    _write("figma/library.json", json.dumps(lib, ensure_ascii=False, indent=2) + "\n")

    builder_src = _read_template("builder.js").replace("__ICONS__", json.dumps(payload, ensure_ascii=False))
    _write("figma/plugin/code.js", builder_src)
    _write("figma/plugin/manifest.json", json.dumps(BUILDER_MANIFEST, ensure_ascii=False, indent=2) + "\n")

    verify_src = _read_template("verify.js").replace("__EXPECTED__", json.dumps(expected, ensure_ascii=False))
    _write("figma/verify/code.js", verify_src)
    _write("figma/verify/manifest.json", json.dumps(VERIFY_MANIFEST, ensure_ascii=False, indent=2) + "\n")
    _write("figma/verify/ui.html", _read_template("verify_ui.html"))

    _write("figma/README.md", _read_template("README.md"))
    print("wrote figma/library.json (%d component sets, %d variants), figma/plugin/*, figma/verify/*, figma/README.md"
          % (len(sets), len(sets) * 2))
    return lib


if __name__ == "__main__":
    import build as _b
    build(_b.build_icons())
