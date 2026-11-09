import os
import sys
import joblib
import numpy as np
import pandas as pd
from sqlalchemy import text

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from config.database import engine

_MODEL_CACHE = None


class AnomalyResult(tuple):
    def __new__(cls, score, status):
        return super().__new__(cls, (score, status))

    @property
    def score(self):
        return self[0]

    @property
    def status(self):
        return self[1]

    def __getitem__(self, item):
        if item == "score":
            return self[0]
        if item == "status":
            return self[1]
        return super().__getitem__(item)


def _get_model():
    global _MODEL_CACHE
    if _MODEL_CACHE is None:
        model_path = os.path.join(ROOT_DIR, "models", "model_iforest.joblib")
        if not os.path.exists(model_path):
            raise FileNotFoundError(f"Artifact model tidak ditemukan di {model_path}")
        _MODEL_CACHE = joblib.load(model_path)
    return _MODEL_CACHE


def hitung_running_average(siswa_id: str, mapel_id: str):
    with engine.connect() as conn:
        row = conn.execute(
            text(
                """
                SELECT AVG(nh.nilai_pengetahuan) AS avg_k, AVG(nh.nilai_keterampilan) AS avg_p
                FROM NILAI_HARIAN nh
                JOIN PENGAJARAN p ON nh.id_pengajaran = p.id_pengajaran
                LEFT JOIN MATA_PELAJARAN m ON p.id_mapel = m.id_mapel
                WHERE nh.id_siswa = :sid
                  AND (p.id_mapel = :mid OR m.kode_mapel = :mid OR m.kode_mapel = CONCAT('MAPEL_', :mid))
                """
            ),
            {"sid": siswa_id, "mid": mapel_id},
        ).fetchone()

        avg_k = float(row.avg_k) if row and row.avg_k is not None else 0.0
        avg_p = float(row.avg_p) if row and row.avg_p is not None else 0.0
        return round(avg_k, 2), round(avg_p, 2)


def get_latest_afektif(siswa_id: str, mapel_id: str) -> float:
    with engine.connect() as conn:
        rows = conn.execute(
            text(
                """
                SELECT nas.jenis_evaluasi, nas.nilai_sikap
                FROM NILAI_AFEKTIF_SUMATIF nas
                JOIN PENGAJARAN p ON nas.id_pengajaran = p.id_pengajaran
                LEFT JOIN MATA_PELAJARAN m ON p.id_mapel = m.id_mapel
                WHERE nas.id_siswa = :sid
                  AND (p.id_mapel = :mid OR m.kode_mapel = :mid OR m.kode_mapel = CONCAT('MAPEL_', :mid))
                """
            ),
            {"sid": siswa_id, "mid": mapel_id},
        ).fetchall()

        if not rows:
            return 80.0

        eval_map = {r.jenis_evaluasi: float(r.nilai_sikap) for r in rows}
        # Prioritas: UAS -> UTS -> Baseline -> default 80.0
        for ev in ["UAS", "UTS", "Baseline"]:
            if ev in eval_map:
                return round(eval_map[ev], 2)
        return 80.0



ORDERED_MAPEL_CODES = ["BIND", "BING", "MAT", "PA", "PES", "PKN", "PM1", "PM2", "PM3"]


def build_student_27_vector(siswa_id: str):
    v = []
    for code in ORDERED_MAPEL_CODES:
        k, p = hitung_running_average(siswa_id, code)
        a = get_latest_afektif(siswa_id, code)
        v.extend([k, p, a])
    return v


def predict_anomaly_score(vector_27):
    model = _get_model()
    arr = np.asarray(vector_27, dtype=float).reshape(1, -1)
    if arr.shape[1] != 27:
        raise ValueError(f"Dimensi vektor input harus 27, diterima: {arr.shape[1]}")

    if hasattr(model, "feature_names_in_"):
        X = pd.DataFrame(arr, columns=model.feature_names_in_)
    else:
        X = arr

    # -score_samples menghasilkan nilai s(x, n) = 2^(-E(h(x))/c(n)) pada skala [0, 1]
    s = float(-model.score_samples(X)[0])
    status = "Anomali" if s >= 0.50 else "Normal"
    return AnomalyResult(round(s, 4), status)
