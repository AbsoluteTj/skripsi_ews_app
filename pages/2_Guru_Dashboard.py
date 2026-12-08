import datetime
import os
import sys
import threading
import uuid
import numpy as np
import pandas as pd
import streamlit as st
from sqlalchemy import text

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from config.database import engine
from services.ews_engine import build_student_27_vector, get_latest_afektif, hitung_running_average, predict_anomaly_score
from services.report_service import determine_domain_anomali, hitung_deviasi_holistik_9_mapel, hitung_deviasi_relatif, map_rekomendasi

st.set_page_config(page_title="Guru Dashboard - EWS Akademik", layout="wide")

# Guarding Page
if not st.session_state.get("logged_in") or not st.session_state.get("user"):
    st.warning("Akses Ditolak: Anda belum login.")
    if st.button("Kembali ke Login"):
        st.switch_page("app.py")
    st.stop()

current_user = st.session_state["user"]
user_roles = current_user.get("roles", [current_user.get("role")])
if not any(r in ["Guru", "Wali Kelas", "Admin"] for r in user_roles):
    st.warning("Akses Ditolak: Halaman khusus Guru dan Wali Kelas.")
    if st.button("Kembali ke Login"):
        st.switch_page("app.py")
    st.stop()

# Background EWS Execution
def run_ews_background_pipeline(id_kelas: str, id_mapel: str):
    try:
        with engine.connect() as conn:
            students = conn.execute(
                text("SELECT s.id_siswa FROM SISWA_KELAS sk JOIN SISWA s ON sk.id_siswa = s.id_siswa WHERE sk.id_kelas = :kid"),
                {"kid": id_kelas},
            ).fetchall()

        if not students:
            return

        anomalies = []
        for s in students:
            v = build_student_27_vector(s.id_siswa)
            score, status = predict_anomaly_score(v)
            if status == "Anomali":
                dev = hitung_deviasi_relatif(s.id_siswa, id_mapel)
                dom = determine_domain_anomali(dev.dK, dev.dP, dev.dA)
                kat = "Underperform" if (dev.dK < 0 or dev.dA < 0 or dev.dP < 0) else "Outperform"
                rek = map_rekomendasi(kat, dom)
                anomalies.append({"sid": s.id_siswa, "score": score, "dom": dom, "rek": rek.id_rekomendasi})

        log_id = str(uuid.uuid4())
        with engine.connect() as conn:
            try:
                conn.execute(
                    text("INSERT INTO LOG_EWS (id_log, id_kelas, tanggal_eksekusi, jumlah_siswa_terisolasi, score_threshold) VALUES (:lid, :kid, NOW(), :cnt, 0.50)"),
                    {"lid": log_id, "kid": id_kelas, "cnt": len(anomalies)},
                )
                if anomalies:
                    detail_inserts = [{"id": str(uuid.uuid4()), "lid": log_id, "sid": a["sid"], "mid": id_mapel, "score": a["score"], "dom": a["dom"], "rek": a["rek"]} for a in anomalies]
                    conn.execute(
                        text("INSERT INTO DETAIL_EWS (id_detail, id_log, id_siswa, id_mapel, anomaly_score, domain_anomali, id_rekomendasi) VALUES (:id, :lid, :sid, :mid, :score, :dom, :rek)"),
                        detail_inserts,
                    )
                conn.commit()
            except Exception as e:
                conn.rollback()
                print(f"[EWS DB Commit Error]: {e}")
    except Exception as e:
        print(f"[EWS Background Error]: {e}")

# Sidebar
with st.sidebar:
    st.markdown("### Panel Guru")
    st.write(f"**Nama:** {current_user.get('nama_lengkap')}")
    st.write(f"**Role:** `{current_user.get('role', 'Guru')}`")
    st.divider()
    if st.button("Logout / Keluar", use_container_width=True):
        st.session_state["logged_in"] = False
        st.session_state["user"] = None
        st.switch_page("app.py")

# Header & Control Bar Filter
st.markdown("## Dashboard Guru & Wali Kelas - EWS Akademik")

