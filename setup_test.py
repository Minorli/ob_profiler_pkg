import configparser
import oracledb
import sys
# Import connection logic from our tool to reuse config parsing
from profiler_tool import get_db_connection

DDL_SPEC = """
CREATE OR REPLACE PACKAGE TEST_PROFILER_PKG AS
    PROCEDURE run_workload;
    PROCEDURE burn_cpu;
    PROCEDURE do_sleep;
END;
"""

DDL_BODY = """
CREATE OR REPLACE PACKAGE BODY TEST_PROFILER_PKG AS
    
    PROCEDURE burn_cpu IS
        v_temp NUMBER := 0;
    BEGIN
        -- Simple CPU loop
        FOR i IN 1..500000 LOOP
            v_temp := SQRT(i);
        END LOOP;
    END;

    PROCEDURE do_sleep IS
    BEGIN
        -- Attempt to sleep for 0.5 seconds to show wait time
        -- Note: DBMS_LOCK might need special grants, so we wrap in block
        BEGIN
             -- OceanBase Oracle tenant usually supports this
            DBMS_LOCK.SLEEP(0.5);
        EXCEPTION WHEN OTHERS THEN
            -- If sleep fails (e.g. privs), just burn more CPU
            burn_cpu;
        END;
    END;

    PROCEDURE run_workload IS
    BEGIN
        -- 1. Burn some CPU
        burn_cpu;
        -- 2. Sleep
        do_sleep;
        -- 3. Burn more CPU
        burn_cpu;
    END;

END;
"""

def setup():
    config = configparser.ConfigParser()
    config.read('config.ini')
    
    print("Connecting to OCEANBASE to deploy test package...")
    try:
        conn = get_db_connection(config, 'OCEANBASE')
    except Exception as e:
        print(f"Connection failed: {e}")
        sys.exit(1)

    cursor = conn.cursor()
    
    try:
        print("Creating Test Package Spec...")
        cursor.execute(DDL_SPEC)
        
        print("Creating Test Package Body...")
        cursor.execute(DDL_BODY)
        
        print("Test Package TEST_PROFILER_PKG Created Successfully.")
    except Exception as e:
        print(f"Error creating package: {e}")
    finally:
        cursor.close()
        conn.close()

if __name__ == "__main__":
    setup()
