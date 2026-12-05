"""
{
    script : run_full_pipeline.py
    desc   : Kich ban tu dong hoa tong luc 1 cham: Tien xu ly 3 Datasets -> Train ML -> Save Artifacts -> Seed DB -> Test Suite.
    run    : python scripts/run_full_pipeline.py
}
"""

import io
import sys
import time
import subprocess
from pathlib import Path
from typing import Any

# Thiet lap ma hoa an toan cho Windows Console
if isinstance(sys.stdout, io.TextIOWrapper):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

# Thiet lap thu muc goc vao sys.path
root_dir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(root_dir))

from backend.scripts.seed_and_train import seed_database  # noqa: E402
from scripts.train_xgboost_real import train_and_save as train_online_hybrid_artifacts  # noqa: E402

def print_step(title: str, step_num: int):
    print("\n" + "=" * 80)
    print(f" [BUOC {step_num}] {title.upper()}")
    print("=" * 80)

def run_data_processing():
    """
    {
        func   : run_data_processing
        desc   : Chay tuan tu cac script tien xu ly cho 3 bo du lieu (ULB, IEEE-CIS, PaySim)
        input  : None
        output : None
        loop   : 1 loop — duyet qua danh sach script tien xu ly
    }
    """
    print_step("Tien xu ly & Chuan hoa 3 Bo Du Lieu (3.6 Trieu ban ghi)", 1)
    
    scripts = [
        ("02a_process_ubl_creditcard.py", "Xu ly du lieu ULB CreditCard (284K rows)"),
        ("02b_merge_ieee_cis.py", "Merge va phan tach IEEE-CIS (590K rows)"),
        ("02c_process_paysim.py", "Loc va trich xuat PaySim Streaming (2.77M rows)"),
        ("03_feature_engineering.py", "Trich xuat dac trung da chieu IEEE-CIS"),
    ]

    # { loop-1: chay tung script tien xu ly }
    for script_name, desc in scripts:
        script_path = root_dir / "scripts" / script_name
        print(f" -> Dang chay {script_name}: {desc}...")
        res = subprocess.run([sys.executable, str(script_path)], cwd=str(root_dir), capture_output=True, text=True)
        if res.returncode != 0:
            print(f"    [CANH BAO] {script_name} tra ve: {res.stderr[:120]}")
        else:
            print(f"    [OK] Hoan tat {script_name}")

def train_and_export_models() -> dict[str, Any]:
    """
    {
        func   : train_and_export_models
        desc   : Huan luyen XGBoost + Isolation Forest tren dung 8 dac trung online tu IEEE-CIS that
        input  : None
        output : dict — ket qua danh gia metric tren tap Test doc lap
        loop   : 0 loops
    }
    """
    print_step("Huan luyen Mo hinh ML 8 Dac Trung & Xuat Artifacts (.joblib)", 2)
    metadata = train_online_hybrid_artifacts()
    print(
        f"    [METRICS] PR-AUC: {metadata['pr_auc']} | Brier Score: {metadata['brier_score']} "
        f"| Optimal Threshold: {metadata['optimal_threshold']}"
    )
    return metadata

def run_database_seed():
    """
    {
        func   : run_database_seed
        desc   : Khoi tao va nap du lieu sach vao CSDL Postgres / SQLite
        input  : None
        output : None
        loop   : 0 loops
    }
    """
    print_step("Khoi Tao CSDL & Dang Ky Model Registry", 3)
    seed_database()
    print("    [OK] CSDL da san sang voi tai khoan Analyst, Manager, ML Engineer va 15 Fraud Cases.")

def run_quality_gates():
    """
    {
        func   : run_quality_gates
        desc   : Kiem tra tieu chuan do dai ma nguon (<300 dong) va chay PyTest test suite
        input  : None
        output : bool
        loop   : 0 loops
    }
    """
    print_step("Kiem Dinh Tieu Chuan Ma Nguon & Toan Bo 105 Test Cases", 4)
    res_code = subprocess.run([sys.executable, "scripts/check_code_standards.py"], cwd=str(root_dir), capture_output=True, text=True)
    print(" -> Code Standards:", res_code.stdout.strip())

    print(" -> Dang chay PyTest suite (105 tests)...")
    res_test = subprocess.run([sys.executable, "-m", "pytest", "tests/", "-q"], cwd=str(root_dir), capture_output=True, text=True)
    print(" -> Test Suite Result:", res_test.stdout.strip() or res_test.stderr.strip())
    return res_test.returncode == 0

def main():
    start_time = time.time()
    print("\n" + "#" * 80)
    print("  KICH BAN TU DONG HOA HOAN THIEN DU AN FRAUD DETECTION PLATFORM")
    print("#" * 80)

    run_data_processing()
    train_and_export_models()
    run_database_seed()
    success = run_quality_gates()

    duration = round(time.time() - start_time, 2)
    print("\n" + "#" * 80)
    print(f"  HOAN THANH TONG LUC TOAN TRINH TRONG {duration} GIAY!")
    print(f"  - Trang thai kiem dinh: {'100% THANH CONG (GREEN)' if success else 'CAN KIEM TRA'}")
    print("  - Backend FastAPI: http://localhost:8000 (Swagger: /docs)")
    print("  - Frontend Next.js 16: http://localhost:3000")
    print("  - Kich hoat Kafka Stream: python scripts/04_kafka_paysim_producer.py --speed 1.0")
    print("#" * 80 + "\n")

if __name__ == "__main__":
    main()
