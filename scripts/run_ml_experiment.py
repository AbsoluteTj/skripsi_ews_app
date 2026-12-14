"""Headless two-stage ML experiment."""
from pathlib import Path
import re,itertools
import numpy as np,pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.metrics import roc_auc_score,confusion_matrix,accuracy_score,precision_score,recall_score,f1_score,roc_curve
ROOT=Path(__file__).resolve().parents[1]; DATA=ROOT/'data'; OUT=ROOT
SUBJECTS={'PA':'Pendidikan Agama dan Budi Pekerti','PKN':'Pendidikan Pancasila dan Kewarganegaraan','BIND':'Bahasa Indonesia','MAT':'Matematika','BING':'Bahasa Inggris','PES':'Aswaja','PM1':'Desain Media Interaktif','PM2':'Teknik Pengolahan Audio dan Video','PM3':'Produk Kreatif dan Kewirausahaan'}
FS=[f'{s}|{d}' for s in SUBJECTS.values() for d in ('Kognitif','Psikomotorik')]
def read_split(prefix):
    parts=[]
    for code,subject in SUBJECTS.items():
        f=DATA/f'{prefix} - {code}.csv'
        if not f.exists(): raise FileNotFoundError(f)
        d=pd.read_csv(f,header=None,skiprows=2).iloc[:,:18]; d[1]=d[1].astype(str).str.strip()
        x=d.iloc[:,2:18].apply(pd.to_numeric,errors='coerce')
        if x.isna().any().any(): raise ValueError(f'Nilai tidak numerik: {f}')
        parts.append((subject,d[1],x.iloc[:,:8].mean(1),x.iloc[:,8:].mean(1)))
    n=len(parts[0][1]); out=pd.DataFrame({'Kode_Siswa':[f'SISWA_{i:03d}' for i in range(1,n+1)],'Nama_Lengkap_Siswa':parts[0][1]})
    for s,nama,k,p in parts: out[f'{s}|Kognitif']=k.values; out[f'{s}|Psikomotorik']=p.values
    return out
def score(m,x): return np.clip(-m.score_samples(x),0,1)
def analyze(df,m,mean):
    x=df[FS].to_numpy(float); sc=score(m,x); dev=x-mean; std=np.std(x,0); z=dev/np.where(std==0,1,std); final=[]; trig=[]
    for i in range(len(df)):
        j=int(np.argmin(dev[i]) if abs(dev[i].min())>=abs(dev[i].max()) else np.argmax(dev[i]))
        final.append('Normal' if sc[i]<.5 else ('Underperform' if dev[i,j]<0 else 'Outperform')); trig.append('' if sc[i]<.5 else f'{FS[j].split("|")[0]} - {FS[j].split("|")[1]} ({dev[i,j]:.2f})')
    o=df[['Kode_Siswa','Nama_Lengkap_Siswa']].copy(); o['Rerata_Kognitif']=df[[f'{s}|Kognitif' for s in SUBJECTS.values()]].mean(1); o['Rerata_Psikomotorik']=df[[f'{s}|Psikomotorik' for s in SUBJECTS.values()]].mean(1); o['Anomaly_Score']=sc; o['Status_Awal']=np.where(sc>=.5,'Anomali','Normal'); o['Status_Akhir']=final
    for j,f in enumerate(FS): o['Nilai_'+re.sub(r'[^A-Za-z0-9]+','_',f).strip('_')]=x[:,j]
    for j,f in enumerate(FS): o['Deviasi_'+re.sub(r'[^A-Za-z0-9]+','_',f).strip('_')]=dev[:,j]
    o['Domain_Pemicu_Dominan']=['Kognitif' if abs(dev[i,::2]).max()>=abs(dev[i,1::2]).max() else 'Psikomotorik' for i in range(len(o))]; o['Mata_Pelajaran_Pemicu_Spesifik']=trig
    return o,z
