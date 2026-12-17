#!/usr/bin/env python3
"""
Gera os SVGs animados do perfil do GitHub de Rafael Dantas (viaautom).

  assets/stats.svg          cartão de estatísticas
  assets/linguagens.svg     linguagens mais usadas
  assets/contribuicoes.svg  gráfico de contribuições em 3D (isométrico)

Usa só a biblioteca padrão do Python. Os dados vêm da API GraphQL do GitHub.
Com o segredo GH_STATS_TOKEN (token pessoal com escopo "repo"), as estatísticas
incluem os repositórios privados; sem ele, usa o GITHUB_TOKEN do Actions e
conta só o que é público.

Uso:
  python scripts/gerar_perfil.py            # dados reais (precisa de token)
  python scripts/gerar_perfil.py --demo     # dados de exemplo, para testar
"""
import datetime as dt
import json
import math
import os
import random
import sys
import urllib.request
from html import escape
from pathlib import Path

USUARIO = os.environ.get("GH_USER", "viaautom")
SAIDA = Path(__file__).resolve().parent.parent / "assets"

# Paleta da Ibexdev (a mesma do banner)
FUNDO_1, FUNDO_2 = "#0b1220", "#111c2e"
BORDA = "#1f2d44"
TEXTO, TEXTO_2 = "#e6edf6", "#8ea0b8"
LARANJA, AZUL, CIANO = "#ff8a1f", "#2b6cb0", "#38b2ac"
FONTE = "'Segoe UI',Helvetica,Arial,sans-serif"


# ---------------------------------------------------------------- dados ----

CONSULTA = """
query($login: String!) {
  user(login: $login) {
    name
    createdAt
    followers { totalCount }
    contributionsCollection {
      totalCommitContributions
      totalPullRequestContributions
      totalIssueContributions
      restrictedContributionsCount
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount } }
      }
    }
    repositories(first: 100, ownerAffiliations: OWNER, isFork: false,
                 orderBy: {field: PUSHED_AT, direction: DESC}) {
      totalCount
      nodes {
        name isPrivate stargazerCount
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges { size node { name color } }
        }
      }
    }
  }
}
"""


def buscar_dados():
    token = os.environ.get("GH_STATS_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if not token:
        sys.exit("Defina GH_STATS_TOKEN ou GITHUB_TOKEN (ou rode com --demo).")
    corpo = json.dumps({"query": CONSULTA, "variables": {"login": USUARIO}}).encode()
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=corpo,
        headers={"Authorization": f"bearer {token}", "User-Agent": "perfil-viaautom"},
    )
    with urllib.request.urlopen(req, timeout=60) as r:
        resposta = json.load(r)
    if "errors" in resposta:
        sys.exit(f"Erro da API: {resposta['errors']}")
    return resposta["data"]["user"]


def dados_demo():
    random.seed(7)
    hoje = dt.date.today()
    inicio = hoje - dt.timedelta(days=364 + (hoje.weekday() + 1) % 7)
    semanas, dia = [], inicio
    while dia <= hoje:
        semana = []
        for _ in range(7):
            if dia > hoje:
                break
            n = 0 if random.random() < 0.55 else int(random.expovariate(0.25)) + 1
            semana.append({"date": dia.isoformat(), "contributionCount": n})
            dia += dt.timedelta(days=1)
        semanas.append({"contributionDays": semana})
    total = sum(d["contributionCount"] for s in semanas for d in s["contributionDays"])
    langs = [("Python", "#3572A5", 900), ("TypeScript", "#3178c6", 700),
             ("JavaScript", "#f1e05a", 420), ("HTML", "#e34c26", 300),
             ("PLpgSQL", "#336790", 120), ("CSS", "#563d7c", 90)]
    return {
        "name": "Rafael Dantas",
        "createdAt": "2019-03-01T00:00:00Z",
        "followers": {"totalCount": 12},
        "contributionsCollection": {
            "totalCommitContributions": int(total * 0.8),
            "totalPullRequestContributions": 9,
            "totalIssueContributions": 4,
            "restrictedContributionsCount": 150,
            "contributionCalendar": {"totalContributions": total, "weeks": semanas},
        },
        "repositories": {
            "totalCount": 22,
            "nodes": [{
                "name": "demo", "isPrivate": False, "stargazerCount": 3,
                "languages": {"edges": [
                    {"size": s * 1000, "node": {"name": n, "color": c}} for n, c, s in langs
                ]},
            }],
        },
    }


