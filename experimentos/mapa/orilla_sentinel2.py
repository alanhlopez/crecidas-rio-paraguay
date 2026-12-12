# Para cada imagen Sentinel-2 sin nubes: agua observada (NDWI) en la grilla del DEM; altura del DEM en la orilla; nivel que mejor separa agua/tierra.
import sys, numpy as np, pandas as pd, rasterio, warnings
from rasterio.warp import reproject, Resampling
from scipy import ndimage
warnings.filterwarnings('ignore')
D='/private/tmp/claude-501/-Users-alanlopez-Documents-scripts-gobierno-crecidas-rio-paraguay/83911281-f8c4-4ad8-8de1-6fa3bdfd3d35/scratchpad/'
a=np.load(D+'dem/crop.npy'); wbm=np.load(D+'dem/wbm.npy'); edm=np.load(D+'dem/edm.npy')
W,S_,E,N=-57.70,-25.37,-57.54,-25.22; ny,nx=a.shape
dst_t=rasterio.transform.from_bounds(W,S_,E,N,nx,ny)
# lados: componente de tierra que contiene el centro de Asunción
tierra=wbm==0; lab,_=ndimage.label(tierra)
r0=int((N+25.29)/(N-S_)*ny); c0=int((-57.60-W)/(E-W)*nx); lado_asu=lab==lab[r0,c0]
np.save(D+'dem/lado_asu.npy',lado_asu)
c=pd.read_csv(D+'s2/candidatas.csv'); c=c[c.nube<1]
c['bin']=(c.nivel*2).round()/2
sel=c.sort_values('nube').groupby('bin').head(1).sort_values('nivel')
out=[]
for _,r in sel.iterrows():
    bands={}
    for k in ['green','nir','scl']:
        with rasterio.Env(AWS_NO_SIGN_REQUEST='YES', GDAL_DISABLE_READDIR_ON_OPEN='EMPTY_DIR'):
            with rasterio.open(r[k]) as s:
                dst=np.zeros((ny*3,nx*3),'float32')
                reproject(rasterio.band(s,1),dst,src_transform=s.transform,src_crs=s.crs,dst_transform=rasterio.transform.from_bounds(W,S_,E,N,nx*3,ny*3),dst_crs='EPSG:4326',resampling=Resampling.nearest)
                bands[k]=dst
    nd=(bands['green']-bands['nir'])/(bands['green']+bands['nir']+1e-6)
    agua=(nd>0).reshape(ny,3,nx,3).mean(axis=(1,3))
    nube=np.isin(bands['scl'],[3,8,9,10]).reshape(ny,3,nx,3).mean(axis=(1,3))>0
    ok=(edm==1)&(~nube)
    # zona de estudio: celdas no editadas a <= 1,5 km (50 celdas) del cauce
    rio=wbm==3; dist=ndimage.distance_transform_edt(~rio); zona=ok&(dist<=50)
    res=dict(fecha=r.fecha,nivel=r.nivel,id=r.id)
    for lado,m in [('asu',zona&lado_asu),('chaco',zona&~lado_asu),('todo',zona)]:
        borde=m&(agua>0.3)&(agua<0.7)
        res[f'orilla_{lado}_n']=int(borde.sum()); res[f'orilla_{lado}_med']=float(np.median(a[borde])) if borde.sum()>20 else np.nan
        # mejor umbral: z que maximiza acuerdo (agua>=0.5 vs a<=z)
        obs=agua[m]>=0.5; h=a[m]; zs=np.arange(52,66,0.05)
        acc=[((h<=z)==obs).mean() for z in zs]; res[f'zfit_{lado}']=float(zs[int(np.argmax(acc))]); res[f'acc_{lado}']=float(max(acc))
    out.append(res); print({k:(round(v,2) if isinstance(v,float) else v) for k,v in res.items() if k!='id'}, flush=True)
    np.save(D+f's2/agua_{r.fecha}.npy',agua.astype('float16'))
pd.DataFrame(out).to_csv(D+'s2/orilla.csv',index=False)
