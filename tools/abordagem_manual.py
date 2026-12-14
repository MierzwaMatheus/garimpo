#!/usr/bin/env python3
"""Página local para abordar os leads à mão (sem o gateway do WhatsApp).

Uma ficha por empresa sem site próprio, na ordem do foco site + Google Meu Negócio, com link do
WhatsApp, a 1ª mensagem e a mensagem do diagnóstico (botão de copiar) e o "enviado" guardado no navegador.

Uso: python3 tools/abordagem_manual.py [saida.html] [id da busca]   (padrão: exports/abordagem.html, todas as buscas)
"""
import html, json, os, sqlite3, sys, urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import garimpo as g  # noqa: E402  (só funções; o servidor não sobe no import)


SAMURAI = "https://www.mmlo.app/portfolio/samurai-gestao-de-oficina"


def acompanhamento(d):
    """Conversa de acompanhamento para oficina: o sistema entra depois do site."""
    moto = "moto" in f"{d.get('category')} {d.get('categories')} {d.get('title')}".lower()
    v = "da moto" if moto else "do carro"
    return ("Aproveitando: além do site, eu também faço sistema pra oficina. "
            f"Na Samurai, que é de motos, o orçamento sai na hora no tablet, com as fotos {v}, e vira ordem de serviço com um clique. "
            "As fotos de entrada e saída vão junto na OS, e isso quase acabou com a discussão de peça faltando ou que chegou quebrada. "
            "Na Ramirez ainda tem a fila da oficina na TV, atualizando sozinha.\n\n"
            f"Se quiser, te mostro funcionando em 15 minutos, sem compromisso. Dá uma olhada: {SAMURAI}")


def nota_foco(d, i):
    rev, rat = int(i.get("reviews") or 0), float(i.get("rating") or 0)
    s = 30 if i["site_kind"] == "nenhum" else 22
    s += min(rev, 150) / 150 * 25
    s += 10 if rat >= 4.5 else 5 if rat >= 4 else 0
    s += 15 if i.get("mobile") else 5 if i.get("tel") else -30
    s += 5 * (not d.get("open_hours")) + 5 * (not (d.get("descriptions") or d.get("about")))
    s += 8 if rev < 20 else 0
    return round(s)


def lacunas(d, i):
    out = ["sem site" if i["site_kind"] == "nenhum" else f"só {i['site_kind']}"]
    if not d.get("open_hours"):
        out.append("sem horário no Google")
    if not (d.get("descriptions") or d.get("about")):
        out.append("sem descrição no Google")
    if int(i.get("reviews") or 0) < 30:
        out.append(f"{i.get('reviews') or 0} avaliações")
    return out


