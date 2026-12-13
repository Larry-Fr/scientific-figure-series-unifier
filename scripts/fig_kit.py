#!/usr/bin/env python3
"""Scientific figure series skill CLI: inspect & audit (100% Python stdlib)."""
from __future__ import annotations

import argparse, json, sys
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path: sys.path.insert(0, str(SCRIPT_DIR))
from media_probe import (SAFE_CJK_FAMILIES, inline_svg_assets, norm_hex, norm_text, probe_env, probe_png, probe_svg, read_png_dimensions, render_svg_to_png, safe_name)  # noqa: E402
SCHEMA_META = {"$schema", "$id", "title", "description", "type", "properties", "required", "additionalProperties", "items", "enum", "default", "examples"}
CONFIG_KEYS = {"style_config", "style_configuration", "style_manifest", "reusable_config", "style", "asset_mapping", "asset_to_stage_mapping", "assets"}
EXCLUDED_KEYS, EXCLUDED_PREFIXES = {"limits", "uncertainty", "warnings", "errors", "notes", "logs"}, ("missing", "source", "input", "reference")

def _load_json(path: Path) -> tuple[Any, str | None]:
    if not path.exists(): return None, f"file not found: {path}"
    try: return json.loads(path.read_text(encoding="utf-8-sig")), None
    except Exception as exc: return None, f"invalid JSON in {path}: {exc}"
def _resolve(raw: str, primary_dir: Path, fallback_dir: Path) -> Path:
    p = Path(raw)
    if p.is_absolute(): return p
    c1, c2 = primary_dir / p, fallback_dir / p
    return c1.resolve() if c1.exists() else (c2.resolve() if c2.exists() else c1.resolve())
def _find_key(obj: Any, names: tuple[str, ...]) -> Any:
    if isinstance(obj, dict):
        for n in names:
            if n in obj and obj[n] is not None: return obj[n]
        for k, v in obj.items():
            if k in ("inputs", "meta", "constraints", "config") and isinstance(v, dict) and (found := _find_key(v, names)) is not None: return found
    return None

def unwrap_output_contract(contract_obj: Any, case_obj: dict | None = None) -> dict:
    req, ftypes, cfg_files, expects_png = [], {}, [], False
    def scan(node: Any, prefix: str = "") -> None:
        nonlocal expects_png
        if isinstance(node, dict):
            for sub in (node.get("allOf") if isinstance(node.get("allOf"), list) else []): scan(sub, prefix)
            for r in (node.get("required") if isinstance(node.get("required"), list) else []):
                if isinstance(r, str) and not prefix and r not in req: req.append(r)
            if isinstance(props := node.get("properties"), dict):
                for k, v in props.items():
                    if k in SCHEMA_META: continue
                    if not prefix: ftypes[k] = str(v.get("type", "any") if isinstance(v, dict) else "any")
                    if k in CONFIG_KEYS or "config" in k.lower() or "mapping" in k.lower():
                        if k not in cfg_files: cfg_files.append(k)
                    if "png" in k.lower() or (isinstance(v, dict) and "png" in json.dumps(v, ensure_ascii=False).lower()): expects_png = True
                    scan(v, f"{prefix}.{k}" if prefix else k)
            elif "properties" not in node and "type" not in node:
                for k, v in node.items():
                    if k in SCHEMA_META: continue
                    if not prefix:
                        if k not in req and not k.startswith("optional"): req.append(k)
                        ftypes[k] = type(v).__name__ if v is not None else "any"
                    if k in CONFIG_KEYS or (isinstance(v, str) and v.lower().endswith(".json")):
                        cfg_files.append(v if isinstance(v, str) and v.lower().endswith(".json") else k)
                    if "png" in k.lower() or (isinstance(v, str) and ".png" in v.lower()): expects_png = True
                    if isinstance(v, (dict, list)): scan(v, f"{prefix}.{k}" if prefix else k)
            if isinstance(node.get("items"), dict): scan(node["items"], f"{prefix}[]")
        elif isinstance(node, list):
            for item in node:
                if isinstance(item, str):
                    if not prefix and item not in req: req.append(item)
                    if "png" in item.lower(): expects_png = True
                elif isinstance(item, dict): scan(item, prefix)
    if contract_obj is None: raw_fmt, req = "none", ["case_id", "status", "figures"]
    elif isinstance(contract_obj, list): raw_fmt = "list"; scan(contract_obj)
    elif isinstance(contract_obj, dict):
        raw_fmt = "json_schema" if any(k in contract_obj for k in ("$schema", "properties", "required", "allOf")) else "dict"; scan(contract_obj)
    else: raw_fmt = "none"
    if isinstance(case_obj, dict) and isinstance(case_obj.get("expects_png_preview"), bool): expects_png = case_obj["expects_png_preview"]
    return {"raw_format": raw_fmt, "required_fields": req, "field_types": ftypes, "explicit_config_files": list(dict.fromkeys(cfg_files)), "expects_png_preview": expects_png}

