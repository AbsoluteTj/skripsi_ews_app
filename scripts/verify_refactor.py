import os
import sys
from sqlalchemy import text

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from config.database import engine
from services.report_service import hitung_deviasi_holistik_9_mapel
from services.ews_engine import build_student_27_vector, predict_anomaly_score

with engine.connect() as conn:
    # 1. Check SISWA table columns
    cols = [c[0] for c in conn.execute(text("DESCRIBE SISWA")).fetchall()]
    assert "kode_siswa" in cols, "kode_siswa missing in SISWA"
    assert "nis" not in cols, "nis still in SISWA"
    assert "nisn" not in cols, "nisn still in SISWA"
    assert "jenis_kelamin" not in cols, "jenis_kelamin still in SISWA"
    print("[PASS] 1. Kolom SISWA: kode_siswa terpasang, nis/nisn/kelamin terhapus.")

    # 2. Check standard Kelas X
    kelass = conn.execute(text("SELECT nama_kelas, tingkat FROM KELAS")).fetchall()
    kelas_names = [k[0] for k in kelass]
    assert any("X Animasi" in k for k in kelas_names), "X Animasi missing"
    assert all(k[1] == "X" for k in kelass), "Tingkat bukan X"
    print(f"[PASS] 2. Format Kelas X baku: {kelas_names}")

    # 3. Check UC06 global classes query
    all_k = conn.execute(text("SELECT id_kelas, nama_kelas, tingkat FROM KELAS ORDER BY tingkat, nama_kelas")).fetchall()
    assert len(all_k) >= 4, f"Expected at least 4 classes, got {len(all_k)}"
    print(f"[PASS] 3. UC06 Dropdown seluruh kelas global aktif: {[k[1] for k in all_k]}")

    # 4. Check Wali account link
    wali_user = conn.execute(text("SELECT id_user FROM USERS WHERE username = 'wali'")).fetchone()
    assert wali_user, "User 'wali' missing"
    active_child = conn.execute(
        text("SELECT id_siswa, kode_siswa, nama_siswa FROM SISWA WHERE id_user_wali = :uid"),
        {"uid": wali_user[0]},
    ).fetchone()
    assert active_child, "Akun wali murid belum terikat pada siswa manapun"
    print(f"[PASS] 4. Kunci Akun Wali Murid: terhubung 1 anak ({active_child.kode_siswa} - {active_child.nama_siswa})")

    # 5. Check holistic 9 mapel deviations
    holistik = hitung_deviasi_holistik_9_mapel(active_child.id_siswa)
    assert len(holistik) == 9, f"Expected 9 mapel, got {len(holistik)}"
    print("[PASS] 5. Matriks Deviasi Holistik 9 Mapel berhasil dihitung:")
    for h in holistik:
        print(f"   - {h['kode_mapel']:<5} | dK: {h['Deviasi ΔK']:<6} | dP: {h['Deviasi ΔP']:<6} | dA: {h['Deviasi ΔA']:<6} | Status: {h['Status Mapel']}")

    # 6. Check 27-dim vector & prediction
    v27 = build_student_27_vector(active_child.id_siswa)
    assert len(v27) == 27, f"Expected 27 features, got {len(v27)}"
    score, status = predict_anomaly_score(v27)
    print(f"[PASS] 6. Vektor 27-Dimensi & Inferensi Isolation Forest: Score={score:.4f}, Status={status}")

    # 7. Check specific teachers per mapel in PENGAJARAN
    p_teachers = conn.execute(
        text("SELECT m.kode_mapel, u.nama_lengkap FROM PENGAJARAN p JOIN MATA_PELAJARAN m ON p.id_mapel = m.id_mapel JOIN USERS u ON p.id_guru = u.id_user ORDER BY m.kode_mapel")
    ).fetchall()
    assert len(p_teachers) >= 9, f"Expected at least 9 pengajaran, got {len(p_teachers)}"
    print("[PASS] 7. Guru Pengampu Spesifik per Mapel:")
    for pt in p_teachers:
        print(f"   - {pt[0]}: {pt[1]}")

print("\nSELURUH VALIDASI UNIT SMOKE TEST BERHASIL LULUS 100%!")
