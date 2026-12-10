import sys, numpy as np
from PIL import Image
def decode(path, C=3, VW=1024, VH=768):
    im = np.asarray(Image.open(path).convert('L')).astype(float)
    s = im.shape[1] / VW; cols, rows = VW // C, VH // C
    ys = ((np.arange(rows) + 0.5) * C * s).astype(int); xs = ((np.arange(cols) + 0.5) * C * s).astype(int)
    bits = (im[np.ix_(ys, xs)] < 128).astype(np.uint8).ravel()
    hdr = lambda a: int(''.join(map(str, bits[a:a+32])), 2)
    idx, n = hdr(0), hdr(32)
    return idx, n, np.packbits(bits[64:64 + 8*n]).tobytes()
if __name__ == '__main__':
    for p in sys.argv[1:]:
        i, n, d = decode(p); print(p.split('/')[-1], 'chunk', i, 'bytes', n, len(d), d[:4].hex())
