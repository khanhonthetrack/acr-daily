// "Are you sure?" without a window (issue #241; the user, 30 Dec 2026: remove them). The button is the answer: what can be done again or put back just
// happens. Only where something is lost that can't be got back (credits, a deletion, somebody else's place) one line comes up beside the button, and
// the second press on it does it. Never the browser's own confirm() (test/sure.test.mjs).
//
//   b.onclick=function(){if(!sure(this,'Delete it?'))return; ...}

/** Its look: beside the button, over the page. */
export const SURE_CSS = `
.sure{position:absolute;z-index:90;max-width:320px;padding:12px 14px;border:1px solid var(--bad,#F5474D);background:#17171A;box-shadow:0 10px 30px rgba(0,0,0,.5);color:var(--fg,#fff);font:400 14px/1.45 Barlow,sans-serif;text-transform:none;letter-spacing:0;white-space:pre-line}
.sure b{display:block;margin-top:6px;color:var(--bad,#F5474D);font-weight:600}
.sureb{outline:2px solid var(--bad,#F5474D)!important;outline-offset:2px}
`;

/** sure(button, text) -> true on the second press within 9 s (not the second click of a double click). again: "Press again..." in the page's language. */
export const sureJs = (again) => `
var SURE=null;
function unsure(){if(!SURE)return;clearTimeout(SURE.off);SURE.box.remove();SURE.b.classList.remove('sureb');SURE=null}
function sure(b,text){var now=Date.now();
  if(SURE&&SURE.b===b&&SURE.text===text){if(now-SURE.at<350)return false;unsure();return true}
  unsure();var q=document.createElement('div'),s=document.createElement('b');q.className='sure';q.setAttribute('role','alert');q.textContent=text;s.textContent=${again};q.appendChild(s);document.body.appendChild(q);
  var r=b.getBoundingClientRect(),w=q.offsetWidth,h=q.offsetHeight,up=r.bottom+8+h>innerHeight&&r.top-8-h>0;
  q.style.left=Math.max(12,Math.min(r.left,document.documentElement.clientWidth-w-12))+scrollX+'px';q.style.top=(up?r.top-8-h:r.bottom+8)+scrollY+'px';
  b.classList.add('sureb');SURE={b:b,text:text,at:now,box:q,off:setTimeout(unsure,9000)};return false}
document.addEventListener('click',function(e){if(SURE&&!SURE.b.contains(e.target)&&!SURE.box.contains(e.target))unsure()},true);
document.addEventListener('keydown',function(e){if(e.key==='Escape')unsure()});
`;