def extract_audit_targets(result_obj: dict, result_dir: Path, cwd: Path) -> dict:
    artifacts, fig_items, configs, seen = [], [], {}, set()
    def add_art(fpath: str, raw: str, fig_id: str | None = None) -> Path:
        p = _resolve(raw, result_dir, cwd)
        if p not in seen: seen.add(p); artifacts.append({"field_path": fpath, "raw": raw, "path": p, "ext": p.suffix.lower(), "fig_id": fig_id})
        return p
    def walk(node: Any, fpath: str, cur_fig: str | None = None) -> None:
        if isinstance(node, dict):
            fid = node.get("fig_id") or node.get("figure_id") or node.get("id") or cur_fig
            svg_p = png_p = None
            for sk in ("svg", "svg_path", "editable_svg", "path", "file"):
                if isinstance(v := node.get(sk), str) and v.strip().lower().endswith(".svg"):
                    svg_p = add_art(f"{fpath}.{sk}" if fpath else sk, v.strip(), str(fid) if fid else None); break
            for pk in ("png", "png_path", "preview_png", "render_png", "preview", "path", "file"):
                if isinstance(v := node.get(pk), str) and v.strip().lower().endswith(".png"):
                    png_p = add_art(f"{fpath}.{pk}" if fpath else pk, v.strip(), str(fid) if fid else None); break
            if svg_p or png_p: fig_items.append({"id": str(fid or (svg_p or png_p).stem), "svg": svg_p, "png": png_p})
            for k, v in node.items():
                kl = k.lower()
                if kl in EXCLUDED_KEYS or kl.startswith(EXCLUDED_PREFIXES) or v is None or v == "": continue
                sub = f"{fpath}.{k}" if fpath else k
                if kl in CONFIG_KEYS:
                    if isinstance(v, dict): configs[k] = v
                    elif isinstance(v, str) and v.strip().lower().endswith(".json"):
                        cp = _resolve(v.strip(), result_dir, cwd); add_art(sub, v.strip())
                        if isinstance(loaded := _load_json(cp)[0], dict): configs[k] = loaded
                        continue
                walk(v, sub, str(k) if not fid and isinstance(v, dict) else (str(fid) if fid else None))
        elif isinstance(node, list):
            for i, item in enumerate(node): walk(item, f"{fpath}[{i}]", cur_fig)
        elif isinstance(node, str) and node.strip().lower().endswith((".svg", ".png")):
            p = add_art(fpath, node.strip(), cur_fig)
            if not any(fi["svg"] == p or fi["png"] == p for fi in fig_items):
                fig_items.append({"id": str(cur_fig or p.stem), "svg": p if p.suffix.lower() == ".svg" else None, "png": p if p.suffix.lower() == ".png" else None})
    walk(result_obj, "")
    return {"artifacts": artifacts, "figure_items": fig_items, "configs": configs}


def _find_resources(case_dir: Path, workdir: Path) -> tuple[bool, str]:
    for base in dict.fromkeys((case_dir, case_dir.parent, case_dir.parent.parent, workdir, workdir.parent, SCRIPT_DIR.parent, Path("/app"), Path("/"))):
        cand = base / "environment" / "resources.yaml"
        if cand.exists():
            try: return True, cand.read_text(encoding="utf-8", errors="ignore")
            except OSError: return True, ""
    return False, ""

