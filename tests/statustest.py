# STATUS regression. Feed live equipment bytes through the Link test bridge.
import json, subprocess, sys
from pathlib import Path
import fu
root = Path(fu.HOME)
out = Path(sys.argv[1]) if len(sys.argv)>1 else root/'status'
out.mkdir(exist_ok=True)
CASES = {'none': (0, 0, 0), 'b1': (1, 0, 0), 'b3': (3, 0, 0), 'b1F': (0x1F, 0, 0), 'b2': (2, 0, 0), 'b4': (4, 0, 0), 'b8': (8, 0, 0), 'b10': (0x10, 0, 0), 'b15': (0x15, 0, 0),
         'w1': (0, 1, 0), 'w2': (0, 2, 0), 'w3': (0, 3, 0), 'wF': (0, 0xF, 0), 'w5': (0, 5, 0), 'w9': (0, 9, 0), 'w4': (0, 4, 0), 'w10': (0, 0x10, 0), 'w20': (0, 0x20, 0), 'w30': (0, 0x30, 0), 'w33': (0, 0x33, 0),
         's10': (0, 0, 0x10), 's20': (0, 0, 0x20), 's30': (0, 0, 0x30), 'm40': (0, 0, 0x40), 'm1': (0, 0, 1), 'm41': (0, 0, 0x41), 'm4F': (0, 0, 0x4F), 'm2': (0, 0, 2), 'm4': (0, 0, 4), 'm8': (0, 0, 8), 'm44': (0, 0, 0x44), 'm80': (0, 0, 0x80),
         'all': (0x1F, 0x3F, 0x7F)}
CASES.update(n1=(31,63,127), n2=(31,63,127), n3=(31,63,127))
script = r'''
(function(cases){
  const text=FG.text;
  for (const tabSize of [0,1,2]) {
  onMenu({opts:{tabSize:tabSize}});
  let calls=[];
  FG.text=function(ctx,s,x,y,col,scale){
    calls.push([String(s),Math.round(x),Math.round(y),FG.width(s)*(scale||1),5*(scale||1)]);
    return text.apply(this,arguments);
  };
  function check(ok,msg){if(!ok)throw Error(msg)}
  for (const [key,[b,w,s]] of Object.entries(cases)){
    __iw.set([b,w,s,4],0x131a);
    const values={n1:[5,99,3,15,2,12],n2:[1234,2099,25,250,74,74],n3:[7,1099,100,100,9,10]};
    const v=values[key]||[2099,2099,250,250,74,74];
    __iw.set(v.slice(0,4).flatMap(n=>[n&255,n>>8]).concat(v.slice(4)),0x1310);
    __iw.set([1,0,9,8,4,3,2,1],0x8d7);        // smallest first: 12'34"89 (0.32; tests/esctest.py has the game's own)
    calls=[];
    __fu.tick();
    const labels=calls.map(q=>q[0]), has=t=>labels.includes(t);
    const pop=n=>n.toString(2).split('1').length-1;
    check(has(pop(b)+'/5') && has(pop(w&15)+'/4') &&
          has((pop(w&48)+pop(s&48))+'/4') && has(pop(s&79)+'/5'),key+' groups');
    check(has('/ '+v[1]) && has('/ '+v[3])===!!(w&1) &&
          has('/ '+v[5])===((w&48)===48) && has('12:34'),key+' meters');
    let [W,H]=__fu.size();
    const pane=calls.filter(q=>q[2]<__fu.layout().tabY);
    pane.forEach(([t,x,y,a,b],i)=>{
      check(x>=0 && x+a<=W && y>=0 && y+b<=H,key+' bounds '+t);
      for(const [u,l,m,c,d] of pane.slice(i+1))
        check(x+a<=l||l+c<=x||y+b<=m||m+d<=y,key+' overlap '+t+' / '+u);
    });
  }
  FG.text=text;
  }
})(CASES);
'''.replace('CASES',json.dumps(CASES))
for size in ['1280x960','512x480','675x776','1920x1080']:
    cmd=[sys.executable,str(Path(__file__).with_name('linktest.py')),root/'rom.gba',
         root/'sweep_early/1_04.bin',out/size,'--size',size,'--tabs','status','--wait','500','--js',script]
    log=subprocess.check_output(cmd,text=True)
    if 'ERR ' in log: raise RuntimeError(log)
    print('PASS',size,len(CASES))
