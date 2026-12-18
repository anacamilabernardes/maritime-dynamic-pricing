import csv, json
from pathlib import Path

root = Path(__file__).parent
with open(root / "data/scenarios.csv") as f:
    rows = list(csv.DictReader(f))
(root / "index.html").write_text(
    """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Cabotage | Booking decision</title>
<style>
*{box-sizing:border-box}body{margin:auto;max-width:970px;background:#f0f5f6;color:#0e3047;font:17px/1.45 system-ui;padding:4vw}
header{color:#007168;letter-spacing:2px;font-weight:700;font-size:13px}h1{font-size:clamp(28px,5vw,45px);line-height:1.12;margin:20px 0 10px}
section{background:white;border-radius:15px;padding:24px;margin:18px 0}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(205px,1fr));gap:20px}
input,select{width:100%;font:inherit;color:inherit;margin-top:8px;padding:10px;border:1px solid #a8bdc6;border-radius:7px;background:white}
strong{display:block;font-size:28px}small{color:#496373}#decision{background:#0e3047;color:white}
#action{color:#81ead2;letter-spacing:2px}#gain{font-size:38px}p{margin:10px 0}
.bar{height:14px;margin:6px 0 14px;background:#008577;border-radius:3px}
</style>
<header>MARITIME PRICING &nbsp; / &nbsp; SYNTHETIC CASE STUDY</header>
<h1>Reserve 50 TEU or wait?</h1>
<p>Santos → Rio de Janeiro → Salvador → Suape &nbsp; · &nbsp; 20 days to departure</p>
<section class="grid"><label>Offer in BRL per TEU<input id="price" type="number" value="2650" min="0" step="10"></label>
<label>Operating scenario<select id="scenario"><option value="0">Demand −25%</option><option value="1" selected>Base case</option><option value="2">Demand +25%</option><option value="3">Variable costs +20%</option></select></label></section>
<section id="decision"><strong id="action"></strong><strong id="gain"></strong>Expected contribution from accepting minus declining</section>
<section><div class="grid"><div>Break-even per TEU<strong id="floor"></strong></div><div>Future margin displaced<strong id="lost"></strong></div></div>
<hr style="border:1px solid #edf2f4;margin:22px 0">Accept · <b id="a"></b><div class="bar" id="ab"></div>Decline · <b id="b"></b><div class="bar" id="bb" style="background:#507390"></div></section>
<small>Offline scenario explorer · BRL · Synthetic inputs. Each scenario uses precomputed booking limits. Changing the offer updates only the block contribution. Assumes 8% cancellation risk, no resale and no overbooking. The threshold is a reservation price, not a market quote.</small>
<script>
const rows=ROWS;
const el=id=>document.getElementById(id), money=v=>v.toLocaleString('pt-BR',{style:'currency',currency:'BRL'});
function render(){
const r=rows[+el('scenario').value],p=+el('price').value;
const b=+r.decline_margin,a=b+(+r.gain_vs_decline)+46*(p-2650);
for(const [key,val] of Object.entries({a,b,gain:a-b,lost:+r.opportunity_cost,floor:+r.floor_per_teu}))el(key).textContent=money(val);
el('action').textContent=a>=b?'ACCEPT':'DECLINE';
el('action').style.color=a>=b?'#81ead2':'#ffd89a';
for(const [key,val] of [['ab',a],['bb',b]])el(key).style.width=Math.max(0,100*val/Math.max(a,b))+'%';
}render();el('price').oninput=el('scenario').onchange=render;
</script></html>""".replace(
        "ROWS", json.dumps(rows)
    )
)