def _merge_fig_constraints(case_obj: dict) -> tuple[Any, dict, dict]:
    pt, ec, ar = _find_key(case_obj, ("preserve", "preserved_content", "preserved_texts", "locked_content")), _find_key(case_obj, ("expected_node_count", "expected_node_counts", "keep_nodes")), _find_key(case_obj, ("asset_requirements",))
    pt_d = dict(pt) if isinstance(pt, dict) else ({} if pt is None else pt)
    ec_d, ar_d = dict(ec) if isinstance(ec, dict) else {}, dict(ar) if isinstance(ar, dict) else {}
    raw_figs = _find_key(case_obj, ("figures", "existing_figures", "target_figures", "series")) or []
    items = [{"id": k, **(v if isinstance(v, dict) else {"path": v})} for k, v in raw_figs.items()] if isinstance(raw_figs, dict) else (raw_figs if isinstance(raw_figs, list) else [])
    for idx, item in enumerate(items):
        if not isinstance(item, dict): continue
        ps = str(item.get("path") or item.get("file") or item.get("svg") or item.get("png") or "")
        fid = str(item.get("id") or item.get("figure_id") or item.get("name") or (Path(ps).stem if ps else f"fig_{idx + 1}"))
        if (f_pt := item.get("preserved_texts") or item.get("keep_texts") or item.get("preserve")) and isinstance(pt_d, dict) and fid not in pt_d: pt_d[fid] = f_pt if isinstance(f_pt, list) else [str(f_pt)]
        if isinstance(f_ec := item.get("expected_node_count") or item.get("node_count"), int) and fid not in ec_d: ec_d[fid] = f_ec
        if isinstance(f_ar := item.get("asset_requirements") or item.get("required_assets"), dict) and fid not in ar_d: ar_d[fid] = f_ar
    return pt_d, ec_d, ar_d
def _discover_configs(case_obj: dict, case_dir: Path, workdir: Path) -> list[dict]:
    cands, seen, out = [], set(), []
    for d in dict.fromkeys((case_dir, workdir)):
        for cn in ("style_config.json", "asset_mapping.json", "style_manifest.json", "reusable_config.json"): cands.append((d / cn, cn))
        if d.is_dir():
            for f in sorted(d.iterdir()):
                if f.is_file() and f.name != "case.json" and f.suffix.lower() in (".json", ".yaml", ".yml") and any(w in f.name.lower() for w in ("style", "asset", "mapping", "config")): cands.append((f, f.name))
    def _scan_refs(obj: Any) -> None:
        if isinstance(obj, dict):
            for k, v in obj.items():
                if isinstance(v, str) and v.strip().lower().endswith((".json", ".yaml", ".yml")) and any(w in k.lower() for w in ("style", "asset", "mapping", "config")): cands.append((_resolve(v.strip(), case_dir, workdir), Path(v.strip()).name))
                elif isinstance(v, (dict, list)): _scan_refs(v)
        elif isinstance(obj, list):
            for v in obj: _scan_refs(v)
    _scan_refs(case_obj)
    for p, kind in cands:
        if (rp := p.resolve()) not in seen and rp.exists() and rp.is_file():
            seen.add(rp); out.append({"path": str(rp), "kind": kind, "excerpt": rp.read_text(encoding="utf-8", errors="ignore")[:600]})
    return out
def _parse_asset_entries(raw_assets: Any) -> list[tuple[str, str]]:
    if isinstance(raw_assets, dict): return [(str(k), str(v.get("path") or v.get("source") or "") if isinstance(v, dict) else str(v)) for k, v in raw_assets.items()]
    entries: list[tuple[str, str]] = []
    for i, it in enumerate(raw_assets if isinstance(raw_assets, list) else []):
        if isinstance(it, str): entries.append((Path(it).stem, it))
        elif isinstance(it, dict): entries.append((str(it.get("id") or it.get("name") or (Path(ps := str(it.get("path") or it.get("source") or it.get("file") or "")).stem if ps else f"asset_{i}")), ps))
    return entries

