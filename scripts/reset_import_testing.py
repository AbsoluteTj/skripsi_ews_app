"""Reset data siswa/EWS lalu impor hanya dataset data/testing - *.csv."""
from pathlib import Path
import sys
import uuid
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from sqlalchemy import text
from config.database import engine

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
CODES = ("BIND", "BING", "MAT", "PA", "PES", "PKN", "PM1", "PM2", "PM3")
MAPEL = {
    "PA": ("Pendidikan Agama dan Budi Pekerti", "Muatan Nasional"),
    "PKN": ("Pendidikan Pancasila dan Kewarganegaraan", "Muatan Nasional"),
    "BIND": ("Bahasa Indonesia", "Muatan Nasional"),
    "BING": ("Bahasa Inggris", "Muatan Nasional"),
    "MAT": ("Matematika", "Muatan Nasional"),
    "PES": ("Pendidikan Jasmani Olahraga dan Kesehatan", "Muatan Kewilayahan"),
    "PM1": ("Desain Grafis Percetakan", "Peminatan Kejuruan"),
    "PM2": ("Animasi 2D dan 3D", "Peminatan Kejuruan"),
    "PM3": ("Produk Kreatif dan Kewirausahaan", "Peminatan Kejuruan"),
}

def load_testing():
    result = {}
    for code in CODES:
        path = DATA / f"testing - {code}.csv"
        if not path.is_file():
            raise FileNotFoundError(path)
        df = pd.read_csv(path, header=[0, 1])
        if len(df) != 64 or df.iloc[:, 1].isna().any():
            raise ValueError(f"Format/jumlah baris tidak valid: {path}")
        result[code] = (df, df.iloc[:, 1].astype(str).str.strip().str.upper())
    names = result[CODES[0]][1].tolist()
    if any(data[1].tolist() != names for data in result.values()):
        raise ValueError("Urutan/nama siswa antar CSV testing tidak sama")
    return result

def main():
    datasets = load_testing()
    names = datasets[CODES[0]][1].tolist()
    with engine.begin() as conn:
        # Hapus transaksi, relasi, hasil EWS, lalu siswa; master tetap.
        for table in ("DETAIL_EWS", "LOG_EWS", "NILAI_HARIAN", "NILAI_AFEKTIF_SUMATIF", "SISWA_KELAS", "SISWA"):
            conn.execute(text(f"DELETE FROM {table}"))
        kelas = conn.execute(text("SELECT id_kelas FROM KELAS WHERE nama_kelas IN ('X Animasi', 'DKV A') ORDER BY nama_kelas LIMIT 1")).scalar_one_or_none()
        if not kelas:
            raise RuntimeError("Master kelas target ('X Animasi' atau 'DKV A') tidak ditemukan")
        wali = conn.execute(text("SELECT id_user FROM USERS WHERE username='wali' LIMIT 1")).scalar_one_or_none()
        pengajaran = {}
        for code in CODES:
            mapel = conn.execute(text("SELECT id_mapel FROM MATA_PELAJARAN WHERE kode_mapel=:k"), {"k": f"MAPEL_{code}"}).scalar_one_or_none()
            if not mapel:
                raise RuntimeError(f"Master mapel MAPEL_{code} tidak ditemukan")
            pid = conn.execute(text("SELECT id_pengajaran FROM PENGAJARAN WHERE id_mapel=:m AND id_kelas=:k LIMIT 1"), {"m": mapel, "k": kelas}).scalar_one_or_none()
            if not pid:
                guru = conn.execute(text("SELECT id_user FROM USERS WHERE username='guru' LIMIT 1")).scalar_one()
                pid = str(uuid.uuid4())
                conn.execute(text("INSERT INTO PENGAJARAN (id_pengajaran,id_guru,id_mapel,id_kelas,tahun_ajaran) VALUES (:id,:g,:m,:k,'2023/2024')"), {"id": pid, "g": guru, "m": mapel, "k": kelas})
            pengajaran[code] = pid
        student_ids = {}
        for i, name in enumerate(names, 1):
            sid = str(uuid.uuid4())
            student_ids[name] = sid
            conn.execute(text("INSERT INTO SISWA (id_siswa,kode_siswa,nama_siswa,id_user_wali) VALUES (:id,:kode,:nama,:wali)"), {"id": sid, "kode": f"SISWA_{i:03d}", "nama": name, "wali": wali if i == 1 else None})
            conn.execute(text("INSERT INTO SISWA_KELAS (id_siswa_kelas,id_siswa,id_kelas,tahun_ajaran,status) VALUES (:id,:s,:k,'2023/2024','Aktif')"), {"id": str(uuid.uuid4()), "s": sid, "k": kelas})
        daily = []
        affective = []
        for code, (df, names_series) in datasets.items():
            for row, name in enumerate(names_series):
                sid, pid = student_ids[name], pengajaran[code]
                for meet in range(1, 9):
                    daily.append({"id": str(uuid.uuid4()), "s": sid, "p": pid, "meet": meet, "k": float(df.iloc[row, 2 + meet - 1]), "pr": float(df.iloc[row, 10 + meet - 1])})
                for j, ev in enumerate(("Baseline", "UTS", "UAS")):
                    affective.append({"id": str(uuid.uuid4()), "s": sid, "p": pid, "ev": ev, "v": float(df.iloc[row, 18 + j])})
        conn.execute(text("INSERT INTO NILAI_HARIAN (id_nilai,id_siswa,id_pengajaran,pertemuan_ke,nilai_pengetahuan,nilai_keterampilan,tanggal_input) VALUES (:id,:s,:p,:meet,:k,:pr,'2023-11-01')"), daily)
        conn.execute(text("INSERT INTO NILAI_AFEKTIF_SUMATIF (id_afektif,id_siswa,id_pengajaran,jenis_evaluasi,nilai_sikap,tanggal_input) VALUES (:id,:s,:p,:ev,:v,'2023-11-01')"), affective)
        checks = {t: conn.execute(text(f"SELECT COUNT(*) FROM {t}" )).scalar() for t in ("SISWA", "SISWA_KELAS", "NILAI_HARIAN", "NILAI_AFEKTIF_SUMATIF")}
        expected = {"SISWA": len(names), "SISWA_KELAS": len(names), "NILAI_HARIAN": len(names) * 9 * 8, "NILAI_AFEKTIF_SUMATIF": len(names) * 9 * 3}
        if checks != expected:
            raise RuntimeError(f"Validasi gagal: {checks}; expected={expected}")
        print(f"Import sukses: {checks}; sumber hanya 9 file testing, {len(names)} siswa.")

if __name__ == "__main__":
    main()
__all__ = ["main"]
# ponytail: skrip sengaja hanya mendukung testing 9-mapel; tambah kode setelah format CSV tervalidasi.
# self-check: python scripts/reset_import_testing.py