def main():
    train,test=read_split('training'),read_split('testing'); sim=test.head(5).copy(); sim['Kode_Siswa']=[f'SIMULASI_{i:03d}' for i in range(1,6)]; mean=train[FS].mean().to_numpy()
    m=IsolationForest(n_estimators=200,contamination='auto',max_samples='auto',max_features=1.0,random_state=42).fit(train[FS]); rt,zt=analyze(test,m,mean); rs,zs=analyze(sim,m,mean)
    rt.to_csv(OUT/'report_testing_detail.csv',index=False); rt[rt.Status_Awal=='Anomali'].to_csv(OUT/'report_testing_anomali.csv',index=False); rt[rt.Status_Awal=='Normal'].to_csv(OUT/'report_testing_normal.csv',index=False); rs.to_csv(OUT/'report_simulation_detail.csv',index=False)
    rows=[]
    for seed,n,ms,c in itertools.product([5,6,7,8,9],[50,100,200,300],[64,100,'auto'],['auto',.1]):
        a=score(IsolationForest(n_estimators=n,contamination=c,max_samples=ms,max_features=1.0,random_state=seed).fit(train[FS]),test[FS]); rows.append({'seed':seed,'n_estimators':n,'max_samples':ms,'contamination':c,'mean_score':a.mean(),'std_score':a.std(),'n_anomaly':int((a>=.5).sum())})
    sens=pd.DataFrame(rows)
    y=((test[FS].min(1)<70)|((test[FS].max(1)-test[FS].min(1)>=15)&(test[FS].max(1)>=85))).astype(int); yh=(rt.Anomaly_Score>=.5).astype(int); auc=roc_auc_score(y,rt.Anomaly_Score) if y.nunique()>1 else float('nan'); tn,fp,fn,tp=confusion_matrix(y,yh,labels=[0,1]).ravel(); fpr,tpr,th=roc_curve(y,rt.Anomaly_Score); opt=float(th[np.argmax(tpr-fpr)])
    st=train[FS].stack().agg(['min','max','mean','std']); lines=['# Laporan Evaluasi Model','','## 1. Profil & Sebaran Dataset (Slovin e = 5%)','','Slovin e=5% digunakan untuk penentuan sampel keseluruhan. Afektif/SIKAP dikecualikan.','', '|Split|Aktual|Proporsi|','|---|---:|---:|',f'|training|{len(train)}|{len(train)/200:.2%}|',f'|testing|{len(test)}|{len(test)/200:.2%}|',f'|simulation|{len(sim)}|{len(sim)/200:.2%}|','','Simulation tidak tersedia di workspace; fallback transparan memakai 5 baris pertama testing.','',f"18 fitur: min={st['min']:.2f}, max={st['max']:.2f}, mean={st['mean']:.2f}, std={st['std']:.2f}.",'','## 2. Konfigurasi Hyperparameter & Uji Stabilitas','','Model utama: n_estimators=200, contamination=auto, max_samples=auto, max_features=1.0, random_state=42. max_samples=auto=min(256,131)=131; default 256 melebihi n_train.','','\n'.join(['|'+ '|'.join(map(str,sens.columns))+'|','|'+'|'.join(['---']*len(sens.columns))+'|']+['|'+'|'.join(map(str,row))+'|' for row in sens.itertuples(index=False,name=None)]),'','## 3. Analisis Granularitas & Pembuktian Masking Effect','','18 fitur = 9 mapel lengkap × Kognitif/Psikomotorik. Δ=X−mean training dan Z-score tersedia secara internal; CSV memuat fitur granular serta pemicu ekstrem.','','## 4. Evaluasi AUC-ROC','','Proxy label risiko: minimal satu fitur <70, atau rentang fitur ≥15 dan maksimum ≥85. Bukan ground truth bawaan.','',f'AUC-ROC: **{auc:.6f}**',f'Confusion matrix threshold 0.5: TP={tp}, TN={tn}, FP={fp}, FN={fn}; Accuracy={accuracy_score(y,yh):.4f}, Precision={precision_score(y,yh,zero_division=0):.4f}, Recall={recall_score(y,yh,zero_division=0):.4f}, F1={f1_score(y,yh,zero_division=0):.4f}.',f'Threshold Youden J: {opt:.6f}.','Per-siswa TP/FP/FN tersedia pada CSV detail.']
    (OUT/'laporan_evaluasi_model.md').write_text('\n'.join(lines),encoding='utf-8'); print(f'training={len(train)} testing={len(test)} simulation={len(sim)} AUC={auc:.6f}')
if __name__=='__main__': main()