with st.expander("Pusat Bantuan & Panduan Sistem Guru"):
    col_gb1, col_gb2 = st.columns(2)
    with col_gb1:
        st.markdown(
            """
            **1. Definisi & Arti Status EWS:**
            - **Normal:** Capaian belajar siswa berada dalam rentang wajar dan konsisten dengan rombel kelas.
            - **Underperform:** Terjadi penurunan capaian belajar di bawah rata-rata kelas, memerlukan tindakan remedial atau bimbingan khusus.
            - **Outperform:** Siswa menunjukkan penguasaan materi yang melampaui rata-rata kelas, disarankan program pengayaan atau akselerasi.

            **2. Cara Membaca Deviasi 3 Domain:**
            - **dK (Selisih Kognitif):** Rerata nilai pengetahuan siswa dikurangi rerata kelas. Nilai negatif menandakan pemahaman konsep teori tertinggal.
            - **dP (Selisih Psikomotorik):** Rerata nilai keterampilan siswa dikurangi rerata kelas. Nilai negatif menandakan kendala pada keterampilan praktikum.
            - **dA (Selisih Afektif):** Nilai evaluasi sikap siswa dikurangi rerata kelas. Nilai negatif menunjukkan perlunya pembinaan sikap dan motivasi.
            """
        )
    with col_gb2:
        st.markdown(
            """
            **3. Petunjuk Alur Kerja Pendidik:**
            - **Langkah 1:** Tentukan Kelas dan Mata Pelajaran yang diampu pada bilah dropdown filter.
            - **Langkah 2 (UC09):** Edit nilai pengetahuan (K_P1..P8) dan keterampilan (P_P1..P8) langsung di spreadsheet tabel, lalu simpan.
            - **Langkah 3 (UC10):** Input evaluasi afektif sumatif (Baseline / Tengah Semester / Akhir Semester) pada Tab 2.
            - **Langkah 4 (UC12 & UC14):** Buka Tab Monitoring Analytics EWS, amati ringkasan 4 kartu metrik, dan tekan tombol **Buka Pop-Up Detail** untuk meninjau matriks 9 mapel & intervensi rekomendasi.
            """
        )

with engine.connect() as conn:
    q_kelas = conn.execute(
        text("SELECT DISTINCT k.id_kelas, k.nama_kelas, k.tahun_ajaran FROM PENGAJARAN p JOIN KELAS k ON p.id_kelas = k.id_kelas WHERE p.id_guru = :uid ORDER BY k.nama_kelas"),
        {"uid": current_user["id_user"]},
    ).fetchall()
    if not q_kelas:
        q_kelas = conn.execute(text("SELECT id_kelas, nama_kelas, tahun_ajaran FROM KELAS ORDER BY nama_kelas")).fetchall()

kelas_dict = {f"{k.nama_kelas} ({k.tahun_ajaran})": k.id_kelas for k in q_kelas}

col_f1, col_f2 = st.columns(2)
with col_f1:
    sel_kelas_label = st.selectbox("Pilih Kelas", options=list(kelas_dict.keys())) if kelas_dict else None
selected_kelas_id = kelas_dict[sel_kelas_label] if sel_kelas_label else None

with engine.connect() as conn:
    q_mapel = conn.execute(
        text("SELECT DISTINCT m.id_mapel, m.kode_mapel, m.nama_mapel, p.id_pengajaran FROM PENGAJARAN p JOIN MATA_PELAJARAN m ON p.id_mapel = m.id_mapel WHERE p.id_kelas = :kid ORDER BY m.nama_mapel"),
        {"kid": selected_kelas_id},
    ).fetchall() if selected_kelas_id else []

mapel_dict = {f"{m.kode_mapel} - {m.nama_mapel}": (m.id_mapel, m.id_pengajaran) for m in q_mapel}

with col_f2:
    sel_mapel_label = st.selectbox("Pilih Mata Pelajaran", options=list(mapel_dict.keys())) if mapel_dict else None

selected_mapel_id, selected_pengajaran_id = mapel_dict[sel_mapel_label] if sel_mapel_label else (None, None)

st.divider()

