import argparse
import configparser
import subprocess
import sys
import time
from datetime import datetime

try:
    import oracledb
except Exception:
    oracledb = None

# ANSI colors
class Colors:
    HEADER = '\033[95m'
    OKBLUE = '\033[94m'
    OKCYAN = '\033[96m'
    OKGREEN = '\033[92m'
    WARNING = '\033[93m'
    FAIL = '\033[91m'
    ENDC = '\033[0m'
    BOLD = '\033[1m'
    UNDERLINE = '\033[4m'

# DDL for the helper package
DDL_PACKAGE_SPEC = """
CREATE OR REPLACE PACKAGE split_dba_source AS
    TYPE TY_C2R_F_1 is RECORD(
        owner varchar2(128), name varchar2(128), type varchar2(12),
        line_number number, text varchar2(32767));
    TYPE TY_C2R_F_2 IS TABLE OF TY_C2R_F_1;

    function pacakage_split_rows(
        in_owner varchar2,
        in_name  varchar2,
        in_type  varchar2) return TY_C2R_F_2;

    procedure get_profile_source_content(
        v_table_target  varchar2, v_table_profile varchar2, v_runid number);
END;
"""

DDL_PACKAGE_BODY = """
CREATE OR REPLACE PACKAGE BODY split_dba_source AS
    function pacakage_split_rows(
        in_owner varchar2,
        in_name  varchar2,
        in_type  varchar2) return TY_C2R_F_2 IS

        result TY_C2R_F_2 := TY_C2R_F_2();
        v_source CLOB;      
        v_source_part CLOB; 
        v_cut_char number;
        v_all_char number;
        v_current_line number := 1; 
        v_l_mark_1 number := 1;     
        v_loop_cnt number;
        v_loop_max number;
        v_first_newline_pos number; 
    begin
        SELECT TEXT INTO V_SOURCE
        FROM DUAL 
        LEFT JOIN 
            (SELECT TEXT 
             FROM DBA_SOURCE 
             WHERE 
                OWNER = IN_OWNER 
                AND NAME = IN_NAME 
                AND TYPE = IN_TYPE 
                AND ROWNUM = 1) 
        ON 1 = 1;

        IF v_source is null 
            then v_l_mark_1 := 0;
            result.extend();
            result(result.count) := TY_C2R_F_1(in_owner, in_name, in_type, 0, 'NULL SOURCE');
        END IF;

        v_cut_char := 15000;
        IF SUBSTR(v_source, -1) != CHR(10)
            THEN v_source := v_source || CHR(10);
        END IF;

        WHILE v_l_mark_1 = 1 LOOP
            v_all_char := LENGTH(v_source);
            IF v_all_char <= v_cut_char
            THEN
                v_source_part := v_source;
                v_l_mark_1 := 0;
            ELSE
                v_source_part := SUBSTR(v_source, 1, v_cut_char);
                v_source      := SUBSTR(v_source, v_cut_char + 1);
                v_first_newline_pos := INSTR(v_source, CHR(10));
                v_source_part := v_source_part || SUBSTR(v_source, 1, v_first_newline_pos);
                v_source      := SUBSTR(v_source, v_first_newline_pos + 1);
            END IF;

            v_loop_cnt := 1;
            v_loop_max := REGEXP_COUNT(v_source_part, CHR(10));
            
            WHILE v_loop_cnt <= v_loop_max LOOP
                v_first_newline_pos := INSTR(v_source_part, CHR(10));
                result.extend();
                result(result.count) := TY_C2R_F_1(in_owner, in_name, in_type, v_current_line, SUBSTR(v_source_part, 1, v_first_newline_pos - 1));
                v_source_part := SUBSTR(v_source_part, v_first_newline_pos + 1);
                v_current_line := v_current_line + 1;
                v_loop_cnt := v_loop_cnt + 1;
            END LOOP;
        END LOOP;
        return result;
    end;

    procedure get_profile_source_content(v_table_target varchar2, v_table_profile varchar2, v_runid number) is
        TYPE cur_type IS REF CURSOR;
        c cur_type;
        v_sql VARCHAR2(4000);
        v_owner VARCHAR2(128);
        v_name VARCHAR2(128);
        v_type VARCHAR2(12);
    begin
        v_sql := 
            'SELECT owner, name, type 
             FROM all_source 
             WHERE (owner, name, type) IN (
                SELECT owner, object_name, object_type FROM dba_objects WHERE object_id IN (
                    SELECT UNIT_NUMBER FROM ' || v_table_profile || ' WHERE runid = :runid))';
        
        OPEN c FOR v_sql USING v_runid;
        LOOP
            FETCH c INTO v_owner, v_name, v_type;
            EXIT WHEN c%NOTFOUND;
            v_sql := 'INSERT INTO ' || v_table_target || ' SELECT * FROM TABLE(SPLIT_DBA_SOURCE.PACAKAGE_SPLIT_ROWS(:v_owner, :v_name, :v_type))';
            EXECUTE IMMEDIATE v_sql USING v_owner, v_name, v_type;
        END LOOP;
        CLOSE c;
        COMMIT;
    end;
END;
"""

