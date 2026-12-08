import glob
import json
import os
import re
import sys
import uuid
import joblib
import pandas as pd
from sklearn.ensemble import IsolationForest
from sqlalchemy import text

# ponytail: root dir append manual untuk eksekusi CLI mandiri
ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from config.database import engine
from scripts.init_db import hash_password

MAPEL_META = {
    "PA": ("Pendidikan Agama dan Budi Pekerti", "Muatan Nasional"),
    "PKN": ("Pendidikan Pancasila dan Kewarganegaraan", "Muatan Nasional"),
    "PPKN": ("Pendidikan Pancasila dan Kewarganegaraan", "Muatan Nasional"),
    "BIND": ("Bahasa Indonesia", "Muatan Nasional"),
    "BIN": ("Bahasa Indonesia", "Muatan Nasional"),
    "BING": ("Bahasa Inggris", "Muatan Nasional"),
    "MAT": ("Matematika", "Muatan Nasional"),
    "PES": ("Pendidikan Jasmani Olahraga dan Kesehatan", "Muatan Kewilayahan"),
    "ASW": ("Ke-Aswajaan", "Muatan Lokal"),
    "PM1": ("Desain Grafis Percetakan", "Peminatan Kejuruan"),
    "PM2": ("Animasi 2D dan 3D", "Peminatan Kejuruan"),
    "PM3": ("Produk Kreatif dan Kewirausahaan", "Peminatan Kejuruan"),
}


def parse_and_align_csvs(data_dir, prefix="training"):
    files = sorted(glob.glob(os.path.join(data_dir, f"{prefix}*.csv")))
    if not files:
        raise FileNotFoundError(f"Tidak ada file {prefix} CSV di {data_dir}")

    mapel_data = {}
    combined_df = None

    for f in files:
        code = re.sub(rf"{prefix}\s*-\s*|\.csv", "", os.path.basename(f), flags=re.I).strip()
        df = pd.read_csv(f, header=[0, 1])
        nama_series = df.iloc[:, 1].astype(str).str.strip().str.upper()

        k_df = df.iloc[:, 2:10].apply(pd.to_numeric, errors="coerce")
        p_df = df.iloc[:, 10:18].apply(pd.to_numeric, errors="coerce")
        a_df = df.iloc[:, 18:21].apply(pd.to_numeric, errors="coerce")

        k_mean = k_df.mean(axis=1)
        p_mean = p_df.mean(axis=1)
        a_last = a_df.ffill(axis=1).iloc[:, -1]

        summary_df = pd.DataFrame({
            "NAMA": nama_series,
            f"K_{code}": k_mean,
            f"P_{code}": p_mean,
            f"A_{code}": a_last,
        })

        if combined_df is None:
            combined_df = summary_df
        else:
            combined_df = pd.merge(combined_df, summary_df, on="NAMA", how="outer")

        mapel_data[code] = {
            "df": df,
            "nama": nama_series,
            "k_df": k_df,
            "p_df": p_df,
            "a_df": a_df,
        }

    feat_cols = [c for c in combined_df.columns if c != "NAMA"]
    combined_df[feat_cols] = combined_df[feat_cols].fillna(combined_df[feat_cols].mean())
    return combined_df, mapel_data


def train_and_save_artifacts(combined_df, mapel_data, models_dir):
    os.makedirs(models_dir, exist_ok=True)
    X = combined_df.drop(columns=["NAMA"])

    model = IsolationForest(n_estimators=100, contamination=0.1, random_state=42)
    model.fit(X)

    model_path = os.path.join(models_dir, "model_iforest.joblib")
    joblib.dump(model, model_path)

    baseline = {}
    for code, m in mapel_data.items():
        baseline[code] = {
            "mean_kognitif": round(float(m["k_df"].values.mean()), 2),
            "mean_psikomotorik": round(float(m["p_df"].values.mean()), 2),
            "mean_afektif": round(float(m["a_df"].values.mean()), 2),
        }

    baseline_path = os.path.join(models_dir, "baseline_kelas.json")
    with open(baseline_path, "w", encoding="utf-8") as fp:
        json.dump(baseline, fp, indent=2)

    return model, baseline