if not selected_kelas_id or not selected_mapel_id:
    st.info("Belum ada penugasan mengajar untuk kelas dan mata pelajaran yang dipilih.")
    st.stop()

tab1, tab2, tab3 = st.tabs(["Input Nilai Harian (UC09)", "Input Nilai Afektif Sumatif (UC10)", "Monitoring Analytics EWS (UC12 & UC14)"])

# TAB 1: Input Nilai Harian Kognitif & Psikomotorik (UC09)
with tab1:
    st.subheader("Input Spreadsheet Nilai Harian (UC09)")
    st.caption("Edit langsung nilai aspek pengetahuan dan Keterampilan pada tabel interaktif di bawah.")

    with engine.connect() as conn:
        students = conn.execute(
            text(
                """
                SELECT s.id_siswa, s.kode_siswa, s.nama_siswa
                FROM SISWA_KELAS sk
                JOIN SISWA s ON sk.id_siswa = s.id_siswa
                WHERE sk.id_kelas = :kid
                ORDER BY s.nama_siswa
                """
            ),
            {"kid": selected_kelas_id},
        ).fetchall()

        existing_scores = conn.execute(
            text(
                """
                SELECT id_siswa, pertemuan_ke, nilai_pengetahuan, nilai_keterampilan
                FROM NILAI_HARIAN
                WHERE id_pengajaran = :pid
                """
            ),
            {"pid": selected_pengajaran_id},
        ).fetchall()

    score_map = {}
    for es in existing_scores:
        score_map[(es.id_siswa, es.pertemuan_ke)] = (es.nilai_pengetahuan, es.nilai_keterampilan)

    grid_rows = []
    for s in students:
        row_dict = {"id_siswa": s.id_siswa, "Kode Siswa": s.kode_siswa, "Nama Siswa": s.nama_siswa}
        for meet in range(1, 9):
            k_val, p_val = score_map.get((s.id_siswa, meet), (None, None))
            row_dict[f"K_P{meet}"] = float(k_val) if k_val is not None else None
            row_dict[f"P_P{meet}"] = float(p_val) if p_val is not None else None
        grid_rows.append(row_dict)

    grid_df = pd.DataFrame(grid_rows)

    column_config = {
        "id_siswa": None,
        "Kode Siswa": st.column_config.TextColumn("Kode Siswa", disabled=True, width="small", help="Kode unik identitas siswa"),
        "Nama Siswa": st.column_config.TextColumn("Nama Siswa", disabled=True, width="medium", help="Nama lengkap siswa terdaftar"),
    }
    for m in range(1, 9):
        column_config[f"K_P{m}"] = st.column_config.NumberColumn(f"K_P{m}", min_value=0.0, max_value=100.0, step=1.0, help=f"Nilai Kognitif (Pengetahuan) Pertemuan {m} skala 0-100")
        column_config[f"P_P{m}"] = st.column_config.NumberColumn(f"P_P{m}", min_value=0.0, max_value=100.0, step=1.0, help=f"Nilai Psikomotorik (Keterampilan) Pertemuan {m} skala 0-100")

    edited_harian_df = st.data_editor(
        grid_df,
        column_config=column_config,
        disabled=["id_siswa", "Kode Siswa", "Nama Siswa"],
        use_container_width=True,
        hide_index=True,
        key="editor_nilai_harian",
    )

    if st.button("Simpan Nilai Harian & Picu EWS", type="primary", use_container_width=False):
        upsert_count = 0
        with engine.connect() as conn:
            try:
                for _, r in edited_harian_df.iterrows():
                    sid = r["id_siswa"]
                    for meet in range(1, 9):
                        k_score = r.get(f"K_P{meet}")
                        p_score = r.get(f"P_P{meet}")
                        if pd.notna(k_score) or pd.notna(p_score):
                            k_num = float(k_score) if pd.notna(k_score) else 0.0
                            p_num = float(p_score) if pd.notna(p_score) else 0.0
                            exists = conn.execute(
                                text(
                                    "SELECT id_nilai FROM NILAI_HARIAN WHERE id_siswa = :s AND id_pengajaran = :p AND pertemuan_ke = :m"
                                ),
                                {"s": sid, "p": selected_pengajaran_id, "m": meet},
                            ).fetchone()
                            if exists:
                                conn.execute(
                                    text(
                                        "UPDATE NILAI_HARIAN SET nilai_pengetahuan = :k, nilai_keterampilan = :p, tanggal_input = CURDATE() WHERE id_nilai = :id"
                                    ),
                                    {"id": exists[0], "k": k_num, "p": p_num},
                                )
                            else:
                                conn.execute(
                                    text(
                                        """
                                        INSERT INTO NILAI_HARIAN (id_nilai, id_siswa, id_pengajaran, pertemuan_ke, nilai_pengetahuan, nilai_keterampilan, tanggal_input)
                                        VALUES (:id, :s, :p, :m, :k, :p_val, CURDATE())
                                        """
                                    ),
                                    {"id": str(uuid.uuid4()), "s": sid, "p": selected_pengajaran_id, "m": meet, "k": k_num, "p_val": p_num},
                                )
                            upsert_count += 1
                conn.commit()
                st.toast("Data Nilai Berhasil Disimpan!")
                threading.Thread(target=run_ews_background_pipeline, args=(selected_kelas_id, selected_mapel_id), daemon=True).start()
                st.success(f"Berhasil menyimpan {upsert_count} entri nilai harian. Pipeline EWS telah dipicu di latar belakang.")
            except Exception as e:
                conn.rollback()
                st.error(f"Gagal menyimpan nilai harian: {e}")