def get_db_connection(config, section):
    if oracledb is None:
        print(f"{Colors.FAIL}oracledb is not available. Install it to use ORACLE target.{Colors.ENDC}")
        sys.exit(1)
    if section not in config:
        print(f"{Colors.FAIL}Section [{section}] not found in config.{Colors.ENDC}")
        sys.exit(1)
    
    cfg = config[section]
    try:
        conn = oracledb.connect(
            user=cfg['user'],
            password=cfg['password'],
            dsn=cfg['dsn']
        )
        print(f"{Colors.OKGREEN}Connected to {section} ({cfg['dsn']}){Colors.ENDC}")
        return conn
    except Exception as e:
        print(f"{Colors.FAIL}Connection failed: {e}{Colors.ENDC}")
        sys.exit(1)

def get_obclient_config(config, section):
    if section not in config:
        print(f"{Colors.FAIL}Section [{section}] not found in config.{Colors.ENDC}")
        sys.exit(1)
    cfg = config[section]
    required = ["executable", "host", "port", "user_string", "password"]
    missing = [key for key in required if key not in cfg or not cfg.get(key, "").strip()]
    if missing:
        missing_str = ", ".join(missing)
        print(f"{Colors.FAIL}Missing obclient config fields in [{section}]: {missing_str}{Colors.ENDC}")
        sys.exit(1)
    return {key: cfg.get(key, "").strip() for key in required}

def get_obclient_timeout(config):
    if "SETTINGS" not in config:
        return None
    val = config["SETTINGS"].get("obclient_timeout", "").strip()
    if not val:
        return None
    try:
        return int(val)
    except ValueError:
        return None

def build_obclient_command(ob_cfg):
    return [
        ob_cfg["executable"],
        "-h", ob_cfg["host"],
        "-P", ob_cfg["port"],
        "-u", ob_cfg["user_string"],
        f"-p{ob_cfg['password']}",
        "--silent",
    ]

def run_obclient_sql(ob_cfg, sql_text, timeout):
    cmd = build_obclient_command(ob_cfg)
    return subprocess.run(
        cmd,
        input=sql_text,
        capture_output=True,
        text=True,
        check=False,
        timeout=timeout,
    )

def obclient_query_lines(ob_cfg, sql_text, timeout):
    try:
        result = run_obclient_sql(ob_cfg, sql_text, timeout)
    except subprocess.TimeoutExpired:
        return False, [], "TimeoutExpired"
    if result.returncode != 0:
        stderr = (result.stderr or "").strip()
        return False, [], stderr or "执行失败"
    lines = [line.strip() for line in (result.stdout or "").splitlines() if line.strip()]
    return True, lines, ""

def normalize_target_call(sql_command):
    cmd = (sql_command or "").strip()
    if not cmd:
        raise ValueError("Empty SQL command.")
    lower = cmd.lower()
    if lower.startswith("exec "):
        cmd = "CALL " + cmd[5:].strip()
    elif lower.startswith("call "):
        pass
    elif lower.startswith(("begin", "declare")):
        raise ValueError("obclient mode requires CALL/EXEC (PL/SQL blocks are not supported here).")
    elif lower.startswith(("select", "with")):
        pass
    else:
        cmd = "CALL " + cmd
    return cmd.rstrip(";")

