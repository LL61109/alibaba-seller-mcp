"""Preview and resume a bounded batch of new eyewear drafts."""
from __future__ import annotations

import json
import re
import time
from pathlib import Path

from .similar import digest, preview, save, submit


FIELDS = {"model", "title", "folder", "parameters", "colors", "source",
          "category_id", "main_images", "detail_images", "price_tiers", "omit", "description"}


def batch_path(ctx, batch_id: str) -> Path:
    if not re.fullmatch(r"[a-f0-9]{64}", batch_id):
        raise ValueError("批次编号无效。")
    return ctx.config.state_dir / "batches" / (batch_id + ".json")


def prepare(ctx, items: list[dict]) -> dict:
    if not isinstance(items, list) or not 1 <= len(items) <= 20:
        raise ValueError("每批需要 1 至 20 款。")
    rows, errors, models, ids = [], [], set(), set()
    for index, item in enumerate(items, 1):
        if not isinstance(item, dict) or set(item) - FIELDS:
            errors.append({"index": index, "error": "资料格式或字段无效"})
            continue
        model = item.get("model", "")
        if not isinstance(model, str) or not model.strip() or model.casefold() in models:
            errors.append({"index": index, "error": "型号为空或本批重复"})
            continue
        models.add(model.casefold())
        try:
            if "型号" in (item.get("parameters") or {}):
                raise ValueError("请用 model 提供型号。")
            row = preview(ctx, item["model"], item["title"], item.get("folder", ""),
                          item.get("parameters") or {}, item.get("colors") or [],
                          item.get("source", ""), item.get("category_id", ""),
                          item.get("main_images"), item.get("detail_images"),
                          item.get("price_tiers"), item.get("omit") or [],
                          item.get("description", ""))
            if row["preview_id"] in ids:
                raise ValueError("本批重复使用同一款图片和资料。")
            ids.add(row["preview_id"])
            rows.append({"index": index, **row})
        except (ValueError, KeyError, TypeError) as exc:
            errors.append({"index": index, "model": model, "error": str(exc)[:300]})
    result = {"ready": not errors, "count": len(items), "previews": rows, "errors": errors}
    if errors:
        return result
    batch_id = digest([r["preview_id"] for r in rows])
    path = batch_path(ctx, batch_id)
    if path.exists():
        record = json.loads(path.read_text(encoding="utf-8"))
        if record["previews"] != [r["preview_id"] for r in rows]:
            raise ValueError("批次编号冲突。")
    else:
        save(path, {"previews": [r["preview_id"] for r in rows], "at": time.time()})
    result["batch_id"] = batch_id
    return result


def create(ctx, batch_id: str) -> dict:
    path = batch_path(ctx, batch_id)
    if not path.is_file():
        raise ValueError("没有这个批次，请先预览。")
    record = json.loads(path.read_text(encoding="utf-8"))
    ids = record["previews"]
    if not 1 <= len(ids) <= 20 or digest(ids) != batch_id:
        raise ValueError("批次内容无效。")
    results = []
    for index, preview_id in enumerate(ids, 1):
        try:
            result = submit(ctx, preview_id)
            results.append({"index": index, "ok": True, **result})
        except Exception as exc:
            # The individual preview may now be pending. Re-running this batch
            # stops there until the operator reconciles that draft in the console.
            results.append({"index": index, "ok": False, "preview_id": preview_id,
                            "error": str(exc)[:300]})
            break
    return {"batch_id": batch_id, "count": len(ids), "completed": sum(r["ok"] for r in results),
            "stopped": len(results) != len(ids) or not results[-1]["ok"], "results": results}