def cmd_inspect(args: argparse.Namespace) -> int:
    case_path = Path(args.input).resolve()
    case_obj, err = _load_json(case_path)
    if err or not isinstance(case_obj, dict):
        print(json.dumps({"error": err or "case.json root must be object"}, ensure_ascii=False)); return 1
    case_dir, workdir = case_path.parent, (Path(args.workdir).resolve() if args.workdir else Path.cwd().resolve())
    task_path = Path(args.task).resolve() if args.task else (case_dir / "task.md")
    task_text = task_path.read_text(encoding="utf-8", errors="ignore") if task_path.exists() else ""
    res_found, res_text = _find_resources(case_dir, workdir)
    env = probe_env(res_text); env["resources_yaml_found"] = res_found
    case_id, contract, warnings = str(_find_key(case_obj, ("case_id", "id")) or case_path.stem), unwrap_output_contract(case_obj.get("output_contract"), case_obj), []
    raw_figs = _find_key(case_obj, ("figures", "existing_figures", "target_figures", "series")) or []
    if isinstance(raw_figs, dict): raw_figs = [{"id": k, **(v if isinstance(v, dict) else {"path": v})} for k, v in raw_figs.items()]
    figures: list[dict] = []
    for idx, item in enumerate(raw_figs if isinstance(raw_figs, list) else []):
        if isinstance(item, str): fid, p_str, kind = Path(item).stem, item, "existing"
        elif isinstance(item, dict):
            p_str = str(item.get("path") or item.get("file") or item.get("svg") or item.get("png") or "")
            fid = str(item.get("id") or item.get("figure_id") or item.get("name") or (Path(p_str).stem if p_str else f"fig_{idx + 1}"))
            kind = str(item.get("kind") or item.get("status") or ("new" if not p_str else "existing"))
        else: continue
        fp = _resolve(p_str, case_dir, workdir) if p_str else None
        ex, ext = bool(fp and fp.exists() and fp.stat().st_size > 0), (fp.suffix.lower() if fp else "")
        figures.append({"id": fid, "path": str(fp) if fp else None, "exists": ex, "kind": kind,
                        "svg_probe": probe_svg(fp) if (ex and ext == ".svg") else None,
                        "png_probe": probe_png(fp) if (ex and ext in (".png", ".jpg", ".jpeg", ".webp")) else None})
    seen_assets, assets = set(), []
    def _mk_asset(aid: str, ap: Path, unreg: bool = False) -> dict:
        ex, ext = (ap.exists() and ap.stat().st_size > 0), ap.suffix.lower()
        svg_pr = probe_svg(ap) if (ex and ext == ".svg") else None
        d = {"id": aid, "safe_prefix": safe_name(aid), "path": str(ap), "exists": ex, "ext": ext, "size_bytes": ap.stat().st_size if ex else 0,
             "namespace_collision_risk": (svg_pr or {}).get("namespace_collision_risk", False), "svg_probe": svg_pr, "png_probe": probe_png(ap) if (ex and ext in (".png", ".jpg", ".jpeg", ".webp")) else None}
        if unreg: d["unregistered"] = True
        return d
    for aid, p_str in _parse_asset_entries(_find_key(case_obj, ("assets", "materials", "icons", "available_assets"))):
        if not p_str: continue
        ap = _resolve(p_str, case_dir, workdir); seen_assets.add(ap)
        if not (ap.exists() and ap.stat().st_size > 0): warnings.append(f"declared asset missing on disk: {p_str}")
        assets.append(_mk_asset(aid, ap))
    for adir in (case_dir / "assets", workdir / "assets"):
        if adir.is_dir():
            for f in sorted(adir.iterdir()):
                if f.is_file() and f.resolve() not in seen_assets and f.suffix.lower() in (".svg", ".png", ".jpg", ".jpeg", ".webp"):
                    seen_assets.add(f.resolve()); assets.append(_mk_asset(safe_name(f.stem), f.resolve(), True))
    ref_raw = _find_key(case_obj, ("reference_image", "reference_figures"))
    ref_list = ref_raw if isinstance(ref_raw, list) else ([ref_raw] if ref_raw else [])
    ref_styles = [{"path": str(rp), "exists": (ex := rp.exists() and rp.stat().st_size > 0),
                   "png_probe": probe_png(rp) if ex and rp.suffix.lower() != ".svg" else None,
                   "svg_probe": probe_svg(rp) if ex and rp.suffix.lower() == ".svg" else None}
                  for r in ref_list for rp in [_resolve(str(r.get("path") if isinstance(r, dict) else r), case_dir, workdir)]]
    existing_configs = _discover_configs(case_obj, case_dir, workdir)
    blob = (json.dumps(case_obj, ensure_ascii=False) + "\n" + task_text).lower()
    explicit_mode = str(case_obj.get("task_mode") or case_obj.get("mode") or case_obj.get("task_type") or "").lower()
    task_mode = next((m for m in ("batch_unify", "incremental_add_or_replace", "reference_transfer") if m in explicit_mode), None) or (
        "incremental_add_or_replace" if any(k in blob for k in ("incremental", "add_or_replace", "新增", "替换", "增补")) else
        "reference_transfer" if any(k in blob for k in ("reference", "参考图", "style_transfer")) else ("batch_unify" if figures else "unknown"))
    pt_d, ec_d, ar_d = _merge_fig_constraints(case_obj)
    mcolors = _find_key(case_obj, ("mandatory_colors",)) or []
    constraints = {"preserved_texts": pt_d, "expected_node_counts": ec_d, "mandatory_colors": mcolors,
                   "orientation": _find_key(case_obj, ("orientation",)), "asset_requirements": ar_d, "task_md_excerpt": task_text[:800]}
    pal_inferred, bg_inferred, vb_inferred, markers_inferred, prio = [], None, None, [], []
    for cfg in existing_configs:
        if cfg["kind"].endswith(".json") and (loaded := _load_json(Path(cfg["path"]))[0]) and isinstance(loaded, dict):
            pal_inferred.extend(sorted(_collect_palette({cfg["kind"]: loaded})))
            bg_inferred = bg_inferred or norm_hex((loaded.get("canvas") or {}).get("background"))
            prio.append(f"existing_config:{cfg['kind']}")
    if mcolors:
        pal_inferred = [norm_hex(str(c)) for c in mcolors if norm_hex(str(c))] + pal_inferred
        prio.append("mandatory_colors")
    def _absorb_probe(pr: dict | None, tag: str) -> None:
        nonlocal bg_inferred, vb_inferred
        if not pr: return
        bg_inferred = bg_inferred or pr.get("background_hex")
        pal_inferred.extend(pr.get("palette_hex_top") or pr.get("host_colors") or [])
        if pr.get("viewBox") and not vb_inferred: vb_inferred = pr.get("viewBox")
        markers_inferred.extend(pr.get("marker_ids") or []); prio.append(tag)
    for rs in ref_styles: _absorb_probe(rs.get("png_probe") or rs.get("svg_probe"), f"reference:{Path(rs['path']).name}")
    for fg in figures: _absorb_probe(fg.get("svg_probe") or fg.get("png_probe"), f"figure:{fg['id']}")
    inferred_baseline = {"source_priority": list(dict.fromkeys(prio)), "background_hex": bg_inferred or "#FFFFFF", "palette_hex": list(dict.fromkeys(pal_inferred))[:10], "recommended_font_family": env["recommended_font_family"], "canvas_viewbox": vb_inferred, "marker_ids": list(dict.fromkeys(markers_inferred))}
    print(json.dumps({"case_id": case_id, "task_mode": task_mode, "output_contract": contract, "figures": figures, "assets": assets, "reference_styles": ref_styles, "existing_configs": existing_configs, "inferred_style_baseline": inferred_baseline, "constraints": constraints, "env": env, "warnings": warnings}, ensure_ascii=False, indent=2))
    return 0