def parse_runid_from_output(output):
    for line in (output or "").splitlines():
        if "RUNID=" in line:
            idx = line.find("RUNID=")
            value = line[idx + 6:].strip()
            digits = "".join(ch for ch in value if ch.isdigit())
            if digits:
                return int(digits)
    return None

def fetch_runid_obclient(ob_cfg, run_comment, timeout):
    comment_sql = run_comment.replace("'", "''")
    sql = (
        "SELECT runid FROM PLSQL_PROFILER_RUNS "
        f"WHERE run_comment = '{comment_sql}' ORDER BY runid DESC FETCH FIRST 1 ROWS ONLY;"
    )
    ok, lines, err = obclient_query_lines(ob_cfg, sql, timeout)
    if not ok:
        print(f"{Colors.FAIL}Failed to fetch RunID: {err}{Colors.ENDC}")
        return None
    for line in lines:
        parts = [p for p in line.replace("|", " ").split() if p]
        for part in parts:
            if part.isdigit():
                return int(part)
    return None

def init_helpers_obclient(ob_cfg, timeout):
    sql_text = f"{DDL_PACKAGE_SPEC}\n/\n{DDL_PACKAGE_BODY}\n/\n"
    print(f"{Colors.WARNING}obclient mode may not parse package DDL correctly. Trying anyway...{Colors.ENDC}")
    try:
        result = run_obclient_sql(ob_cfg, sql_text, timeout)
    except subprocess.TimeoutExpired:
        print(f"{Colors.FAIL}obclient init timeout.{Colors.ENDC}")
        return
    if result.returncode != 0:
        stderr = (result.stderr or "").strip()
        print(f"{Colors.FAIL}Failed to deploy helpers via obclient: {stderr}{Colors.ENDC}")
        print(f"{Colors.WARNING}You can run the DDL manually from guide.txt if needed.{Colors.ENDC}")
        return
    print(f"{Colors.OKGREEN}Helpers deployed successfully (obclient).{Colors.ENDC}")

def init_helpers(conn):
    cursor = conn.cursor()
    print(f"{Colors.OKBLUE}Deploying helper package split_dba_source...{Colors.ENDC}")
    try:
        cursor.execute(DDL_PACKAGE_SPEC)
        print("Package Spec created.")
        cursor.execute(DDL_PACKAGE_BODY)
        print("Package Body created.")
        print(f"{Colors.OKGREEN}Helpers deployed successfully.{Colors.ENDC}")
    except Exception as e:
        print(f"{Colors.FAIL}Failed to deploy helpers: {e}{Colors.ENDC}")
    finally:
        cursor.close()

def run_profiling(conn, sql_command, comment=None):
    cursor = conn.cursor()
    run_comment = comment or f"run_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    
    print(f"{Colors.OKBLUE}Starting profiler (Comment: {run_comment})...{Colors.ENDC}")
    try:
        # Start Profiler
        cursor.callproc("DBMS_PROFILER.START_PROFILER", [run_comment])
        
        # Execute the target SQL
        print(f"Executing: {Colors.BOLD}{sql_command}{Colors.ENDC}")
        start_time = time.time()
        
        # Determine if it's a PL/SQL block or a simple statement
        if sql_command.strip().lower().startswith("exec "):
             # Convert 'exec proc' to 'begin proc; end;'
             plsql = f"BEGIN {sql_command.strip()[5:]}; END;"
             cursor.execute(plsql)
        elif not sql_command.strip().lower().startswith("begin"):
             # Attempt to wrap in block if looks like a call, or just execute
             try:
                 cursor.execute(sql_command)
             except:
                 cursor.execute(f"BEGIN {sql_command}; END;")
        else:
             cursor.execute(sql_command)
             
        elapsed = time.time() - start_time
        print(f"{Colors.OKGREEN}Execution finished in {elapsed:.4f}s{Colors.ENDC}")
        
        # Stop Profiler
        cursor.callproc("DBMS_PROFILER.STOP_PROFILER")
        
        # Get RunID
        cursor.execute("SELECT runid FROM PLSQL_PROFILER_RUNS WHERE run_comment = :1", [run_comment])
        row = cursor.fetchone()
        if row:
            runid = row[0]
            print(f"{Colors.OKCYAN}Profiler RunID: {runid}{Colors.ENDC}")
            return runid
        else:
            print(f"{Colors.FAIL}Could not retrieve RunID.{Colors.ENDC}")
            return None
            
    except Exception as e:
        print(f"{Colors.FAIL}Profiling failed: {e}{Colors.ENDC}")
        # Try to stop profiler just in case
        try:
            cursor.callproc("DBMS_PROFILER.STOP_PROFILER")
        except:
            pass
        return None
    finally:
        cursor.close()

