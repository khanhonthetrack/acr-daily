// A long form as a few small steps, with Back and Next (the user, 26 Dec 2026: the mods' form first, src/modsendpage.js; then "do the same for
// other forms which are long"). Every form that makes an event has them: they share the builder (leaguepages.js BUILDER_JS), which puts its own
// parts and its page's into one stepper().
//
// Back and Next are always at the same place, the same size. The browser's back button goes a step back too. A step says what is missing when Next
// is pressed, at the field itself; the server checks everything again. The last step is a look at all of it, with an Edit beside each part.
//
//   stepper(box,{steps: [{id, name (in the bar), title, note, draw: function(section), check: function() -> what is wrong (a text, or
//       [text, field]) or nothing, sum: function() -> [what, a small line] for the last look, skip: function() -> true: not in this form,
//       keep: true: drawn once (its fields hold what was typed)}],
//     look: {name, title, note, draw: function(section) (more on the last look)}, send: {label, fn (this: the button)}, msg: the id of the line for
//     messages, edit: true (starts at the last look), onshow: function(id, first, last)})
//   -> {draw() (all but the kept ones again), go(id), loaded() (a file filled it in: on to the first part with something missing, else the last look)}
// Every step is in the page the whole time, the others hidden: so a form reads its fields as if it were one page.

import { tq } from './i18n.js';

/** Where you are (.stp), Back and Next (.nv), a line of the last look (.ln): the mods' form's too. --sc: the colour. */
export const STEPS_CSS = `
/* where you are: a piece of road for each step, driven up to here */
.stp{display:flex;gap:6px;margin:24px 0 14px;padding:0;list-style:none}
.stp li{flex:1;min-width:0}
.stp button{display:block;width:100%;padding:0;border:0;background:none;text-align:left;color:var(--fg3);font:600 13px/1.2 Barlow,sans-serif;cursor:pointer}
.stp button:before{content:'';display:block;height:4px;margin-bottom:8px;background:var(--line2)}
.stp .was button{color:var(--fg2)}.stp .was button:before{background:var(--sc,var(--acc))}
.stp .on button{color:var(--fg)}.stp .on button:before{background:var(--sc,var(--acc))}
.stp button[disabled]{cursor:default}.stp button:not([disabled]):hover{color:var(--fg)}
@media(max-width:560px){.stp span{display:none}.stp .on span{display:block;white-space:nowrap}}
.ln{display:flex;align-items:center;gap:16px;margin:0;padding:14px 0;border-top:1px solid var(--line)}.ln:last-child{border-bottom:1px solid var(--line)}
.ln>div{flex:1;min-width:0;overflow-wrap:anywhere;font-size:15px;line-height:1.45}.ln small{display:block;color:var(--fg3);font-size:13px;line-height:1.4}
.ln .btn{flex:none}
/* Back and Next: always here, always as wide */
.nv{display:flex;justify-content:space-between;gap:12px;margin:10px 0 0;padding:20px 0 0;border-top:1px solid var(--line)}
.nv .btn{min-width:150px;height:46px;padding:0 20px;text-align:center;font-size:15px;line-height:44px}
.wiz{max-width:980px}
.wiz .stepbox{border:1px solid var(--line);background:var(--panel);padding:26px}
.wiz section{min-height:330px}.wiz section[hidden]{display:none}
.wiz section>h2{margin:0;font:800 30px/1.05 'Barlow Condensed',sans-serif}
.wiz section>h2+.note{margin:8px 0 0}
/* labels, fields, choices: as any form has them, and as the mods' */
.wiz label{margin-top:20px}
.wiz label>span,.wiz .q{display:block;margin-bottom:7px;font:600 14px/1.3 Barlow,sans-serif;letter-spacing:0;text-transform:none;color:var(--fg)}
.wiz .q{margin:26px 0 10px}.wiz .q small{display:block;margin-top:3px;font-weight:400}
.wiz small{color:var(--fg3);font-size:13px;line-height:1.45}.wiz label>small{display:block;margin-top:7px}
.wiz input[type=text],.wiz input[type=number],.wiz input[type=time],.wiz input[type=datetime-local],.wiz select{height:44px;padding:0 12px;font-size:16px}
.wiz textarea{min-height:96px;padding:11px 12px;font-size:16px;line-height:1.4}
.wiz h3{margin:30px 0 0;font:600 17px/1.3 Barlow,sans-serif;letter-spacing:0;text-transform:none;color:var(--fg)}
.wiz .radio label{margin:0}.wiz .radio span{margin:0;padding:12px 16px;font-size:14px;color:var(--fg2)}.wiz .radio input:checked+span{color:var(--fg)}
.wiz .op{display:flex;gap:12px;align-items:flex-start;margin:0;padding:12px 14px;border:1px solid var(--line2);background:#0E0E10;cursor:pointer}.wiz .op+.op{border-top:0}
.wiz .op input,.wiz .tk input{flex:none;width:18px;height:18px;margin:1px 0 0;accent-color:var(--sc,var(--acc))}
.wiz .op>span,.wiz .tk>span{margin:0;font-weight:400;font-size:15px;line-height:1.35}.wiz .op small,.wiz .tk small{display:block;margin-top:2px}
.wiz .op.off{opacity:.5;cursor:default}
.wiz .tk{display:flex;gap:12px;align-items:flex-start;margin:12px 0 0;cursor:pointer}
.wiz .classes label>span{all:unset}
.wiz .day{margin-top:18px}.wiz .dayhead b{font:600 16px/1.2 Barlow,sans-serif;letter-spacing:0;text-transform:none}
.wiz .st input,.wiz .st select{height:40px!important;padding:0 8px!important;font-size:15px!important}
.wiz input,.wiz select{color-scheme:dark}
.wiz .st.hd{padding:12px 0 0;border:0;color:var(--fg3);font-size:13px}
@media(max-width:760px){.wiz .st.hd{display:none}}
.wiz .day{background:#0E0E10}
.wiz .bad{border-color:var(--bad)!important}.wiz .stepbox>.msg{min-height:20px;margin:16px 0 0}
.wiz .msg.bad{border:0}.wiz .lns{margin-top:20px}
.wiz .step-k{display:block;font:400 13px/1.4 Barlow,sans-serif;color:var(--fg3)}
.formcard:has(.wiz){padding:0;border:0;background:none}
/* (the coffee button would lie on Next) */
@media(max-width:900px){body:has(.wiz) #bmc-wbtn{display:none!important}}
@media(max-width:620px){.wiz .stepbox{padding:20px 14px}.wiz section{min-height:0}.nv .btn{flex:1;min-width:0}}
`;

