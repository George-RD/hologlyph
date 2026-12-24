"""Put the host inside a copy of the live head, so that it plays a scene on the
head's own clock. Usage: standin.py <copied project> <script.json> <speech.bin>

The player moves time on by a frame for every value it is given from outside, so
streaming a mouth at it, sixteen values a frame, runs the head ten times too
fast and in fits and starts. An app does not do that; only the test did."""
import json, shutil, sys
where, script, speech = sys.argv[1:4]
plan = json.load(open(script)); shutil.copy(speech, where + '/speech.bin')
code = open(where + '/main.as').read(); scene = open(where + '/scene.rml').read()
def swap(text, a, b):
    assert text.count(a) == 1, a
    return text.replace(a, b)
lines = []
for n, (at, change) in enumerate(plan):
    if at == 0: continue   # the player sets these before the first frame
    acts = []
    for key, value in change.items():
        if key == 'say': acts.append(f'this.sayFrom = {value[0]}; this.sayTo = {value[1]}; this.sayAt = {at};')
        elif key == 'blink': acts.append('this.face.blink();')
        else: acts.append(f'if (this.{key} != null) this.{key}!.value = {json.dumps(value)};')
    if acts: lines.append(f'        if (now >= {at} && was < {at}) {{ {" ".join(acts)} }}')
code = swap(code, '    override direct(dt: f32): void {\n', '''    speech: Float32Array = new Float32Array(0);
    sayFrom: f32 = 0;
    sayTo: f32 = -1;
    sayAt: f32 = 0;
    host(now: f32, was: f32): void {
''' + '\n'.join(lines) + '''
        let from = this.sayFrom + now - this.sayAt, i = <i32>(from * 60) * 16;
        let on = from < this.sayTo && i >= 0 && i + 15 < this.speech.length;
        for (let k = 0; k < 15; k++) this.heardSay[k] = on ? this.speech[i + k] : 0;
        this.heardSay[15] = on ? this.speech[i + 15] : 0;
    }
    heardSay: Float32Array = new Float32Array(16);
    override direct(dt: f32): void {
        this.host(this.clock, this.clock - dt);
''')
code = code.replace('this.num(this.mouth[i], 0)', 'this.heardSay[i]').replace('this.num(this.voiceIn, 0)', 'this.heardSay[15]')
code = swap(code, '        return super.init(context);\n', '''        let speech = context.blob("speech");
        if (speech != null) this.speech = Float32Array.wrap(speech.toArrayBuffer());
        return super.init(context);
''')
scene = swap(scene, '<BlobAsset file="face.bin" name="face" id="0:82"/>', '<BlobAsset file="face.bin" name="face" id="0:82"/>\n    <BlobAsset file="speech.bin" name="speech" id="0:982"/>')
open(where + '/main.as', 'w').write(code); open(where + '/scene.rml', 'w').write(scene)
