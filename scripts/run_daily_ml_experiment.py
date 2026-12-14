"""Headless Isolation Forest per daily meeting; simulation files are mandatory."""
from pathlib import Path
import re
import numpy as np,pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.metrics import roc_auc_score,average_precision_score,confusion_matrix,accuracy_score,precision_score,recall_score,f1_score
ROOT=Path(__file__).resolve().parents[1]; DATA=ROOT/'data'; OUT=ROOT
SUB={'PA':'Pendidikan Agama dan Budi Pekerti','PKN':'Pendidikan Pancasila dan Kewarganegaraan','BIND':'Bahasa Indonesia','MAT':'Matematika','BING':'Bahasa Inggris','PES':'Aswaja','PM1':'Desain Media Interaktif','PM2':'Teknik Pengolahan Audio dan Video','PM3':'Produk Kreatif dan Kewirausahaan'}
DOM=('Kognitif','Psikomotorik')
def fs(t): return [f'{s}|{d}|t{t}' for s in SUB.values() for d in DOM]
def read(prefix):
    names=None; parts=[]
    for c,s in SUB.items():
        p=DATA/f'{prefix} - {c}.csv'
        if not p.exists(): raise SystemExit(f'ERROR: file wajib tidak ditemukan: {p}')
        d=pd.read_csv(p,header=None,skiprows=2); n=d.iloc[:,1].astype(str).str.strip(); x=d.iloc[:,2:18].apply(pd.to_numeric,errors='coerce')
        if x.isna().any().any(): raise ValueError(f'Nilai non-numerik: {p}')
        if names is None:names=n
        elif not names.equals(n):raise ValueError(f'Urutan siswa berbeda: {p}')
        parts.append((s,x.to_numpy(float)))
    o=pd.DataFrame({'Kode_Siswa':[f'SISWA_{i:03d}' for i in range(1,len(names)+1)],'Nama_Lengkap_Siswa':names})
    for s,x in parts:
        for t in range(8):o[f'{s}|Kognitif|t{t+1}']=x[:,t];o[f'{s}|Psikomotorik|t{t+1}']=x[:,8+t]
    return o
def scores(train,data,t):
    m=IsolationForest(n_estimators=200,max_samples='auto',contamination='auto',max_features=1.0,random_state=42).fit(train[fs(t)])
    return np.clip(-m.score_samples(data[fs(t)]),0,1)
def detail(train,data,t,sc,avg=None):
    F=fs(t); x=data[F].to_numpy(); dev=x-train[F].mean().to_numpy(); o=data[['Kode_Siswa','Nama_Lengkap_Siswa']].copy();o['Pertemuan']=t;o['Anomaly_Score']=sc;o['Status_Awal']=np.where(sc>=.5,'Anomali','Normal'); st=[];tr=[]
    for i in range(len(o)):
        j=int(np.argmin(dev[i]) if abs(dev[i].min())>=abs(dev[i].max()) else np.argmax(dev[i]));st.append('Normal' if sc[i]<.5 else ('Underperform' if dev[i,j]<0 else 'Outperform'));tr.append('' if sc[i]<.5 else f'{F[j].split("|")[0]} - {F[j].split("|")[1]} ({dev[i,j]:.2f})')
    o['Status_Akhir']=st;o['Mata_Pelajaran_Pemicu_Spesifik']=tr
    for j,f in enumerate(F):o['Nilai_'+re.sub(r'[^A-Za-z0-9]+','_',f).strip('_')]=x[:,j];o['Deviasi_'+re.sub(r'[^A-Za-z0-9]+','_',f).strip('_')]=dev[:,j]
    if avg is not None:o['Temporal_Masking_Effect']=(sc>=.5)&(avg<.5)
    return o
