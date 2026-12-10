import pandas as pd, numpy as np, json, subprocess
from proy import *
t0=len(v)-1
pick=analogs(t0); P=fan(t0,pick)
q=np.percentile(P,[10,25,50,75,90],axis=0)
rows=[]
for k in range(-66,1):
    rows.append(dict(fecha=idx[t0+k].strftime('%Y-%m-%d'),dia=k,observado=round(float(v[t0+k]),2),p10=None,p25=None,mediana=None,p75=None,p90=None))
for h in range(1,HMAX+1):
    f=(idx[t0]+pd.Timedelta(days=h)).strftime('%Y-%m-%d')
    rows.append(dict(fecha=f,dia=h,observado=None,**{n:round(float(q[i,h]),2) for i,n in enumerate(['p10','p25','mediana','p75','p90'])}))
rows[66].update(p10=round(float(v[t0]),2),p25=round(float(v[t0]),2),mediana=round(float(v[t0]),2),p75=round(float(v[t0]),2),p90=round(float(v[t0]),2))
code={f:open(f).read() for f in ['enso.py','proy.py','build_proy.py']}
meta=[{"label":"Método","value":"Análogos: los 15 años con El Niño cuya trayectoria de los 60 días previos (forma y nivel), en la misma época (±30 días), más se parece a la actual. A cada uno se le suma el cambio que tuvo el río en los 240 días siguientes al nivel de hoy."},
      {"label":"Entrada","value":"nivel_rio_asuncion_1904_2026.csv (DMH, hasta 09/12/2026)"}]+[{"label":f,"value":c,"type":"code","lang":"python"} for f,c in code.items()]
json.dump({"rows":rows,"meta":meta},open('proyeccion.json','w'),ensure_ascii=False)
A=[]
for dist,t in pick:
    s=v[t:t+HMAX+1]-v[t]+v[t0]; ss=v[t:t+HMAX+1]
    temporada=f"{yr[t] if idx[t].month>=8 else yr[t]-1}-{str((yr[t] if idx[t].month>=8 else yr[t]-1)+1)[2:]}"
    A.append(dict(temporada=temporada,fecha_analoga=idx[t].strftime('%Y-%m-%d'),parecido=round(float(dist),2),nivel_ese_dia_m=round(float(v[t]),2),
       pico_real_240d_m=round(float(ss.max()),2),pico_ajustado_240d_m=round(float(s.max()),2),fecha_pico_real=(idx[t+int(ss.argmax())]).strftime('%Y-%m-%d'),
       supera_5_5=bool(s.max()>5.5),supera_7=bool(s.max()>7),supera_8=bool(s.max()>8)))
pd.DataFrame(A).to_csv('analogos.csv',index=False); print(pd.DataFrame(A).to_string())
