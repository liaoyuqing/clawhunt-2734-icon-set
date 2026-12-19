#!/usr/bin/env python3
"""AC3 model check: the Figma library, the local plugins and the delivered SVGs agree.

The editable model is figma/library.json (schema clawhunt-figma-library/2). It is what
tools/figma.py turns into the real Figma Desktop local builder plugin; the plugin is then
run inside Figma by the delivery lead (never by this script). This static check re-derives:

  * page name is 「图标组件」; component sets == 32, unique, named ic-<object>
  * the 32 objects are exactly the objects of icons/manifest.json
  * every set has 2 variants: style keys line/fill, Figma nodes Style=Line / Style=Fill,
    property Style with values Line and Fill, each pointing at a delivered 24x24 SVG
  * each variant SVG declares viewBox="0 0 24 24" and keeps currentColor
  * the builder plugin payload (const ICONS = [...]) equals the 64 delivered SVGs
  * the builder code calls figma.createComponent and figma.combineAsVariants for the pair
  * both local plugin manifests are well formed and the verifier embeds the same 32 sets

Runtime evidence from Figma Desktop is checked separately by tools/check_figma_real.py.

    python tools/check_figma.py [--json out.json]
"""
import argparse
import hashlib
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
LIB = os.path.join(ROOT, "figma", "library.json")
PLUGIN = os.path.join(ROOT, "figma", "plugin", "code.js")
PLUGIN_MANIFEST = os.path.join(ROOT, "figma", "plugin", "manifest.json")
VERIFY = os.path.join(ROOT, "figma", "verify", "code.js")
VERIFY_MANIFEST = os.path.join(ROOT, "figma", "verify", "manifest.json")
VERIFY_UI = os.path.join(ROOT, "figma", "verify", "ui.html")
ICONS = os.path.join(ROOT, "icons")

OBJECTS = 32
STYLES = ("line", "fill")
FIGMA_NAMES = {"line": "Style=Line", "fill": "Style=Fill"}
PROPERTY_VALUES = {"line": "Line", "fill": "Fill"}
PAGE_NAME = "图标组件"


def fail(msg, errs):
    errs.append(msg)
    print("  FAIL  " + msg)


def ok(msg):
    print("  ok    " + msg)


