import argparse
import random
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Tuple


@dataclass
class PackageConfig:
    package_name: str
    proc_count: int
    lines_per_proc: int
    type_count: int
    param_count: int
    seed: int


DOMAIN_NAMES = [
    "policy",
    "claim",
    "underwriting",
    "agent",
    "billing",
    "fraud",
    "risk",
    "reinsure",
    "customer",
    "product",
    "ledger",
    "pricing",
]

VERB_NAMES = [
    "calc",
    "issue",
    "renew",
    "cancel",
    "init",
    "adjudicate",
    "pay",
    "score",
    "load",
    "apply",
    "assign",
    "collect",
    "refund",
    "validate",
    "allocate",
    "adjust",
]

FIELD_POOL = [
    ("policy_id", "t_id"),
    ("claim_id", "t_id"),
    ("customer_id", "t_id"),
    ("agent_id", "t_id"),
    ("product_code", "t_code"),
    ("channel_code", "t_code"),
    ("premium", "t_money"),
    ("sum_insured", "t_money"),
    ("reserve_amt", "t_money"),
    ("rate", "t_rate"),
    ("discount", "t_percent"),
    ("status", "t_code"),
    ("risk_score", "NUMBER"),
    ("eff_date", "DATE"),
    ("exp_date", "DATE"),
    ("loss_date", "DATE"),
    ("report_date", "DATE"),
]


def default_for_type(type_name: str) -> str:
    if type_name in ("NUMBER", "t_money", "t_rate", "t_percent"):
        return "0"
    if type_name in ("DATE",):
        return "SYSDATE"
    if type_name in ("TIMESTAMP",):
        return "SYSTIMESTAMP"
    if type_name in ("t_id", "t_code", "t_text", "VARCHAR2"):
        return "''"
    return "NULL"


def build_types(rng: random.Random, count: int) -> Tuple[List[str], List[str]]:
    type_names: List[str] = []
    type_defs: List[str] = []
    for idx in range(1, count + 1):
        domain = DOMAIN_NAMES[(idx - 1) % len(DOMAIN_NAMES)]
        rec_name = f"t_{domain}_rec_{idx:03d}"
        tab_name = f"t_{domain}_tab_{idx:03d}"
        field_count = 6 + (idx % 3)
        fields = rng.sample(FIELD_POOL, k=min(field_count, len(FIELD_POOL)))
        field_lines = ",\n        ".join(f"{name} {dtype}" for name, dtype in fields)
        type_defs.append(f"    TYPE {rec_name} IS RECORD(\n        {field_lines}\n    );")
        type_defs.append(f"    TYPE {tab_name} IS TABLE OF {rec_name} INDEX BY PLS_INTEGER;")
        type_names.append(rec_name)
        type_names.append(tab_name)
    return type_names, type_defs


def build_params(
    rng: random.Random,
    param_count: int,
    extra_types: List[str],
) -> List[Tuple[str, str, str, str]]:
    if param_count < 6:
        param_count = 6
    params: List[Tuple[str, str, str, str]] = []
    params.append(("p_mode", "NUMBER", "IN", "0"))
    params.append(("p_out_result", "NUMBER", "OUT", ""))
    params.append(("p_io_note", "t_text", "IN OUT", ""))
    base_params = [
        ("p_policy_id", "t_id", "IN", "NULL"),
        ("p_claim_id", "t_id", "IN", "NULL"),
        ("p_customer_id", "t_id", "IN", "NULL"),
        ("p_agent_id", "t_id", "IN", "NULL"),
        ("p_product_code", "t_code", "IN", "NULL"),
        ("p_effective_date", "DATE", "IN", "SYSDATE"),
        ("p_amount", "t_money", "IN", "0"),
        ("p_rate", "t_rate", "IN", "0"),
        ("p_discount", "t_percent", "IN", "0"),
    ]
    for name, dtype, mode, default in base_params:
        if len(params) >= param_count:
            break
        params.append((name, dtype, mode, default))

    pool = ["NUMBER", "DATE", "t_id", "t_code", "t_money", "t_rate", "t_percent", "t_text"]
    pool.extend(t for t in extra_types if "_rec_" in t)
    for i in range(1, param_count - len(params) + 1):
        dtype = rng.choice(pool)
        params.append((f"p_in_{i:02d}", dtype, "IN", default_for_type(dtype)))
    return params