def resumir(u):
    cc = u["contributionsCollection"]
    dias = [d for s in cc["contributionCalendar"]["weeks"] for d in s["contributionDays"]]
    # sequências (streaks)
    atual = maior = corrida = 0
    for d in dias:
        corrida = corrida + 1 if d["contributionCount"] > 0 else 0
        maior = max(maior, corrida)
    for d in reversed(dias):
        if d["contributionCount"] > 0:
            atual += 1
        elif atual == 0 and d is dias[-1]:
            continue  # hoje ainda sem contribuição não quebra a sequência
        else:
            break

    linguagens = {}
    for repo in u["repositories"]["nodes"]:
        for e in repo["languages"]["edges"]:
            nome = e["node"]["name"]
            cor = e["node"]["color"] or TEXTO_2
            tam, _ = linguagens.get(nome, (0, cor))
            linguagens[nome] = (tam + e["size"], cor)
    top = sorted(linguagens.items(), key=lambda kv: -kv[1][0])[:6]
    soma = sum(v[0] for _, v in top) or 1

    return {
        "nome": u["name"] or USUARIO,
        "total": cc["contributionCalendar"]["totalContributions"],
        "commits": cc["totalCommitContributions"] + cc["restrictedContributionsCount"],
        "prs": cc["totalPullRequestContributions"],
        "issues": cc["totalIssueContributions"],
        "repos": u["repositories"]["totalCount"],
        "estrelas": sum(r["stargazerCount"] for r in u["repositories"]["nodes"]),
        "seguidores": u["followers"]["totalCount"],
        "seq_atual": atual,
        "seq_maior": maior,
        "semanas": cc["contributionCalendar"]["weeks"],
        "linguagens": [(n, c, t / soma) for n, (t, c) in top],
    }


# ------------------------------------------------------------ utilitários ---