def sha256_text(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default="")
    args = ap.parse_args()
    errs = []

    if not os.path.exists(LIB):
        print("missing figma/library.json - run python tools/build.py")
        return 1
    with open(LIB, encoding="utf-8") as fh:
        lib = json.load(fh)
    sets = lib["component_sets"]
    print("component sets: %d" % len(sets))
    if lib.get("schema") != "clawhunt-figma-library/2":
        fail("library schema is %r, expected clawhunt-figma-library/2" % lib.get("schema"), errs)
    else:
        ok("library schema == clawhunt-figma-library/2")

    page = (lib.get("page") or {}).get("name")
    if page != PAGE_NAME:
        fail("page name is %r, expected %r" % (page, PAGE_NAME), errs)
    else:
        ok("page name == %s" % PAGE_NAME)

    if len(sets) != OBJECTS:
        fail("component sets = %d, expected %d" % (len(sets), OBJECTS), errs)
    else:
        ok("component sets == %d" % OBJECTS)

    names = [s["component_set"] for s in sets]
    if len(set(names)) != len(names):
        fail("duplicate component set names", errs)
    else:
        ok("component set names are unique")

    bad_naming = []
    for s in sets:
        if s["component_set"] != "ic-" + s["object"]:
            bad_naming.append("%s/object=%s" % (s["component_set"], s.get("object")))
        if not str(s.get("usage", "")).strip():
            bad_naming.append("%s/no usage" % s["component_set"])
    if bad_naming:
        fail("component set names are not ic-<object>: %s" % "; ".join(bad_naming[:6]), errs)
    else:
        ok("every component set is named ic-<object> (e.g. ic-home) and has a usage description")

    with open(os.path.join(ICONS, "manifest.json"), encoding="utf-8") as fh:
        man = json.load(fh)
    man_objs = {m["object"] for m in man}
    lib_objs = [s.get("object") for s in sets]
    missing = sorted(man_objs - set(lib_objs))
    extra = sorted(set(lib_objs) - man_objs)
    if missing or extra or len(set(lib_objs)) != len(lib_objs):
        fail("component sets do not match the icon objects: +%s -%s" % (extra, missing), errs)
    else:
        ok("all %d icon objects appear as exactly one component set" % len(man_objs))

    bad_variant, bad_file, bad_viewbox, bad_paint = [], [], [], []
    per_set = {}
    figma_variant_names = set()
    for s in sets:
        vs = s.get("variants", [])
        per_set[s["component_set"]] = len(vs)
        got = sorted(v["name"] for v in vs)
        if got != sorted(STYLES):
            bad_variant.append("%s=%s" % (s["component_set"], got))
            continue
        for v in vs:
            style = v["name"]
            if v.get("figma_name") != FIGMA_NAMES[style] or v.get("property_value") != PROPERTY_VALUES[style]:
                bad_variant.append("%s: %s/%s" % (s["component_set"], style, v.get("figma_name")))
            figma_variant_names.add(v.get("figma_name"))
            if v.get("file") != "icons/%s-%s.svg" % (s["component_set"], style):
                bad_file.append("%s: unexpected file %r" % (s["component_set"], v.get("file")))
            if [v.get("width"), v.get("height")] != [24, 24]:
                bad_viewbox.append("%s: size %sx%s" % (v.get("file"), v.get("width"), v.get("height")))
            p = os.path.join(ROOT, str(v.get("file", "")).replace("/", os.sep))
            if not os.path.exists(p):
                bad_file.append(str(v.get("file")))
                continue
            with open(p, encoding="utf-8") as fh:
                text = fh.read()
            if 'viewBox="0 0 24 24"' not in text:
                bad_viewbox.append(v["file"])
            if "currentColor" not in text:
                bad_paint.append(v["file"])

    if bad_variant:
        fail("variants are not exactly line/fill -> Style=Line/Style=Fill: %s" % "; ".join(bad_variant[:6]), errs)
    else:
        ok("every component set has exactly 2 variants: line -> Style=Line, fill -> Style=Fill")
    if bad_file:
        fail("variant files missing or misnamed: %s" % ", ".join(bad_file[:6]), errs)
    else:
        ok("every variant points at its ic-<object>-<style>.svg file")
    if bad_viewbox:
        fail("variant SVG without viewBox 0 0 24 24 (or non-24x24 model size): %s" % ", ".join(bad_viewbox[:6]), errs)
    else:
        ok('every variant SVG declares viewBox="0 0 24 24" and is modelled at 24x24')
    if bad_paint:
        fail("variant SVG lost currentColor: %s" % ", ".join(bad_paint[:6]), errs)
    else:
        ok("every variant SVG keeps currentColor (source files untouched)")

    naming = lib.get("naming") or {}
    if naming.get("variant_property") != "Style" or naming.get("variant_values") != ["Line", "Fill"]:
        fail("library naming is not Style/Line/Fill: %r" % naming, errs)
    else:
        ok("library naming: variant property Style, values Line and Fill")

    counts = lib.get("counts") or {}
    want_counts = {"pages": 1, "objects": 32, "component_sets": 32, "variants_per_set": 2, "components": 64}
    if counts != want_counts:
        fail("declared counts %r != %r" % (counts, want_counts), errs)
    else:
        ok("declared counts == 1 page / 32 objects / 32 component sets / 2 variants per set / 64 components")

    # The builder payload must be the same art, or the Figma file would drift from icons/.
    embed_bad = []
    src = ""
    if os.path.exists(PLUGIN):
        with open(PLUGIN, encoding="utf-8") as fh:
            src = fh.read()
        m = re.search(r"const ICONS = (\[.*?\]);\n", src, re.S)
        if not m:
            embed_bad.append("plugin payload not found")
        else:
            try:
                data = json.loads(m.group(1))
            except ValueError as e:
                data = []
                embed_bad.append("plugin payload is not JSON: %s" % e)
            if len(data) != len(sets):
                embed_bad.append("plugin has %d objects, library has %d" % (len(data), len(sets)))
            for i, item in enumerate(data):
                if i < len(sets) and item.get("object") != sets[i].get("object"):
                    embed_bad.append("plugin object #%d is %r, library has %r" % (i, item.get("object"), sets[i].get("object")))
                for style in STYLES:
                    p = os.path.join(ICONS, "ic-%s-%s.svg" % (item["object"], style))
                    if not os.path.exists(p):
                        embed_bad.append("missing icons/ic-%s-%s.svg" % (item["object"], style))
                        continue
                    with open(p, encoding="utf-8") as fh:
                        disk = fh.read().strip()
                    if item.get("svg", {}).get(style, "").strip() != disk:
                        embed_bad.append("%s/%s differs from %s" % (item.get("object"), style, os.path.basename(p)))
        # The builder must really create a component per variant and combine each pair.
        for needle in ("figma.createComponent()", "figma.combineAsVariants(variants, page)",
                       "set.name = 'ic-' + icon.object;", "comp.name = VARIANT_PROPERTY + '=' + VARIANTS[k].value;",
                       "const PAGE_NAME = '图标组件';", "const VARIANT_PROPERTY = 'Style';",
                       "{ key: 'line', value: 'Line' }", "{ key: 'fill', value: 'Fill' }",
                       "figma.setCurrentPageAsync(page)", "figma.createNodeFromSvg(importable)"):
            if needle not in src:
                embed_bad.append("builder code lacks %r" % needle)
        if ".split('currentColor').join('#000000')" not in src:
            embed_bad.append("builder does not resolve currentColor for SVG import")
    else:
        embed_bad.append("figma/plugin/code.js missing")
    if embed_bad:
        fail("builder plugin: %s" % "; ".join(embed_bad[:6]), errs)
    else:
        ok("builder payload equals the 64 delivered SVGs, byte for byte (currentColor preserved in payload)")
        ok("builder creates a Component per variant, names Style=Line/Style=Fill on combine, and builds ic-<object> sets")

    manifests_bad = []
    try:
        with open(PLUGIN_MANIFEST, encoding="utf-8") as fh:
            bm = json.load(fh)
        expect_b = {"name": "clawhunt-2734-icon-builder", "id": "2734000000000000001", "api": "1.0.0", "main": "code.js",
                    "editorType": ["figma"], "documentAccess": "dynamic-page",
                    "networkAccess": {"allowedDomains": ["none"]}}
        if bm != expect_b:
            manifests_bad.append("builder manifest differs: %r" % (bm,))
        with open(VERIFY_MANIFEST, encoding="utf-8") as fh:
            vm = json.load(fh)
        expect_v = dict(expect_b)
        expect_v.update({"name": "clawhunt-2734-icon-verifier", "id": "2734000000000000002", "ui": "ui.html"})
        if vm != expect_v:
            manifests_bad.append("verifier manifest differs: %r" % (vm,))
    except (OSError, ValueError) as e:
        manifests_bad.append("manifest error: %s" % e)
    if manifests_bad:
        fail("local plugin manifests: %s" % "; ".join(manifests_bad), errs)
    else:
        ok("local manifests: builder (code.js) and verifier (code.js + ui.html), editorType figma, dynamic-page, no network")

    verify_bad = []
    verify_src = ""
    if os.path.exists(VERIFY) and os.path.exists(VERIFY_UI):
        with open(VERIFY, encoding="utf-8") as fh:
            verify_src = fh.read()
        with open(VERIFY_UI, encoding="utf-8") as fh:
            ui_src = fh.read()
        m = re.search(r"const EXPECTED_SETS = (\{.*\});\n", verify_src)
        if not m:
            verify_bad.append("verifier expected-set table not found")
        else:
            expected = json.loads(m.group(1))
            if list(expected.keys()) != names:
                verify_bad.append("verifier expected sets differ from library component sets")
        for needle in ("figma.root.children", "variantGroupProperties", "Style=Line", "Style=Fill",
                       "figma.showUI(__html__", "figma.ui.postMessage", "paintedShapes", "descendantTypes"):
            if needle not in verify_src:
                verify_bad.append("verifier code lacks %r" % needle)
        for needle in ("figma-verify-report.json", "navigator.clipboard", "复制 JSON"):
            if needle not in ui_src:
                verify_bad.append("verifier UI lacks %r" % needle)
        if "figma.createComponent" in verify_src or "combineAsVariants" in verify_src:
            verify_bad.append("verifier must only read the document")
    else:
        verify_bad.append("figma/verify/code.js or ui.html missing")
    if verify_bad:
        fail("verifier plugin: %s" % "; ".join(verify_bad[:6]), errs)
    else:
        ok("verifier plugin embeds the same 32 expected sets and only reads the document (showUI report + copy JSON)")

    src_hash = sha256_text(src) if src else None
    verify_hash = sha256_text(verify_src) if verify_src else None
    print("declared counts in library.json: %s" % counts)
    print("builder code sha256: %s" % src_hash)
    print("verifier code sha256: %s" % verify_hash)

    result = {
        "schema": lib.get("schema"),
        "page": page,
        "component_sets": len(sets),
        "expected_sets": OBJECTS,
        "component_set_names": names,
        "variants_per_set": sorted(set(per_set.values())),
        "variant_names": sorted({v["name"] for s in sets for v in s.get("variants", [])}),
        "figma_variant_names": sorted(n for n in figma_variant_names if n),
        "variant_property": naming.get("variant_property"),
        "variant_values": naming.get("variant_values"),
        "components": sum(per_set.values()),
        "plugin_matches_svg": not embed_bad,
        "manifests_ok": not manifests_bad,
        "verifier_ok": not verify_bad,
        "builder_code_sha256": src_hash,
        "verifier_code_sha256": verify_hash,
        "counts": counts,
        "errors": errs,
        "passed": not errs,
    }
    if args.json:
        p = args.json if os.path.isabs(args.json) else os.path.join(ROOT, args.json)
        d = os.path.dirname(p)
        if d:
            os.makedirs(d, exist_ok=True)
        with open(p, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(result, fh, ensure_ascii=False, indent=2)
            fh.write("\n")
    print("")
    print("check_figma: %d error(s)" % len(errs))
    return 0 if not errs else 1


if __name__ == "__main__":
    sys.exit(main())