def ingest_to_database(testing_df, testing_mapel_data):
    with engine.connect() as conn:
        try:
            print("Membersihkan data transaksi nilai harian, afektif, dan log EWS lama...")
            conn.execute(text("DELETE FROM DETAIL_EWS"))
            conn.execute(text("DELETE FROM LOG_EWS"))
            conn.execute(text("DELETE FROM NILAI_HARIAN"))
            conn.execute(text("DELETE FROM NILAI_AFEKTIF_SUMATIF"))
            conn.commit()

            wali_row = conn.execute(text("SELECT id_user FROM USERS WHERE username = 'wali'")).fetchone()
            wali_id = wali_row[0] if wali_row else None

            guru_row = conn.execute(text("SELECT id_user FROM USERS WHERE username = 'guru'")).fetchone()
            default_guru_id = guru_row[0] if guru_row else None

            kelas_row = conn.execute(text("SELECT id_kelas FROM KELAS WHERE nama_kelas = 'X Animasi'")).fetchone()
            if kelas_row:
                kelas_id = kelas_row[0]
            else:
                kelas_id = str(uuid.uuid4())
                conn.execute(
                    text("INSERT INTO KELAS (id_kelas, nama_kelas, tingkat, tahun_ajaran, id_wali_kelas) VALUES (:id, 'X Animasi', 'X', '2023/2024', :w)"),
                    {"id": kelas_id, "w": default_guru_id},
                )

            teacher_user_map = {
                "PA": "guru_pa",
                "PKN": "guru_pkn",
                "PPKN": "guru_pkn",
                "BIND": "guru_bind",
                "BIN": "guru_bind",
                "BING": "guru_bing",
                "MAT": "guru_mat",
                "PES": "guru_pes",
                "ASW": "guru_pa",
                "PM1": "guru_pm1",
                "PM2": "guru_pm2",
                "PM3": "guru_pm3",
            }

            pengajaran_id_map = {}
            for code in testing_mapel_data.keys():
                kode_m = f"MAPEL_{code}"
                mrow = conn.execute(text("SELECT id_mapel FROM MATA_PELAJARAN WHERE kode_mapel = :k"), {"k": kode_m}).fetchone()
                if not mrow:
                    nama_m, kat_m = MAPEL_META.get(code, (f"Mata Pelajaran {code}", "Kejuruan"))
                    m_id = str(uuid.uuid4())
                    conn.execute(
                        text("INSERT INTO MATA_PELAJARAN (id_mapel, kode_mapel, nama_mapel, kategori) VALUES (:id, :k, :n, :kat)"),
                        {"id": m_id, "k": kode_m, "n": nama_m, "kat": kat_m},
                    )
                else:
                    m_id = mrow[0]

                t_username = teacher_user_map.get(code, "guru")
                trow = conn.execute(text("SELECT id_user FROM USERS WHERE username = :u"), {"u": t_username}).fetchone()
                g_id = trow[0] if trow else default_guru_id

                prow = conn.execute(
                    text("SELECT id_pengajaran FROM PENGAJARAN WHERE id_mapel = :m AND id_kelas = :k AND tahun_ajaran = '2023/2024'"),
                    {"m": m_id, "k": kelas_id},
                ).fetchone()
                if prow:
                    p_id = prow[0]
                else:
                    p_id = str(uuid.uuid4())
                    conn.execute(
                        text("INSERT INTO PENGAJARAN (id_pengajaran, id_guru, id_mapel, id_kelas, tahun_ajaran) VALUES (:id, :g, :m, :k, '2023/2024')"),
                        {"id": p_id, "g": g_id, "m": m_id, "k": kelas_id},
                    )
                pengajaran_id_map[code] = p_id

            siswa_id_map = {}
            students = testing_df["NAMA"].tolist()
            for idx, nama in enumerate(students):
                s_kode = f"SISWA_{idx+1:03d}"
                s_wali = wali_id if idx == 0 else None
                srow = conn.execute(text("SELECT id_siswa FROM SISWA WHERE kode_siswa = :k OR nama_siswa = :n"), {"k": s_kode, "n": nama}).fetchone()
                if srow:
                    s_id = srow[0]
                    if s_wali:
                        conn.execute(text("UPDATE SISWA SET id_user_wali = :w WHERE id_siswa = :id"), {"w": s_wali, "id": s_id})
                else:
                    s_id = str(uuid.uuid4())
                    conn.execute(
                        text("INSERT INTO SISWA (id_siswa, kode_siswa, nama_siswa, id_user_wali) VALUES (:id, :k, :nama, :w)"),
                        {"id": s_id, "k": s_kode, "nama": nama, "w": s_wali},
                    )

                sk_exists = conn.execute(
                    text("SELECT 1 FROM SISWA_KELAS WHERE id_siswa = :s AND id_kelas = :k"),
                    {"s": s_id, "k": kelas_id},
                ).fetchone()
                if not sk_exists:
                    conn.execute(
                        text("INSERT INTO SISWA_KELAS (id_siswa_kelas, id_siswa, id_kelas, tahun_ajaran, status) VALUES (:id, :s, :k, '2023/2024', 'Aktif')"),
                        {"id": str(uuid.uuid4()), "s": s_id, "k": kelas_id},
                    )
                siswa_id_map[nama] = s_id

            harian_rows = []
            afektif_rows = []
            eval_types = ["Baseline", "UTS", "UAS"]

            for code, m in testing_mapel_data.items():
                p_id = pengajaran_id_map[code]
                nama_series = m["nama"]
                k_df = m["k_df"]
                p_df = m["p_df"]
                a_df = m["a_df"]

                for row_idx, nama in enumerate(nama_series):
                    s_id = siswa_id_map.get(nama)
                    if not s_id:
                        continue

                    for meet in range(1, 9):
                        col_idx = meet - 1
                        k_val = float(k_df.iat[row_idx, col_idx])
                        p_val = float(p_df.iat[row_idx, col_idx])
                        exists = conn.execute(
                            text("SELECT id_nilai FROM NILAI_HARIAN WHERE id_siswa = :s AND id_pengajaran = :p AND pertemuan_ke = :m"),
                            {"s": s_id, "p": p_id, "m": meet},
                        ).fetchone()
                        if exists:
                            conn.execute(
                                text("UPDATE NILAI_HARIAN SET nilai_pengetahuan = :k, nilai_keterampilan = :pr, tanggal_input = '2023-11-01' WHERE id_nilai = :id"),
                                {"k": k_val, "pr": p_val, "id": exists[0]},
                            )
                        else:
                            harian_rows.append({
                                "id": str(uuid.uuid4()),
                                "s": s_id,
                                "p": p_id,
                                "meet": meet,
                                "k": k_val,
                                "pr": p_val,
                                "tgl": "2023-11-01",
                            })

                    for ev_idx, ev_type in enumerate(eval_types):
                        a_val = float(a_df.iat[row_idx, ev_idx])
                        exists_af = conn.execute(
                            text("SELECT id_afektif FROM NILAI_AFEKTIF_SUMATIF WHERE id_siswa = :s AND id_pengajaran = :p AND jenis_evaluasi = :ev"),
                            {"s": s_id, "p": p_id, "ev": ev_type},
                        ).fetchone()
                        if exists_af:
                            conn.execute(
                                text("UPDATE NILAI_AFEKTIF_SUMATIF SET nilai_sikap = :skp, tanggal_input = '2023-11-01' WHERE id_afektif = :id"),
                                {"skp": a_val, "id": exists_af[0]},
                            )
                        else:
                            afektif_rows.append({
                                "id": str(uuid.uuid4()),
                                "s": s_id,
                                "p": p_id,
                                "ev": ev_type,
                                "skp": a_val,
                                "tgl": "2023-11-01",
                            })

            if harian_rows:
                conn.execute(
                    text(
                        """
                        INSERT INTO NILAI_HARIAN (id_nilai, id_siswa, id_pengajaran, pertemuan_ke, nilai_pengetahuan, nilai_keterampilan, tanggal_input)
                        VALUES (:id, :s, :p, :meet, :k, :pr, :tgl)
                        """
                    ),
                    harian_rows,
                )

            if afektif_rows:
                conn.execute(
                    text(
                        """
                        INSERT INTO NILAI_AFEKTIF_SUMATIF (id_afektif, id_siswa, id_pengajaran, jenis_evaluasi, nilai_sikap, tanggal_input)
                        VALUES (:id, :s, :p, :ev, :skp, :tgl)
                        """
                    ),
                    afektif_rows,
                )

            conn.commit()
            return len(students), len(harian_rows), len(afektif_rows)
        except Exception as e:
            conn.rollback()
            raise e


def main():
    data_dir = os.path.join(ROOT_DIR, "data")
    models_dir = os.path.join(ROOT_DIR, "models")

    print("[1/3] Membaca 9 file CSV Training (131 siswa) dan fitting Isolation Forest...")
    training_df, training_mapel_data = parse_and_align_csvs(data_dir, prefix="training")
    print(f"Matriks fitur 27-dimensi training: {training_df.shape[0]} baris, {training_df.shape[1]-1} fitur.")

    print("[2/3] Melatih model IsolationForest dan menyimpan artifact...")
    train_and_save_artifacts(training_df, training_mapel_data, models_dir)
    print("Model tersimpan di models/model_iforest.joblib dan baseline di models/baseline_kelas.json.")

    print("[3/3] Membaca 9 file CSV Testing (64 siswa aktif Kelas X) dan ingest ke MySQL...")
    testing_df, testing_mapel_data = parse_and_align_csvs(data_dir, prefix="testing")
    n_siswa, n_harian, n_afektif = ingest_to_database(testing_df, testing_mapel_data)
    print(f"Ingest DB sukses: {n_siswa} siswa aktif X Animasi, {n_harian} baris nilai harian baru, {n_afektif} baris afektif baru.")


if __name__ == "__main__":
    main()