def main():
    tr,te=read('training'),read('testing')
    if (len(tr),len(te))!=(131,64): raise ValueError(f'Ukuran wajib 131/64 tidak terpenuhi: {len(tr)}/{len(te)}')
    atr=np.mean([tr[fs(t)].to_numpy() for t in range(1,9)],0); ate=np.mean([te[fs(t)].to_numpy() for t in range(1,9)],0)
    am=IsolationForest(n_estimators=200,max_samples='auto',contamination='auto',max_features=1.0,random_state=42).fit(atr); avg=np.clip(-am.score_samples(ate),0,1)
    details=[]; summary=[]; stability=[]
    for t in range(1,9):
        s=scores(tr,te,t); d=detail(tr,te,t,s,avg); details.append(d); y=(te[fs(t)].min(1)<70).astype(int)
        summary.append({'Pertemuan':t,'Jumlah_Anomali':sum(s>=.5),'Jumlah_Underperform':sum(d.Status_Akhir=='Underperform'),'Jumlah_Outperform':sum(d.Status_Akhir=='Outperform'),'AUC_ROC':roc_auc_score(y,s) if y.nunique()>1 else np.nan,'AUC_PR':average_precision_score(y,s) if y.nunique()>1 else np.nan,'Temporal_Masking_Effect':sum(d.Temporal_Masking_Effect)})
        for seed in (5,6,7,8,9):
            for n in (50,100,200,300):
                m=IsolationForest(n_estimators=n,max_samples='auto',contamination='auto',max_features=1.0,random_state=seed).fit(tr[fs(t)]);q=np.clip(-m.score_samples(te[fs(t)]),0,1);stability.append({'Pertemuan':t,'random_state':seed,'n_estimators':n,'mean_score':q.mean(),'std_score':q.std(),'jumlah_anomali':sum(q>=.5)})
    all_d=pd.concat(details,ignore_index=True); all_d.to_csv(OUT/'report_testing_harian_detail.csv',index=False); pd.DataFrame(summary).to_csv(OUT/'report_harian_ringkasan_pertemuan.csv',index=False); pd.DataFrame(stability).to_csv(OUT/'stabilitas_harian.csv',index=False)
    chosen=[]
    for status in ('Underperform','Outperform','Normal'):
        z=all_d[all_d.Status_Akhir==status].sort_values('Anomaly_Score',ascending=False)
        if len(z): chosen.append(z.iloc[0].Kode_Siswa)
    for k in all_d[all_d.Temporal_Masking_Effect].Kode_Siswa:
        if k not in chosen: chosen.append(k); break
    for k in all_d.Kode_Siswa:
        if len(chosen)>=5: break
        if k not in chosen: chosen.append(k)
    all_d[all_d.Kode_Siswa.isin(chosen)].to_csv(OUT/'report_sample_5_siswa.csv',index=False)
    gt=ROOT/'ground_truth_wali_kelas.csv'; proxy=not gt.exists()
    if proxy: pd.DataFrame({'Kode_Siswa':te.Kode_Siswa,'Nama_Lengkap_Siswa':te.Nama_Lengkap_Siswa,'Label_Biner':['']*64,'Label_Kelas':['']*64}).to_csv(OUT/'template_ground_truth_wali_kelas.csv',index=False); y=(te[fs(1)].min(1)<70).astype(int).to_numpy()
    else: y=pd.read_csv(gt).set_index('Kode_Siswa').loc[te.Kode_Siswa,'Label_Biner'].astype(int).to_numpy()
    s=scores(tr,te,1); st=details[0].Status_Akhir; yl=np.where(y==0,'Normal',np.where(st=='Outperform','Outperform','Underperform')); cm=confusion_matrix(yl,st,labels=['Normal','Underperform','Outperform']); auc=roc_auc_score(y,s) if len(set(y))>1 else np.nan; pr=average_precision_score(y,s) if len(set(y))>1 else np.nan
    report=f'''# Laporan Evaluasi Harian\n\n## Profil & Sebaran Dataset\nSlovin e = 5%; total aktual **195 siswa**: training=131 (67.18%), testing=64 (32.82%). Domain Afektif/SIKAP dikecualikan.\n\n## Konfigurasi & Stabilitas\nIsolationForest: n_estimators=200, max_samples=auto, contamination=auto, max_features=1.0, random_state=42. Stabilitas seed 5-9 dan estimator 50/100/200/300 tersimpan pada `stabilitas_harian.csv`.\n\n## Masking Effect\nPerbandingan harian t=1..8 terhadap rata-rata 8 pertemuan. `Temporal_Masking_Effect` menandai anomali harian tetapi normal pada agregat. Sampel ilustrasi: `report_sample_5_siswa.csv`.\n\n## Evaluasi\nReference: {"proxy KKM=70; ground truth wali kelas belum tersedia" if proxy else "ground_truth_wali_kelas.csv"}. AUC-ROC={auc:.6f}; AUC-PR={pr:.6f}.\n\nConfusion Matrix Tahap 2 (Normal, Underperform, Outperform):\n```\n{cm}\n```\nAccuracy={accuracy_score(y,s>=.5):.4f}; Precision={precision_score(y,s>=.5,zero_division=0):.4f}; Recall={recall_score(y,s>=.5,zero_division=0):.4f}; F1={f1_score(y,s>=.5,zero_division=0):.4f}.\n'''
    (OUT/'laporan_evaluasi_harian.md').write_text(report,encoding='utf-8')
if __name__=='__main__': main()
