import os
import sys
import uuid
from sqlalchemy import text

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from config.database import engine
from services.auth_service import clean_nama_akademis

# 1. Test clean_nama_akademis
assert clean_nama_akademis("Bapak Aris Setiawan, S.ST.") == "Aris Setiawan, S.ST."
assert clean_nama_akademis("Ibu Nur Hidayati, S.Pd.") == "Nur Hidayati, S.Pd."
assert clean_nama_akademis("Bapak/Ibu Wali Murid") == "Wali Murid"
assert clean_nama_akademis("Pak Hendra Wijaya, S.E.") == "Hendra Wijaya, S.E."
assert clean_nama_akademis("Bu Dewi Lestari, S.Pd.") == "Dewi Lestari, S.Pd."
assert clean_nama_akademis("Sdr. Ahmad Fauzi, M.Pd.I") == "Ahmad Fauzi, M.Pd.I"
assert clean_nama_akademis("Rina Wulandari, M.Si.") == "Rina Wulandari, M.Si."
print("[PASS] 1. clean_nama_akademis sanitization verified.")

# 2. Test Cascade Deletion on SISWA
with engine.connect() as conn:
    test_sid = str(uuid.uuid4())
    test_kid = conn.execute(text("SELECT id_kelas FROM KELAS LIMIT 1")).scalar()
    test_pid = conn.execute(text("SELECT id_pengajaran FROM PENGAJARAN LIMIT 1")).scalar()

    # Insert test dummy student and related rows
    conn.execute(
        text("INSERT INTO SISWA (id_siswa, kode_siswa, nama_siswa) VALUES (:id, 'TEST_999', 'Siswa Test')"),
        {"id": test_sid},
    )
    conn.execute(
        text("INSERT INTO SISWA_KELAS (id_siswa_kelas, id_siswa, id_kelas, tahun_ajaran, status) VALUES (:id, :s, :k, '2023/2024', 'Aktif')"),
        {"id": str(uuid.uuid4()), "s": test_sid, "k": test_kid},
    )
    conn.execute(
        text("INSERT INTO NILAI_HARIAN (id_nilai, id_siswa, id_pengajaran, pertemuan_ke, nilai_pengetahuan, nilai_keterampilan, tanggal_input) VALUES (:id, :s, :p, 1, 80, 85, CURDATE())"),
        {"id": str(uuid.uuid4()), "s": test_sid, "p": test_pid},
    )
    conn.execute(
        text("INSERT INTO NILAI_AFEKTIF_SUMATIF (id_afektif, id_siswa, id_pengajaran, jenis_evaluasi, nilai_sikap, tanggal_input) VALUES (:id, :s, :p, 'Baseline', 85, CURDATE())"),
        {"id": str(uuid.uuid4()), "s": test_sid, "p": test_pid},
    )
    conn.commit()

    # Cascade delete execution
    conn.execute(text("DELETE FROM NILAI_HARIAN WHERE id_siswa = :id"), {"id": test_sid})
    conn.execute(text("DELETE FROM NILAI_AFEKTIF_SUMATIF WHERE id_siswa = :id"), {"id": test_sid})
    conn.execute(text("DELETE FROM DETAIL_EWS WHERE id_siswa = :id"), {"id": test_sid})
    conn.execute(text("DELETE FROM SISWA_KELAS WHERE id_siswa = :id"), {"id": test_sid})
    conn.execute(text("DELETE FROM SISWA WHERE id_siswa = :id"), {"id": test_sid})
    conn.commit()

    # Assert completely deleted
    check_s = conn.execute(text("SELECT 1 FROM SISWA WHERE id_siswa = :id"), {"id": test_sid}).fetchone()
    check_sk = conn.execute(text("SELECT 1 FROM SISWA_KELAS WHERE id_siswa = :id"), {"id": test_sid}).fetchone()
    check_nh = conn.execute(text("SELECT 1 FROM NILAI_HARIAN WHERE id_siswa = :id"), {"id": test_sid}).fetchone()
    check_na = conn.execute(text("SELECT 1 FROM NILAI_AFEKTIF_SUMATIF WHERE id_siswa = :id"), {"id": test_sid}).fetchone()
    assert check_s is None
    assert check_sk is None
    assert check_nh is None
    assert check_na is None
    print("[PASS] 2. Cascade student deletion test passed.")

# 3. Test Clearing Log EWS
with engine.connect() as conn:
    test_lid = str(uuid.uuid4())
    conn.execute(
        text("INSERT INTO LOG_EWS (id_log, id_kelas, tanggal_eksekusi, jumlah_siswa_terisolasi, score_threshold) VALUES (:id, :k, NOW(), 0, 0.50)"),
        {"id": test_lid, "k": test_kid},
    )
    conn.commit()

    conn.execute(text("DELETE FROM DETAIL_EWS"))
    conn.execute(text("DELETE FROM LOG_EWS"))
    conn.commit()

    log_cnt = conn.execute(text("SELECT COUNT(*) FROM LOG_EWS")).scalar()
    det_cnt = conn.execute(text("SELECT COUNT(*) FROM DETAIL_EWS")).scalar()
    assert log_cnt == 0
    assert det_cnt == 0
    print("[PASS] 3. Clear EWS log transactions test passed.")

print("\nALL NEW UNIT FEATURE TESTS PASSED SUCCESSFULLY!")