def _collect_palette(configs: dict[str, dict]) -> set[str]:
    pal: set[str] = set()
    def scan(obj: Any) -> None:
        if isinstance(obj, str) and (hx := norm_hex(obj)): pal.add(hx)
        elif isinstance(obj, dict):
            for v in obj.values(): scan(v)
        elif isinstance(obj, list):
            for v in obj: scan(v)
    for k, cfg in configs.items():
        if "style" in k.lower() or "palette" in cfg or "canvas" in cfg:
            scan(cfg.get("palette", {})); scan(cfg.get("canvas", {}))
            if "palette" not in cfg and "canvas" not in cfg: scan(cfg)
    return pal

def _type_matches(val: Any, expected: str) -> bool:
    mp = {"array": list, "list": list, "object": dict, "dict": dict, "string": str, "str": str, "boolean": bool, "bool": bool}
    e = expected.lower()
    if e in mp: return isinstance(val, mp[e])
    if e in ("integer", "int"): return isinstance(val, int) and not isinstance(val, bool)
    if e in ("number", "float"): return isinstance(val, (int, float)) and not isinstance(val, bool)
    return True

def cmd_audit(args: argparse.Namespace) -> int:
    case_path, res_path, cwd = Path(args.input).resolve(), Path(args.output).resolve(), Path.cwd().resolve()
    errors, warnings, passes = [], [], []
    case_obj, c_err = _load_json(case_path)
    if c_err or not isinstance(case_obj, dict):
        print(json.dumps({"status": "fail", "exit_code": 1, "errors": [f"[Check 1] {c_err or 'invalid case.json'}"], "warnings": [], "passes": []}, ensure_ascii=False)); return 1
    res_obj, r_err = _load_json(res_path)
    if r_err or not isinstance(res_obj, dict):
        print(json.dumps({"status": "fail", "exit_code": 1, "errors": [f"[Check 1] result.json invalid or missing: {r_err or 'root not dict'}"], "warnings": [], "passes": []}, ensure_ascii=False)); return 1
    exp_cid, got_cid = str(_find_key(case_obj, ("case_id", "id")) or case_path.stem), res_obj.get("case_id")
    if not got_cid or str(got_cid) != exp_cid: errors.append(f"[Check 1] case_id mismatch: expected {exp_cid!r}, got {got_cid!r}")
    else: passes.append(f"[Check 1] case_id verified: {exp_cid}")
    contract, targets, env = unwrap_output_contract(case_obj.get("output_contract"), case_obj), extract_audit_targets(res_obj, res_path.parent, cwd), probe_env()
    status_val = str(res_obj.get("status") or "").lower()
    honest_partial, no_renderer = status_val in ("partial", "needs_review") and bool(res_obj.get("limits") or res_obj.get("uncertainty")), env["best_renderer"] is None
    if args.inline_assets and case_obj.get("allow_inline_assets", True) is not False:
        fb_dirs = [case_path.parent, case_path.parent / "assets", case_path.parent / "materials", cwd, cwd / "assets"]
        for art in targets["artifacts"]:
            if art["ext"] == ".svg" and art["path"].exists(): inline_svg_assets(art["path"], fallback_dirs=fb_dirs)
    if args.render and env["best_renderer"]:
        for fi in targets["figure_items"]:
            if fi["svg"] and fi["svg"].exists():
                dst = fi["png"] or (fi["svg"].with_suffix(".png") if contract["expects_png_preview"] else None)
                if dst and (not dst.exists() or dst.stat().st_mtime < fi["svg"].stat().st_mtime):
                    ok, msg = render_svg_to_png(fi["svg"], dst, env["best_renderer"]); (passes if ok else warnings).append(f"[Stage B] {fi['id']}: {msg}")
    for rf in contract["required_fields"]:
        val = res_obj.get(rf)
        if rf not in res_obj or val is None or val == "":
            (warnings if (honest_partial and no_renderer and "png" in rf.lower()) else errors).append(
                f"[Check 15] PNG-related field {rf!r} exempted under honest {status_val}" if (honest_partial and no_renderer and "png" in rf.lower()) else f"[Check 2] missing or null required field: {rf}")
        elif rf in contract["field_types"] and not _type_matches(val, contract["field_types"][rf]):
            errors.append(f"[Check 2] type mismatch for {rf}: expected {contract['field_types'][rf]}")
    valid_pngs, png_probes = [], {}
    for art in targets["artifacts"]:
        p = art["path"]
        if not p.exists() or p.stat().st_size == 0:
            (warnings if (art["ext"] == ".png" and honest_partial and no_renderer) else errors).append(
                f"[Check 15] missing PNG {art['raw']} exempted (no renderer, status={status_val})" if (art["ext"] == ".png" and honest_partial and no_renderer) else f"[Check 3] declared artifact missing or empty: {art['raw']} ({art['field_path']})")
        elif art["ext"] == ".png":
            if not read_png_dimensions(p): errors.append(f"[Check 4] invalid PNG magic or IHDR: {art['raw']}")
            else:
                pp = probe_png(p); png_probes[p] = pp
                if pp.get("probe_status") == "ok" and pp.get("blank_or_corrupt"): errors.append(f"[Check 4] rendered PNG appears blank/monochrome: {art['raw']}")
                else: valid_pngs.append(p)
    svg_probes: dict[str, dict] = {}
    for fi in targets["figure_items"]:
        sp = fi["svg"]
        if not sp:
            if fi["png"] and fi["png"] in valid_pngs: warnings.append(f"[Check 15] {fi['id']} delivered PNG-only; SVG checks exempted")
            continue
        if not sp.exists() or sp.stat().st_size == 0: continue
        pr = probe_svg(sp); svg_probes[fi["id"]] = pr
        if not pr["valid"]: errors.append(f"[Check 5] invalid SVG ({fi['id']}): {pr.get('error') or 'missing <svg> or canvas'}"); continue
        if pr["duplicate_ids"]: errors.append(f"[Check 6] duplicate id in {fi['id']}: {', '.join(pr['duplicate_ids'][:5])}")
        if pr["dangling_refs"]: errors.append(f"[Check 7] dangling #ref in {fi['id']}: {', '.join(pr['dangling_refs'][:5])}")
        for iref in pr["image_refs"]:
            if not iref.startswith("data:") and "://" not in iref and (not (sp.parent / iref).resolve().exists() or (sp.parent / iref).resolve().stat().st_size == 0):
                errors.append(f"[Check 8] broken <image> link in {fi['id']}: {iref}")
        if pr["risky_classes"] or pr["duplicate_css_classes"]: warnings.append(f"[Check 13] {fi['id']} risky/duplicate CSS classes: {pr['risky_classes'] or pr['duplicate_css_classes']}")
        for gi in pr.get("geometry_issues") or []: warnings.append(f"[Check 17] {fi['id']} geometry: {gi}")
        if fi["png"] and fi["png"] in png_probes and (pp := png_probes[fi["png"]]).get("aspect_ratio") and pr.get("viewBox"):
            try:
                vb_p = [float(x) for x in re.split(r"[\s,]+", pr["viewBox"].strip())]; svg_ar = vb_p[2] / vb_p[3]
                if abs(pp["aspect_ratio"] - svg_ar) / max(0.01, svg_ar) > 0.15: warnings.append(f"[Check 17] {fi['id']} PNG/SVG aspect ratio mismatch ({pp['aspect_ratio']} vs {svg_ar:.3f})")
            except Exception: pass
    pt, exp_counts, asset_reqs = _merge_fig_constraints(case_obj)
    if isinstance(pt, dict):
        for fid, items in pt.items():
            if fid in svg_probes and isinstance(items, list):
                pool = norm_text("".join(svg_probes[fid]["text_list"]))
                for txt in items:
                    if norm_text(str(txt)) not in pool: errors.append(f"[Check 9] preserved_text missing in {fid}: {txt}")
    elif isinstance(pt, list) and pt and svg_probes:
        pool = norm_text("".join(t for pr in svg_probes.values() for t in pr["text_list"]))
        for txt in pt:
            if norm_text(str(txt)) not in pool: errors.append(f"[Check 9] preserved_text missing across SVG series: {txt}")
    missing_assets = {aid for aid, ps in _parse_asset_entries(_find_key(case_obj, ("assets", "materials", "icons", "available_assets"))) if ps and not _resolve(ps, case_path.parent, cwd).exists()}
    if isinstance(exp_counts, dict):
        for fid, exp_n in exp_counts.items():
            if fid in svg_probes and svg_probes[fid]["node_id_counts"] and isinstance(exp_n, int) and sum(svg_probes[fid]["node_id_counts"].values()) != exp_n:
                errors.append(f"[Check 10] node count mismatch in {fid}: expected {exp_n}, got {sum(svg_probes[fid]['node_id_counts'].values())}")
    if isinstance(asset_reqs, dict):
        for fid, reqs in asset_reqs.items():
            if fid in svg_probes and isinstance(reqs, dict):
                pr = svg_probes[fid]; ac = pr["asset_id_counts"]
                for aid, exp_c in reqs.items():
                    if ac: got_c = ac.get(aid, 0)
                    elif aid in pr["all_ids"] or any(aid in r for r in pr["image_refs"]): continue
                    else: got_c = 0
                    if got_c != exp_c:
                        (warnings if (honest_partial and aid in missing_assets) else errors).append(
                            f"[Check 15] missing input asset {aid} exempted in {fid}" if (honest_partial and aid in missing_assets) else f"[Check 10] asset {aid} count mismatch in {fid}: expected {exp_c}, got {got_c}")
    if isinstance(mcolors := _find_key(case_obj, ("mandatory_colors",)), list) and mcolors and svg_probes:
        eff = {c for pr in svg_probes.values() for c in pr["effective_colors"]}
        for mc in mcolors:
            if (hx := norm_hex(str(mc))) and hx not in eff: errors.append(f"[Check 11] mandatory color {hx} has 0 hits in SVG series")
    palette, prim_fonts, bgs, vbs, msets = _collect_palette(targets["configs"]), set(), set(), set(), []
    for fid, pr in svg_probes.items():
        if palette and (extra := [c for c in pr["host_colors"] if c not in palette]): warnings.append(f"[Check 14] {fid} host colors outside style_config: {', '.join(extra[:6])}")
        if f_src := (pr.get("host_fonts") or pr.get("fonts") or []):
            prim_fonts.add(f_src[0].split(",")[0].strip().strip("\"'").lower())
            if pr["has_cjk_text"] and not any(k in ",".join(f_src).lower() for k in SAFE_CJK_FAMILIES): warnings.append(f"[Check 14] {fid} has CJK text without safe CJK font fallback")
        if pr["fonts"] and not env["cjk_fonts"]: warnings.append(f"[Check 16] {fid} uses safe fallback font chain (system fc-list empty/limited)")
        if pr.get("background_hex"): bgs.add(pr["background_hex"])
        if pr.get("viewBox"): vbs.add(pr["viewBox"].strip())
        if pr.get("marker_ids"): msets.append(set(pr["marker_ids"]))
    if len(prim_fonts) > 1: warnings.append(f"[Check 14] primary font-family drift across figures: {sorted(prim_fonts)}")
    if len(bgs) > 1: warnings.append(f"[Check 18] background drift across SVG series: {sorted(bgs)}")
    if len(vbs) > 1: warnings.append(f"[Check 18] viewBox drift across SVG series: {sorted(vbs)}")
    if len(msets) > 1 and len(set(frozenset(s) for s in msets)) > 1: warnings.append("[Check 18] marker library drift across SVG series")
    if (base_sc := case_path.parent / "style_config.json").exists() and (bl := _load_json(base_sc)[0]) and isinstance(bl, dict):
        for k, cfg in targets["configs"].items():
            if "style" in k.lower() and isinstance(cfg, dict) and ((bl.get("fonts") or {}).get("family") != (cfg.get("fonts") or {}).get("family") or _collect_palette({k: bl}) - _collect_palette({k: cfg})):
                warnings.append(f"[Check 18] incremental style_config drift detected against {base_sc.name}")
    if contract["expects_png_preview"] and not valid_pngs:
        (warnings if (honest_partial and no_renderer) else errors).append("[Check 15] no renderer available; honest partial status accepted" if (honest_partial and no_renderer) else "[Check 12] contract expects PNG preview but no valid PNG was produced")
    if status_val == "success" and errors: errors.append("[Check 12] status=='success' reported despite audit errors")
    exit_code = 1 if errors else 0
    s_mat = {"backgrounds": sorted(bgs), "viewboxes": sorted(vbs), "primary_fonts": sorted(prim_fonts)}
    print(json.dumps({"status": "fail" if errors else "pass", "exit_code": exit_code, "errors": errors, "warnings": warnings, "passes": passes, "series_matrix": s_mat}, ensure_ascii=False, indent=2))
    return exit_code


def main() -> int:
    ap = argparse.ArgumentParser(prog="fig_kit.py", description="Scientific figure series inspect & audit CLI")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p_in = sub.add_parser("inspect"); p_in.add_argument("--input", required=True); p_in.add_argument("--task"); p_in.add_argument("--workdir")
    p_au = sub.add_parser("audit"); p_au.add_argument("--input", required=True); p_au.add_argument("--output", required=True); p_au.add_argument("--render", action="store_true"); p_au.add_argument("--inline-assets", action="store_true")
    ns = ap.parse_args(); return cmd_inspect(ns) if ns.cmd == "inspect" else cmd_audit(ns)
if __name__ == "__main__": sys.exit(main())
