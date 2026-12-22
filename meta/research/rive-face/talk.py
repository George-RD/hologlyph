"""A harder speech test: talk.py <dir>. Writes talk.bin (as speech.bin) and talk.wav."""
import re, sys
src = open('voice.py').read()
lines = [(0.6,"Hello! I have been practising."),(3.2,"Peter baked five fresh blueberry muffins."),(6.6,"Would you like to hear a secret?"),(9.2,"I can smile while I talk now."),(11.9,"Oh! Look over there. Maybe we should move."),(15.6,"Mmm. That is beautiful, my friend.")]
src = re.sub(r'LEN = [\d.]+', 'LEN = 19.6', src)
src = re.sub(r'LINES = \[.*?\]\n', lambda m: 'LINES = '+repr(lines)+'\n', src, flags=re.S)
src = src.split('rng = np.random')[0].replace('/speech.bin','/talk.bin')
src += '''
wet = np.zeros(n)
for d, g in ((.031,.2),(.047,.15),(.083,.1)):
    k = int(d*SR); wet[k:] += voice[:-k]*g
mix = voice*.85+wet; mix /= abs(mix).max()/.9
w = wave.open(out + "/talk.wav", "wb"); w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((mix*32767).astype("<i2").tobytes())
on = np.flatnonzero(track[:,15]>.05)/60; print(len(track), [ (round(a,2)) for a in on[np.r_[True,np.diff(on)>.3]]])
'''
exec(src)
