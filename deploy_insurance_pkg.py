import argparse
import configparser
import subprocess
import sys
from pathlib import Path


class Colors:
    OKGREEN = "\033[92m"
    OKBLUE = "\033[94m"
    FAIL = "\033[91m"
    ENDC = "\033[0m"


def load_obclient_config(config_path: Path, section: str) -> dict:
    config = configparser.ConfigParser()
    config.read(config_path)
    if section not in config:
        print(f"{Colors.FAIL}Section [{section}] not found in config.{Colors.ENDC}")
        sys.exit(1)
    cfg = config[section]
    required = ["executable", "host", "port", "user_string", "password"]
    missing = [key for key in required if key not in cfg or not cfg.get(key, "").strip()]
    if missing:
        print(f"{Colors.FAIL}Missing config fields in [{section}]: {', '.join(missing)}{Colors.ENDC}")
        sys.exit(1)
    return {key: cfg.get(key, "").strip() for key in required}


def build_obclient_command(ob_cfg: dict) -> list:
    return [
        ob_cfg["executable"],
        "-h", ob_cfg["host"],
        "-P", ob_cfg["port"],
        "-u", ob_cfg["user_string"],
        f"-p{ob_cfg['password']}",
        "--silent",
    ]


def run_obclient_sql(ob_cfg: dict, sql_text: str, timeout: int) -> subprocess.CompletedProcess:
    return subprocess.run(
        build_obclient_command(ob_cfg),
        input=sql_text,
        capture_output=True,
        text=True,
        check=False,
        timeout=timeout,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Deploy insurance workload package via obclient.")
    parser.add_argument("--sql", type=Path, default=Path("insurance_workload_pkg.sql"), help="SQL file to deploy")
    parser.add_argument("--config", type=Path, default=Path("config.ini"), help="Config file path")
    parser.add_argument("--target", default="OCEANBASE", help="Config section name for OB")
    parser.add_argument("--timeout", type=int, default=600, help="obclient timeout seconds")
    args = parser.parse_args()

    if not args.sql.exists():
        print(f"{Colors.FAIL}SQL file not found: {args.sql}{Colors.ENDC}")
        sys.exit(1)

    ob_cfg = load_obclient_config(args.config, args.target)
    sql_text = args.sql.read_text(encoding="utf-8")
    print(f"{Colors.OKBLUE}Deploying {args.sql} via obclient...{Colors.ENDC}")
    try:
        result = run_obclient_sql(ob_cfg, sql_text, args.timeout)
    except subprocess.TimeoutExpired:
        print(f"{Colors.FAIL}obclient timed out after {args.timeout} seconds.{Colors.ENDC}")
        sys.exit(1)
    if result.returncode != 0:
        stderr = (result.stderr or "").strip()
        print(f"{Colors.FAIL}Deployment failed: {stderr}{Colors.ENDC}")
        sys.exit(1)
    print(f"{Colors.OKGREEN}Deployment completed successfully.{Colors.ENDC}")


if __name__ == "__main__":
    main()