# TAB 2: Input Nilai Afektif Sumatif (UC10)
with tab2:
    st.subheader("Input Nilai Afektif Sumatif (UC10)")
    st.info(
        "**Aturan Forward-Fill Imputation:** Nilai Afektif sumatif ini disimpan terpisah. "
        "Engine EWS akan otomatis menerapkan metode **Forward-Fill Imputation** "
        "(mengambil nilai afektif terakhir yang diinput: **UAS** -> **UTS** -> **Baseline**) "
        "untuk diseimbangkan dengan nilai kognitif & psikomotorik harian saat mengeksekusi Isolation Forest."
    )

    ev_type = st.selectbox("Jenis Evaluasi Sumatif", options=["Baseline", "UTS", "UAS"], key="sel_ev_type")

    with engine.connect() as conn:
        afektif_scores = conn.execute(
            text(
                """
                SELECT id_siswa, nilai_sikap
                FROM NILAI_AFEKTIF_SUMATIF
                WHERE id_pengajaran = :pid AND jenis_evaluasi = :ev
                """
            ),
            {"pid": selected_pengajaran_id, "ev": ev_type},
        ).fetchall()

    afektif_map = {af.id_siswa: float(af.nilai_sikap) for af in afektif_scores}

    af_rows = []
    for s in students:
        val = afektif_map.get(s.id_siswa, 80.0)
        af_rows.append({"id_siswa": s.id_siswa, "Kode Siswa": s.kode_siswa, "Nama Siswa": s.nama_siswa, "Nilai Sikap": val})

    af_df = pd.DataFrame(af_rows)

    edited_af_df = st.data_editor(
        af_df,
        column_config={
            "id_siswa": None,
            "Kode Siswa": st.column_config.TextColumn("Kode Siswa", disabled=True, width="small", help="Kode unik identitas siswa"),
            "Nama Siswa": st.column_config.TextColumn("Nama Siswa", disabled=True, width="medium", help="Nama lengkap siswa"),
            "Nilai Sikap": st.column_config.NumberColumn("Nilai Sikap (0-100)", min_value=0.0, max_value=100.0, step=1.0, help="Nilai Sikap Afektif Sumatif skala 0-100"),
        },
        disabled=["id_siswa", "Kode Siswa", "Nama Siswa"],
        use_container_width=True,
        hide_index=True,
        key="editor_nilai_afektif",
    )

    if st.button("Simpan Nilai Afektif Sumatif", type="primary"):
        with engine.connect() as conn:
            try:
                for _, r in edited_af_df.iterrows():
                    sid = r["id_siswa"]
                    sikap_val = float(r["Nilai Sikap"]) if pd.notna(r["Nilai Sikap"]) else 80.0
                    exists = conn.execute(
                        text(
                            "SELECT id_afektif FROM NILAI_AFEKTIF_SUMATIF WHERE id_siswa = :s AND id_pengajaran = :p AND jenis_evaluasi = :ev"
                        ),
                        {"s": sid, "p": selected_pengajaran_id, "ev": ev_type},
                    ).fetchone()

                    if exists:
                        conn.execute(
                            text("UPDATE NILAI_AFEKTIF_SUMATIF SET nilai_sikap = :val, tanggal_input = CURDATE() WHERE id_afektif = :id"),
                            {"id": exists[0], "val": sikap_val},
                        )
                    else:
                        conn.execute(
                            text(
                                """
                                INSERT INTO NILAI_AFEKTIF_SUMATIF (id_afektif, id_siswa, id_pengajaran, jenis_evaluasi, nilai_sikap, tanggal_input)
                                VALUES (:id, :s, :p, :ev, :val, CURDATE())
                                """
                            ),
                            {"id": str(uuid.uuid4()), "s": sid, "p": selected_pengajaran_id, "ev": ev_type, "val": sikap_val},
                        )
                conn.commit()
                st.toast("Nilai Afektif Berhasil Disimpan!")
                threading.Thread(target=run_ews_background_pipeline, args=(selected_kelas_id, selected_mapel_id), daemon=True).start()
                st.success(f"Nilai afektif ({ev_type}) berhasil diperbarui dan pipeline EWS dipicu di latar belakang.")
            except Exception as e:
                conn.rollback()
                st.error(f"Gagal menyimpan nilai afektif: {e}")