def main():
    dest = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "exports", "abordagem.html")
    c = sqlite3.connect(os.path.join(ROOT, "data", "garimpo.db"))
    mp = os.path.join(ROOT, "data", "marca.json")  # nota 0 a 3 de cuidado com a marca, dada olhando a foto de capa do Google
    marca = json.load(open(mp)) if os.path.isfile(mp) else {}
    c.row_factory = sqlite3.Row
    cards = []
    hunt = sys.argv[2] if len(sys.argv) > 2 else None
    sql = "SELECT key, data, intel, diag_slug FROM leads" + (" WHERE key IN (SELECT key FROM lead_hunts WHERE hunt_id=?)" if hunt else "")
    for r in c.execute(sql, (int(hunt),) if hunt else ()):
        d, i = json.loads(r["data"]), json.loads(r["intel"])
        if i.get("site_kind") == "próprio" or i.get("closed") or not i.get("tel"):
            continue
        nm = g.brand(d.get("title", ""), d.get("category", ""))
        url = g.diag_url(r["diag_slug"]) if r["diag_slug"] else ""
        segunda = (f"Prontinho! Aqui está o diagnóstico gratuito de {nm}, com os gráficos e tudo que dá pra melhorar no Google e no ChatGPT:\n\n{url}\n\n"
                   "Abre no celular mesmo. Qualquer dúvida é só me chamar aqui.") if url else ""
        cards.append({"key": r["key"], "nota": nota_foco(d, i), "nome": d.get("title", ""), "cat": d.get("category", ""),
                      "bairro": (d.get("complete_address") or {}).get("borough", "") if isinstance(d.get("complete_address"), dict) else "",
                      "tel": d.get("phone", ""), "num": i.get("tel"), "celular": bool(i.get("mobile")),
                      "rev": i.get("reviews") or 0, "rat": i.get("rating") or 0, "gaps": lacunas(d, i),
                      "maps": d.get("link", ""), "diag": url, "msg1": i.get("pitch", ""), "msg2": segunda,
                      "marca": marca.get(r["key"]), "insta": bool(i.get("instagram")), "msg3": acompanhamento(d) if g.is_auto(d.get("category", ""), d, d.get("title", "")) else ""})
    # 1º quem cuida da marca (nota visual, Instagram conta como sinal), depois celular, depois a nota do foco
    cards.sort(key=lambda x: (-((x["marca"] if x["marca"] is not None else 1) + (0.5 if x["insta"] else 0)), -x["celular"], -x["nota"]))
    SELO = {3: ("marca forte", "m3"), 2: ("marca ok", "m2"), 1: ("marca fraca", "m1"), 0: ("sem foto própria", "m0")}
    e = lambda s: html.escape(str(s), quote=True)
    items = []
    for n, x in enumerate(cards, 1):
        wa = f"https://wa.me/{x['num']}?text={urllib.parse.quote(x['msg1'])}"
        nota = str(round(float(x["rat"]), 1)).replace(".", ",")
        items.append(f"""<article class="card" data-key="{e(x['key'])}">
<header><span class="n">{n}</span><div class="t"><h2>{e(x['nome'])}</h2>
<p>{e(x['cat'])}{' · ' + e(x['bairro']) if x['bairro'] else ''} · {x['rev']} avaliações, nota {nota}</p></div>
<label class="ok"><input type="checkbox"> enviado</label></header>
<div class="tags">{f'<span class="{SELO[x["marca"]][1]}">{SELO[x["marca"]][0]}</span>' if x['marca'] is not None else ''}{'<span class="m2">tem Instagram</span>' if x['insta'] else ''}{''.join(f'<span>{e(t)}</span>' for t in x['gaps'])}{'' if x['celular'] else '<span class="fixo">telefone fixo: pode não ter WhatsApp</span>'}</div>
<div class="acts"><a class="wa" href="{e(wa)}" target="_blank" rel="noopener">Abrir no WhatsApp · {e(x['tel'])}</a>
<a href="{e(x['maps'])}" target="_blank" rel="noopener">Google Maps</a>{f'<a href="{e(x["diag"])}" target="_blank" rel="noopener">Diagnóstico</a>' if x['diag'] else ''}</div>
<div class="msg"><div class="mh"><b>1ª mensagem</b><button data-copy="m1">Copiar</button></div><pre id="m1">{e(x['msg1'])}</pre></div>
{f'<details class="msg"><summary><b>Quando responder EU QUERO</b></summary><div class="mh"><span></span><button data-copy="m2">Copiar</button></div><pre id="m2">{e(x["msg2"])}</pre></details>' if x['msg2'] else ''}
{f'<details class="msg"><summary><b>Acompanhamento: sistema da oficina</b></summary><div class="mh"><span></span><button data-copy="m3">Copiar</button></div><pre id="m3">{e(x["msg3"])}</pre></details>' if x['msg3'] else ''}
</article>""")
    page = f"""<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Abordagem · {len(cards)} empresas</title><style>
:root{{--bg:#f4f1ea;--card:#fffdf8;--ink:#1d1b16;--mut:#6b655a;--line:#e3ddd0;--wa:#1f8f4e;--acc:#c2410c}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--ink);font:15px/1.45 ui-sans-serif,system-ui,sans-serif}}
.top{{position:sticky;top:0;z-index:2;background:var(--ink);color:#f4f1ea;padding:12px 16px;display:flex;flex-wrap:wrap;gap:10px;align-items:center;justify-content:space-between}}
.top h1{{margin:0;font-size:17px;letter-spacing:.02em}}.top .ctl{{display:flex;gap:10px;align-items:center;flex-wrap:wrap}}
.top input[type=search]{{padding:7px 10px;border-radius:8px;border:0;min-width:200px}}.top label{{font-size:13px}}
.bar{{height:4px;background:#3a362e}}.bar i{{display:block;height:100%;background:var(--wa);width:0;transition:width .3s}}
main{{max-width:860px;margin:0 auto;padding:16px;display:grid;gap:14px}}
.card{{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:14px 16px}}
.card.done{{opacity:.5}}header{{display:flex;gap:12px;align-items:flex-start}}
.n{{flex:none;width:30px;height:30px;border-radius:50%;background:var(--ink);color:#fff;display:grid;place-items:center;font-weight:700;font-size:13px}}
.t{{flex:1;min-width:0}}h2{{margin:0;font-size:16px}}.t p{{margin:2px 0 0;color:var(--mut);font-size:13px}}
.ok{{flex:none;font-size:13px;display:flex;gap:6px;align-items:center;cursor:pointer}}
.tags{{display:flex;flex-wrap:wrap;gap:6px;margin:10px 0}}.tags span{{font-size:12px;background:#efe9dc;border-radius:20px;padding:2px 9px}}
.tags .m3{{background:#1d1b16;color:#f4f1ea}}.tags .m2{{background:#dbe7d3}}.tags .m1{{background:#efe9dc;color:var(--mut)}}.tags .m0{{background:#eee;color:#999}}
.tags .fixo{{background:#fde7d6;color:var(--acc)}}
.acts{{display:flex;flex-wrap:wrap;gap:8px;margin-bottom:10px}}.acts a{{font-size:13px;color:var(--ink);border:1px solid var(--line);border-radius:8px;padding:6px 10px;text-decoration:none}}
.acts a.wa{{background:var(--wa);color:#fff;border-color:var(--wa);font-weight:600}}
.msg{{border-top:1px dashed var(--line);padding-top:8px;margin-top:8px}}.mh{{display:flex;justify-content:space-between;align-items:center}}
summary{{cursor:pointer}}pre{{white-space:pre-wrap;font:14px/1.5 inherit;font-family:inherit;margin:6px 0 0;background:#f8f5ee;border-radius:8px;padding:10px}}
button{{font:inherit;font-size:13px;border:0;background:var(--ink);color:#fff;border-radius:8px;padding:6px 12px;cursor:pointer}}button.feito{{background:var(--wa)}}
@media (max-width:560px){{header{{flex-wrap:wrap}}.ok{{width:100%;justify-content:flex-end}}.top input[type=search]{{min-width:0;flex:1}}}}
</style></head><body>
<div class="top"><h1>Abordagem · <span id="cnt"></span></h1><div class="ctl"><input type="search" id="q" placeholder="Filtrar por nome, bairro, categoria">
<label><input type="checkbox" id="hide"> esconder enviados</label></div></div><div class="bar"><i id="bar"></i></div>
<main>{''.join(items)}</main>
<script>
const K='garimpo-enviados', st=JSON.parse(localStorage.getItem(K)||'{{}}'), cards=[...document.querySelectorAll('.card')];
function upd(){{const h=document.getElementById('hide').checked,q=document.getElementById('q').value.toLowerCase();let d=0;
cards.forEach(c=>{{const ok=!!st[c.dataset.key];d+=ok;c.classList.toggle('done',ok);c.querySelector('.ok input').checked=ok;
c.style.display=(h&&ok)||(q&&!c.textContent.toLowerCase().includes(q))?'none':''}});
document.getElementById('cnt').textContent=d+' de '+cards.length+' enviados';document.getElementById('bar').style.width=(100*d/cards.length)+'%'}}
cards.forEach(c=>{{c.querySelector('.ok input').onchange=ev=>{{ev.target.checked?st[c.dataset.key]=Date.now():delete st[c.dataset.key];localStorage.setItem(K,JSON.stringify(st));upd()}};
c.querySelectorAll('button[data-copy]').forEach(b=>b.onclick=async()=>{{const t=c.querySelector('#'+b.dataset.copy).textContent;
try{{await navigator.clipboard.writeText(t)}}catch(_){{const a=document.createElement('textarea');a.value=t;document.body.append(a);a.select();document.execCommand('copy');a.remove()}}
b.textContent='Copiado ✓';b.classList.add('feito');setTimeout(()=>{{b.textContent='Copiar';b.classList.remove('feito')}},1500)}})}});
document.getElementById('q').oninput=upd;document.getElementById('hide').onchange=upd;upd();
</script></body></html>"""
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    with open(dest, "w") as f:
        f.write(page)
    print(f"{len(cards)} empresas → {dest}")


if __name__ == "__main__":
    main()