def print_report(conn, runid):
    cursor = conn.cursor()
    print(f"\n{Colors.HEADER}--- Profiling Report (Top 20 by Time) ---")
    
    sql = """
    select 
      a.unit_name,
      b.line#,
      b.total_occur, 
      b.total_time/1000000 as total_time_ms, 
      round(b.total_time/1000000000, 2) as total_time_s,
      -- Extract source snippet if possible (simplified here, better to use the helper table for full source)
      (SELECT DBMS_LOB.SUBSTR(TO_LOB(src.text), 50, 1) FROM ALL_SOURCE src 
       WHERE src.name = a.unit_name AND src.type = a.unit_type AND src.line = b.line# AND ROWNUM=1) as source_code
    from 
      PLSQL_PROFILER_UNITS a, 
      plsql_profiler_data b
    where 
      a.runid = b.runid 
      and a.unit_number = b.unit_number 
      and a.runid = :1
    order by 
      total_time_ms desc 
    fetch first 20 rows only
    """
    
    try:
        cursor.execute(sql, [runid])
        rows = cursor.fetchall()
        
        print(f"{'UNIT_NAME':<30} | {'LINE':<6} | {'OCCUR':<8} | {'TIME(ms)':<10} | {'SOURCE (Approx)'}")
        print("-" * 100)
        for row in rows:
            unit, line, occur, time_ms, time_s, source = row
            source = (source or "").strip().replace('\n', ' ')
            print(f"{unit:<30} | {line:<6} | {occur:<8} | {time_ms:<10.2f} | {source[:40]}")
            
    except Exception as e:
        print(f"{Colors.FAIL}Error generating report: {e}{Colors.ENDC}")
    finally:
        cursor.close()

def run_profiling_obclient(ob_cfg, sql_command, comment=None, timeout=None):
    run_comment = comment or f"run_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    print(f"{Colors.OKBLUE}Starting profiler (Comment: {run_comment})...{Colors.ENDC}")
    try:
        call_stmt = normalize_target_call(sql_command)
    except ValueError as exc:
        print(f"{Colors.FAIL}{exc}{Colors.ENDC}")
        return None
    comment_sql = run_comment.replace("'", "''")
    sql_text = (
        f"CALL DBMS_PROFILER.START_PROFILER('{comment_sql}');\n"
        f"{call_stmt};\n"
        "CALL DBMS_PROFILER.STOP_PROFILER();\n"
        f"SELECT 'RUNID=' || runid FROM PLSQL_PROFILER_RUNS "
        f"WHERE run_comment = '{comment_sql}' ORDER BY runid DESC FETCH FIRST 1 ROWS ONLY;\n"
    )
    print(f"Executing via obclient: {Colors.BOLD}{call_stmt}{Colors.ENDC}")
    start_time = time.time()
    try:
        result = run_obclient_sql(ob_cfg, sql_text, timeout)
    except subprocess.TimeoutExpired:
        print(f"{Colors.FAIL}Profiling failed: obclient timeout.{Colors.ENDC}")
        return None
    elapsed = time.time() - start_time
    if result.returncode != 0:
        stderr = (result.stderr or "").strip()
        print(f"{Colors.FAIL}Profiling failed: {stderr}{Colors.ENDC}")
        return None
    print(f"{Colors.OKGREEN}Execution finished in {elapsed:.4f}s{Colors.ENDC}")
    runid = parse_runid_from_output(result.stdout)
    if runid is None:
        runid = fetch_runid_obclient(ob_cfg, run_comment, timeout)
    if runid:
        print(f"{Colors.OKCYAN}Profiler RunID: {runid}{Colors.ENDC}")
        return runid
    print(f"{Colors.FAIL}Could not retrieve RunID.{Colors.ENDC}")
    return None