# TAB 3: Monitoring Analytics EWS (UC12 & UC14)
with tab3:
    st.subheader("Monitoring Analytics EWS (UC12 & UC14)")
    st.info("**Status EWS:** Sinkronisasi Otomatis Aktif (Pipeline Deteksi Anomali Siap)")

    analytics_rows = []
    student_details = {}

    for s in students:
        v = build_student_27_vector(s.id_siswa)
        score, base_status = predict_anomaly_score(v)
        dev = hitung_deviasi_relatif(s.id_siswa, selected_mapel_id)
        domain = determine_domain_anomali(dev.dK, dev.dP, dev.dA)

        if base_status == "Normal":
            final_status = "Normal"
        else:
            final_status = "Underperform" if (dev.dK < 0 or dev.dA < 0 or dev.dP < 0) else "Outperform"

        saran_obj = map_rekomendasi(final_status, domain)
        saran_text = str(saran_obj)

        cur_k, cur_p = hitung_running_average(s.id_siswa, selected_mapel_id)
        cur_a = get_latest_afektif(s.id_siswa, selected_mapel_id)

        analytics_rows.append({
            "Kode Siswa": s.kode_siswa,
            "Nama Siswa": s.nama_siswa,
            "Rerata Kognitif": cur_k,
            "Rerata Psiko": cur_p,
            "Afektif Terakhir": cur_a,
            "Anomaly Score": score,
            "Status EWS": final_status,
            "Domain Pemicu": domain if final_status != "Normal" else "-",
        })

        student_details[f"{s.kode_siswa} - {s.nama_siswa}"] = {
            "sid": s.id_siswa,
            "name": s.nama_siswa,
            "kode_siswa": s.kode_siswa,
            "score": score,
            "status": final_status,
            "domain": domain,
            "saran": saran_text,
            "dK": dev.dK,
            "dP": dev.dP,
            "dA": dev.dA,
        }

    analytics_df = pd.DataFrame(analytics_rows)

    # 4 Stat Cards
    total_stu = len(analytics_df)
    n_anomali = (analytics_df["Status EWS"] != "Normal").sum()
    n_under = (analytics_df["Status EWS"] == "Underperform").sum()
    n_out = (analytics_df["Status EWS"] == "Outperform").sum()

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Total Siswa", total_stu, help="Jumlah siswa dalam kelas yang dievaluasi")
    m2.metric("Siswa Terisolasi", int(n_anomali), delta=f"{n_anomali} anomali", delta_color="inverse", help="Jumlah siswa yang diisolasi oleh algoritma EWS")
    m3.metric("Underperform (Risiko)", int(n_under), delta=f"{n_under} siswa", delta_color="inverse", help="Siswa berisiko ketertinggalan akademik")
    m4.metric("Outperform (Unggul)", int(n_out), delta=f"{n_out} siswa", delta_color="normal", help="Siswa dengan performa melampaui rata-rata kelas")

    # Pemisahan Tampilan Siswa Terisolasi & Normal EWS
    tab_terisolasi, tab_normal = st.tabs([
        "Siswa Terisolasi / Perlu Perhatian",
        "Siswa Normal",
    ])

    column_config_analytics = {
        "Kode Siswa": st.column_config.TextColumn("Kode Siswa", help="Kode unik identitas siswa"),
        "Nama Siswa": st.column_config.TextColumn("Nama Siswa", help="Nama lengkap siswa"),
        "Rerata Kognitif": st.column_config.NumberColumn("Rerata Kognitif", format="%.2f", help="Rata-rata kumulatif nilai pengetahuan (teori) dari pertemuan harian"),
        "Rerata Psiko": st.column_config.NumberColumn("Rerata Psiko", format="%.2f", help="Rata-rata kumulatif nilai keterampilan (praktik) dari pertemuan harian"),
        "Afektif Terakhir": st.column_config.NumberColumn("Afektif Terakhir", format="%.2f", help="Nilai evaluasi sikap sumatif terkini dengan forward-fill"),
        "Anomaly Score": st.column_config.NumberColumn("Anomaly Score", format="%.4f", help="Skor anomali Isolation Forest (skor >= 0.50 menandakan anomali statistik)"),
        "Status EWS": st.column_config.TextColumn("Status EWS", help="Status Early Warning System: Normal, Underperform, atau Outperform"),
        "Domain Pemicu": st.column_config.TextColumn("Domain Pemicu", help="Domain penyebab utama anomali: Kognitif, Psikomotorik, Afektif, atau Multi-Domain"),
    }

    # Modal Dialog Detail Deviasi Holistik 9 Mapel (UC14)
    @st.dialog("Matriks Deviasi Holistik 9 Mapel & Master Rekomendasi EWS", width="large")
    def show_detail_dialog(data):
        st.markdown(f"### Siswa: **{data['name']}** (`{data['kode_siswa']}`)")
        c1, c2, c3 = st.columns(3)
        c1.metric("Anomaly Score", f"{data['score']:.4f}", help="Skor anomali Isolation Forest model")
        c2.metric("Status EWS", data['status'], help="Status hasil prediksi algoritma EWS")
        c3.metric("Domain Pemicu", data['domain'], help="Domain yang mengalami deviasi paling mencolok")
        st.divider()

        st.markdown("#### Matriks Deviasi Holistik 9 Mata Pelajaran (ΔK, ΔP, ΔA)")
        st.caption("Membandingkan capaian belajar anak terhadap baseline rata-rata kelas di seluruh mata pelajaran.")
        holistik_list = hitung_deviasi_holistik_9_mapel(data['sid'], selected_kelas_id)
        df_h = pd.DataFrame(holistik_list)[[
            "Mata Pelajaran", "Guru Pengampu", "Rerata Kognitif", "Rerata Psikomotorik",
            "Nilai Afektif", "Deviasi ΔK", "Deviasi ΔP", "Deviasi ΔA", "Status Mapel"
        ]]
        column_config_holistik = {
            "Mata Pelajaran": st.column_config.TextColumn("Mata Pelajaran", help="Mata pelajaran kurikulum SMK"),
            "Guru Pengampu": st.column_config.TextColumn("Guru Pengampu", help="Pendidik penanggung jawab mata pelajaran"),
            "Rerata Kognitif": st.column_config.NumberColumn("Rerata Kognitif", format="%.2f", help="Capaian rerata nilai kognitif siswa pada mapel ini"),
            "Rerata Psikomotorik": st.column_config.NumberColumn("Rerata Psikomotorik", format="%.2f", help="Capaian rerata nilai psikomotorik siswa pada mapel ini"),
            "Nilai Afektif": st.column_config.NumberColumn("Nilai Afektif", format="%.2f", help="Nilai sikap terkini siswa pada mapel ini"),
            "Deviasi ΔK": st.column_config.TextColumn("Deviasi ΔK", help="Selisih rerata kognitif siswa terhadap rerata kelas (ΔK = Siswa - Kelas)"),
            "Deviasi ΔP": st.column_config.TextColumn("Deviasi ΔP", help="Selisih rerata psikomotorik siswa terhadap rerata kelas (ΔP = Siswa - Kelas)"),
            "Deviasi ΔA": st.column_config.TextColumn("Deviasi ΔA", help="Selisih nilai afektif siswa terhadap rerata kelas (ΔA = Siswa - Kelas)"),
            "Status Mapel": st.column_config.TextColumn("Status Mapel", help="Kategori deviasi performa siswa pada mata pelajaran ini"),
        }
        st.dataframe(df_h, column_config=column_config_holistik, use_container_width=True, hide_index=True)

        st.divider()
        if data["status"] == "Underperform":
            st.error(f"**Saran Intervensi Akademik:**\n\n{data['saran']}")
        elif data["status"] == "Outperform":
            st.success(f"**Saran Intervensi Akselerasi / Pengayaan:**\n\n{data['saran']}")
        else:
            st.info(f"**Rekomendasi Pemeliharaan Belajar:**\n\n{data['saran']}")

    with tab_terisolasi:
        st.markdown("#### Daftar Siswa Terisolasi / Perlu Perhatian EWS")
        st.caption("Khusus siswa dengan status Anomali (Anomaly Score >= 0.50, kategori Underperform & Outperform).")
        isolated_df = analytics_df[analytics_df["Status EWS"] != "Normal"]

        if isolated_df.empty:
            st.success("Tidak ada siswa terisolasi / anomali. Seluruh siswa berada dalam rentang wajar normal.")
        else:
            st.dataframe(isolated_df, column_config=column_config_analytics, use_container_width=True, hide_index=True)

            st.markdown("##### Inspeksi Deviasi & Rekomendasi Siswa Terisolasi")
            isolated_opts = {k: v for k, v in student_details.items() if v["status"] != "Normal"}
            col_sel_iso, col_btn_iso = st.columns([3, 1])
            with col_sel_iso:
                inspect_iso_label = st.selectbox("Pilih Siswa Terisolasi", options=list(isolated_opts.keys()), key="sel_inspect_iso")
            with col_btn_iso:
                st.write("")
                st.write("")
                if st.button("Buka Pop-Up Detail", use_container_width=True, type="primary", key="btn_open_popup_iso"):
                    if inspect_iso_label:
                        show_detail_dialog(isolated_opts[inspect_iso_label])

    with tab_normal:
        st.markdown("#### Daftar Siswa Normal EWS")
        st.caption("Siswa dengan capaian performa dalam rentang wajar (Anomaly Score < 0.50).")
        normal_df = analytics_df[analytics_df["Status EWS"] == "Normal"]

        if normal_df.empty:
            st.info("Seluruh siswa pada rombel ini terdeteksi mengalami anomali performa.")
        else:
            st.dataframe(normal_df, column_config=column_config_analytics, use_container_width=True, hide_index=True)

            st.markdown("##### Inspeksi Detail Siswa Normal")
            normal_opts = {k: v for k, v in student_details.items() if v["status"] == "Normal"}
            col_sel_norm, col_btn_norm = st.columns([3, 1])
            with col_sel_norm:
                inspect_norm_label = st.selectbox("Pilih Siswa Normal", options=list(normal_opts.keys()), key="sel_inspect_norm")
            with col_btn_norm:
                st.write("")
                st.write("")
                if st.button("Buka Pop-Up Detail", use_container_width=True, key="btn_open_popup_norm"):
                    if inspect_norm_label:
                        show_detail_dialog(normal_opts[inspect_norm_label])