def moldura(largura, altura, titulo, corpo, estilo=""):
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{largura}" height="{altura}" viewBox="0 0 {largura} {altura}" role="img" aria-label="{escape(titulo)}">
<defs>
<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{FUNDO_1}"/><stop offset="1" stop-color="{FUNDO_2}"/></linearGradient>
<linearGradient id="brilho" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="{LARANJA}" stop-opacity="0"/><stop offset=".5" stop-color="{LARANJA}" stop-opacity=".9"/><stop offset="1" stop-color="{LARANJA}" stop-opacity="0"/></linearGradient>
<style>
text{{font-family:{FONTE}}}
.tit{{fill:{TEXTO};font-size:17px;font-weight:700}}
.sub{{fill:{TEXTO_2};font-size:12px}}
.entra{{opacity:0;animation:entra .7s ease-out forwards}}
@keyframes entra{{from{{opacity:0;transform:translateY(10px)}}to{{opacity:1;transform:none}}}}
.borda{{animation:corre 4s linear infinite}}
@keyframes corre{{from{{transform:translateX(-{largura}px)}}to{{transform:translateX({largura}px)}}}}
{estilo}
</style>
</defs>
<rect width="{largura}" height="{altura}" rx="14" fill="url(#bg)" stroke="{BORDA}"/>
<g clip-path="inset(0 round 14px)"><rect class="borda" y="0" width="{largura}" height="2" fill="url(#brilho)"/></g>
{corpo}
</svg>
"""


def fmt(n):
    return f"{n:,}".replace(",", ".")


# ---------------------------------------------------------------- cartões ---

ICONES = {
    "commit": "M8 4a4 4 0 1 0 0 8a4 4 0 1 0 0-8zM0 8h4M12 8h4",
    "repo": "M3 2h9v12H3zM3 11h9M5 2v9",
    "estrela": "M8 1l2.2 4.5 4.8.7-3.5 3.4.8 4.9L8 12.2 3.7 14.5l.8-4.9L1 6.2l4.8-.7z",
    "pr": "M4 3v10M4 3a1.5 1.5 0 1 0 0 .1M12 13V6c0-2-1-3-3-3H7M12 13a1.5 1.5 0 1 0 0 .1",
    "fogo": "M8 1c1 3 4 4 4 8a4 4 0 0 1-8 0c0-2 1-3 2-4 0 2 1 3 2 3 0-3-1-5 0-7z",
    "pessoas": "M6 7a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5zM1 14c0-3 2-5 5-5s5 2 5 5M11 2.5a2.5 2.5 0 0 1 0 5M13 9c1.5.7 2 2.5 2 5",
}


def cartao_stats(r):
    L, A = 495, 215
    itens = [
        ("commit", "Contribuições no ano", fmt(r["total"])),
        ("fogo", "Sequência atual · recorde", f'{r["seq_atual"]} · {r["seq_maior"]} dias'),
        ("repo", "Repositórios", fmt(r["repos"])),
        ("pr", "Pull requests · issues", f'{r["prs"]} · {r["issues"]}'),
        ("estrela", "Estrelas recebidas", fmt(r["estrelas"])),
        ("pessoas", "Seguidores", fmt(r["seguidores"])),
    ]
    linhas = []
    for i, (ic, rotulo, valor) in enumerate(itens):
        col, lin = i % 2, i // 2
        x, y = 25 + col * 235, 92 + lin * 42
        atraso = 0.25 + i * 0.12
        linhas.append(
            f'<g class="entra" style="animation-delay:{atraso:.2f}s">'
            f'<g transform="translate({x},{y - 12})"><path d="{ICONES[ic]}" fill="none" '
            f'stroke="{LARANJA}" stroke-width="1.4" stroke-linejoin="round"/></g>'
            f'<text x="{x + 24}" y="{y - 1}" class="sub">{escape(rotulo)}</text>'
            f'<text x="{x + 24}" y="{y + 17}" fill="{TEXTO}" font-size="16" font-weight="700">{escape(valor)}</text></g>'
        )
    pulso = (f'<circle cx="{L - 32}" cy="34" r="5" fill="{LARANJA}">'
             f'<animate attributeName="r" values="4;6;4" dur="2s" repeatCount="indefinite"/></circle>'
             f'<circle cx="{L - 32}" cy="34" r="5" fill="none" stroke="{LARANJA}">'
             f'<animate attributeName="r" values="5;14" dur="2s" repeatCount="indefinite"/>'
             f'<animate attributeName="opacity" values=".8;0" dur="2s" repeatCount="indefinite"/></circle>')
    corpo = (f'<text x="25" y="40" class="tit entra">GitHub em números</text>'
             f'<text x="25" y="58" class="sub entra" style="animation-delay:.1s">Últimos 12 meses · atualizado todo dia</text>'
             + pulso + "".join(linhas))
    return moldura(L, A, "Estatísticas do GitHub de Rafael Dantas", corpo)


def cartao_linguagens(r):
    L, A = 495, 215
    barra_x, barra_y, barra_l = 25, 82, 445
    partes, x = [], barra_x
    for i, (nome, cor, frac) in enumerate(r["linguagens"]):
        w = max(frac * barra_l, 2)
        partes.append(
            f'<rect x="{x:.1f}" y="{barra_y}" width="{w:.1f}" height="10" fill="{cor}" '
            f'class="cresce" style="animation-delay:{0.2 + i * 0.12:.2f}s"/>'
        )
        x += w
    lista = []
    for i, (nome, cor, frac) in enumerate(r["linguagens"]):
        col, lin = i % 2, i // 2
        lx, ly = 25 + col * 235, 132 + lin * 28
        lista.append(
            f'<g class="entra" style="animation-delay:{0.5 + i * 0.1:.2f}s">'
            f'<circle cx="{lx + 5}" cy="{ly - 4}" r="5" fill="{cor}"/>'
            f'<text x="{lx + 18}" y="{ly}" fill="{TEXTO}" font-size="13">{escape(nome)}</text>'
            f'<text x="{lx + 205}" y="{ly}" text-anchor="end" class="sub">{frac * 100:.1f}%</text></g>'
        )
    estilo = (".cresce{transform-box:fill-box;transform-origin:left;transform:scaleX(0);"
              "animation:cresce .8s cubic-bezier(.2,.8,.2,1) forwards}"
              "@keyframes cresce{to{transform:scaleX(1)}}")
    corpo = (f'<text x="25" y="40" class="tit entra">Linguagens mais usadas</text>'
             f'<text x="25" y="58" class="sub entra" style="animation-delay:.1s">Por volume de código nos meus repositórios</text>'
             f'<clipPath id="pill"><rect x="{barra_x}" y="{barra_y}" width="{barra_l}" height="10" rx="5"/></clipPath>'
             f'<rect x="{barra_x}" y="{barra_y}" width="{barra_l}" height="10" rx="5" fill="{BORDA}"/>'
             f'<g clip-path="url(#pill)">{"".join(partes)}</g>' + "".join(lista))
    return moldura(L, A, "Linguagens mais usadas por Rafael Dantas", corpo, estilo)


def grafico_3d(r):
    """Calendário de contribuições como um 'skyline' isométrico."""
    L, A = 1000, 420
    semanas = r["semanas"]
    maximo = max((d["contributionCount"] for s in semanas for d in s["contributionDays"]), default=1) or 1
    ux, uy = 14.6, 3.0       # vetor de uma semana (para a direita)
    vx, vy = -5.2, 7.0       # vetor de um dia (para baixo)
    ox, oy = 175, 150        # origem: semana 0, domingo
    alt_max = 85
    cores = [("#1a2638", "#152030", "#111a28"),
             ("#2b4f7a", "#223f62", "#1a314d"),
             ("#2b6cb0", "#22568d", "#1a426c"),
             ("#38b2ac", "#2d8f8a", "#226b68"),
             ("#ff8a1f", "#cc6e19", "#995313")]

    def nivel(n):
        if n == 0:
            return 0
        f = n / maximo
        return 1 if f < .25 else 2 if f < .5 else 3 if f < .75 else 4

    def pts(*ps):
        return " ".join(f"{x:.1f},{y:.1f}" for x, y in ps)

    g = 0.82  # fração ocupada pela torre (o resto é o vão entre elas)
    blocos = []
    celulas = [(w, di, d) for w, s in enumerate(semanas)
               for di, d in enumerate(s["contributionDays"])]
    celulas.sort(key=lambda c: (c[0] * uy + c[1] * vy, c[0]))  # de trás para frente
    for w, di, d in celulas:
        n = d["contributionCount"]
        h = 2.5 + (math.sqrt(n / maximo) * alt_max if n else 0)
        x0, y0 = ox + w * ux + di * vx, oy + w * uy + di * vy
        P = (x0, y0)
        U = (x0 + ux * g, y0 + uy * g)
        V = (x0 + vx * g, y0 + vy * g)
        UV = (x0 + (ux + vx) * g, y0 + (uy + vy) * g)
        up = lambda q: (q[0], q[1] - h)
        topo, frente, lado = cores[nivel(n)]
        atraso = 0.3 + w * 0.03 + di * 0.012
        titulo = f'{d["date"]}: {n} contribuiç{"ão" if n == 1 else "ões"}'
        blocos.append(
            f'<g class="b" style="animation-delay:{atraso:.2f}s"><title>{titulo}</title>'
            f'<polygon points="{pts(up(V), up(UV), UV, V)}" fill="{frente}"/>'
            f'<polygon points="{pts(up(U), up(UV), UV, U)}" fill="{lado}"/>'
            f'<polygon points="{pts(up(P), up(U), up(UV), up(V))}" fill="{topo}"/></g>'
        )

    legenda = "".join(
        f'<rect x="{L - 205 + i * 20}" y="{A - 36}" width="14" height="14" rx="3" fill="{c[0]}"/>'
        for i, c in enumerate(cores)
    )
    estilo = (".b{transform-box:fill-box;transform-origin:50% 100%;transform:scaleY(0);"
              "animation:sobe .9s cubic-bezier(.2,.9,.25,1.15) forwards}"
              "@keyframes sobe{to{transform:scaleY(1)}}"
              ".flut{animation:flut 6s ease-in-out infinite}"
              "@keyframes flut{50%{transform:translateY(-4px)}}")
    corpo = (
        f'<text x="30" y="44" class="tit entra" font-size="20">Contribuições em 3D</text>'
        f'<text x="30" y="64" class="sub entra" style="animation-delay:.1s">Cada torre é um dia dos últimos 12 meses · a altura é o volume de trabalho</text>'
        f'<g class="entra" style="animation-delay:.2s">'
        f'<text x="30" y="{A - 72}" fill="{LARANJA}" font-size="34" font-weight="800">{fmt(r["total"])}</text>'
        f'<text x="30" y="{A - 50}" class="sub">contribuições no ano</text>'
        f'<text x="30" y="{A - 24}" fill="{TEXTO}" font-size="13">🔥 recorde de {r["seq_maior"]} dias seguidos</text></g>'
        f'<g class="flut">{"".join(blocos)}</g>'
        f'<text x="{L - 245}" y="{A - 25}" class="sub">menos</text>{legenda}'
        f'<text x="{L - 102}" y="{A - 25}" class="sub">mais</text>'
    )
    return moldura(L, A, "Gráfico 3D de contribuições de Rafael Dantas", corpo, estilo)


# ------------------------------------------------------------------ main ----

def main():
    usuario = dados_demo() if "--demo" in sys.argv else buscar_dados()
    r = resumir(usuario)
    SAIDA.mkdir(parents=True, exist_ok=True)
    (SAIDA / "stats.svg").write_text(cartao_stats(r), encoding="utf-8")
    (SAIDA / "linguagens.svg").write_text(cartao_linguagens(r), encoding="utf-8")
    (SAIDA / "contribuicoes.svg").write_text(grafico_3d(r), encoding="utf-8")
    print(f"SVGs gerados em {SAIDA} · {r['total']} contribuições, {r['repos']} repositórios")


if __name__ == "__main__":
    main()