def format_param_list(params: List[Tuple[str, str, str, str]]) -> str:
    rendered = []
    for name, dtype, mode, default in params:
        if mode == "IN" and default:
            rendered.append(f"{name} {mode} {dtype} DEFAULT {default}")
        else:
            rendered.append(f"{name} {mode} {dtype}")
    return ",\n        ".join(rendered)


def build_proc_name(idx: int) -> str:
    domain = DOMAIN_NAMES[(idx - 1) % len(DOMAIN_NAMES)]
    verb = VERB_NAMES[(idx - 1) % len(VERB_NAMES)]
    return f"proc_{domain}_{verb}_{idx:03d}"


def build_procedure_body(
    rng: random.Random,
    proc_name: str,
    params: List[Tuple[str, str, str, str]],
    lines_per_proc: int,
) -> List[str]:
    lines: List[str] = []
    param_list = format_param_list(params)
    lines.append(f"    PROCEDURE {proc_name}(\n        {param_list}\n    ) IS")
    lines.append("        v_dummy NUMBER := 0;")
    lines.append("        v_text  t_text := NVL(p_io_note, '');")
    lines.append("        v_idx   PLS_INTEGER;")
    lines.append("    BEGIN")
    lines.append("        IF p_mode = 0 THEN")
    lines.append("            FOR v_idx IN 1..1000 LOOP")
    lines.append("                v_dummy := v_dummy + v_idx * 0.01;")
    lines.append("            END LOOP;")
    lines.append("            v_text := v_text || TO_CHAR(v_dummy);")
    lines.append("        ELSE")
    for i in range(lines_per_proc):
        if i % 7 == 0:
            lines.append("            IF v_dummy > 100000 THEN v_dummy := v_dummy - 100000; END IF;")
        elif i % 5 == 0:
            lines.append("            v_text := v_text || 'X';")
        else:
            add_val = (i % 9) + 1
            lines.append(f"            v_dummy := v_dummy + {add_val};")
    lines.append("        END IF;")
    lines.append("        p_out_result := v_dummy;")
    lines.append("        p_io_note := v_text;")
    lines.append(f"    END {proc_name};")
    return lines