def print_report_obclient(ob_cfg, runid, timeout=None):
    print(f"\n{Colors.HEADER}--- Profiling Report (Top 20 by Time) ---")
    sql = f"""
    select 
      a.unit_name || '|' || b.line# || '|' || b.total_occur || '|' ||
      to_char(b.total_time/1000000, 'FM9999999990.00') as row_text
    from 
      PLSQL_PROFILER_UNITS a, 
      plsql_profiler_data b
    where 
      a.runid = b.runid 
      and a.unit_number = b.unit_number 
      and a.runid = {int(runid)}
    order by 
      b.total_time desc 
    fetch first 20 rows only;
    """
    try:
        result = run_obclient_sql(ob_cfg, sql, timeout)
    except subprocess.TimeoutExpired:
        print(f"{Colors.FAIL}Report query timeout.{Colors.ENDC}")
        return
    if result.returncode != 0:
        stderr = (result.stderr or "").strip()
        print(f"{Colors.FAIL}Error generating report: {stderr}{Colors.ENDC}")
        return
    raw_lines = [line.strip() for line in (result.stdout or "").splitlines() if line.strip()]
    data_lines = [line for line in raw_lines if "|" in line]
    if not data_lines:
        print(f"{Colors.WARNING}No parsable rows found, raw output:{Colors.ENDC}")
        for line in raw_lines:
            print(line)
        return
    print(f"{'UNIT_NAME':<30} | {'LINE':<6} | {'OCCUR':<8} | {'TIME(ms)':<10}")
    print("-" * 70)
    for line in data_lines:
        parts = line.split("|", 3)
        if len(parts) < 4:
            continue
        unit, line_no, occur, time_ms = parts
        try:
            time_val = float(time_ms)
        except ValueError:
            time_val = 0.0
        print(f"{unit:<30} | {line_no:<6} | {occur:<8} | {time_val:<10.2f}")

def main():
    parser = argparse.ArgumentParser(description="OceanBase/Oracle Profiler Tool")
    parser.add_argument('--target', choices=['ORACLE', 'OCEANBASE'], default='OCEANBASE', help="Target database section in config.ini")
    parser.add_argument('--init', action='store_true', help="Initialize helper packages in DB")
    parser.add_argument('--run', help="SQL command/Procedure to profile (e.g. 'exec my_proc')")
    parser.add_argument('--report', type=int, help="Generate report for specific RunID")
    
    args = parser.parse_args()
    
    config = configparser.ConfigParser()
    config.read('config.ini')
    
    if not args.init and not args.run and not args.report:
        parser.print_help()
        return

    if args.target == "OCEANBASE":
        ob_cfg = get_obclient_config(config, args.target)
        ob_timeout = get_obclient_timeout(config)
        if args.init:
            init_helpers_obclient(ob_cfg, ob_timeout)
        if args.run:
            runid = run_profiling_obclient(ob_cfg, args.run, timeout=ob_timeout)
            if runid:
                print_report_obclient(ob_cfg, runid, timeout=ob_timeout)
        if args.report:
            print_report_obclient(ob_cfg, args.report, timeout=ob_timeout)
        return

    conn = get_db_connection(config, args.target)
    if args.init:
        init_helpers(conn)
    if args.run:
        runid = run_profiling(conn, args.run)
        if runid:
            print_report(conn, runid)
    if args.report:
        print_report(conn, args.report)
    conn.close()

if __name__ == "__main__":
    main()