export const STEPS_JS = () => `
function stepper(box,o){
  var AT=null,FAR=0,ONE=false,secs={},LOOK={id:'look',name:o.look.name,title:o.look.title,note:o.look.note};   // ONE: one part put right from the last look, then back to it
  box.innerHTML='';box.classList.add('wiz');
  var bar=el('ol','stp'),pane=el('div','stepbox'),hold=el('div'),er=el('div','msg'),nv=el('div','nv'),bk=el('button','btn ghost',${tq('Back')}),nx=el('button','btn');
  bk.type=nx.type='button';er.id=o.msg;er.setAttribute('role','alert');add(nv,bk,nx);add(pane,hold,er,nv);add(box,bar,pane);
  function list(){return o.steps.filter(function(s){return !(s.skip&&s.skip())}).concat([LOOK])}
  function step(id){return list().filter(function(s){return s.id===id})[0]}
  function start(){return o.edit?'look':list()[0].id}
  function paint(s){var n=secs[s.id];if(n&&s.keep)return;if(!n){n=secs[s.id]=el('section');n.hidden=true;n.setAttribute('data-step',s.id);hold.appendChild(n)}
    n.innerHTML='';n.appendChild(el('h2',null,s.title));if(s.note)n.appendChild(el('p','note',s.note));if(s===LOOK)look(n);else s.draw(n)}
  function look(n){var rows=el('div','lns');n.appendChild(rows);list().forEach(function(s){var x=s.sum&&s.sum();if(!x)return;var r=el('div','ln'),d=el('div'),b=el('button','btn ghost small',${tq('Edit')});
      b.type='button';b.setAttribute('aria-label',b.textContent+': '+s.name);b.onclick=function(){ONE=true;go(s.id)};
      add(d,el('span','step-k',s.name),x[0]||'–');if(x[1])d.appendChild(el('small',null,x[1]));add(r,d,b);rows.appendChild(r)});
    if(o.look.draw)o.look.draw(n)}
  function say(m,at){[].forEach.call(hold.querySelectorAll('.bad'),function(x){x.classList.remove('bad')});msg(o.msg,m?m.charAt(0).toUpperCase()+m.slice(1):'');
    if(at){at.classList.add('bad');if(at.focus)at.focus()}return !!m}
  // what is still missing on a step, said at the field itself -> true: not on to the next one yet
  function wrong(s){var w=s.check&&s.check();if(!w)return false;return typeof w==='string'?say(w):say(w[0],w[1])}
  function road(){var S=list(),at=S.map(function(s){return s.id}).indexOf(AT);bar.innerHTML='';S.forEach(function(s,i){var li=el('li',i===at?'on':i<at?'was':''),x=el('button');x.type='button';x.appendChild(el('span',null,s.name));
      x.setAttribute('aria-label',(i+1)+'. '+s.name);if(i===at)x.setAttribute('aria-current','step');x.disabled=i>FAR;x.onclick=function(){if(nx.disabled)return;if(i<at||!wrong(step(AT))){ONE=false;go(s.id)}};li.appendChild(x);bar.appendChild(li)})}
  function show(id){var S=list(),i=S.map(function(s){return s.id}).indexOf(id);if(i<0){i=0;id=S[0].id}AT=id;FAR=Math.max(FAR,o.edit?S.length:i);
    if(id==='look'){ONE=false;paint(LOOK)}
    Object.keys(secs).forEach(function(k){secs[k].hidden=k!==id});say('');road();
    var last=id==='look';bk.style.visibility=i||ONE?'':'hidden';nx.textContent=last?o.send.label:ONE?${tq('Done')}:${tq('Next')};if(o.onshow)o.onshow(id,i===0,last)}
  // (each step a page of the browser's history: its back button goes one back, not off the page)
  function go(id){if(id===AT)return;show(id);history.pushState({step:id},'');var y=bar.getBoundingClientRect().top+scrollY-90;if(scrollY>y)scrollTo(0,Math.max(0,y))}
  window.addEventListener('popstate',function(e){if(!nx.disabled&&box.isConnected)show(e.state&&e.state.step||start())});
  bk.onclick=function(){if(nx.disabled)return;var S=list(),i=S.indexOf(step(AT));if(ONE)go('look');else if(i)go(S[i-1].id)};
  nx.onclick=function(){var s=step(AT),S=list();if(wrong(s))return;if(AT!=='look'){go(ONE?'look':S[S.indexOf(s)+1].id);return}
    // (all of it once more before it goes)
    var bad=S.filter(function(x){return x.check&&x.check()})[0];if(bad){ONE=true;show(bad.id);history.pushState({step:bad.id},'');wrong(bad);return}
    say('');o.send.fn.call(nx)};
  // (Enter in a field: Next, as in any form; not on the last look, nor where the field has its own use for it)
  box.addEventListener('keydown',function(e){var x=e.target;if(e.key!=='Enter'||e.defaultPrevented||e.isComposing||AT==='look'||x.tagName!=='INPUT'||/^(checkbox|radio|file|button)$/.test(x.type))return;e.preventDefault();x.blur();nx.onclick()});
  // (put right: no longer red)
  box.addEventListener('input',function(){if(er.textContent&&AT!=='look')say('')});
  function draw(){o.steps.forEach(function(s){if(!(s.skip&&s.skip()))paint(s)});var one=ONE;show(AT||start());if(one&&AT!=='look'){ONE=true;bk.style.visibility='';nx.textContent=${tq('Done')}}}
  function loaded(){FAR=list().length;ONE=false;var bad=list().filter(function(x){return x.check&&x.check()})[0],to=bad?bad.id:'look';if(to===AT)show(to);else go(to)}
  return {draw:draw,go:go,loaded:loaded}}
`;