def generate_package_sql(cfg: PackageConfig) -> Tuple[str, Dict[str, List[str]]]:
    rng = random.Random(cfg.seed)
    type_names, type_defs = build_types(rng, cfg.type_count)
    proc_names = [build_proc_name(i) for i in range(1, cfg.proc_count + 1)]
    params = build_params(rng, cfg.param_count, type_names)

    spec_lines: List[str] = []
    spec_lines.append(f"CREATE OR REPLACE PACKAGE {cfg.package_name} AS")
    spec_lines.append("    SUBTYPE t_id IS VARCHAR2(64);")
    spec_lines.append("    SUBTYPE t_code IS VARCHAR2(32);")
    spec_lines.append("    SUBTYPE t_text IS VARCHAR2(4000);")
    spec_lines.append("    SUBTYPE t_money IS NUMBER(18,2);")
    spec_lines.append("    SUBTYPE t_rate IS NUMBER(9,6);")
    spec_lines.append("    SUBTYPE t_percent IS NUMBER(5,2);")
    spec_lines.append("    TYPE t_text_tab IS TABLE OF t_text INDEX BY PLS_INTEGER;")
    spec_lines.extend(type_defs)
    spec_lines.append("")
    spec_lines.append("    PROCEDURE run_profile_workload(")
    spec_lines.append("        p_iterations IN NUMBER DEFAULT 3,")
    spec_lines.append("        p_filler_mode IN NUMBER DEFAULT 0,")
    spec_lines.append("        p_sleep_seconds IN NUMBER DEFAULT 0.1")
    spec_lines.append("    );")
    for proc_name in proc_names:
        spec_lines.append(f"    PROCEDURE {proc_name}(")
        spec_lines.append(f"        {format_param_list(params)}")
        spec_lines.append("    );")
    spec_lines.append("END;")
    spec_lines.append("/")

    body_lines: List[str] = []
    body_lines.append(f"CREATE OR REPLACE PACKAGE BODY {cfg.package_name} AS")
    body_lines.append("    PROCEDURE burn_cpu(p_loops IN NUMBER) IS")
    body_lines.append("        v_num NUMBER := 0;")
    body_lines.append("    BEGIN")
    body_lines.append("        FOR i IN 1..p_loops LOOP")
    body_lines.append("            v_num := v_num + i * 0.0001;")
    body_lines.append("        END LOOP;")
    body_lines.append("    END burn_cpu;")
    body_lines.append("")
    body_lines.append("    PROCEDURE safe_sleep(p_seconds IN NUMBER) IS")
    body_lines.append("    BEGIN")
    body_lines.append("        BEGIN")
    body_lines.append("            DBMS_LOCK.SLEEP(p_seconds);")
    body_lines.append("        EXCEPTION WHEN OTHERS THEN")
    body_lines.append("            burn_cpu(5000);")
    body_lines.append("        END;")
    body_lines.append("    END safe_sleep;")
    body_lines.append("")
    for proc_name in proc_names:
        body_lines.extend(build_procedure_body(rng, proc_name, params, cfg.lines_per_proc))
        body_lines.append("")
    body_lines.append("    PROCEDURE run_profile_workload(")
    body_lines.append("        p_iterations IN NUMBER DEFAULT 3,")
    body_lines.append("        p_filler_mode IN NUMBER DEFAULT 0,")
    body_lines.append("        p_sleep_seconds IN NUMBER DEFAULT 0.1")
    body_lines.append("    ) IS")
    body_lines.append("        v_note t_text := '';")
    body_lines.append("        v_out NUMBER := 0;")
    body_lines.append("    BEGIN")
    body_lines.append("        FOR i IN 1..p_iterations LOOP")
    for idx, proc_name in enumerate(proc_names[: min(20, len(proc_names))], start=1):
        body_lines.append(
            f"            {proc_name}(p_mode => p_filler_mode, p_out_result => v_out, p_io_note => v_note);"
        )
        if idx % 5 == 0:
            body_lines.append("            burn_cpu(20000);")
            body_lines.append("            safe_sleep(p_sleep_seconds);")
    body_lines.append("        END LOOP;")
    body_lines.append("    END run_profile_workload;")
    body_lines.append("END;")
    body_lines.append("/")

    sql_text = "\n".join(spec_lines + [""] + body_lines) + "\n"
    meta = {
        "package_name": [cfg.package_name],
        "procedure_names": proc_names,
        "type_names": type_names,
    }
    return sql_text, meta


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate insurance-scale PL/SQL package for profiling.")
    parser.add_argument("--package-name", default="INSURANCE_WORKLOAD_PKG", help="Package name")
    parser.add_argument("--proc-count", type=int, default=120, help="Number of procedures to generate")
    parser.add_argument("--lines-per-proc", type=int, default=220, help="Filler lines per procedure")
    parser.add_argument("--type-count", type=int, default=40, help="Number of custom types to generate")
    parser.add_argument("--param-count", type=int, default=20, help="Parameters per procedure")
    parser.add_argument("--seed", type=int, default=42, help="Deterministic RNG seed")
    parser.add_argument("--out", type=Path, default=Path("insurance_workload_pkg.sql"), help="Output SQL file")
    args = parser.parse_args()

    cfg = PackageConfig(
        package_name=args.package_name,
        proc_count=args.proc_count,
        lines_per_proc=args.lines_per_proc,
        type_count=args.type_count,
        param_count=args.param_count,
        seed=args.seed,
    )
    sql_text, meta = generate_package_sql(cfg)
    args.out.write_text(sql_text, encoding="utf-8")
    line_count = sql_text.count("\n")
    print(f"Generated {args.out} ({line_count} lines)")
    print(f"Package: {cfg.package_name}, Procedures: {len(meta['procedure_names'])}, Types: {len(meta['type_names'])}")


if __name__ == "__main__":
    main()
