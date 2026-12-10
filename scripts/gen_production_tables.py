"""生成生产级 CDD 条件表验收集（法源 §10 逐表验收）。

这些文件是**生产级验收样本**，不是客户生产数据；真实生产表按同一 Schema
落入 ``examples/cdd/production/`` 并在 manifest 登记后即可复用验收门禁。

用法：
  python scripts/gen_production_tables.py            # 生成
  python scripts/gen_production_tables.py --check    # 仅核对生成物漂移
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "examples" / "cdd" / "production"

# 三条生存条件在 L4 必须保留；这些 ID 与 CDD contract.M2_SURVIVAL 同源。
SURVIVAL: tuple[dict[str, Any], ...] = (
    {
        "id": "C-EXIT",
        "desc": "任何情况下提供安全退出入口",
        "tier": "M2",
        "subject": "session.active",
        "operator": "exists",
        "threshold": "",
        "context": "any",
        "weight": 0.15,
        "source": "session.active",
        "fallback": "L4",
        "owner": "平台产品",
        "version": "1.0.0",
        "layout_role": "exit",
        "layout_visible": True,
    },
    {
        "id": "C-HELP",
        "desc": "任何情况下提供求助入口",
        "tier": "M2",
        "subject": "help.available",
        "operator": "exists",
        "threshold": "",
        "context": "any",
        "weight": 0.15,
        "source": "svc.help.available",
        "fallback": "L4",
        "owner": "平台产品",
        "version": "1.0.0",
        "layout_role": "help",
        "layout_visible": True,
    },
    {
        "id": "C-READONLY-CORE",
        "desc": "已授权角色必须看到只读核心字段",
        "tier": "M2",
        "subject": "user.role",
        "operator": "in",
        "threshold": ["readonly", "edit", "approve", "admin"],
        "context": "any",
        "weight": 0.15,
        "source": "iam.user.role",
        "fallback": "L4",
        "owner": "平台产品",
        "version": "1.0.0",
        "layout_role": "core",
        "layout_visible": True,
    },
)

SPECS: tuple[dict[str, Any], ...] = (
    {
        "id": "order-prod",
        "domain": "order",
        "safe_subject": "order.total",
        "safe_operator": "gte",
        "safe_threshold": 100000,
        "audit_subject": "order.audit_trail",
        "adv_subject": "order.channel",
        "adv_operator": "in",
        "adv_threshold": ["web", "app", "api"],
        "safe_value": 150000,
        "adv_value": "web",
    },
    {
        "id": "inventory-prod",
        "domain": "inventory",
        "safe_subject": "stock.available",
        "safe_operator": "gte",
        "safe_threshold": 10,
        "audit_subject": "stock.audit_trail",
        "adv_subject": "stock.turnover",
        "adv_operator": "gte",
        "adv_threshold": 2,
        "safe_value": 42,
        "adv_value": 3,
    },
    {
        "id": "approval-prod",
        "domain": "approval",
        "safe_subject": "expense.amount",
        "safe_operator": "lte",
        "safe_threshold": 5000,
        "audit_subject": "expense.audit_trail",
        "adv_subject": "expense.priority",
        "adv_operator": "in",
        "adv_threshold": ["normal", "urgent"],
        "safe_value": 3200,
        "adv_value": "normal",
    },
    {
        "id": "ticket-prod",
        "domain": "ticket",
        "safe_subject": "ticket.sla_remaining",
        "safe_operator": "gt",
        "safe_threshold": 0,
        "audit_subject": "ticket.audit_trail",
        "adv_subject": "ticket.assignee",
        "adv_operator": "exists",
        "adv_threshold": "",
        "safe_value": 1800,
        "adv_value": "u-7",
    },
    {
        "id": "access-prod",
        "domain": "access",
        "safe_subject": "access.risk_score",
        "safe_operator": "lt",
        "safe_threshold": 80,
        "audit_subject": "access.audit_trail",
        "adv_subject": "access.mfa_bound",
        "adv_operator": "exists",
        "adv_threshold": "",
        "safe_value": 20,
        "adv_value": True,
    },
)


def _condition(
    *,
    ident: str,
    desc: str,
    tier: str,
    subject: str,
    operator: str,
    threshold: Any,
    weight: float,
    source: str,
    fallback: str,
    role: str,
    owner: str = "领域产品",
) -> dict[str, Any]:
    return {
        "id": ident,
        "desc": desc,
        "tier": tier,
        "subject": subject,
        "operator": operator,
        "threshold": threshold,
        "context": "any",
        "weight": weight,
        "source": source,
        "fallback": fallback,
        "owner": owner,
        "version": "1.0.0",
        "layout_role": role,
        "layout_visible": True,
    }


def _table_payload(spec: dict[str, Any]) -> dict[str, Any]:
    domain = str(spec["domain"])
    prefix = domain.upper()
    conditions: list[dict[str, Any]] = [dict(c) for c in SURVIVAL]
    conditions.extend(
        [
            _condition(
                ident=f"C-{prefix}-SAFE",
                desc=f"{domain} 主条件满足时才展示核心操作区",
                tier="M1",
                subject=str(spec["safe_subject"]),
                operator=str(spec["safe_operator"]),
                threshold=spec["safe_threshold"],
                weight=0.20,
                source=str(spec["safe_subject"]),
                fallback="L4",
                role="main",
            ),
            _condition(
                ident=f"C-{prefix}-AUDIT",
                desc=f"{domain} 审计链存在才允许执行写操作",
                tier="M1",
                subject=str(spec["audit_subject"]),
                operator="exists",
                threshold="",
                weight=0.15,
                source=str(spec["audit_subject"]),
                fallback="L4",
                role="audit",
            ),
            _condition(
                ident=f"C-{prefix}-ADV",
                desc=f"{domain} 高级操作入口仅在辅助条件命中时展示",
                tier="M2",
                subject=str(spec["adv_subject"]),
                operator=str(spec["adv_operator"]),
                threshold=spec["adv_threshold"],
                weight=0.10,
                source=str(spec["adv_subject"]),
                fallback="L2",
                role="advanced",
            ),
            _condition(
                ident=f"C-{prefix}-COMPACT",
                desc="窄视口切换为紧凑列表",
                tier="M3",
                subject="viewport.width",
                operator="lt",
                threshold=768,
                weight=0.05,
                source="client.viewport.width",
                fallback="L2",
                role="compact",
                owner="前端组",
            ),
            _condition(
                ident=f"C-{prefix}-I18N",
                desc="中文环境显示本地化提示",
                tier="optional",
                subject="locale",
                operator="eq",
                threshold="zh-CN",
                weight=0.05,
                source="client.locale",
                fallback="L2",
                role="i18n",
                owner="前端组",
            ),
        ]
    )
    total = sum(c["weight"] for c in conditions)
    assert abs(total - 1.0) < 1e-9, total
    return {
        "version": "1.0.0",
        "domain": domain,
        "conditions": conditions,
    }


def _instance_payload(spec: dict[str, Any], *, negative: bool) -> dict[str, Any]:
    domain = str(spec["domain"])
    safe_subject = str(spec["safe_subject"])
    values: dict[str, Any] = {
        "session.active": "open",
        "help.available": True,
        "user.role": "edit",
        "viewport.width": 1024,
        "locale": "zh-CN",
        safe_subject: None if negative else spec["safe_value"],
        str(spec["audit_subject"]): f"A-{domain}-1",
        str(spec["adv_subject"]): spec["adv_value"],
    }
    return {
        "instance_id": f"I-{domain.upper()}-{'NEG' if negative else '001'}",
        "values": values,
        "context": "any",
        "dims": {
            "data": "normal" if not negative else "failed",
            "viewport": "md",
            "permission": "edit",
            "locale": "zh-CN",
            "theme": "light",
        },
    }


def _render(payload: dict[str, Any]) -> str:
    return json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def generated_files() -> dict[Path, str]:
    files: dict[Path, str] = {}
    manifest_tables: list[dict[str, str]] = []
    for spec in SPECS:
        ident = str(spec["id"])
        domain = str(spec["domain"])
        table_name = f"{domain}_table.json"
        instance_name = f"{domain}_instance.json"
        negative_name = f"{domain}_negative.json"
        files[OUT / table_name] = _render(_table_payload(spec))
        files[OUT / instance_name] = _render(_instance_payload(spec, negative=False))
        files[OUT / negative_name] = _render(_instance_payload(spec, negative=True))
        manifest_tables.append(
            {
                "id": ident,
                "domain": domain,
                "table": table_name,
                "instance": instance_name,
                "negative_instance": negative_name,
                "negative_subject": str(spec["safe_subject"]),
                "threshold": "0.85",
            }
        )
    manifest = {
        "version": "1.0.0",
        "description": "生产级 CDD 逐表验收样本集；不是客户生产数据。",
        "schema": "nova-gui/examples/cdd/production/<domain>_table.json",
        "tables": manifest_tables,
    }
    files[OUT / "manifest.json"] = _render(manifest)
    return files


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="生成生产级 CDD 条件表验收集")
    parser.add_argument("--check", action="store_true", help="只核对生成物是否漂移")
    args = parser.parse_args(argv)
    files = generated_files()
    if args.check:
        drift = [
            str(path.relative_to(ROOT))
            for path, text in files.items()
            if not path.is_file() or path.read_text(encoding="utf-8") != text
        ]
        print(f"生成物漂移：{len(drift)}/{len(files)}")
        for name in drift:
            print(f"  DRIFT {name}")
        return 1 if drift else 0
    OUT.mkdir(parents=True, exist_ok=True)
    for path, text in files.items():
        path.write_text(text, encoding="utf-8")
    print(f"已生成 {len(files)} 个文件 → {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
